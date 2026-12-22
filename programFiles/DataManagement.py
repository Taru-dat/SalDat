#Wishlist feature: add an option to switch between multiple databases.
#Imports
import os
import sqlite3
import tempfile
import tkinter as tk
from contextlib import closing
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk


APP_DIRECTORY = Path(__file__).resolve().parent.parent
DATA_DIRECTORY = APP_DIRECTORY / "data"
DATABASE_PATH = DATA_DIRECTORY / "records.db"
REQUIRED_COLUMNS = {"ID", "Start_Date", "End_Date", "Category", "Info"}


def create_backup(source_path, destination_path):
	"""Copy a database safely to a separate backup file."""
	source_path = Path(source_path).resolve()
	destination_path = Path(destination_path).resolve()
	if not source_path.is_file():
		raise FileNotFoundError(f"Database not found: {source_path}")
	if source_path == destination_path:
		raise ValueError("The backup must be saved to a different file.")

	destination_path.parent.mkdir(parents=True, exist_ok=True)
	descriptor, temporary_name = tempfile.mkstemp(
		prefix=".records-backup-",
		suffix=".tmp.db",
		dir=destination_path.parent,
	)
	os.close(descriptor)
	temporary_path = Path(temporary_name)
	try:
		with closing(sqlite3.connect(source_path)) as source:
			with closing(sqlite3.connect(temporary_path)) as destination:
				source.backup(destination)
		os.replace(temporary_path, destination_path)
	finally:
		temporary_path.unlink(missing_ok=True)


def validate_backup(backup_path):
	"""Check that a backup is healthy and has the fields SalDat needs."""
	database_uri = Path(backup_path).resolve().as_uri() + "?mode=ro"
	with closing(sqlite3.connect(database_uri, uri=True)) as connection:
		if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
			raise sqlite3.DatabaseError("The selected backup is damaged.")

		columns = {row[1] for row in connection.execute("PRAGMA table_info(Entries)")}
		if not REQUIRED_COLUMNS.issubset(columns):
			raise sqlite3.DatabaseError("The selected file is not a SalDat database backup.")


def restore_backup(backup_path, database_path):
	"""Replace a database with a backup and save a safety copy first."""
	backup_path = Path(backup_path).resolve()
	database_path = Path(database_path).resolve()
	if backup_path == database_path:
		raise ValueError("Choose a backup file, not the current database.")

	validate_backup(backup_path)
	database_path.parent.mkdir(parents=True, exist_ok=True)
	descriptor, temporary_name = tempfile.mkstemp(
		prefix=".records-restore-",
		suffix=".tmp.db",
		dir=database_path.parent,
	)
	os.close(descriptor)
	temporary_path = Path(temporary_name)
	try:
		backup_uri = backup_path.as_uri() + "?mode=ro"
		with closing(sqlite3.connect(backup_uri, uri=True)) as source:
			with closing(sqlite3.connect(temporary_path)) as destination:
				source.backup(destination)
		validate_backup(temporary_path)

		safety_backup = None
		if database_path.is_file():
			safety_backup = database_path.parent / "backups" / (
				f"records_before_restore_{datetime.now():%Y%m%d_%H%M%S_%f}.db"
			)
			create_backup(database_path, safety_backup)
			with closing(sqlite3.connect(database_path, timeout=2)) as connection:
				if connection.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]:
					raise sqlite3.OperationalError(
						"Close other SalDat windows before restoring the database."
					)

		for suffix in ("-wal", "-shm", "-journal"):
			Path(f"{database_path}{suffix}").unlink(missing_ok=True)
		os.replace(temporary_path, database_path)
		return safety_backup
	finally:
		temporary_path.unlink(missing_ok=True)


def delete_database(database_path):
	"""Delete the database and its SQLite temporary files."""
	database_path = Path(database_path)
	if not database_path.is_file():
		raise FileNotFoundError(f"Database not found: {database_path}")

	with closing(sqlite3.connect(database_path, timeout=2)) as connection:
		if connection.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]:
			raise sqlite3.OperationalError("The database is in use by another application.")

	for suffix in ("-wal", "-shm", "-journal"):
		Path(f"{database_path}{suffix}").unlink(missing_ok=True)
	database_path.unlink()


