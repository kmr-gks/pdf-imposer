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


def test_drop_accepts_one_pdf_with_spaces_and_braces(desktop, tmp_path):
    root, window = desktop
    source = tmp_path / "入力 {最終 版}.PDF"
    source.touch()
    drop_data = "{" + source.as_posix() + "}"
    assert window._accept_drop(drop_data)
    assert window.source == source
    assert Path(window.input_text.get()) == source
    assert not window._accept_drop(f"{drop_data} {drop_data}")
    assert not window._accept_drop("{" + (tmp_path / "missing.pdf").as_posix() + "}")
    assert window.source == source
    root.update()


def test_tcl_drop_parsing_preserves_the_pdf_path(tmp_path):
    toolkit = pytest.importorskip("tkinter")
    from pdf_imposer.gui import _dropped_pdf

    interpreter = toolkit.Tcl()
    source = tmp_path / "入力 {最終 版}.PDF"
    source.touch()
    drop_data = "{" + source.as_posix() + "}"
    assert _dropped_pdf(interpreter, drop_data) == source
    assert _dropped_pdf(interpreter, f"{drop_data} {drop_data}") is None
    assert _dropped_pdf(interpreter, "{") is None
    assert _dropped_pdf(interpreter, "{" + (tmp_path / "missing.pdf").as_posix() + "}") is None


def test_both_path_fields_can_scroll_to_the_end(desktop, tmp_path):
    root, window = desktop
    source = tmp_path / ("long-name-" * 12 + "final.pdf")
    window._set_input(source)
    root.update()

    for entry in (window.input_entry, window.output_entry):
        start, end = entry.xview()
        assert start > 0
        assert end == 1.0
        entry.xview_moveto(0)
        root.update()
        start, end = entry.xview()
        assert start == 0
        assert end < 1.0
        entry.xview_moveto(1)
        root.update()
        assert entry.xview()[1] == 1.0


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
