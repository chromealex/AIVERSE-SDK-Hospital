"""Generate the reviewed synthetic fixture and exercise the native SDK host."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from bim_lift_motion_preview import runtime_bundle
from bim_lift_runtime_bundle import verify_runtime_bundle
from bim_mesh_preview import load_kernel


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    args = parser.parse_args()
    pin = json.loads((ROOT / "native/engine.lock.json").read_text())["revision"]
    revision = subprocess.check_output(
        ["git", "-C", str(args.engine), "rev-parse", "HEAD"], text=True).strip()
    if revision != pin:
        parser.error("Use the engine revision from native/engine.lock.json")
    kernel_root = args.engine.resolve() / "tools/importers/bim"
    kernels = [load_kernel(kernel_root / name) for name in (
        "lift_motion_layout.py", "lift_doors.py", "lift_cabin.py",
        "lift_shaft.py", "orthogonal_mesh.py")]
    source = json.loads((ROOT / "examples/bim-lift-doors.json").read_text())
    _, files = verify_runtime_bundle(runtime_bundle(source, *kernels))
    binary = args.binary.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="hospital-native-", dir=args.work_dir) as temporary:
        root = Path(temporary)
        names = ["manifest.json", "lift-collision-layout.json", "lift-reference.glb"]
        for name in names:
            (root / name).write_bytes(files[name])
        subprocess.run([str(binary), *(str(root / name) for name in names)], check=True)


if __name__ == "__main__":
    main()