class DataManagement:
	def __init__(self, root):
		"""Set up the data-management window."""
		self.root = root
		self.root.title("Data Management")
		self.root.geometry("430x300")
		self.root.resizable(False, False)
		self.root.configure(bg="#F2F4F1")
		self.build_window()

	def build_window(self):
		"""Create the buttons for backing up, restoring, and deleting data."""
		style = ttk.Style(self.root)
		style.configure("TFrame", background="#F2F4F1")
		style.configure("TLabel", background="#F2F4F1", foreground="#1F302F")
		style.configure("Title.TLabel", font=("Segoe UI", 18, "bold"))
		style.configure("Action.TButton", font=("Segoe UI", 10), padding=(12, 9))

		page = ttk.Frame(self.root, padding=26)
		page.pack(fill="both", expand=True)
		ttk.Label(page, text="Database management", style="Title.TLabel").pack(anchor="w")
		ttk.Label(page, text="Choose an action for data/records.db").pack(
			anchor="w", pady=(5, 16)
		)
		ttk.Button(
			page,
			text="Create a backup",
			style="Action.TButton",
			command=self.backup_database,
		).pack(fill="x", pady=4)
		ttk.Button(
			page,
			text="Restore from backup",
			style="Action.TButton",
			command=self.restore_database,
		).pack(fill="x", pady=4)
		ttk.Button(
			page,
			text="Delete the database",
			style="Action.TButton",
			command=self.confirm_delete,
		).pack(fill="x", pady=4)

	def backup_database(self):
		"""Ask where to save a backup, then create it."""
		default_name = f"records_backup_{datetime.now():%Y%m%d_%H%M%S}.db"
		selected_path = filedialog.asksaveasfilename(
			parent=self.root,
			title="Create database backup",
			initialdir=DATA_DIRECTORY if DATA_DIRECTORY.exists() else APP_DIRECTORY,
			initialfile=default_name,
			defaultextension=".db",
			filetypes=(("SQLite database", "*.db *.sqlite"), ("All files", "*.*")),
		)
		if not selected_path:
			return

		try:
			destination = Path(selected_path)
			create_backup(DATABASE_PATH, destination)
		except (OSError, sqlite3.Error, ValueError) as error:
			messagebox.showerror("Backup failed", str(error), parent=self.root)
			return

		messagebox.showinfo(
			"Backup created",
			f"Backup saved to:\n{Path(selected_path).resolve()}",
			parent=self.root,
		)

	def restore_database(self):
		"""Choose a backup and confirm before replacing the current database."""
		selected_path = filedialog.askopenfilename(
			parent=self.root,
			title="Choose a database backup",
			initialdir=DATA_DIRECTORY if DATA_DIRECTORY.exists() else APP_DIRECTORY,
			filetypes=(("SQLite database", "*.db *.sqlite"), ("All files", "*.*")),
		)
		if not selected_path:
			return

		confirmed = messagebox.askyesno(
			"Restore from backup?",
			"This replaces the current database with the selected backup. "
			"The current database will be backed up first. Close other SalDat windows. Continue?",
			icon="warning",
			parent=self.root,
		)
		if not confirmed:
			return

		try:
			safety_backup = restore_backup(selected_path, DATABASE_PATH)
		except (OSError, sqlite3.Error, ValueError) as error:
			messagebox.showerror("Restore failed", str(error), parent=self.root)
			return

		message = "The database was restored successfully."
		if safety_backup:
			message += f"\n\nPrevious database saved to:\n{safety_backup}"
		messagebox.showinfo("Backup restored", message, parent=self.root)

	def confirm_delete(self):
		"""Ask for confirmation before deleting the database."""
		if not DATABASE_PATH.is_file():
			messagebox.showinfo(
				"Database not found",
				"There is no database to delete.",
				parent=self.root,
			)
			return

		confirmed = messagebox.askyesno(
			"Delete database?",
			"Are you sure you want to permanently delete data/records.db? "
			"Close other SalDat windows first. This cannot be undone.",
			icon="warning",
			parent=self.root,
		)
		if not confirmed:
			return

		try:
			delete_database(DATABASE_PATH)
		except (OSError, sqlite3.Error) as error:
			messagebox.showerror("Database could not be deleted", str(error), parent=self.root)
			return

		messagebox.showinfo(
			"Database deleted",
			"The database file has been deleted.",
			parent=self.root,
		)


def main():
	"""Open the data-management window."""
	root = tk.Tk()
	DataManagement(root)
	root.mainloop()


if __name__ == "__main__":
	main()
