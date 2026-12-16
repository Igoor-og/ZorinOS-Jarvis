import tempfile, unittest
from pathlib import Path
from app.core.security import safe_child, sha256_file
class SecurityTests(unittest.TestCase):
    def test_reject_traversal(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError): safe_child(d,"../escape")
    def test_hash(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"x"; p.write_text("jarvis")
            self.assertEqual(len(sha256_file(p)),64)
if __name__=="__main__": unittest.main()
