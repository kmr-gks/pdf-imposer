"""Desktop interface for PDF Imposer."""

import argparse
import math
import shutil
import sys
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from tkinter import filedialog, messagebox, ttk
from typing import Callable, NamedTuple

from pdf_imposer.blank import insert_blank_pages
from pdf_imposer.booklet_pdf import create_booklet_pdf
from pdf_imposer.crop import crop_pdf
from pdf_imposer.processing import default_output_path, process_auto


class Operation(NamedTuple):
    suffix: str
    write: Callable[..., None]
    uses_margin: bool = False


OPERATIONS = {
    "Booklet": Operation("booklet", create_booklet_pdf),
    "Crop margins": Operation("cropped", crop_pdf, True),
    "Insert blank pages": Operation("blank", insert_blank_pages),
    "Crop and make booklet": Operation("auto", process_auto, True),
}
PDF_FILES = (("PDF documents", "*.pdf"), ("All files", "*"))


def _dropped_pdf(interpreter, data):
    try:
        paths = interpreter.splitlist(data)
        if len(paths) == 1:
            path = Path(paths[0])
            if path.suffix.lower() == ".pdf" and path.is_file():
                return path
    except (tk.TclError, OSError, ValueError):
        pass
    return None


def _save_pdf(operation, source, output, margin, overwrite):
    # Complete processing beside the destination before opening or replacing it.
    with TemporaryDirectory(dir=output.parent) as directory:
        staged = Path(directory) / "output.pdf"
        options = {"margin": margin} if operation.uses_margin else {}
        operation.write(str(source), str(staged), **options)
        if overwrite:
            staged.replace(output)
        else:
            destination = output.open("xb")
            try:
                with destination, staged.open("rb") as processed:
                    shutil.copyfileobj(processed, destination)
            except OSError:
                output.unlink(missing_ok=True)
                raise


