"""Validate and optionally unpack an experimental synthetic BIM lift bundle.

This is asset intake only. The native AIVERSE owner must still validate the
layout and load the reference GLB before registering physics or graphics.
SHA-256 verifies consistency, not publisher authenticity.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import stat
import struct
import zipfile

FILES = {"manifest.json", "lift-reference.glb", "lift-collision-layout.json"}
LIMITS = {"manifest.json": 256 * 1024, "lift-reference.glb": 32 * 1024 * 1024,
          "lift-collision-layout.json": 16 * 1024 * 1024}
BUNDLE_LIMIT = sum(LIMITS.values()) + 64 * 1024


def _json(data):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key: " + key)
            result[key] = value
        return result

    def constant(value):
        raise ValueError("nonfinite JSON value: " + value)

    result = json.loads(data, object_pairs_hook=pairs, parse_constant=constant)
    if not isinstance(result, dict):
        raise ValueError("expected JSON object")
    return result


def _reference_json(data):
    if len(data) < 28:
        raise ValueError("truncated GLB")
    magic, version, length, n, kind = struct.unpack_from("<4sIIII", data)
    if (magic, version, length, kind) != (b"glTF", 2, len(data), 0x4E4F534A):
        raise ValueError("invalid GLB header")
    if n % 4 or n > len(data)-28:
        raise ValueError("invalid GLB JSON chunk")
    bin_size, bin_type = struct.unpack_from("<II", data, 20+n)
    if bin_type != 0x004E4942 or bin_size != len(data)-28-n:
        raise ValueError("invalid GLB BIN chunk")
    return _json(data[20:20+n])


def verify_runtime_bundle(data):
    """Return exact verified payload bytes and parsed manifest; no extraction."""
    if len(data) > BUNDLE_LIMIT:
        raise ValueError("bundle size budget")
    payloads = {}
    with zipfile.ZipFile(io.BytesIO(data), "r") as archive:
        entries = archive.infolist()
        if len(entries) != len(FILES) or {e.filename for e in entries} != FILES:
            raise ValueError("unexpected or duplicate bundle entries")
        for entry in entries:
            if (entry.is_dir() or stat.S_ISLNK(entry.external_attr >> 16)
                    or entry.flag_bits & 1 or entry.compress_type != zipfile.ZIP_STORED
                    or entry.file_size <= 0 or entry.file_size > LIMITS[entry.filename]
                    or entry.compress_size != entry.file_size):
                raise ValueError("unsupported bundle member: " + entry.filename)
            with archive.open(entry) as source:
                payload = source.read(LIMITS[entry.filename]+1)
            if len(payload) != entry.file_size:
                raise ValueError("bundle member size mismatch")
            payloads[entry.filename] = payload

    manifest = _json(payloads["manifest.json"])
    if (manifest.get("format") != "aiverse-hospital-authored-lift-bundle"
            or type(manifest.get("schema")) is not int or manifest["schema"] != 1
            or manifest.get("synthetic") is not True or manifest.get("experimental") is not True
            or manifest.get("coordinateFrame") != "reference-anchor-relative-Y-up"
            or manifest.get("modelPolicy") !=
            "node-local-mesh-only; replace reference translation with committed runtime pose"):
        raise ValueError("unsupported runtime bundle contract")
    records = manifest.get("files")
    if not isinstance(records, dict) or set(records) != FILES-{"manifest.json"}:
        raise ValueError("invalid manifest file inventory")
    for name, record in records.items():
        payload = payloads[name]
        if (not isinstance(record, dict) or set(record) != {"bytes", "sha256"}
                or type(record["bytes"]) is not int or record["bytes"] != len(payload)
                or record["sha256"] != hashlib.sha256(payload).hexdigest()):
            raise ValueError("manifest checksum or size mismatch: " + name)
    ids = manifest.get("nodeIds")
    if (not isinstance(ids, list) or not 1 <= len(ids) <= 82
            or any(not isinstance(key, str) or not 1 <= len(key) <= 96 for key in ids)
            or len(set(ids)) != len(ids)):
        raise ValueError("invalid manifest node inventory")
    collision = _json(payloads["lift-collision-layout.json"])
    motion = collision.get("motion")
    if (collision.get("format") != "aiverse-lift-collision-layout"
            or type(collision.get("schema")) is not int or collision["schema"] != 1
            or collision.get("synthetic") is not True or not isinstance(motion, dict)
            or motion.get("format") != "aiverse-lift-motion-layout"
            or type(motion.get("schema")) is not int or motion["schema"] != 1
            or motion.get("synthetic") is not True or motion.get("axis") != "Y-up"
            or motion.get("units") != "mm"):
        raise ValueError("invalid synthetic collision contract")
    reference = _reference_json(payloads["lift-reference.glb"])
    try:
        if ([n["id"] for n in motion["nodes"]] != ids
                or [n["id"] for n in collision["boxes"]] != ids
                or [n["name"] for n in reference["nodes"]] != ids
                or reference["extras"]["synthetic"] is not True
                or reference["extras"]["sourceAnchorM"] != motion["sourceAnchorM"]):
            raise ValueError("reference and collision resource inventories differ")
        for binding, node in zip(motion["nodes"], reference["nodes"], strict=True):
            if (len(node["translation"]) != 3 or len(binding["closedMm"]) != 3
                    or any(type(mm) is not int or type(m) not in (int, float)
                           or abs(m-mm/1000) > 1e-6
                           for mm, m in zip(binding["closedMm"], node["translation"], strict=True))):
                raise ValueError("reference node translation differs")
    except (KeyError, TypeError) as error:
        raise ValueError("invalid node binding") from error
    return manifest, payloads


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--extract-dir", type=Path, help="new directory for verified exact payloads")
    args = parser.parse_args()
    try:
        with args.bundle.open("rb") as source:
            data = source.read(BUNDLE_LIMIT+1)
        manifest, payloads = verify_runtime_bundle(data)
        if args.extract_dir is not None:
            args.extract_dir.mkdir(exist_ok=False)
            written = []
            try:
                for name, payload in sorted(payloads.items()):
                    path = args.extract_dir / name
                    with path.open("xb") as target:
                        written.append(path)
                        target.write(payload)
            except Exception:
                for path in written:
                    path.unlink()
                args.extract_dir.rmdir()
                raise
        print(json.dumps(manifest, indent=2, allow_nan=False))
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        parser.exit(1, str(error)+"\n")


if __name__ == "__main__":
    main()
