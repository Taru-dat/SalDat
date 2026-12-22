import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from programFiles.DisplayAplication import build_dashboard
from programFiles.collectorAplicaton import open_entry_form


APP_DIRECTORY = Path(__file__).resolve().parent
PROGRAM_DIRECTORY = APP_DIRECTORY / "programFiles"


def main():
	"""Open SalDat with the records dashboard and tool buttons."""
	root = tk.Tk()
	root.title("SalDat")
	root.geometry("1050x700")
	root.minsize(800, 550)

	header = ttk.Frame(root, padding=16)
	header.pack(fill="x")
	ttk.Label(header, text="SalDat", font=("Segoe UI", 20, "bold")).pack(side="left")
	dashboard = ttk.Frame(root)
	dashboard.pack(fill="both", expand=True)
	build_dashboard(dashboard)

	buttons = []
	active_process = None

	def open_tool(script_name):
		"""Launch one tool and refresh the dashboard when it closes."""
		nonlocal active_process
		if active_process is not None:
			return

		script_path = PROGRAM_DIRECTORY / script_name
		try:
			active_process = subprocess.Popen(
				[sys.executable, str(script_path)],
				cwd=APP_DIRECTORY,
			)
		except OSError as error:
			messagebox.showerror("Could not open tool", str(error), parent=root)
			return

		for button in buttons:
			button.configure(state="disabled")

		def check_tool_closed():
			"""Check whether the tool has closed, then refresh the records."""
			nonlocal active_process
			if active_process.poll() is None:
				root.after(300, check_tool_closed)
				return

			active_process = None
			for button in buttons:
				button.configure(state="normal")
			build_dashboard(dashboard)

		root.after(300, check_tool_closed)

	buttons.append(
		ttk.Button(
			header,
			text="Data management",
			command=lambda: open_tool("DataManagement.py"),
		)
	)
	buttons[-1].pack(side="right", padx=(8, 0))
	buttons.append(
		ttk.Button(
			header,
			text="Add entry",
			command=lambda: open_entry_form(
				root,
				on_saved=lambda: build_dashboard(dashboard),
			),
		)
	)
	buttons[-1].pack(side="right")

	root.mainloop()


if __name__ == "__main__":
	main()
