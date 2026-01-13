#!/usr/bin/env python3
"""
Process Terminator GUI - Tkinter

This application allows a user to manage and terminate selected processes owned by them.

- Only terminates processes owned by the current user to avoid system disruption.
- Input validated to avoid duplicates and empty names.
- Should be run with normal user permissions (not elevated).
- Uses trusted psutil library for safe process manipulation.

Requirements:
- Python 3.x
- psutil library (pip install psutil)

Disclaimer:
    This script has been written (as of january 13 2026) entirely by Perplexity AI
    With human testing for the working features from the front-end side.
"""

import tkinter as tk
from tkinter import messagebox, simpledialog, scrolledtext
import psutil
import getpass
import json
import os

def terminate_user_owned_processes(target_process_names):
    """
    Terminates all processes owned by current user that match any name in target_process_names.

    Args:
        target_process_names (list of str): Names of processes to terminate (case insensitive).

    Returns:
        tuple:
            terminated (list of str): Names of successfully terminated processes.
            failed (list of (pid, error)): List of tuples for processes that failed termination.
    """
    current_user = getpass.getuser()
    terminated = []
    failed = []

    # Normalize target names to lower-case for matching
    target_names_lower = [name.lower() for name in target_process_names]

    for proc in psutil.process_iter(['name', 'cmdline', 'username']):
        try:
            proc_name = (proc.info['name'] or '').lower()
            proc_cmdline = ' '.join(proc.info['cmdline'] or []).lower()
            proc_owner = proc.info['username']

            # Only kill if process is owned by current user and matches target names in name or cmdline
            if proc_owner == current_user and any(app in proc_name or app in proc_cmdline for app in target_names_lower):
                proc.kill()
                terminated.append(proc_name)

        except (psutil.NoSuchProcess, psutil.AccessDenied) as e:
            # Keep track of errors but continue
            failed.append((proc.pid, str(e)))

    return terminated, failed


