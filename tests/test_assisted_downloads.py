"""Testes dos downloads oficiais com validação de integridade."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from app.core.security import validate_https_url
from app.services import applications, assisted_downloads


class AssistedDownloadsTests(unittest.TestCase):
    def test_registry_uses_only_https_and_verified_hashes(self):
        for app_id, source in assisted_downloads.SOURCES.items():
            with self.subTest(app_id=app_id):
                self.assertTrue(source.get("official_page", "").startswith("https://"))
                if source.get("url"):
                    self.assertTrue(validate_https_url(source["url"]))
                    self.assertEqual(Path(source["filename"]).name, source["filename"])
                    if source.get("hash_name"):
                        expected_length = {"sha1": 40, "sha256": 64}[source["hash_name"]]
                        self.assertEqual(len(source["hash"]), expected_length)

    def test_verified_hashes_from_official_pages(self):
        oo = assisted_downloads.SOURCES["openoffice"]
        self.assertEqual(oo["hash"], "34eb4335b062b44a3536840ff9a9d2d6408cd290a538d2643f5a619e0981d5e6")
        self.assertIn("downloads.apache.org/openoffice/4.1.17", oo["url"])
        xampp = assisted_downloads.SOURCES["xampp"]
        self.assertEqual(xampp["hash"], "871e39c26154f40ff9ef7f221c9681773f64d2cf")
        self.assertEqual(xampp["hash_name"], "sha1")
        self.assertIn("XAMPP%20Linux/8.6.0", xampp["url"])

    def test_sources_without_official_binary_are_marked_none(self):
        for app_id in ("bluegriffon", "cisco-it-essentials", "intel-defect-simulator"):
            source = assisted_downloads.SOURCES[app_id]
            self.assertIsNone(source["url"])
            self.assertEqual(source["kind"], "none")
            self.assertIn("note", source)

    def test_download_rejects_unknown_app(self):
        with self.assertRaises(ValueError):
            assisted_downloads.download("inexistente")

    def test_download_uses_official_url_and_verifies_hash(self):
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder)
            def fake_download(url, target, **kwargs):
                Path(target).write_bytes(b"conteudo de teste")
                return 17

            with patch.object(assisted_downloads, "downloads_dir", return_value=dest), \
                 patch.object(applications, "_download", side_effect=fake_download) as dl:
                result = assisted_downloads.download("openoffice")
            self.assertTrue(result["ok"])
            self.assertTrue(result["hash_verified"])
            self.assertEqual(dl.call_args.args[0], assisted_downloads.SOURCES["openoffice"]["url"])
            self.assertEqual(dl.call_args.kwargs["expected_hash"], assisted_downloads.SOURCES["openoffice"]["hash"])
            self.assertEqual(dl.call_args.kwargs["hash_name"], "sha256")

    def test_download_and_install_uses_existing_deb_installer(self):
        with patch.object(assisted_downloads, "download",
                          return_value={"ok": True, "path": "/tmp/openoffice.tar.gz"}), \
             patch.object(applications, "install_local_file",
                          return_value={"ok": True, "message": "Pacotes instalados."}) as install:
            result = assisted_downloads.download_and_install("openoffice")
        self.assertTrue(result["ok"])
        self.assertTrue(install.called)
        self.assertEqual(install.call_args.args[0]["id"], "openoffice")

    def test_download_rejects_hash_mismatch_and_removes_file(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "arquivo.bin"
            response = MagicMock()
            response.__enter__.return_value.read.side_effect = [b"conteudo errado", b""]
            with patch.object(applications.urllib.request, "urlopen", return_value=response):
                with self.assertRaises(ValueError):
                    applications._download("https://exemplo.org/arquivo", target,
                                           expected_hash=hashlib.sha256(b"outro").hexdigest())
            self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
