"""Build and validate the manual installation ZIP from the current Git commit."""

from __future__ import annotations

import argparse
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = "candy/manifest.json"


def main() -> None:
    """Check release metadata and package only tracked integration files."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--tag", help="Require a matching release tag name")
    args = parser.parse_args()

    manifest = json.loads(
        subprocess.check_output(
            ["git", "show", f"HEAD:custom_components/{MANIFEST_PATH}"], cwd=ROOT
        )
    )
    version = manifest["version"]
    if (
        manifest["domain"] != "candy"
        or not isinstance(version, str)
        or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+[a-zA-Z0-9.+-]*", version)
    ):
        parser.error("Candy manifest domain or version is invalid")
    if args.tag is not None:
        if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", args.tag):
            parser.error("automatic releases require a stable vMAJOR.MINOR.PATCH tag")
        if args.tag != f"v{version}":
            parser.error(f"release tag must match the manifest version v{version}")

    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    package = output_dir / f"candy-{version}.zip"
    tracked = subprocess.check_output(
        ["git", "archive", "--format=zip", "HEAD", "custom_components/candy"],
        cwd=ROOT,
    )
    # Archive from the commit to retain its timestamp, then remove the source
    # directory prefix for installations under custom_components/.
    with ZipFile(BytesIO(tracked)) as source, ZipFile(package, "w") as archive:
        for entry in source.infolist():
            if not entry.filename.startswith("custom_components/candy/"):
                continue
            content = source.read(entry)
            entry.filename = entry.filename.removeprefix("custom_components/")
            archive.writestr(entry, content)
    license_notice = subprocess.check_output(
        ["git", "show", "HEAD:LICENSE.md"], cwd=ROOT
    )
    with ZipFile(package) as archive:
        if archive.testzip() is not None or (
            json.loads(archive.read(MANIFEST_PATH)) != manifest
            or "candy/__init__.py" not in archive.namelist()
            or archive.read("candy/LICENSE.md") != license_notice
        ):
            parser.error(
                "the package is incomplete or its metadata does not match HEAD"
            )

    sys.stdout.write(f"{package}\n")


if __name__ == "__main__":
    main()
