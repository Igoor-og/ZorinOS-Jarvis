"""Testes do gerenciador de catálogo (adição, edição, remoção, import/export)."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.services import catalog


ORIGINAL = {
    "version": 1,
    "applications": [
        {"id": "libreoffice", "name": "LibreOffice", "category": "Escritório",
         "method": "apt", "package": "libreoffice", "description": "Suíte de escritório."},
        {"id": "gimp", "name": "GIMP", "category": "Gráficos",
         "method": "flatpak", "flatpak_id": "org.gimp.GIMP", "description": "Editor de imagens."},
    ],
}


class CatalogManagerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.original = self.root / "catalogo.json"
        self.custom = self.root / "catalogo_personalizado.json"
        self.original.write_text(json.dumps(ORIGINAL, ensure_ascii=False), encoding="utf-8")
        self.custom.write_text(json.dumps({"version": 1, "applications": [], "removed_ids": []}), encoding="utf-8")
        self.patches = [
            patch.object(catalog, "original_catalog_path", return_value=self.original),
            patch.object(catalog, "custom_catalog_path", return_value=self.custom),
            patch.object(catalog, "backups_dir", return_value=self.root / "backups"),
        ]
        for item in self.patches:
            item.start()
        self.addCleanup(self.tmp.cleanup)
        for item in reversed(self.patches):
            self.addCleanup(item.stop)

    def _original_bytes(self):
        return self.original.read_bytes()

    def test_load_all_preserves_original(self):
        before = self._original_bytes()
        ids = {a["id"] for a in catalog.load_all()}
        self.assertEqual(ids, {"libreoffice", "gimp"})
        self.assertEqual(before, self._original_bytes())

    def test_add_app_goes_to_custom_file_only(self):
        before = self._original_bytes()
        catalog.add_app({
            "id": "meu-app", "name": "Meu App", "category": "Testes",
            "method": "apt", "package": "meu-app", "description": "Aplicativo de teste.",
        })
        self.assertIn("meu-app", {a["id"] for a in catalog.load_all()})
        self.assertNotIn("meu-app", {a["id"] for a in catalog.load_original()})
        self.assertEqual(before, self._original_bytes())

    def test_add_rejects_command_fields(self):
        for field in ("command", "exec_command", "script"):
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    catalog.add_app({
                        "id": "perigoso", "name": "Perigoso", "category": "Testes",
                        "method": "apt", "package": "perigoso", "description": "x",
                        field: "rm -rf /",
                    })

    def test_add_rejects_unknown_method_and_bad_url(self):
        with self.assertRaises(ValueError):
            catalog.add_app({"id": "xapp", "name": "X", "category": "C", "method": "curl", "description": "d"})
        with self.assertRaises(ValueError):
            catalog.add_app({"id": "xapp", "name": "X", "category": "C", "method": "appimage",
                             "description": "d", "download_url": "http://inseguro"})

    def test_edit_original_creates_override_without_changing_original(self):
        before = self._original_bytes()
        catalog.update_app("libreoffice", {"description": "Descrição editada"})
        item = catalog.find_by_id("libreoffice")
        self.assertEqual(item["description"], "Descrição editada")
        self.assertEqual(before, self._original_bytes())
        self.assertTrue(catalog.is_custom("libreoffice"))

    def test_remove_marks_original_without_uninstalling(self):
        before = self._original_bytes()
        catalog.remove_app("gimp")
        self.assertNotIn("gimp", {a["id"] for a in catalog.load_all()})
        self.assertEqual(before, self._original_bytes())
        self.assertIn("gimp", catalog.load_custom()["removed_ids"])

    def test_import_export_roundtrip(self):
        target = self.root / "exportado.json"
        catalog.export_catalog(target)
        data = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(len(data["applications"]), 2)
        catalog.restore_original_catalog()
        result = catalog.import_catalog(target)
        self.assertEqual(result["imported"], 2)
        self.assertEqual(result["errors"], [])
        self.assertEqual(len(catalog.load_all()), 2)

    def test_import_reports_invalid_items_without_stopping(self):
        payload = {"applications": [
            {"id": "valido", "name": "Válido", "category": "C", "method": "apt", "package": "valido-pkg", "description": "d"},
            {"id": "ruim", "name": "Ruim", "category": "C", "method": "exec", "description": "d"},
        ]}
        source = self.root / "entrada.json"
        source.write_text(json.dumps(payload), encoding="utf-8")
        result = catalog.import_catalog(source)
        self.assertEqual(result["imported"], 1)
        self.assertEqual(len(result["errors"]), 1)

    def test_restore_original_creates_backup_before_clearing(self):
        catalog.add_app({"id": "temp", "name": "Temp", "category": "C", "method": "apt",
                         "package": "temp-pkg", "description": "d"})
        backup = catalog.restore_original_catalog()
        self.assertIsNotNone(backup)
        saved = json.loads(Path(backup).read_text(encoding="utf-8"))
        self.assertEqual([a["id"] for a in saved["applications"]], ["temp"])
        self.assertEqual(catalog.load_custom()["applications"], [])

    def test_sha256_field_is_validated(self):
        base = {"id": "com-hash", "name": "Com Hash", "category": "C", "method": "appimage",
                "description": "d", "download_url": "https://exemplo.org/app.AppImage"}
        clean = catalog.validate_app(dict(base, sha256="A" * 64))
        self.assertEqual(clean["sha256"], "a" * 64)
        with self.assertRaises(ValueError):
            catalog.validate_app(dict(base, sha256="invalido"))

    def test_restore_original_clears_custom(self):
        catalog.add_app({"id": "temp", "name": "Temp", "category": "C", "method": "apt",
                         "package": "temp", "description": "d"})
        catalog.remove_app("gimp")
        catalog.restore_original_catalog()
        custom = catalog.load_custom()
        self.assertEqual(custom["applications"], [])
        self.assertEqual(custom["removed_ids"], [])
        self.assertEqual(len(catalog.load_all()), 2)


if __name__ == "__main__":
    unittest.main()
