"""Development artifact contract test; does not execute Studio or the renderer."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("stage_preview", ROOT / "tools" / "stage_preview.py")
stage_preview = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(stage_preview)


class PreviewArtifact(unittest.TestCase):
    def test_exact_bytes_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            path = stage_preview.stage(temp)
            manifest = json.loads((path / "plugin.json").read_text(encoding="utf-8"))
            body = (path / "preview.html").read_bytes()
            self.assertEqual(path.name, "hospital-sdk")
            self.assertEqual(manifest["id"], "hospital-sdk")
            self.assertEqual(manifest["preview"], {
                "abi": "aiverse-studio-preview-1", "entry": "preview.html", "picking": True,
            })
            self.assertEqual(manifest["files"]["preview.html"], hashlib.sha256(body).hexdigest())
            self.assertEqual(body, (ROOT / "preview" / "preview.html").read_bytes())
            with self.assertRaises(FileExistsError):
                stage_preview.stage(temp)
            self.assertEqual((path / "preview.html").read_bytes(), body)


if __name__ == "__main__":
    unittest.main()
