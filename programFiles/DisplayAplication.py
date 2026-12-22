import sqlite3
import tkinter as tk
from collections import Counter
from contextlib import closing
from pathlib import Path
from tkinter import messagebox, ttk

from programFiles.collectorAplicaton import open_entry_form


DATABASE_PATH = Path(__file__).resolve().parent.parent / "data" / "records.db"
CATEGORY_COLORS = {
	"Event": "#D956BC",
	"Medical": "#FF7171",
	"Else": "#38D4EB",
}


def load_entries():
	"""Read all entries from the database without changing it."""
	# Open the database in read-only mode so this display cannot change its data.
	database_uri = DATABASE_PATH.as_uri() + "?mode=ro"
	with closing(sqlite3.connect(database_uri, uri=True)) as connection:
		connection.row_factory = sqlite3.Row
		return connection.execute(
			"SELECT ID, Start_Date, End_Date, Category, Info FROM Entries "
			"ORDER BY Start_Date DESC, ID DESC"
		).fetchall()


def delete_entry(entry_id):
	"""Remove one entry from the database by its ID."""
	with closing(sqlite3.connect(DATABASE_PATH)) as connection:
		result = connection.execute("DELETE FROM Entries WHERE ID = ?", (entry_id,))
		if result.rowcount == 0:
			raise ValueError("This entry no longer exists.")
		connection.commit()


def build_dashboard(parent):
	"""Show the entry count, category chart, and year-grouped entries in a frame."""
	for widget in parent.winfo_children():
		widget.destroy()

	try:
		entries = load_entries()
	except sqlite3.Error as error:
		ttk.Label(parent, text=f"Could not read database: {error}").pack(padx=20, pady=20)
		return

	page = ttk.Frame(parent, padding=20)
	page.pack(fill="both", expand=True)
	ttk.Label(page, text="Records overview", font=("Segoe UI", 20, "bold")).pack(anchor="w")
	ttk.Label(page, text=f"Total entries: {len(entries)}", font=("Segoe UI", 14)).pack(
		anchor="w", pady=(4, 16)
	)

	content = ttk.Frame(page)
	content.pack(fill="both", expand=True)

	category_panel = ttk.LabelFrame(content, text="Entries by category", padding=12)
	category_panel.pack(side="left", fill="y", padx=(0, 12))

	category_counts = Counter(entry["Category"] for entry in entries)
	chart = tk.Canvas(category_panel, width=220, height=220, highlightthickness=0)
	chart.pack(pady=8)

	if entries:
		start_angle = 90
		for category, color in CATEGORY_COLORS.items():
			count = category_counts[category]
			if count == 0:
				continue

			# Slice size is the category's share of the full 360-degree circle.
			slice_angle = 360 * count / len(entries)
			chart.create_arc(
				10, 10, 210, 210,
				start=start_angle,
				extent=slice_angle,
				fill=color,
				outline="white",
				style=tk.PIESLICE,
			)
			start_angle += slice_angle
	else:
		chart.create_text(110, 110, text="No entries yet")

	for category, color in CATEGORY_COLORS.items():
		count = category_counts[category]
		share = count / len(entries) if entries else 0
		row = tk.Frame(category_panel)
		row.pack(fill="x", pady=3)
		tk.Label(row, text="  ", background=color).pack(side="left", padx=(0, 8))
		tk.Label(row, text=f"{category}: {count} ({share:.0%})").pack(side="left")

	entries_panel = ttk.LabelFrame(content, text="Entries by start-date year", padding=12)
	entries_panel.pack(side="left", fill="both", expand=True)
	actions = ttk.Frame(entries_panel)
	actions.pack(fill="x", pady=(0, 8))

	edit_button = ttk.Button(actions, text="Edit", state="disabled")
	edit_button.pack(side="left", padx=(0, 6))
	delete_button = ttk.Button(actions, text="Delete", state="disabled")
	delete_button.pack(side="left")

	table = ttk.Treeview(
		entries_panel,
		columns=("date", "category", "info"),
		show="tree headings",
	)
	table.heading("#0", text="Year")
	table.heading("date", text="Date")
	table.heading("category", text="Category")
	table.heading("info", text="Entry")
	table.column("#0", width=90, stretch=False)
	table.column("date", width=180, stretch=False)
	table.column("category", width=100, stretch=False)
	table.column("info", width=250)
	scrollbar = ttk.Scrollbar(entries_panel, orient="vertical", command=table.yview)
	table.configure(yscrollcommand=scrollbar.set)
	table.pack(side="left", fill="both", expand=True)
	scrollbar.pack(side="right", fill="y")

	entries_by_year = {}
	for entry in entries:
		year = entry["Start_Date"][:4]
		if not year.isdigit():
			year = "Unknown"
		entries_by_year.setdefault(year, []).append(entry)

	for year in sorted(entries_by_year, reverse=True):
		if year == "Unknown":
			continue
		add_year_group(table, year, entries_by_year[year])
	if "Unknown" in entries_by_year:
		add_year_group(table, "Unknown", entries_by_year["Unknown"])

	def selected_entry_id():
		"""Return the selected entry ID, or None for a year heading."""
		selection = table.selection()
		if not selection or table.parent(selection[0]) == "":
			return None
		return int(selection[0])

	def update_action_buttons(event=None):
		"""Enable edit and delete only when an individual entry is selected."""
		state = "normal" if selected_entry_id() is not None else "disabled"
		edit_button.configure(state=state)
		delete_button.configure(state=state)

	def edit_selected_entry():
		"""Open the add-entry form with the selected entry's values filled in."""
		entry_id = selected_entry_id()
		if entry_id is not None:
			open_entry_form(
				parent.winfo_toplevel(),
				entry_id,
				on_saved=lambda: build_dashboard(parent),
			)

	def delete_selected_entry():
		"""Confirm and delete the selected entry, then refresh the dashboard."""
		entry_id = selected_entry_id()
		if entry_id is None:
			return

		confirmed = messagebox.askyesno(
			"Delete entry?",
			"Are you sure you want to permanently delete this entry?",
			icon="warning",
			parent=parent.winfo_toplevel(),
		)
		if not confirmed:
			return

		try:
			delete_entry(entry_id)
		except (OSError, sqlite3.Error, ValueError) as error:
			messagebox.showerror("Could not delete entry", str(error), parent=parent.winfo_toplevel())
			return

		build_dashboard(parent)

	edit_button.configure(command=edit_selected_entry)
	delete_button.configure(command=delete_selected_entry)
	table.bind("<<TreeviewSelect>>", update_action_buttons)

def add_year_group(table, year, entries):
	"""Add one year heading and its entries to the table."""
	group = table.insert("", "end", text=year, values=(f"{len(entries)} entries", "", ""))
	for entry in entries:
		start_date = entry["Start_Date"]
		end_date = entry["End_Date"]
		date = start_date if start_date == end_date else f"{start_date} to {end_date}"
		table.insert(
			group,
			"end",
			iid=str(entry["ID"]),
			values=(date, entry["Category"], entry["Info"] or "-"),
		)


def main():
	"""Open the records dashboard as a standalone window."""
	root = tk.Tk()
	root.title("Records Overview")
	root.geometry("1050x700")
	build_dashboard(root)
	root.mainloop()


if __name__ == "__main__":
	main()
