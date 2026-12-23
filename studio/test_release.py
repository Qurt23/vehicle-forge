import json
import tempfile
from pathlib import Path
import unittest
from support_report import summarize
from tools.check_bundle import check_source


class ReleaseChecks(unittest.TestCase):
    def test_support_report_excludes_free_text(self):
        token = "private-user-secret"
        text = summarize(dict(name=token, version=token, error=token, abi=token),
                         ["Error " + token, token], [dict(severity=token)])
        self.assertNotIn(token, text)
        self.assertEqual(json.loads(text)["recentEvents"], ["error"])

    def test_export_rejects_encoded_parent_even_if_it_returns_inside(self):
        import project
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root/"same").mkdir()
            (root/"texture.png").touch()
            doc = {"images": [{"uri": "same/%2e%2e/texture.png"}]}
            with patch.object(project, "read_geometry_source", return_value=(doc, b"")):
                with self.assertRaises(ValueError):
                    list(project.assets(root/"test.glb"))

    def test_source_bundle_rejects_ambient_libraries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            for name,data in (("app.asi",b""),("pkg.whl",b""),("readme.txt",b"MZpayload"),
                              ("archive.dat",b"PK\x03\x04"),("large.glb",b"version https://git-lfs.github.com/spec/v1")):
                path = root/name
                path.write_bytes(data)
                with self.assertRaises(ValueError):
                    check_source(path)
