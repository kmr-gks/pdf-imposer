"""Exercise the desktop window and the GUI launcher shipped in release archives."""

import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import fitz
import pytest


@pytest.fixture(scope="module")
def desktop():
    # Use one Tcl interpreter for the window, as the packaged application does.
    toolkit = pytest.importorskip("tkinter")
    from pdf_imposer.gui import PdfImposerWindow

    try:
        root = toolkit.Tk()
    except toolkit.TclError as error:
        if os.environ.get("PDF_IMPOSER_EXECUTABLE_DIR"):
            pytest.fail(f"The release test requires a desktop display: {error}")
        pytest.skip(f"No desktop display available: {error}")
    with ThreadPoolExecutor(max_workers=1) as pool:
        try:
            yield root, PdfImposerWindow(root, pool)
        finally:
            root.destroy()


@pytest.mark.parametrize(
    ("mode", "suffix", "count"),
    [
        ("Booklet", "booklet", 2),
        ("Crop margins", "cropped", 3),
        ("Insert blank pages", "blank", 5),
        ("Crop and make booklet", "auto", 2),
    ],
)
def test_window_processes_selected_pdf(desktop, tmp_path, monkeypatch, mode, suffix, count):
    from pdf_imposer.gui import filedialog, messagebox

    root, window = desktop
    errors = []
    monkeypatch.setattr(
        messagebox, "showerror", lambda title, message, **options: errors.append(message)
    )
    source = tmp_path / "入力 ファイル.pdf"
    with fitz.open() as document:
        for page_number in range(3):
            document.new_page().insert_text((100, 100), f"Page {page_number + 1}")
        document.save(str(source))
    original = source.read_bytes()

    monkeypatch.setattr(filedialog, "askopenfilename", lambda **options: str(source))
    window.input_button.invoke()
    window.operation_box.set(mode)
    root.update()
    window.operation_box.event_generate("<<ComboboxSelected>>")
    root.update()
    output = tmp_path / f"入力 ファイル-{suffix}.pdf"
    assert Path(window.output_text.get()) == output
    window.run_button.invoke()

    deadline = time.monotonic() + 20
    while window.job is not None and time.monotonic() < deadline:
        root.update()
        time.sleep(0.02)
    assert window.job is None, "The desktop window did not finish the PDF job"
    assert not errors
    assert window.status.get() == f"Saved {output.name}"
    assert source.read_bytes() == original
    with fitz.open(str(output)) as document:
        assert len(document) == count


def test_packaged_gui_opens_its_window():
    executable_dir = os.environ.get("PDF_IMPOSER_EXECUTABLE_DIR")
    if not executable_dir:
        pytest.skip("Set PDF_IMPOSER_EXECUTABLE_DIR to test the packaged launcher")
    executable_name = {
        "darwin": "PDF-Imposer.app/Contents/MacOS/PDF-Imposer",
        "win32": "pdf-imposer-gui.exe",
    }.get(sys.platform, "pdf-imposer-gui")
    executable = (Path(executable_dir) / executable_name).resolve(strict=True)
    result = subprocess.run([executable, "--smoke-test"], capture_output=True, timeout=60)
    assert result.returncode == 0, (result.stdout, result.stderr)
