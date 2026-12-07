"""Run the existing AIVERSE native authored-world acceptance on a Hospital bundle.

No engine copy, alternate physics owner, plugin install, or implicit build.
Requires a locally built compatible aiverse_building_authored_world_test.
The fixture is the reviewed synthetic two-stop south-facing lift, not arbitrary IFC.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile
import zipfile

from bim_lift_runtime_bundle import BUNDLE_LIMIT, verify_runtime_bundle


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--native-test", type=Path, required=True,
                        help="trusted locally built AIVERSE authored world acceptance executable")
    parser.add_argument("--work-dir", type=Path, required=True,
                        help="existing disposable build directory for verified inputs")
    args = parser.parse_args()
    try:
        binary = args.native_test.resolve(strict=True)
        if not binary.is_file() or not args.work_dir.is_dir():
            raise ValueError("native test executable and existing work directory required")
        with args.bundle.open("rb") as source:
            data = source.read(BUNDLE_LIMIT+1)
        manifest, payloads = verify_runtime_bundle(data)
        if len(manifest["nodeIds"]) != 16:
            raise ValueError("native acceptance requires the reviewed 16-node fixture")
        with tempfile.TemporaryDirectory(prefix="hospital-lift-", dir=args.work_dir) as temp:
            path = Path(temp)
            for name in ("lift-reference.glb", "lift-collision-layout.json"):
                with (path / name).open("xb") as target:
                    target.write(payloads[name])
            result = subprocess.run([str(binary), str(path / "lift-collision-layout.json"),
                                     str(path / "lift-reference.glb")], check=False)
            if result.returncode:
                raise ValueError("native authored world acceptance failed: " + str(result.returncode))
        print("Hospital synthetic bundle native acceptance executable returned success")
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        parser.exit(1, str(error)+"\n")


if __name__ == "__main__":
    main()