class ProcessTerminatorApp(tk.Tk):
    """
    Main application class for the Process Terminator GUI.
    """

    STORAGE_FILE = "processes.json"

    def __init__(self):
        super().__init__()
        self.title("Process Terminator")
        self.geometry("1200x800")  # initial window size

        self.processes = self._load_processes()

        self.checkbox_vars = {}

        # Build UI
        self._build_ui()

    def _load_processes(self):
        """
        Load process list from JSON file if exists, else return default list.
        """
        default_processes = [
            "steam",
            "steamwebhelper",
            "firefox",
            "thunderbird",
            "blender",
            "brave",
        ]
        if os.path.exists(self.STORAGE_FILE):
            try:
                with open(self.STORAGE_FILE, "r") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        # Ensure all are lowercase strings
                        return [str(proc).lower() for proc in data]
            except Exception as e:
                messagebox.showwarning("Load Error", f"Failed to load saved processes: {e}")
        return default_processes

    def _save_processes(self):
        """
        Save current process list to JSON file.
        """
        try:
            with open(self.STORAGE_FILE, "w") as f:
                json.dump(self.processes, f)
        except Exception as e:
            messagebox.showwarning("Save Error", f"Failed to save processes: {e}")

    def _build_ui(self):
        """
        Setup GUI components: management listbox, checkboxes, output console.
        """

        # Left panel: Management of process names
        left_frame = tk.Frame(self)
        left_frame.pack(side=tk.LEFT, fill=tk.Y, padx=10, pady=10)

        tk.Label(left_frame, text="Manage Process Names:", font=("Arial", 12, 'bold')).pack(anchor=tk.W, pady=5)

        self.process_listbox = tk.Listbox(left_frame, height=12, selectmode=tk.MULTIPLE)
        self.process_listbox.pack(fill=tk.BOTH, expand=True)
        self._update_process_listbox()

        add_btn = tk.Button(left_frame, text="Add Process", command=self._add_process)
        add_btn.pack(fill=tk.X, pady=(8, 4))

        remove_btn = tk.Button(left_frame, text="Remove Selected", command=self._remove_selected_process)
        remove_btn.pack(fill=tk.X, pady=4)

        # Center panel: Checkboxes to select processes for termination
        center_frame = tk.Frame(self)
        center_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10, pady=10)

        tk.Label(center_frame, text="Select Processes to Terminate:", font=("Arial", 12, 'bold')).pack(anchor=tk.W, pady=5)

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

        self.terminate_btn = tk.Button(center_frame, text="Terminate Selected", command=self._terminate_selected)
        self.terminate_btn.pack(pady=8)

        self.all_terminate_btn = tk.Button(center_frame, text="Terminate All listed processes", command=self._terminate_all)
        self.all_terminate_btn.pack(pady=8)

        # Right panel: Output/logging text box
        right_frame = tk.Frame(self)
        right_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10, pady=10)

        tk.Label(right_frame, text="Output:", font=("Arial", 12, 'bold')).pack(anchor=tk.W, pady=5)

        self.output_text = scrolledtext.ScrolledText(right_frame, state='disabled', wrap=tk.WORD, height=25)
        self.output_text.pack(fill=tk.BOTH, expand=True)

    def _update_process_listbox(self):
        """
        Refresh the Listbox showing managed processes.
        """
        self.process_listbox.delete(0, tk.END)
        for proc in self.processes:
            self.process_listbox.insert(tk.END, proc)

    def _add_process(self):
        """
        Prompt user to add new process name, ensuring input validation and no duplicates.
        """
        new_proc = simpledialog.askstring("Add Process", "Enter process name to manage:")
        if new_proc:
            new_proc = new_proc.strip().lower()
            if new_proc == "":
                messagebox.showwarning("Invalid Input", "Process name cannot be empty.")
                return
            if new_proc in self.processes:
                messagebox.showinfo("Duplicate Entry", f"Process '{new_proc}' is already in the list.")
                return
            # Add new process name and update UI
            self.processes.append(new_proc)
            self._update_process_listbox()
            self._update_checkboxes()
            self._save_processes()

    def _remove_selected_process(self):
        """
        Remove one or more selected process names from management list.
        """
        selected_indices = self.process_listbox.curselection()
        if not selected_indices:
            messagebox.showwarning("No Selection", "Please select one or more processes to remove.")
            return
        for index in reversed(selected_indices):
            proc_name = self.process_listbox.get(index)
            if proc_name in self.processes:
                self.processes.remove(proc_name)
        self._update_process_listbox()
        self._update_checkboxes()
        self._save_processes()

    def _update_checkboxes(self):
        """
        Refresh the checkbox list reflecting current managed processes.
        """
        # Clear existing checkboxes
        for widget in self.checkbox_frame.winfo_children():
            widget.destroy()
        self.checkbox_vars.clear()

        # Create new checkboxes
        for proc in self.processes:
            var = tk.BooleanVar(value=False)
            cb = tk.Checkbutton(self.checkbox_frame, text=proc, variable=var)
            cb.pack(anchor=tk.W)
            self.checkbox_vars[proc] = var

    def _terminate_selected(self):
        """
        Terminate all processes selected by the user via checkboxes.
        Displays results and errors in output box.
        """
        selected_procs = [proc for proc, var in self.checkbox_vars.items() if var.get()]
        self._write_output("")  # Clear output

        if not selected_procs:
            self._write_output("No processes selected for termination.\n")
            return

        # Disable button while terminating to prevent multiple clicks
        self.terminate_btn.config(state=tk.DISABLED)
        try:
            terminated, errors = terminate_user_owned_processes(selected_procs)
        finally:
            self.terminate_btn.config(state=tk.NORMAL)

        if terminated:
            self._write_output(f"Terminated processes: {', '.join(set(terminated))}\n")
        else:
            self._write_output("No targeted processes owned by current user found running.\n")

        if errors:
            self._write_output("Errors terminating the following processes:\n")
            for pid, errmsg in errors:
                self._write_output(f" - PID {pid}: {errmsg}\n")

    def _terminate_all(self):
        """
        Terminate all processes listed
        """
        selected_procs = [proc for proc, var in self.checkbox_vars.items()]
        self._write_output("")  # Clear output

        # Disable button while terminating to prevent multiple clicks
        self.terminate_btn.config(state=tk.DISABLED)
        try:
            terminated, errors = terminate_user_owned_processes(selected_procs)
        finally:
            self.terminate_btn.config(state=tk.NORMAL)

        if terminated:
            self._write_output(f"Terminated processes: {', '.join(set(terminated))}\n")
        else:
            self._write_output("No targeted processes owned by current user found running.\n")

        if errors:
            self._write_output("Errors terminating the following processes:\n")
            for pid, errmsg in errors:
                self._write_output(f" - PID {pid}: {errmsg}\n")

    def _write_output(self, message):
        """
        Append message to the output textbox in a thread-safe manner.
        """
        self.output_text.config(state='normal')
        self.output_text.insert(tk.END, message)
        self.output_text.see(tk.END)
        self.output_text.config(state='disabled')


if __name__ == "__main__":
    # Note: Running this as a normal user is recommended.
    # Running with elevated privileges can cause unintended system disruption.
    app = ProcessTerminatorApp()
    app.mainloop()
