"""M1 installation and offline app-shell packaging contract."""
import re
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

class M1Packaging(unittest.TestCase):
    def test_docker_contains_new_and_existing_runtime_modules(self):
        text=(ROOT/'Dockerfile').read_text()
        source=' '.join(x.split(' ./')[0].replace('COPY ','') for x in text.splitlines() if x.startswith('COPY '))
        for file in ('process_foundation.py','form_lifecycle.py','server.py','workflow_engine.py'):
            self.assertIn(file,source)

    def test_process_ui_is_served_and_cached_offline(self):
        index=(ROOT/'static/index.html').read_text()
        worker=(ROOT/'static/service-worker.js').read_text()
        server=(ROOT/'server.py').read_text()
        self.assertIn('src="/process_ui.js"',index)
        self.assertIn('"/process_ui.js"',worker)
        self.assertIn('"/process_ui.js"',server)
        self.assertTrue((ROOT/'static/process_ui.js').exists())

if __name__=='__main__':unittest.main()
