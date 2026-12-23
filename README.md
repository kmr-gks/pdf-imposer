# pdf-imposer

A command-line tool to optimize PDFs for printing on Windows, macOS, and Linux. It can crop PDFs, create booklet-formatted PDFs, and combine both operations.

## Features

+ **Crop**: Auto-detect content bounding boxes and scale page content to reduce margins using PyMuPDF

- **Booklet**: Pad pages to a multiple of 4 and reorder for booklet printing using pypdf
- **Auto**: Run a complete pipeline (crop + booklet) with a single command

## Installation

### Standalone download

Download the archive for your OS and CPU from [GitHub Releases](https://github.com/kmr-gks/pdf-imposer/releases). These builds include Python.

| OS | Intel or AMD (64-bit) | ARM (64-bit) |
| --- | --- | --- |
| Windows | `pdf-imposer-windows-x86_64.zip` | `pdf-imposer-windows-arm64.zip` |
| macOS | `pdf-imposer-macos-universal.dmg` | `pdf-imposer-macos-universal.dmg` |
| Linux (glibc, Ubuntu 22.04 or newer) | `pdf-imposer-linux-x86_64.tar.gz` | `pdf-imposer-linux-arm64.tar.gz` |

Open the download and launch the desktop app for your system.

| OS | Open the desktop app |
| --- | --- |
| Windows | Double-click `pdf-imposer-gui.exe`. |
| macOS | Open the DMG, drag `PDF-Imposer.app` to **Applications**, then open the app. The same DMG works on Intel and Apple Silicon. |
| Linux | Run `./pdf-imposer-gui` from a terminal in your desktop session. |

Drop one PDF onto the input field or the drop area, or select it with **Browse…**. Choose an operation and click **Process PDF**. By default, the result is saved next to the input. Use **Browse…** next to **Output PDF** to change the destination. The input and output fields have horizontal scrollbars for long paths.

#### Standalone command line

Open a terminal in the extracted folder or the mounted macOS disk image and pass the path to your PDF.

Windows PowerShell:

```powershell
.\pdf-imposer.exe booklet "C:\path\to\file.pdf"
```

macOS or Linux:

```sh
./pdf-imposer booklet "/path/to/file.pdf"
```

Add the extracted folder to your PATH to run `pdf-imposer booklet file.pdf` from any directory. macOS builds lack Developer ID signing and notarization, so Gatekeeper may require you to approve the executable on its first run. See [Apple's instructions for opening an app](https://support.apple.com/en-us/102445).

### Install with pipx

Use [pipx](https://pipx.pypa.io/stable/how-to/install-pipx.html) to install `pdf-imposer` on your PATH from source. Install Git before running the GitHub install command below.

#### Windows (PowerShell)

With 64-bit Python 3 installed, run:

```powershell
py -m pip install --user pipx
py -m pipx ensurepath
```

#### macOS

```sh
brew install pipx
pipx ensurepath
```

#### Linux

On Debian and Ubuntu releases that package pipx, use the following commands. For other distributions, see the [pipx installation guide](https://pipx.pypa.io/stable/how-to/install-pipx.html#linux).

```sh
sudo apt install pipx
pipx ensurepath
```

#### Install and run

Open a new terminal so the updated PATH takes effect. This command works in PowerShell and in macOS and Linux terminals:

```text
pipx install git+https://github.com/kmr-gks/pdf-imposer.git
```

After installation, run `pdf-imposer --help` or use the commands below from any directory.
Run `pdf-imposer-gui` to open the desktop window. For this installation method,
your Python must include Tkinter. On Linux it is often available as
`python3-tk` from the system package manager.

## Usage

### Crop command

Reduce visible margins by auto-detecting content boundaries and scaling page content:
The page size remains unchanged; margins are reduced by scaling content rather than trimming pages.

```bash
pdf-imposer crop input.pdf output-cropped.pdf
```

With custom margin:

```bash
pdf-imposer crop input.pdf output-cropped.pdf --margin 20
```

### Booklet command

Reorder pages for booklet-style printing (double-sided, fold in half). This creates `file-booklet.pdf` next to the input:

```bash
pdf-imposer booklet file.pdf
```

To choose an output path, pass it as the second argument. Quote paths that contain spaces:

```text
pdf-imposer booklet input.pdf output-booklet.pdf
pdf-imposer booklet "印刷資料/入力 ファイル.pdf" "印刷資料/印刷用.pdf"
```

This command:

- Pads the page count to the nearest multiple of 4 (adds blank pages if needed)
- Reorders pages so that when printed double-sided and folded, they appear in correct sequence

### Auto command

Run the complete pipeline (crop then booklet):

```bash
pdf-imposer auto input.pdf output-final.pdf
```

With custom margin:

```bash
pdf-imposer auto input.pdf output-final.pdf --margin 15
```

### Help

Get help for any command:

```bash
pdf-imposer --help
pdf-imposer crop --help
pdf-imposer booklet --help
pdf-imposer auto --help
```

## How Booklet Printing Works

Booklet printing arranges pages so that when you:

1. Print double-sided
2. Fold the pages in half
3. Staple along the fold

The pages appear in the correct reading order. For example, a 4-page document becomes:

- Front of sheet: Pages 4 and 1 (side by side)
- Back of sheet: Pages 2 and 3 (side by side)

When folded, you read: 1, 2, 3, 4.

## Development

Install the development dependencies in an active virtual environment:

```text
pip install -e ".[dev]"
```

Run the tests and lint checks:

```text
pytest
ruff check .
ruff format --check .
```

## Requirements

For installations from source:

- Python >= 3.8
- PyMuPDF >= 1.23.0
- pypdf >= 3.0.0
- click >= 8.0.0

## License

The project source is available under the MIT License. See [LICENSE](LICENSE).
Standalone distributions include PyMuPDF and MuPDF under GNU AGPL v3, with the
corresponding source and build scripts available alongside the binaries.

## Publishing a release

Push a version tag such as `v0.1.0` to trigger the standalone release workflow. It
builds and tests the desktop and command-line launchers on all six OS and CPU combinations before publishing them with SHA-256 checksums
and a corresponding-source archive. The workflow can also be run manually to
build and test artifacts before tagging.
