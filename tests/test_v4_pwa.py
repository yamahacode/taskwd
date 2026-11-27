"""Static PWA installability prerequisites; device installation remains a manual gate."""
import json
import struct
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
STATIC=ROOT/"static"

class PWAAssets(unittest.TestCase):
    def test_manifest_is_installable_shape(self):
        manifest=json.loads((STATIC/"manifest.webmanifest").read_text())
        self.assertEqual(manifest["display"],"standalone")
        self.assertEqual(manifest["start_url"],"/")
        self.assertEqual(manifest["scope"],"/")
        self.assertTrue(manifest["name"])
        self.assertEqual({icon["sizes"] for icon in manifest["icons"]},{"192x192","512x512"})
        for icon in manifest["icons"]:
            path=STATIC/icon["src"].lstrip("/")
            self.assertTrue(path.is_file())
            image=path.read_bytes()
            self.assertEqual(image[:8],b"\x89PNG\r\n\x1a\n")
            w,h=struct.unpack(">II",image[16:24])
            self.assertEqual(f"{w}x{h}",icon["sizes"])

    def test_shell_offline_only_not_api_data(self):
        sw=(STATIC/"service-worker.js").read_text()
        html=(STATIC/"index.html").read_text()
        self.assertIn('navigator.serviceWorker.register("/service-worker.js")',
                      (STATIC/"app.js").read_text())
        self.assertIn('"/api/"',sw)
        self.assertIn('method!=="GET"',sw)
        self.assertIn('"/manifest.webmanifest"',sw)
        self.assertIn('rel="manifest"',html)
        for name in ("index.html","styles.css","app.js","workflow_ui.js",
                     "forms_ui.js","connections_ui.js","service-worker.js"):
            self.assertTrue((STATIC/name).is_file())

if __name__=="__main__":
    unittest.main()
