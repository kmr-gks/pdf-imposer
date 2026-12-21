"""PDF processing shared by the command line and desktop window."""

from io import BytesIO
from pathlib import Path
from typing import Callable, Optional

from .booklet_pdf import create_booklet_pdf
from .crop import crop_pdf


def default_output_path(input_path: Path, suffix: str) -> Path:
    extension = input_path.suffix or ".pdf"
    output = input_path.with_name(f"{input_path.stem}-{suffix}{extension}")
    counter = 1
    while output.exists():
        output = input_path.with_name(f"{input_path.stem}-{suffix}-{counter}{extension}")
        counter += 1
    return output


def process_auto(
    input_path: str,
    output_path: str,
    margin: float = 10,
    before_booklet: Optional[Callable[[], None]] = None,
) -> None:
    with BytesIO() as cropped_pdf:
        crop_pdf(input_path, cropped_pdf, margin=margin)
        cropped_pdf.seek(0)
        if before_booklet is not None:
            before_booklet()
        create_booklet_pdf(cropped_pdf, output_path)
