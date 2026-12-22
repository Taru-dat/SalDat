import sqlite3
import tkinter as tk
from contextlib import closing
from pathlib import Path
from tkinter import messagebox, ttk


DATABASE_PATH = Path(__file__).resolve().parent.parent / "data" / "records.db"


def prepare_database():
    """Create the entries table and add older missing fields if needed."""
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DATABASE_PATH)) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS Entries (
                ID INTEGER PRIMARY KEY AUTOINCREMENT,
                Start_Date TEXT NOT NULL,
                End_Date TEXT NOT NULL,
                Category TEXT NOT NULL DEFAULT 'Else'
                    CHECK (Category IN ('Event', 'Medical', 'Else')),
                Info TEXT NOT NULL DEFAULT '',
                CHECK (End_Date >= Start_Date)
            )
        """)
        columns = {
            column[1]
            for column in connection.execute("PRAGMA table_info(Entries)")
        }
        if "Category" not in columns:
            connection.execute(
                "ALTER TABLE Entries ADD COLUMN Category TEXT NOT NULL DEFAULT 'Else'"
            )
        if "Info" not in columns:
            connection.execute("ALTER TABLE Entries ADD COLUMN Info TEXT NOT NULL DEFAULT ''")
        connection.commit()


def get_entry(entry_id):
    """Return one entry's saved fields, or None if it no longer exists."""
    with closing(sqlite3.connect(DATABASE_PATH)) as connection:
        return connection.execute(
            "SELECT Start_Date, End_Date, Category, Info FROM Entries WHERE ID = ?",
            (entry_id,),
        ).fetchone()


def save_entry(start_date, end_date, category, info, entry_id=None):
    """Insert a new entry or update the entry with the given ID."""
    with closing(sqlite3.connect(DATABASE_PATH)) as connection:
        if entry_id is None:
            connection.execute(
                "INSERT INTO Entries (Start_Date, End_Date, Category, Info) "
                "VALUES (?, ?, ?, ?)",
                (start_date, end_date, category, info),
            )
        else:
            result = connection.execute(
                "UPDATE Entries SET Start_Date = ?, End_Date = ?, "
                "Category = ?, Info = ? WHERE ID = ?",
                (start_date, end_date, category, info, entry_id),
            )
            if result.rowcount == 0:
                raise ValueError("This entry no longer exists.")
        connection.commit()


def build_entry_form(window, entry_id=None, on_saved=None):
    """Build the add or edit form and save changes when submitted."""
    prepare_database()
    entry = get_entry(entry_id) if entry_id is not None else None
    if entry_id is not None and entry is None:
        messagebox.showerror("Entry not found", "This entry no longer exists.", parent=window)
        window.destroy()
        return

    is_editing = entry_id is not None
    window.title("Edit Entry" if is_editing else "Add New Entry")
    window.geometry("350x360")

    tk.Label(window, text="Start Date (YYYY-MM-DD)").pack()
    start_date_entry = tk.Entry(window)
    start_date_entry.pack()

    tk.Label(window, text="End Date (YYYY-MM-DD)").pack()
    end_date_entry = tk.Entry(window)
    end_date_entry.pack()

    tk.Label(window, text="Category").pack()
    category_dropdown = ttk.Combobox(
        window,
        values=("Event", "Medical", "Else"),
        state="readonly",
    )
    category_dropdown.pack()

    tk.Label(window, text="Info").pack()
    info_entry = tk.Text(window, width=30, height=5)
    info_entry.pack()

    if entry is not None:
        start_date_entry.insert(0, entry[0])
        end_date_entry.insert(0, entry[1])
        category_dropdown.set(entry[2])
        info_entry.insert("1.0", entry[3])

    def submit_entry():
        """Check the form, save its values, and close it on success."""
        start_date = start_date_entry.get().strip()
        end_date = end_date_entry.get().strip() or start_date
        category = category_dropdown.get()
        info = info_entry.get("1.0", "end-1c")

        if not start_date:
            messagebox.showerror("Missing date", "Enter a start date.", parent=window)
            return
        if not category:
            messagebox.showerror("Missing category", "Choose a category.", parent=window)
            return

        try:
            save_entry(start_date, end_date, category, info, entry_id)
        except (sqlite3.IntegrityError, ValueError) as error:
            messagebox.showerror("Could not save entry", str(error), parent=window)
            return

        if on_saved is not None:
            on_saved()
        window.destroy()

    tk.Button(window, text="Submit", command=submit_entry).pack(pady=15)


def open_entry_form(parent, entry_id=None, on_saved=None):
    """Open the shared entry form in a new window."""
    window = tk.Toplevel(parent)
    build_entry_form(window, entry_id, on_saved)
    return window


def main():
    """Open the add-entry form as a standalone application."""
    window = tk.Tk()
    build_entry_form(window)
    window.mainloop()


if __name__ == "__main__":
    main()
