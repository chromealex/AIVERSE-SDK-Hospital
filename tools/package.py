"""Package, install or remove the Hospital SDK preview for one user's Studio plugin profile.

build:   python3 tools/package.py build <profile>/hospital-sdk <output.zip>
install: python3 package.py install   (from the unpacked archive; Medical SDK 1.5.3+ must be installed)
remove:  python3 package.py remove    (Hospital first, then Medical, then restart Studio and MCP)
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import tempfile
import zipfile

ID = "hospital-sdk"
ABI = "aiverse-studio-1"
BASE = ("medical-sdk", "aiverse-medical-1", (1, 5, 3))
TARGET = platform.system().lower() + "-" + platform.machine().lower()
FILES = {"plugin.module": 64 << 20, "panel.js": 32 << 20, "panel.css": 1 << 20}


def home():
    override = os.environ.get("AIVERSE_STUDIO_PLUGIN_HOME")
    if override is not None:
        path = Path(override)
        if not path.is_absolute():
            raise ValueError("Plugin home must be absolute")
        return path
    base = Path(os.environ["LOCALAPPDATA"]) / "AIVERSE" if os.name == "nt" else Path.home() / ".aiverse"
    return base / "StudioPlugins"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def version_tuple(text):
    parts = text.split(".")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        raise ValueError("Invalid version " + text)
    return tuple(int(p) for p in parts)


def check(directory):
    manifest = directory / "plugin.json"
    if directory.is_symlink() or manifest.is_symlink() or not manifest.is_file() or manifest.stat().st_size > 16384:
        raise ValueError("Invalid installation")
    info = json.loads(manifest.read_bytes())
    if (info.get("id"), info.get("abi")) != (ID, ABI) or set(info.get("files", {})) != set(FILES):
        raise ValueError("Incompatible Hospital SDK package")
    version_tuple(info["version"])
    for name, maximum in FILES.items():
        file = directory / name
        if file.is_symlink() or not file.is_file() or not 0 < file.stat().st_size <= maximum:
            raise ValueError("Invalid " + name)
        if digest(file.read_bytes()) != info["files"][name]:
            raise ValueError("Checksum mismatch for " + name)
    return info


def check_portable(data, member):
    """Catch build-machine paths, including those embedded by C/C++ __FILE__."""
    roots = ["/" + part + "/" for part in ("Users", "Volumes", "home", "private/var/folders", "private/tmp")]
    roots.append(chr(92) + "Users" + chr(92))
    for prefix in roots:
        for encoding in ("utf-8", "utf-16-le", "utf-16-be"):
            if prefix.encode(encoding) in data:
                raise ValueError("Local path in " + member + ". Rebuild with compiler prefix maps.")


def build(source, output):
    info = check(source)
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in [*FILES, "plugin.json"]:
            archive.write(source / name, ID + "/" + name)
        archive.write(__file__, "package.py")
        archive.writestr("README.txt", "AIVERSE Hospital SDK preview " + info["version"] + " " + TARGET +
                         "\nSynthetic data only. Not a medical device. Requires Medical SDK 1.5.3 or newer.\n"
                         "Quit Studio and MCP. Install Medical SDK first, then run python3 package.py install here.\n"
                         "Use python3 package.py status or python3 package.py remove. Remove Hospital before Medical.\n"
                         "Install only from a trusted source. This package contains native code.\n")
        if platform.system() == "Darwin":
            for action in ["install", "remove"]:
                item = zipfile.ZipInfo(action + ".command")
                item.external_attr = 0o100755 << 16
                archive.writestr(item, '#!/bin/sh\ncd "$(dirname "$0")" || exit 1\nexec python3 package.py ' + action + '\n')
    try:
        with zipfile.ZipFile(output) as archive:
            for member in archive.namelist():
                check_portable(archive.read(member), member)
    except ValueError:
        output.unlink()
        raise
    checksum = digest(output.read_bytes())
    item = dict(version=info["version"], archive=output.name, size=output.stat().st_size, sha256=checksum)
    catalog = dict(id=ID, abi=ABI, builds={TARGET: item})
    output.with_suffix(".catalog.json").write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")
    print(output.name, checksum)


def check_base(root):
    base_id, base_abi, minimum = BASE
    manifest = root / base_id / "plugin.json"
    if not manifest.is_file():
        raise ValueError("Install Medical SDK 1.5.3 or newer first")
    info = json.loads(manifest.read_bytes())
    if info.get("abi") != base_abi or version_tuple(info.get("version", "0.0.0")) < minimum:
        raise ValueError("Medical SDK 1.5.3 or newer required")


def install(source):
    root = home()
    check_base(root)
    check(source)
    target = root / ID
    with tempfile.TemporaryDirectory(dir=root) as temp:
        stage = Path(temp) / ID
        stage.mkdir()
        for name in [*FILES, "plugin.json"]:
            shutil.copyfile(source / name, stage / name)
        check(stage)
        (stage / "plugin.module").chmod(0o755)
        if target.exists():
            old = Path(temp) / "previous"
            check_owned(target)
            target.rename(old)
        stage.rename(target)
    print("Installed", target, "Restart Studio and MCP.")


def check_owned(target):
    # Never recursively delete a user-controlled directory or unrelated files.
    if target.is_symlink() or not target.is_dir():
        raise ValueError("Unexpected installation path")
    names = {*FILES, "plugin.json"}
    if any(f.name not in names or f.is_symlink() or not f.is_file() for f in target.iterdir()):
        raise ValueError("Unrecognized files in installation")


def remove():
    target = home() / ID
    if not target.exists():
        print("Not installed")
        return
    check_owned(target)
    for name in [*FILES, "plugin.json"]:
        (target / name).unlink(missing_ok=True)
    target.rmdir()
    print("Removed", target, "Restart Studio and MCP.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    pack = commands.add_parser("build")
    pack.add_argument("source", type=Path)
    pack.add_argument("output", type=Path)
    commands.add_parser("install").add_argument("source", nargs="?", type=Path, default=Path(__file__).resolve().parent / ID)
    commands.add_parser("remove")
    commands.add_parser("status")
    args = parser.parse_args()
    try:
        if args.command == "build":
            build(args.source, args.output)
        elif args.command == "install":
            install(args.source)
        elif args.command == "remove":
            remove()
        else:
            path = home() / ID
            print(check(path)["version"] if path.exists() else "Not installed", path)
    except (OSError, KeyError, ValueError, zipfile.BadZipFile) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
