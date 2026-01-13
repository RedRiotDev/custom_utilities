#!/usr/bin/env python3
"""
Systemd User Service Manager GUI - Tkinter

Manage starting/stopping user-level systemd services named in a JSON db.

(as of january 13 2026) AI claims:
- User permissions only; controls --user systemctl services.
- Validates service names (alphanumeric, dash, underscore).
- JSON file db.json with restrictive permissions to store service list.
- Uses subprocess without shell for secure execution.

Disclaimer:
    This script has been written (as of january 13 2026) entirely by Perplexity AI
    With human testing for the working features from the front-end side.
"""

import tkinter as tk
from tkinter import messagebox, simpledialog, scrolledtext
import stat
import subprocess
import re

import psutil
import getpass
import json
import os

class SystemdServiceManagerApp(tk.Tk):
    STORAGE_FILE = "db.json"

    def __init__(self):
        super().__init__()
        self.title("Systemd User Service Manager")
        self.geometry("1200x800")

        self.processes = self._load_processes()
        self.checkbox_vars = {}
        self._build_ui()

    def _load_processes(self):
        # Default user-level services including 'tor' assuming user has tor.service configured
        default_services = [
            "monerod",
            "opentabletdriver",
            "tor",          # User-level tor.service
            "i2pd"
        ]
        if os.path.exists(self.STORAGE_FILE):
            try:
                with open(self.STORAGE_FILE, "r") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        return [str(proc).lower() for proc in data]
            except Exception as e:
                messagebox.showwarning("Load Error", f"Failed to load service list: {e}")
        return default_services

    def _save_processes(self):
        try:
            with open(self.STORAGE_FILE, "w") as f:
                json.dump(self.processes, f)
            os.chmod(self.STORAGE_FILE, stat.S_IRUSR | stat.S_IWUSR)  # User read/write only
        except Exception as e:
            messagebox.showwarning("Save Error", f"Failed to save services: {e}")

    def _build_ui(self):
        left_frame = tk.Frame(self)
        left_frame.pack(side=tk.LEFT, fill=tk.Y, padx=10, pady=10)

        tk.Label(left_frame, text="Manage Service Names:", font=("Arial", 12, 'bold')).pack(anchor=tk.W, pady=5)

        self.process_listbox = tk.Listbox(left_frame, height=12, selectmode=tk.MULTIPLE)
        self.process_listbox.pack(fill=tk.BOTH, expand=True)
        self._update_process_listbox()

        add_btn = tk.Button(left_frame, text="Add Service", command=self._add_process)
        add_btn.pack(fill=tk.X, pady=(8, 4))

        remove_btn = tk.Button(left_frame, text="Remove Selected", command=self._remove_selected_process)
        remove_btn.pack(fill=tk.X, pady=4)

        center_frame = tk.Frame(self)
        center_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10, pady=10)

        tk.Label(center_frame, text="Select Services to Start/Stop:", font=("Arial", 12, 'bold')).pack(anchor=tk.W, pady=5)

        checkbox_canvas = tk.Canvas(center_frame)
        scrollbar = tk.Scrollbar(center_frame, orient="vertical", command=checkbox_canvas.yview)
        self.checkbox_frame = tk.Frame(checkbox_canvas)

        self.checkbox_frame.bind(
            "<Configure>",
            lambda e: checkbox_canvas.configure(scrollregion=checkbox_canvas.bbox("all"))
        )

        checkbox_canvas.create_window((0, 0), window=self.checkbox_frame, anchor='nw')
        checkbox_canvas.configure(yscrollcommand=scrollbar.set)

        checkbox_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self._update_checkboxes()

        self.start_btn = tk.Button(center_frame, text="Start Selected Services", command=self._start_selected)
        self.start_btn.pack(pady=8)

        self.stop_btn = tk.Button(center_frame, text="Stop Selected Services", command=self._stop_selected)
        self.stop_btn.pack(pady=8)

        self.stop_all_btn = tk.Button(center_frame, text="Stop All Services", command=self._stop_all)
        self.stop_all_btn.pack(pady=8)

        right_frame = tk.Frame(self)
        right_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10, pady=10)

        tk.Label(right_frame, text="Output:", font=("Arial", 12, 'bold')).pack(anchor=tk.W, pady=5)

        self.output_text = scrolledtext.ScrolledText(right_frame, state='disabled', wrap=tk.WORD, height=25)
        self.output_text.pack(fill=tk.BOTH, expand=True)

    def _update_process_listbox(self):
        self.process_listbox.delete(0, tk.END)
        for proc in self.processes:
            self.process_listbox.insert(tk.END, proc)

    def _add_process(self):
        new_proc = simpledialog.askstring("Add Service", "Enter systemd user service name (alphanumeric, '-', '_' only):")
        if new_proc:
            new_proc = new_proc.strip().lower()
            if new_proc == "":
                messagebox.showwarning("Invalid Input", "Service name cannot be empty.")
                return
            if not re.match(r'^[a-z0-9_-]+$', new_proc):
                messagebox.showwarning("Invalid Input", "Service name contains invalid characters.")
                return
            if new_proc in self.processes:
                messagebox.showinfo("Duplicate Entry", f"Service '{new_proc}' already exists.")
                return
            self.processes.append(new_proc)
            self._update_process_listbox()
            self._update_checkboxes()
            self._save_processes()

    def _remove_selected_process(self):
        selected_indices = self.process_listbox.curselection()
        if not selected_indices:
            messagebox.showwarning("No Selection", "Please select one or more services to remove.")
            return
        for index in reversed(selected_indices):
            proc_name = self.process_listbox.get(index)
            if proc_name in self.processes:
                self.processes.remove(proc_name)
        self._update_process_listbox()
        self._update_checkboxes()
        self._save_processes()

    def _update_checkboxes(self):
        for widget in self.checkbox_frame.winfo_children():
            widget.destroy()
        self.checkbox_vars.clear()
        for proc in self.processes:
            var = tk.BooleanVar(value=False)
            cb = tk.Checkbutton(self.checkbox_frame, text=proc, variable=var)
            cb.pack(anchor=tk.W)
            self.checkbox_vars[proc] = var

    def _run_systemctl_command(self, action, service_name):
        try:
            completed = subprocess.run(
                ["systemctl", "--user", action, f"{service_name}.service"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=True,
                text=True
            )
            return True, completed.stdout.strip()
        except subprocess.CalledProcessError as e:
            return False, e.stderr.strip()

    def _is_service_active(self, service_name):
        try:
            completed = subprocess.run(
                ["systemctl", "--user", "is-active", f"{service_name}.service"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=True,
                text=True
            )
            return completed.stdout.strip() == "active"
        except subprocess.CalledProcessError:
            return False

    def _start_selected(self):
        selected_services = [proc for proc, var in self.checkbox_vars.items() if var.get()]
        self._write_output("")
        if not selected_services:
            self._write_output("No services selected for starting.\n")
            return
        self.start_btn.config(state=tk.DISABLED)
        try:
            for svc in selected_services:
                if self._is_service_active(svc):
                    self._write_output(f"Service '{svc}' is already running.\n")
                else:
                    success, output = self._run_systemctl_command("start", svc)
                    if success:
                        self._write_output(f"Started service: {svc}\n")
                    else:
                        self._write_output(f"Failed to start {svc}: {output}\n")
        finally:
            self.start_btn.config(state=tk.NORMAL)

    def _stop_selected(self):
        selected_services = [proc for proc, var in self.checkbox_vars.items() if var.get()]
        self._write_output("")
        if not selected_services:
            self._write_output("No services selected for stopping.\n")
            return
        self.stop_btn.config(state=tk.DISABLED)
        try:
            for svc in selected_services:
                if not self._is_service_active(svc):
                    self._write_output(f"Service '{svc}' is not running.\n")
                else:
                    success, output = self._run_systemctl_command("stop", svc)
                    if success:
                        self._write_output(f"Stopped service: {svc}\n")
                    else:
                        self._write_output(f"Failed to stop {svc}: {output}\n")
        finally:
            self.stop_btn.config(state=tk.NORMAL)

    def _stop_all(self):
        self._write_output("")
        self.stop_all_btn.config(state=tk.DISABLED)
        try:
            for svc in self.processes:
                if not self._is_service_active(svc):
                    self._write_output(f"Service '{svc}' is not running.\n")
                else:
                    success, output = self._run_systemctl_command("stop", svc)
                    if success:
                        self._write_output(f"Stopped service: {svc}\n")
                    else:
                        self._write_output(f"Failed to stop {svc}: {output}\n")
        finally:
            self.stop_all_btn.config(state=tk.NORMAL)

    def _write_output(self, message):
        self.output_text.config(state='normal')
        self.output_text.insert(tk.END, message)
        self.output_text.see(tk.END)
        self.output_text.config(state='disabled')

if __name__ == "__main__":
    app = SystemdServiceManagerApp()
    app.mainloop()
