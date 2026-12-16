import unittest
from unittest.mock import patch, MagicMock

from app.services import applications


class InstallationTests(unittest.TestCase):
    def test_sublime_text_uses_official_apt_repository(self):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b'fake-public-key'
        with patch.object(applications.shutil, 'which', return_value='/usr/bin/tool'), \
             patch.object(applications.urllib.request, 'urlopen', return_value=response), \
             patch.object(applications, '_run', return_value=(0, 'ok', '')) as run:
            result = applications._install_sublime_text({})
        self.assertTrue(result['ok'])
        commands = [call.args[0] for call in run.call_args_list]
        self.assertTrue(any('/etc/apt/keyrings/sublimehq-pub.asc' in command for command in commands))
        self.assertTrue(any('/etc/apt/sources.list.d/sublime-text.sources' in command for command in commands))
        self.assertIn('sublime-text', commands[-1])

    def test_sublime_catalog_uses_supported_method(self):
        item = next(x for x in applications.load_catalog() if x['id'] == 'sublime-text')
        self.assertEqual(item['method'], 'apt_repo')
        self.assertEqual(item['package'], 'sublime-text')

    def test_catalog_has_real_install_methods_for_supported_external_apps(self):
        catalog = {x["id"]: x for x in applications.load_catalog()}
        self.assertEqual(catalog["codium"]["method"], "apt_repo")
        self.assertEqual(catalog["antares-sql"]["method"], "appimage")
        self.assertEqual(catalog["theia-ide"]["method"], "appimage")
        self.assertEqual(catalog["unity-hub"]["method"], "appimage")

    def test_legacy_apps_are_assisted_not_silently_claimed_installed(self):
        catalog = {x["id"]: x for x in applications.load_catalog()}
        for app_id in ("cisco-it-essentials", "intel-defect-simulator", "visualg", "bluegriffon"):
            self.assertEqual(catalog[app_id]["method"], "assisted")
        self.assertEqual(catalog["phpmyadmin"]["method"], "apt")
        self.assertEqual(catalog["phpmyadmin"]["package"], "phpmyadmin")

    def test_local_appimage_rejects_invalid_binary(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "bad.AppImage"
            source.write_bytes(b"not-an-elf")
            result = applications.install_local_file({"id": "test-app"}, source)
        self.assertFalse(result["ok"])
        self.assertIn("ELF", result["message"])

    def test_tar_gz_deb_bundle_uses_apt_without_extracting_other_paths(self):
        import tempfile, tarfile, io
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            archive_path = Path(folder) / "openoffice.tar.gz"
            with tarfile.open(archive_path, "w:gz") as archive:
                payload = b"fake-deb"
                info = tarfile.TarInfo("en-US/DEBS/example.deb")
                info.size = len(payload)
                archive.addfile(info, io.BytesIO(payload))
                bad = tarfile.TarInfo("../../outside.deb")
                bad.size = len(payload)
                archive.addfile(bad, io.BytesIO(payload))
            with patch.object(applications.shutil, "which", return_value="/usr/bin/tool"), \
                 patch.object(applications, "_run", return_value=(0, "installed", "")) as run:
                result = applications.install_local_file({"id": "openoffice"}, archive_path)
        self.assertTrue(result["ok"])
        command = run.call_args.args[0]
        self.assertEqual(command[:4], ["pkexec", "apt-get", "install", "-y"])
        self.assertEqual(len(command), 5)

    def test_windows_exe_requires_wine(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "setup.exe"
            source.write_bytes(b"MZ")
            with patch.object(applications.shutil, "which", return_value=None):
                result = applications.install_local_file({"id": "legacy"}, source)
        self.assertFalse(result["ok"])
        self.assertIn("Wine", result["message"])


if __name__ == '__main__':
    unittest.main()
