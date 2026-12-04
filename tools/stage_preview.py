#!/usr/bin/env python3
"""Stage a development-only Hospital SDK preview for an approved native host.

No install/update, download, dependency resolution, or native module loading.
The existing Studio package manager must own those operations before release.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "hospital-sdk"
VERSION = "0.1.0-preview.1"


def stage(output):
    output = Path(output).resolve()
    body = (ROOT / "preview" / "preview.html").read_bytes()
    if not 0 < len(body) <= 4 * 1024 * 1024:
        raise ValueError("Invalid preview HTML size")
    manifest = {
        "id": PACKAGE,
        "version": VERSION,
        "preview": {
            "abi": "aiverse-studio-preview-1",
            "entry": "preview.html",
            "picking": True,
        },
        "files": {"preview.html": hashlib.sha256(body).hexdigest()},
    }
    output.mkdir(parents=True, exist_ok=True)
    target = output / PACKAGE
    if target.exists() or target.is_symlink():
        raise FileExistsError("Refusing to overwrite an existing SDK directory")
    with tempfile.TemporaryDirectory(prefix=".hospital-preview-", dir=output) as temp:
        folder = Path(temp) / PACKAGE
        folder.mkdir()
        (folder / "preview.html").write_bytes(body)
        (folder / "plugin.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        folder.rename(target)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="Separate development staging directory")
    args = parser.parse_args()
    print(stage(args.output))


if __name__ == "__main__":
    main()
