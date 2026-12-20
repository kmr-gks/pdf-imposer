"""Command-line interface for PDF Imposer."""

import sys
from io import BytesIO
from pathlib import Path

import click

from . import __version__
from .blank import insert_blank_pages
from .booklet_pdf import create_booklet_pdf
from .crop import crop_pdf


@click.group()
@click.version_option(version=__version__)
def main():
    """PDF Imposer - Optimize PDFs for printing on macOS and Windows."""
    pass


def _default_output_path(input_pdf: str, suffix: str) -> str:
    p = Path(input_pdf)
    # input.pdf -> input-<suffix>.pdf
    # if output file already exists, try input-<suffix>-1.pdf, input-<suffix>-2.pdf, etc.
    output_path = p.with_name(f"{p.stem}-{suffix}{p.suffix or '.pdf'}")
    exist_file_counter = 1
    while output_path.exists():
        output_path = p.with_name(f"{p.stem}-{suffix}-{exist_file_counter}{p.suffix or '.pdf'}")
        exist_file_counter += 1
    return str(output_path)


def _echo(message: str, *, err: bool = False) -> None:
    try:
        click.echo(message, err=err)
    except UnicodeEncodeError as error:
        # Redirected Windows streams can use a code page that cannot display the path.
        escaped_message = message.encode(error.encoding, errors="backslashreplace")
        click.echo(escaped_message.decode(error.encoding), err=err)


@main.command()
@click.argument("input_pdf", type=click.Path(exists=True, dir_okay=False))
@click.argument("output_pdf", required=False, type=click.Path(dir_okay=False))
@click.option(
    "--margin",
    default=10,
    type=float,
    help="Margin to preserve around content in points (default: 10)",
)
def crop(input_pdf, output_pdf, margin):
    """
    Auto-detect content bounding box and remove margins.

    This command analyzes each page to find the content boundaries and crops
    the PDF to remove unnecessary white space, while preserving a small margin.
    """
    if output_pdf is None:
        output_pdf = _default_output_path(input_pdf, "cropped")
    try:
        _echo(f"Cropping {input_pdf}...")
        crop_pdf(input_pdf, output_pdf, margin=margin)
        _echo(f"Cropped PDF saved to {output_pdf}")
    except Exception as e:
        _echo(f"Error: {e}", err=True)
        sys.exit(1)


@main.command()
@click.argument("input_pdf", type=click.Path(exists=True, dir_okay=False))
@click.argument("output_pdf", required=False, type=click.Path(dir_okay=False))
def booklet(input_pdf, output_pdf):
    """
    Reorder pages for booklet printing.

    This command pads the page count to a multiple of 4 and reorders pages
    so that when printed double-sided and folded in half, the pages appear
    in the correct sequence.
    """
    if output_pdf is None:
        output_pdf = _default_output_path(input_pdf, "booklet")
    try:
        _echo(f"Creating booklet from {input_pdf}...")
        create_booklet_pdf(input_pdf, output_pdf)
        _echo(f"Booklet PDF saved to {output_pdf}")
    except Exception as e:
        _echo(f"Error: {e}", err=True)
        sys.exit(1)


@main.command()
@click.argument("input_pdf", type=click.Path(exists=True, dir_okay=False))
@click.argument("output_pdf", required=False, type=click.Path(dir_okay=False))
def blank(input_pdf, output_pdf):
    """
    Insert blank pages before all pages except the first page.

    Example:
        [1,2,3] -> [1,blank,2,blank,3]

    This is useful for creating note/calculation space on the left page
    when printing as a booklet.
    """
    if output_pdf is None:
        output_pdf = _default_output_path(input_pdf, "blank")

    try:
        _echo(f"Inserting blank pages into {input_pdf}...")
        insert_blank_pages(input_pdf, output_pdf)
        _echo(f"Blank-inserted PDF saved to {output_pdf}")
    except Exception as e:
        _echo(f"Error: {e}", err=True)
        sys.exit(1)


@main.command()
@click.argument("input_pdf", type=click.Path(exists=True, dir_okay=False))
@click.argument("output_pdf", required=False, type=click.Path(dir_okay=False))
@click.option(
    "--margin",
    default=10,
    type=float,
    help="Margin to preserve around content in points (default: 10)",
)
def auto(input_pdf, output_pdf, margin):
    """
    Run a basic pipeline: crop then booklet.

    This command applies both cropping and booklet formatting in sequence,
    creating an optimized PDF ready for booklet-style printing.
    """
    if output_pdf is None:
        output_pdf = _default_output_path(input_pdf, "auto")

    try:
        _echo(f"Processing {input_pdf}...")
        with BytesIO() as cropped_pdf:
            _echo("Step 1: Cropping...")
            crop_pdf(input_pdf, cropped_pdf, margin=margin)

            _echo("Step 2: Creating booklet...")
            cropped_pdf.seek(0)
            create_booklet_pdf(cropped_pdf, output_pdf)

        _echo(f"Processed PDF saved to {output_pdf}")
    except Exception as e:
        _echo(f"Error: {e}", err=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
