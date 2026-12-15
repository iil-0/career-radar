import contextlib
import io
import runpy
import unittest
from pathlib import Path


class OfflineDemo(unittest.TestCase):
    def test_demo_runs_offline_and_keeps_ids_stable(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            runpy.run_path(str(Path(__file__).resolve().parents[1] / 'demo' / 'run_demo.py'), run_name='__main__')
        text = out.getvalue()
        self.assertIn('Sheet after 3 days: 2 opportunity rows', text)
        self.assertIn('original ID kept', text)


if __name__ == '__main__':
    unittest.main()