class PdfImposerWindow:
    def __init__(self, root, executor):
        self.root = root
        self.executor = executor
        self.source = None
        self.custom_output = None
        self.job = None
        self.input_text = tk.StringVar(root)
        self.output_text = tk.StringVar(root)
        self.operation_name = tk.StringVar(root, value="Booklet")
        self.margin = tk.StringVar(root, value="10")
        self.status = tk.StringVar(root, value="Drop a PDF or browse for a file.")

        root.title("PDF Imposer")
        root.minsize(560, 375)
        root.protocol("WM_DELETE_WINDOW", self._close)
        shortcut = "<Command-o>" if sys.platform == "darwin" else "<Control-o>"
        root.bind(shortcut, self._choose_input)

        panel = ttk.Frame(root, padding=24)
        panel.pack(fill="both", expand=True)
        panel.columnconfigure(1, weight=1)
        heading = ttk.Label(panel, text="PDF Imposer", font="TkHeadingFont")
        heading.grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 16))

        self.input_entry, self.input_button = self._path_row(
            panel, 1, "Input PDF", self.input_text, self._choose_input
        )
        self.drop_hint = ttk.Label(
            panel, text="Drop one PDF here", anchor="center", relief="groove", padding=10
        )
        self.drop_hint.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(4, 8))
        ttk.Label(panel, text="Operation").grid(row=3, column=0, sticky="w", padx=(0, 12))
        self.operation_box = ttk.Combobox(
            panel, textvariable=self.operation_name, values=tuple(OPERATIONS), state="readonly"
        )
        self.operation_box.grid(row=3, column=1, columnspan=2, sticky="ew", pady=5)
        self.operation_box.bind("<<ComboboxSelected>>", self._refresh_operation)

        ttk.Label(panel, text="Margin (pt)").grid(row=4, column=0, sticky="w", padx=(0, 12))
        self.margin_box = ttk.Entry(panel, textvariable=self.margin, width=8)
        self.margin_box.grid(row=4, column=1, sticky="w", pady=5)
        self.output_entry, self.output_button = self._path_row(
            panel, 5, "Output PDF", self.output_text, self._choose_output
        )

        ttk.Separator(panel).grid(row=6, column=0, columnspan=3, sticky="ew", pady=(12, 10))
        ttk.Label(panel, textvariable=self.status, wraplength=365, justify="left").grid(
            row=7, column=0, columnspan=2, sticky="w", padx=(0, 12)
        )
        self.run_button = ttk.Button(panel, text="Process PDF", command=self._start)
        self.run_button.grid(row=7, column=2, sticky="e")

        self._refresh_operation()
        self.input_button.focus_set()

    @staticmethod
    def _path_row(panel, row, label, variable, choose):
        ttk.Label(panel, text=label).grid(row=row, column=0, sticky="w", padx=(0, 12))
        path_box = ttk.Frame(panel)
        path_box.grid(row=row, column=1, sticky="ew", pady=5)
        # Older Tk releases can report stale scroll bounds for themed entries after a text change.
        entry = tk.Entry(path_box, textvariable=variable, state="readonly", width=34)
        entry.pack(fill="x")
        scrollbar = ttk.Scrollbar(path_box, orient="horizontal", command=entry.xview)
        scrollbar.pack(fill="x")
        entry.configure(xscrollcommand=scrollbar.set)
        variable.trace_add("write", lambda *_: entry.after_idle(entry.xview_moveto, 1))
        button = ttk.Button(panel, text="Browse…", command=choose)
        button.grid(row=row, column=2, padx=(8, 0), sticky="ew")
        return entry, button

    def enable_file_drop(self):
        from tkinterdnd2 import COPY, DND_FILES, REFUSE_DROP, TkinterDnD

        TkinterDnD.require(self.root)

        def drop(event):
            return COPY if self._accept_drop(event.data) else REFUSE_DROP

        for widget in (self.drop_hint, self.input_entry):
            widget.drop_target_register(DND_FILES)
            widget.dnd_bind("<<Drop>>", drop)

    def _accept_drop(self, data):
        if self.job is not None:
            return False
        source = _dropped_pdf(self.root.tk, data)
        if source is None:
            self.status.set("Drop one PDF file at a time.")
            return False
        self._set_input(source)
        return True

    def _set_input(self, source):
        self.source = source
        self.custom_output = None
        self.input_text.set(str(source))
        self.status.set("Ready to process.")
        self._refresh_operation()

    def _choose_input(self, _event=None):
        if self.job is not None:
            return
        selected = filedialog.askopenfilename(
            parent=self.root, title="Choose an input PDF", filetypes=PDF_FILES
        )
        if selected:
            self._set_input(Path(selected))

    def _choose_output(self):
        suggested = Path(self.output_text.get())
        selected = filedialog.asksaveasfilename(
            parent=self.root,
            title="Choose where to save the PDF",
            filetypes=PDF_FILES,
            defaultextension=".pdf",
            initialdir=str(suggested.parent),
            initialfile=suggested.name,
            confirmoverwrite=False,
        )
        if selected:
            self.custom_output = Path(selected)
            self.output_text.set(selected)

    def _refresh_operation(self, _event=None):
        operation = OPERATIONS[self.operation_name.get()]
        self.margin_box.configure(state="normal" if operation.uses_margin else "disabled")
        if self.source is not None:
            output = self.custom_output or default_output_path(self.source, operation.suffix)
            self.output_text.set(str(output))
        state = "normal" if self.source is not None else "disabled"
        self.output_button.configure(state=state)
        self.run_button.configure(state=state)

    def _start(self):
        if self.source is None or self.job is not None:
            return
        operation = OPERATIONS[self.operation_name.get()]
        margin = 10.0
        if operation.uses_margin:
            try:
                margin = float(self.margin.get())
                if not math.isfinite(margin) or margin < 0:
                    raise ValueError
            except ValueError:
                messagebox.showerror(
                    "Invalid margin", "Enter a non-negative number.", parent=self.root
                )
                return

        output = self.custom_output or default_output_path(self.source, operation.suffix)
        overwrite = output.exists()
        if output.resolve() == self.source.resolve() or (
            overwrite and self.source.exists() and output.samefile(self.source)
        ):
            messagebox.showerror(
                "Choose another output", "Select a different file.", parent=self.root
            )
            return
        if overwrite and not messagebox.askyesno(
            "Replace existing PDF?", f"Replace {output.name}?", parent=self.root
        ):
            return

        self.output_text.set(str(output))
        self.status.set("Processing PDF…")
        for widget in (
            self.input_button,
            self.output_button,
            self.operation_box,
            self.margin_box,
            self.run_button,
        ):
            widget.configure(state="disabled")
        self.job = self.executor.submit(
            _save_pdf, operation, self.source, output, margin, overwrite
        )
        self.root.after(100, self._finish, output)

    def _finish(self, output):
        if not self.job.done():
            self.root.after(100, self._finish, output)
            return
        try:
            self.job.result()
            self.status.set(f"Saved {output.name}")
        except Exception as error:
            self.status.set("The PDF could not be processed.")
            messagebox.showerror("PDF processing failed", str(error), parent=self.root)
        finally:
            self.job = None
            self.input_button.configure(state="normal")
            self.operation_box.configure(state="readonly")
            self._refresh_operation()
            self.output_text.set(str(output))

    def _close(self):
        if self.job is None:
            self.root.destroy()
        else:
            self.root.bell()


def main():
    parser = argparse.ArgumentParser(description="Open PDF Imposer's desktop window.")
    parser.add_argument("--smoke-test", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    root = tk.Tk()
    with ThreadPoolExecutor(max_workers=1) as executor:
        window = PdfImposerWindow(root, executor)
        try:
            window.enable_file_drop()
        except (ImportError, RuntimeError, tk.TclError):
            if args.smoke_test:
                raise
            window.drop_hint.grid_remove()
            window.status.set("Choose a PDF to begin.")
        if args.smoke_test:
            root.after(150, root.destroy)
        root.mainloop()


if __name__ == "__main__":
    main()
