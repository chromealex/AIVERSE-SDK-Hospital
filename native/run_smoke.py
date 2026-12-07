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
from lift_replay import build_replay, verify_replay


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--trace-output", type=Path, help="new JSON file with actual native samples")
    parser.add_argument("--replay-output", type=Path, help="new view-only animated GLB")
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
        command = [str(binary), *(str(root / name) for name in names)]
        if args.trace_output is None and args.replay_output is None:
            subprocess.run(command, check=True)
        else:
            result = subprocess.run(command + ["--trace"], check=True, stdout=subprocess.PIPE, text=True)
            prefix = "HOSPITAL_NATIVE_TRACE "
            reports = [line[len(prefix):] for line in result.stdout.splitlines() if line.startswith(prefix)]
            if len(reports) != 1:
                raise ValueError("Expected one native committed trace")
            trace = json.loads(reports[0])
            replay = build_replay(files["lift-reference.glb"], trace)
            verify_replay(files["lift-reference.glb"], replay, trace)
            # Never overwrite the immutable source or a prior recording.
            paths = [p for p in (args.trace_output, args.replay_output) if p is not None]
            if len({p.resolve() for p in paths}) != len(paths) or any(p.exists() or p.is_symlink() for p in paths):
                raise ValueError("Replay outputs must be distinct new files")
            if args.trace_output is not None:
                with args.trace_output.open("x") as out:
                    json.dump(trace, out, separators=(",", ":"), allow_nan=False)
                    out.write("\n")
            if args.replay_output is not None:
                with args.replay_output.open("xb") as out:
                    out.write(replay)
            print("Hospital SDK native host, scheduled NPC trip and committed replay: PASS")


if __name__ == "__main__":
    main()
