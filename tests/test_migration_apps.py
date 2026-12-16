import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.services import migration_apps, wallpaper


class MigrationAppsTests(unittest.TestCase):
    def test_inventory_collects_user_selected_apt_apps_without_core_packages(self):
        with tempfile.TemporaryDirectory() as folder:
            profile = Path(folder) / "perfil_migracao"
            home = Path(folder) / "home"
            home.mkdir()
            with patch.object(migration_apps, "PROFILE", profile), \
                 patch.object(migration_apps, "_apt_manual_packages", return_value=(["libreoffice", "gimp"], None)), \
                 patch.object(migration_apps, "_flatpak_apps", return_value=["org.gimp.GIMP"]), \
                 patch.object(migration_apps, "_snap_apps", return_value=["vlc"]), \
                 patch.object(migration_apps, "_copy_tree_limited", return_value=([], 0)), \
                 patch.object(Path, "glob", return_value=[]), \
                 patch.object(Path, "home", return_value=home):
                result = migration_apps.collect_app_inventory({"hostname": "origem"})
                data = migration_apps.load_app_inventory()
            self.assertEqual(data["apt_manual"], ["libreoffice", "gimp"])
            self.assertEqual(data["flatpak_ids"], ["org.gimp.GIMP"])
            self.assertEqual(data["snap_ids"], ["vlc"])
            self.assertTrue(Path(result["path"]).is_file())

    def test_restore_apt_uses_one_noninteractive_transaction_without_update(self):
        with patch.object(migration_apps.shutil, "which", side_effect=lambda name: "/usr/bin/" + name), \
             patch.object(migration_apps, "_run", return_value=(0, "ok", "")) as run:
            results = migration_apps.restore_selected(["gimp", "libreoffice"], [], [], False)
        command = run.call_args.args[0]
        self.assertIn("install", command)
        self.assertNotIn("update", command)
        self.assertEqual(command[-2:], ["gimp", "libreoffice"])
        self.assertTrue(results[0]["ok"])

    def test_wallpaper_capture_and_restore_preserves_sha256(self):
        import subprocess
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "fundo.png"
            source.write_bytes(b"fake image bytes")
            profile = root / "perfil_migracao"
            fake = type("Completed", (), {"returncode": 0, "stdout": repr(source.as_uri()), "stderr": ""})()
            with patch.object(wallpaper.shutil, "which", return_value="/usr/bin/gsettings"), \
                 patch("subprocess.run", return_value=fake):
                copied, metadata = wallpaper.capture_current_wallpaper(profile)
            self.assertTrue(copied.is_file())
            self.assertEqual(metadata["sha256"], migration_apps.sha256_file(copied))
            with patch("app.services.customization.set_wallpaper", return_value=(True, "ok")):
                (status, destination) = wallpaper.restore_profile_wallpaper(profile)
            self.assertTrue(status[0])
            self.assertTrue(destination.is_file())
            self.assertEqual(destination.read_bytes(), source.read_bytes())


if __name__ == "__main__":
    unittest.main()
