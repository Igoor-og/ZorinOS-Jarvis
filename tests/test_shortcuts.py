import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.services.shortcuts import _safe_name, create_shortcut


class ShortcutTests(unittest.TestCase):
    def test_name(self):
        self.assertEqual(_safe_name("Meu Atalho"), "Meu Atalho")

    def test_empty(self):
        with self.assertRaises(ValueError):
            _safe_name("///")

    def test_web_shortcut_targets_brave(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch("app.services.shortcuts.desktop_dir", return_value=Path(tmp)), \
                 patch("app.services.shortcuts._find_brave", return_value=["/usr/bin/brave-browser"]):
                target = create_shortcut("Meu Site", url="https://example.com")
            text = target.read_text(encoding="utf-8")
            self.assertIn("Exec=/usr/bin/brave-browser --new-window https://example.com", text)
            if os.name == "posix":
                # Bits de execução são uma garantia POSIX; no Windows o chmod
                # não altera st_mode da mesma forma.
                self.assertTrue(target.stat().st_mode & 0o111)

    def test_rejects_non_https(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch("app.services.shortcuts.desktop_dir", return_value=Path(tmp)):
                with self.assertRaises(ValueError):
                    create_shortcut("Site", url="http://example.com")

    def test_duplicate_shortcut_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch("app.services.shortcuts.desktop_dir", return_value=Path(tmp)), \
                 patch("app.services.shortcuts._find_brave", return_value=["/usr/bin/brave-browser"]):
                create_shortcut("Site", url="https://example.com")
                with self.assertRaises(FileExistsError):
                    create_shortcut("Site", url="https://example.org")


if __name__ == "__main__":
    unittest.main()
