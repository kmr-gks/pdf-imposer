"""Exercise the installed CLI with real PDF files on each CI platform."""

import os
import shutil
import subprocess
from pathlib import Path

import fitz
import pytest


@pytest.mark.parametrize(
    ("command", "suffix", "page_count"),
    [("crop", "cropped", 3), ("blank", "blank", 5), ("booklet", "booklet", 2), ("auto", "auto", 2)],
)
def test_cli_accepts_paths_with_spaces_and_japanese(
    tmp_path, monkeypatch, command, suffix, page_count
):
    executable_dir = os.environ.get("PDF_IMPOSER_EXECUTABLE_DIR")
    launcher = shutil.which("pdf-imposer", path=executable_dir)
    assert launcher is not None, "Install pdf-imposer and add its launcher to PATH before testing"
    launcher = Path(launcher).resolve()
    folder = tmp_path / "印刷 資料"
    folder.mkdir()
    source = folder / "入力 ファイル.pdf"
    with fitz.open() as document:
        for index in range(3):
            page = document.new_page()
            page.insert_text((100, 100), f"Page {index + 1}")
        document.save(str(source))

    original_pdf = source.read_bytes()
    output = folder / f"入力 ファイル-{suffix}.pdf"
    intermediate = output.with_suffix(".tmp.pdf")
    if command == "auto":
        intermediate.write_bytes(b"existing file")

    # Reproduce a redirected Windows stream with a legacy encoding on all runners.
    monkeypatch.setenv("PYTHONIOENCODING", "cp1252:strict")
    result = subprocess.run(
        [launcher, command, source.name],
        cwd=folder,
        capture_output=True,
        timeout=30,
    )

    assert result.returncode == 0, result.stderr
    with fitz.open(str(output)) as document:
        assert len(document) == page_count
        assert "Page 1" in "".join(page.get_text() for page in document)
    assert source.read_bytes() == original_pdf
    if command == "auto":
        assert intermediate.read_bytes() == b"existing file"
