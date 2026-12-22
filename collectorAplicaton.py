# imports
import sqlite3
import tkinter as tk
from tkinter import messagebox
from tkinter import ttk

connection = sqlite3.connect("data/records.db")

cursor = connection.cursor()
cursor.execute("""
    CREATE TABLE IF NOT EXISTS Entries (
        ID INTEGER PRIMARY KEY AUTOINCREMENT,
        Start_Date TEXT NOT NULL,
        End_Date TEXT NOT NULL,
        Category TEXT NOT NULL
            CHECK (Category IN ('Event', 'Medical', 'Else')),
        Info TEXT NOT NULL DEFAULT '',
        CHECK (End_Date >= Start_Date)
    )
""")
cursor.execute("PRAGMA table_info(Entries)")
columns = {column[1] for column in cursor.fetchall()}
if "Category" not in columns:
    cursor.execute("""
        ALTER TABLE Entries
        ADD COLUMN Category TEXT NOT NULL DEFAULT 'Else'
            CHECK (Category IN ('Event', 'Medical', 'Else'))
    """)
if "Info" not in columns:
    cursor.execute("ALTER TABLE Entries ADD COLUMN Info TEXT NOT NULL DEFAULT ''")
connection.commit()

#The Form

window = tk.Tk()
window.title("Add New Entry")
window.geometry("350x360")

# Start date
tk.Label(window, text="Start Date (YYYY-MM-DD)").pack()
start_date_entry = tk.Entry(window)
start_date_entry.pack()

# End date
tk.Label(window, text="End Date (YYYY-MM-DD)").pack()
end_date_entry = tk.Entry(window)
end_date_entry.pack()

# Category
tk.Label(window, text="Category").pack()
category_dropdown = ttk.Combobox(
    window,
    values=("Event", "Medical", "Else"),
    state="readonly",
)
category_dropdown.pack()

# Info
tk.Label(window, text="Info").pack()
info_entry = tk.Text(window, width=30, height=5)
info_entry.pack()

def submit_entry():
    """Check the form and save the new entry to the database."""
    start_date = start_date_entry.get().strip()
    end_date = end_date_entry.get().strip() or start_date
    category = category_dropdown.get()
    info = info_entry.get("1.0", "end-1c")

    if not start_date:
        messagebox.showerror("Missing date", "Enter a start date.")
        return
    if not category:
        messagebox.showerror("Missing category", "Choose a category.")
        return

    try:
        cursor.execute(
            "INSERT INTO Entries (Start_Date, End_Date, Category, Info) VALUES (?, ?, ?, ?)",
            (start_date, end_date, category, info),
        )
        connection.commit()
    except sqlite3.IntegrityError as error:
        messagebox.showerror("Invalid entry", str(error))
        return

    window.destroy()

# Submit button
tk.Button(window, text="Submit", command=submit_entry).pack(pady=15)

window.mainloop()

cursor.execute("SELECT * FROM Entries")
for row in cursor.fetchall():
    print(row)

connection.close()
