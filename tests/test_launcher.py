"""Testes do ícone do J.A.R.V.I.S. e da criação em lote de atalhos."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.core.paths import catalogo_dir
from app.services import jarvis_launcher, shortcuts


class LauncherTests(unittest.TestCase):
    def test_icon_files_are_valid(self):
        png = (catalogo_dir() / "jarvis_icon.png").read_bytes()
        ico = (catalogo_dir() / "jarvis_icon.ico").read_bytes()
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertTrue(ico.startswith(b"\x00\x00\x01\x00"))

    def test_bulk_shortcuts_reports_each_result(self):
        items = [{"name": "A", "url": "https://a.com"},
                 {"name": "B", "url": "https://b.com"},
                 {"name": "C", "url": "https://c.com"}]
        with patch.object(shortcuts, "create_shortcut",
                          side_effect=[Path("/tmp/A.desktop"), FileExistsError("existe"), ValueError("invalido")]):
            results = shortcuts.create_shortcuts_bulk(items)
        self.assertEqual([r["ok"] for r in results], [True, True, False])
        self.assertIn("já existia", results[1]["message"])
        self.assertIn("invalido", results[2]["message"])

    def test_posix_launcher_uses_project_script_and_icon(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "projeto"
            desktop = Path(folder) / "Desktop"
            root.mkdir()
            desktop.mkdir()
            (root / "iniciar_jarvis.sh").write_text("#!/usr/bin/env bash\n", encoding="utf-8")
            with patch.object(jarvis_launcher, "_is_posix", return_value=True), \
                 patch.object(jarvis_launcher, "app_root", return_value=root), \
                 patch.object(jarvis_launcher, "desktop_dir", return_value=desktop), \
                 patch.object(jarvis_launcher, "ICON_PNG", catalogo_dir() / "jarvis_icon.png"):
                result = jarvis_launcher.create_launcher()
            target = Path(result["path"])
            self.assertTrue(target.is_file())
            text = target.read_text(encoding="utf-8")
            self.assertIn("Name=J.A.R.V.I.S. 4.1", text)
            self.assertIn("iniciar_jarvis.sh", text)
            self.assertIn("jarvis_icon.png", text)
            self.assertIn("Terminal=false", text)
            if os.name == "posix":
                self.assertTrue(target.stat().st_mode & 0o111)

    def test_windows_launcher_creates_bat_and_lnk_with_icon(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "projeto"
            desktop = Path(folder) / "Desktop"
            root.mkdir()
            desktop.mkdir()
            with patch.object(jarvis_launcher, "_is_posix", return_value=False), \
                 patch.object(jarvis_launcher, "app_root", return_value=root), \
                 patch.object(jarvis_launcher, "desktop_dir", return_value=desktop), \
                 patch.object(jarvis_launcher, "ICON_ICO", catalogo_dir() / "jarvis_icon.ico"), \
                 patch.object(jarvis_launcher.shutil, "which", return_value="powershell"), \
                 patch.object(jarvis_launcher.subprocess, "run",
                              return_value=subprocess.CompletedProcess([], 0, "", "")) as run:
                result = jarvis_launcher.create_launcher()
            self.assertTrue(result["ok"])
            self.assertTrue(result["path"].endswith(".lnk"))
            self.assertTrue((desktop / "iniciar_jarvis.bat").is_file())
            command = run.call_args.args[0][-1]
            self.assertIn("IconLocation", command)
            self.assertIn("jarvis_icon.ico", command)


if __name__ == "__main__":
    unittest.main()
