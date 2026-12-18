#!/usr/bin/env python3
"""Muse Launcher for Linux: a small desktop account manager for Chromium."""

import os
import subprocess
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from muse_launcher_core import (
    Account,
    browser_command,
    data_directory,
    export_accounts,
    find_browser,
    import_accounts,
    load_accounts,
    merge_imported,
    next_account_id,
    normalize_custom_url,
    normalize_proxy,
    normalize_timezone,
    remove_profile_directory,
    save_accounts,
    timezone_options,
)

TIMEZONE_OPTIONS = timezone_options()


class AccountDialog(tk.Toplevel):
    def __init__(self, parent, account=None):
        super().__init__(parent)
        self.title("Edit account" if account else "Add account")
        self.resizable(False, False)
        self.transient(parent)
        self.result = None
        self.account = account

        body = ttk.Frame(self, padding=18)
        body.grid(row=0, column=0, sticky="nsew")
        body.columnconfigure(1, weight=1)

        self.name_var = tk.StringVar(value=account.name if account else "")
        self.avatar_var = tk.StringVar(value=account.avatar if account else "m")
        self.proxy_var = tk.StringVar(value=account.proxy if account else "")
        self.tags_var = tk.StringVar(value=", ".join(account.tags or []) if account else "")
        self.url_var = tk.StringVar(value=account.custom_url if account else "")
        self.timezone_var = tk.StringVar(value=account.timezone if account else "")

        fields = (
            ("Name", self.name_var),
            ("Text avatar", self.avatar_var),
            ("Custom URL", self.url_var),
            ("Custom time zone", self.timezone_var),
            ("Proxy", self.proxy_var),
            ("Tags (comma-separated)", self.tags_var),
        )
        for row, (label, variable) in enumerate(fields):
            ttk.Label(body, text=label).grid(row=row, column=0, sticky="w", padx=(0, 12), pady=7)
            if label == "Custom time zone":
                entry = ttk.Combobox(body, textvariable=variable, values=TIMEZONE_OPTIONS,
                                     width=45, state="normal")
                entry.bind("<KeyRelease>", self._filter_timezones)
                self.timezone_entry = entry
            else:
                entry = ttk.Entry(body, textvariable=variable, width=48)
            entry.grid(row=row, column=1, sticky="ew", pady=7)
            if row == 0:
                self.name_entry = entry

        ttk.Label(
            body,
            text="Leave Custom URL blank to open muse.ai. Use an IANA time-zone ID such as Asia/Kolkata; blank follows the computer. Proxy credentials are not supported by the Linux edition.",
            wraplength=500,
            justify="left",
        ).grid(row=6, column=0, columnspan=2, sticky="w", pady=(6, 12))

        buttons = ttk.Frame(body)
        buttons.grid(row=7, column=0, columnspan=2, sticky="e")
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="right", padx=(8, 0))
        ttk.Button(buttons, text="Save", command=self._save).pack(side="right")

        self.bind("<Escape>", lambda _event: self.destroy())
        self.bind("<Return>", lambda _event: self._save())
        self.grab_set()
        self.name_entry.focus_set()
        self.wait_visibility()
        self.name_entry.focus_force()

    def _filter_timezones(self, event):
        if event.keysym in ("Return", "Escape", "Up", "Down", "Tab", "Shift_L", "Control_L", "Alt_L"):
            return
        query = self.timezone_var.get().strip().lower()
        matches = [zone for zone in TIMEZONE_OPTIONS if query in zone.lower()] if query else TIMEZONE_OPTIONS
        self.timezone_entry.configure(values=matches)

    def _save(self):
        name = self.name_var.get().strip()
        if not name:
            messagebox.showerror("Name required", "Enter a name for this account.", parent=self)
            return
        try:
            proxy = normalize_proxy(self.proxy_var.get())
            custom_url = normalize_custom_url(self.url_var.get())
            timezone = normalize_timezone(self.timezone_var.get())
        except ValueError as exc:
            messagebox.showerror("Invalid account setting", str(exc), parent=self)
            return
        tags = []
        for item in self.tags_var.get().split(","):
            value = item.strip()
            if value and value not in tags:
                tags.append(value)
        account_id = self.account.id if self.account else 0
        self.result = Account(
            account_id,
            name,
            self.avatar_var.get().strip() or "m",
            proxy,
            tags,
            custom_url,
            timezone,
        )
        self.destroy()


class MuseLauncherApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Muse Launcher for Linux")
        self.root.geometry("900x580")
        self.root.minsize(740, 470)
        self.data_dir = data_directory()
        self.storage_error = None
        try:
            self.accounts = load_accounts(self.data_dir / "accounts.json")
        except ValueError as exc:
            self.accounts = []
            self.storage_error = str(exc)
            messagebox.showerror(
                "Account data could not be loaded",
                "Your existing account file was left untouched. Import a valid JSON backup before saving changes.\n\n{}".format(exc),
                parent=root,
            )

        self._build_ui()
        self._refresh_accounts()
        self._update_browser_status()

    def _build_ui(self):
        outer = ttk.Frame(self.root, padding=16)
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(1, weight=1)

        header = ttk.Frame(outer)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text="Muse Launcher", font=("TkDefaultFont", 18, "bold")).grid(row=0, column=0, sticky="w")
        ttk.Label(header, text="Linux desktop · isolated Chromium profile per account").grid(row=1, column=0, sticky="w", pady=(3, 0))
        ttk.Button(header, text="Import backup…", command=self._import_backup).grid(row=0, column=1, rowspan=2, padx=(8, 0))
        ttk.Button(header, text="Export backup…", command=self._export_backup).grid(row=0, column=2, rowspan=2, padx=(8, 0))

        content = ttk.Frame(outer)
        content.grid(row=1, column=0, sticky="nsew")
        content.columnconfigure(0, weight=2, minsize=230)
        content.columnconfigure(1, weight=3, minsize=350)
        content.rowconfigure(0, weight=1)

        account_frame = ttk.LabelFrame(content, text="Accounts", padding=10)
        account_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        account_frame.columnconfigure(0, weight=1)
        account_frame.rowconfigure(0, weight=1)
        self.account_list = tk.Listbox(account_frame, activestyle="dotbox", exportselection=False)
        self.account_list.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(account_frame, orient="vertical", command=self.account_list.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.account_list.configure(yscrollcommand=scrollbar.set)
        self.account_list.bind("<<ListboxSelect>>", lambda _event: self._show_selected())
        self.account_list.bind("<Double-Button-1>", lambda _event: self._launch_selected())

        list_buttons = ttk.Frame(account_frame)
        list_buttons.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        for col in range(3):
            list_buttons.columnconfigure(col, weight=1)
        ttk.Button(list_buttons, text="Add", command=self._add_account).grid(row=0, column=0, sticky="ew", padx=(0, 4))
        ttk.Button(list_buttons, text="Edit", command=self._edit_selected).grid(row=0, column=1, sticky="ew", padx=4)
        ttk.Button(list_buttons, text="Delete", command=self._delete_selected).grid(row=0, column=2, sticky="ew", padx=(4, 0))

        detail = ttk.LabelFrame(content, text="Selected account", padding=16)
        detail.grid(row=0, column=1, sticky="nsew")
        detail.columnconfigure(0, weight=1)
        self.avatar_label = ttk.Label(detail, text="m", font=("TkDefaultFont", 24, "bold"), anchor="center", width=4)
        self.avatar_label.grid(row=0, column=0, sticky="w", pady=(0, 10))
        self.name_label = ttk.Label(detail, text="No account selected", font=("TkDefaultFont", 15, "bold"))
        self.name_label.grid(row=1, column=0, sticky="w")
        self.tags_label = ttk.Label(detail, text="", wraplength=390)
        self.tags_label.grid(row=2, column=0, sticky="w", pady=(6, 12))
        ttk.Separator(detail).grid(row=3, column=0, sticky="ew", pady=8)
        self.url_label = ttk.Label(detail, text="Home URL: —", wraplength=390, justify="left")
        self.url_label.grid(row=4, column=0, sticky="w", pady=(4, 0))
        self.timezone_label = ttk.Label(detail, text="Time zone: —", wraplength=390, justify="left")
        self.timezone_label.grid(row=5, column=0, sticky="w", pady=(6, 0))
        self.proxy_label = ttk.Label(detail, text="Network: —", wraplength=390, justify="left")
        self.proxy_label.grid(row=6, column=0, sticky="w", pady=(6, 0))
        ttk.Label(
            detail,
            text="Cookies and site storage are kept locally in a separate Chromium profile for each account.",
            wraplength=390,
            justify="left",
        ).grid(row=7, column=0, sticky="w", pady=(14, 18))
        self.launch_button = ttk.Button(detail, text="Open Muse", command=self._launch_selected)
        self.launch_button.grid(row=8, column=0, sticky="ew")

        footer = ttk.Frame(outer)
        footer.grid(row=2, column=0, sticky="ew", pady=(12, 0))
        footer.columnconfigure(0, weight=1)
        self.status_label = ttk.Label(footer, text="")
        self.status_label.grid(row=0, column=0, sticky="w")
        ttk.Button(footer, text="Open data folder", command=self._open_data_folder).grid(row=0, column=1, sticky="e")

    def _update_browser_status(self):
        try:
            browser = find_browser()
            self.status_label.configure(text="Browser: {} · Data: {}".format(Path(browser).name, self.data_dir))
        except FileNotFoundError:
            self.status_label.configure(text="No Chromium-based browser found · install Chromium or set MUSE_LAUNCHER_BROWSER")

    def _refresh_accounts(self, selected_id=None):
        self.account_list.delete(0, tk.END)
        selected_index = None
        for index, account in enumerate(self.accounts):
            tags = " · {}".format(", ".join(account.tags)) if account.tags else ""
            self.account_list.insert(tk.END, "{}  {}{}".format(account.avatar or "m", account.name, tags))
            if account.id == selected_id:
                selected_index = index
        if selected_index is None and self.accounts:
            selected_index = 0
        if selected_index is not None:
            self.account_list.selection_set(selected_index)
            self.account_list.activate(selected_index)
        self._show_selected()

    def _selected_account(self):
        selection = self.account_list.curselection()
        if not selection:
            return None
        index = selection[0]
        return self.accounts[index] if 0 <= index < len(self.accounts) else None

    def _show_selected(self):
        account = self._selected_account()
        if account is None:
            self.avatar_label.configure(text="m")
            self.name_label.configure(text="No account selected")
            self.tags_label.configure(text="Add an account to create a separate Muse login environment.")
            self.url_label.configure(text="Home URL: —")
            self.timezone_label.configure(text="Time zone: —")
            self.proxy_label.configure(text="Network: —")
            self.launch_button.configure(state="disabled")
            return
        self.avatar_label.configure(text=account.avatar or "m")
        self.name_label.configure(text=account.name)
        self.tags_label.configure(text="Tags: {}".format(", ".join(account.tags)) if account.tags else "No tags")
        self.url_label.configure(text="Home URL: {}".format(account.custom_url or "https://muse.ai/ (default)"))
        self.timezone_label.configure(text="Time zone: {}".format(account.timezone or "System default"))
        self.proxy_label.configure(text="Network: {}".format(account.proxy or "Direct / system"))
        self.launch_button.configure(state="normal")

    def _save(self):
        if self.storage_error:
            messagebox.showerror(
                "Account file not loaded",
                "Import a valid backup before saving changes. Your existing file remains untouched until then.",
                parent=self.root,
            )
            return False
        try:
            save_accounts(self.accounts, self.data_dir / "accounts.json")
            return True
        except (OSError, ValueError) as exc:
            messagebox.showerror("Could not save accounts", str(exc), parent=self.root)
            return False

    def _add_account(self):
        dialog = AccountDialog(self.root)
        self.root.wait_window(dialog)
        if dialog.result is None:
            return
        dialog.result.id = next_account_id(self.accounts)
        self.accounts.append(dialog.result)
        if self._save():
            self._refresh_accounts(dialog.result.id)

    def _edit_selected(self):
        current = self._selected_account()
        if current is None:
            return
        dialog = AccountDialog(self.root, current)
        self.root.wait_window(dialog)
        if dialog.result is None:
            return
        index = next(i for i, account in enumerate(self.accounts) if account.id == current.id)
        self.accounts[index] = dialog.result
        if self._save():
            self._refresh_accounts(dialog.result.id)

    def _delete_selected(self):
        account = self._selected_account()
        if account is None:
            return
        confirmed = messagebox.askyesno(
            "Delete account?",
            "Delete ‘{}’ and its local Chromium profile, including its saved Muse login? Close this account’s browser window first.".format(account.name),
            parent=self.root,
        )
        if not confirmed:
            return
        try:
            remove_profile_directory(account.id, root=self.data_dir)
        except RuntimeError as exc:
            messagebox.showerror("Profile is in use", str(exc), parent=self.root)
            return
        except OSError as exc:
            messagebox.showerror("Could not delete profile", str(exc), parent=self.root)
            return
        self.accounts = [item for item in self.accounts if item.id != account.id]
        if self._save():
            self._refresh_accounts()

    def _launch_selected(self):
        account = self._selected_account()
        if account is None:
            return
        try:
            executable = find_browser()
            command = browser_command(account, browser=executable, profile_root=self.data_dir)
            old_umask = os.umask(0o077)
            try:
                subprocess.Popen(
                    command,
                    close_fds=True,
                    start_new_session=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            finally:
                os.umask(old_umask)
            self.status_label.configure(text="Opened {} in a separate browser profile".format(account.name))
        except (FileNotFoundError, OSError, ValueError, RuntimeError) as exc:
            messagebox.showerror("Could not open Muse", str(exc), parent=self.root)

    def _import_backup(self):
        filename = filedialog.askopenfilename(
            parent=self.root,
            title="Import account backup",
            filetypes=(("JSON backup", "*.json"), ("All files", "*")),
        )
        if not filename:
            return
        try:
            imported = import_accounts(filename)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Could not import backup", str(exc), parent=self.root)
            return
        current = [] if self.storage_error else self.accounts
        merged = merge_imported(current, imported)
        if not messagebox.askyesno(
            "Apply backup?",
            "Import {} account(s)? Matching IDs will be updated and new IDs appended. Proxy passwords, if present, are removed. Browser profiles and login sessions are not included.".format(len(imported)),
            parent=self.root,
        ):
            return
        previous = self.accounts
        previous_error = self.storage_error
        self.accounts = merged
        self.storage_error = None
        if self._save():
            self._refresh_accounts()
            messagebox.showinfo("Backup imported", "Imported {} account(s). Sign in again in each new Linux browser profile.".format(len(imported)), parent=self.root)
        else:
            self.accounts = previous
            self.storage_error = previous_error

    def _export_backup(self):
        filename = filedialog.asksaveasfilename(
            parent=self.root,
            title="Export account backup",
            defaultextension=".json",
            initialfile="muse-launcher-backup.json",
            filetypes=(("JSON backup", "*.json"),),
        )
        if not filename:
            return
        try:
            export_accounts(self.accounts, filename)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Could not export backup", str(exc), parent=self.root)
            return
        messagebox.showinfo(
            "Backup exported",
            "Account settings were exported. Browser profiles, Muse logins, and proxy passwords are not included.",
            parent=self.root,
        )

    def _open_data_folder(self):
        self.data_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            self.data_dir.chmod(0o700)
        except OSError:
            pass
        try:
            subprocess.Popen(["xdg-open", str(self.data_dir)], close_fds=True, start_new_session=True)
        except OSError as exc:
            messagebox.showerror("Could not open folder", str(exc), parent=self.root)


def main():
    root = tk.Tk()
    MuseLauncherApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
