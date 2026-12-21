"""Archive standalone releases and the source required to rebuild them."""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from importlib.metadata import distribution
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen, urlretrieve

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
REQUIREMENTS = ROOT / "packaging" / "requirements.txt"
PYTHON_VERSION = (ROOT / "packaging" / "python-version.txt").read_text().strip()
RUNTIME_PACKAGES = ("pymupdf", "pypdf", "click", "colorama")


def archive_binary(target):
    is_windows = sys.platform == "win32"
    executable = DIST / ("pdf-imposer.exe" if is_windows else "pdf-imposer")
    with TemporaryDirectory() as directory:
        staging = Path(directory)
        shutil.copy2(executable, staging)
        if sys.platform == "darwin":
            bundle = "PDF-Imposer.app"
            shutil.copytree(DIST / "gui" / bundle, staging / bundle, symlinks=True)
        else:
            gui = "pdf-imposer-gui.exe" if is_windows else "pdf-imposer-gui"
            shutil.copy2(DIST / gui, staging)
        shutil.copy2(ROOT / "LICENSE", staging)
        licenses = staging / "licenses"
        licenses.mkdir()

        for name in RUNTIME_PACKAGES if is_windows else RUNTIME_PACKAGES[:-1]:
            package = distribution(name)
            license_files = [
                path
                for path in package.files
                if any(part.endswith(".dist-info") for part in path.parts)
                and path.name.startswith(("LICENSE", "COPYING"))
            ]
            if not license_files:
                raise RuntimeError(f"No license file found for {name} {package.version}")
            for path in license_files:
                shutil.copy2(package.locate_file(path), licenses / f"{name}-{path.name}")

        urlretrieve(
            f"https://raw.githubusercontent.com/python/cpython/v{PYTHON_VERSION}/LICENSE",
            licenses / "python-LICENSE.txt",
        )
        for toolkit in ("tcl", "tk"):
            urlretrieve(
                f"https://raw.githubusercontent.com/tcltk/{toolkit}/core-8-6-15/license.terms",
                licenses / f"{toolkit}-LICENSE.txt",
            )
        (staging / "NOTICE.txt").write_text(
            "This standalone distribution includes PyMuPDF and MuPDF under GNU AGPL v3.\n"
            "See licenses/pymupdf-COPYING for the license text and download the matching\n"
            "pdf-imposer-corresponding-source.tar.gz from the same GitHub Release.\n"
            "The original pdf-imposer source also remains available under the MIT License.\n",
            encoding="utf-8",
        )
        archive_format = "zip" if is_windows else "gztar"
        archive = shutil.make_archive(str(DIST / f"pdf-imposer-{target}"), archive_format, staging)

    # Test the files extracted from the archive, with their distributed permissions.
    shutil.unpack_archive(archive, DIST / "smoke")


def archive_sources():
    DIST.mkdir(exist_ok=True)
    with TemporaryDirectory() as directory:
        staging = Path(directory)
        subprocess.run(
            [
                "git",
                "archive",
                "--format=tar.gz",
                "--prefix=pdf-imposer/",
                "-o",
                str(staging / "pdf-imposer.tar.gz"),
                "HEAD",
            ],
            cwd=ROOT,
            check=True,
        )
        versions = dict(
            line.partition(";")[0].strip().split("==")
            for line in REQUIREMENTS.read_text().splitlines()
            if line and not line.startswith("#")
        )
        for name, version in versions.items():
            with urlopen(f"https://pypi.org/pypi/{name}/{version}/json", timeout=60) as response:
                (source,) = (
                    file for file in json.load(response)["urls"] if file["packagetype"] == "sdist"
                )
            path = staging / source["filename"]
            urlretrieve(source["url"], path)
            with path.open("rb") as source_file:
                digest = hashlib.file_digest(source_file, "sha256").hexdigest()
            if digest != source["digests"]["sha256"]:
                raise RuntimeError(f"Source archive checksum mismatch for {name} {version}")

        mupdf_version = versions["pymupdf"]
        mupdf_name = f"mupdf-{mupdf_version}-source.tar.gz"
        urlretrieve(f"https://mupdf.com/downloads/archive/{mupdf_name}", staging / mupdf_name)
        cpython_name = f"Python-{PYTHON_VERSION}.tar.xz"
        urlretrieve(
            f"https://www.python.org/ftp/python/{PYTHON_VERSION}/{cpython_name}",
            staging / cpython_name,
        )
        shutil.make_archive(str(DIST / "pdf-imposer-corresponding-source"), "gztar", staging)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", help="Archive the built executable for this release target")
    arguments = parser.parse_args()
    if arguments.target:
        archive_binary(arguments.target)
    else:
        archive_sources()
