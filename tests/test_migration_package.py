"""Testes do pacote completo de migração entre computadores."""
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from app.services import migration_package


class MigrationPackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.profile = root / "perfil_migracao"
        self.package = self.profile / "pacote_jarvis"
        self.profile.mkdir(parents=True)
        self.package.mkdir(parents=True)
        self.profiles_file = root / "perfis_teste.json"
        self.profiles_file.write_text(json.dumps({
            "version": 1,
            "builtin": {"Gamer": {"theme": "dark", "accent": "purple"}},
            "custom": {},
        }, ensure_ascii=False), encoding="utf-8")
        self.patches = [
            patch.object(migration_package, "profile_dir", return_value=self.profile),
            patch.object(migration_package, "package_dir", return_value=self.package),
            patch.object(migration_package.reports, "save_report",
                         return_value=(root / "r.json", root / "r.txt")),
            patch.object(migration_package.migration_apps, "collect_app_inventory",
                         return_value={"path": "x", "apt": ["gimp"], "flatpak": [], "snap": [],
                                       "portable_count": 0, "cached_debs": 0, "warnings": []}),
            patch.object(migration_package.migration_apps, "load_app_inventory",
                         return_value={"portable_files": [], "apt_cached_debs": []}),
            patch.object(migration_package.wallpaper, "capture_current_wallpaper",
                         return_value=(self.profile / "fundo.jpg", {"profile_path": "wallpapers/fundo.jpg",
                                                                    "sha256": "abc", "size": 3})),
            patch.object(migration_package.migration_apps, "restore_selected", return_value=[]),
            patch.object(migration_package.migration, "restore", return_value=[]),
            patch.object(migration_package.wallpaper, "restore_profile_wallpaper",
                         return_value=((True, "ok"), Path.home() / "fundo.jpg")),
            patch.object(migration_package.personalization, "apply_settings", return_value=[]),
            patch.object(migration_package.personalization, "profiles_path",
                         return_value=self.profiles_file),
            patch.object(migration_package.shortcuts, "create_shortcut", return_value=Path("/tmp/atalho.desktop")),
        ]
        for item in self.patches:
            item.start()
        self.addCleanup(self.tmp.cleanup)
        for item in reversed(self.patches):
            self.addCleanup(item.stop)

    def test_create_read_and_apply_package(self):
        sections = {"apps": True, "portable": False, "configs": False,
                    "wallpaper": True, "profiles": True, "shortcuts": True}
        created = migration_package.create_package({"hostname": "origem"}, sections=sections)
        inventory_path = Path(created["path"])
        self.assertTrue(inventory_path.is_file())
        inventory = migration_package.read_package()
        self.assertTrue(inventory["_integrity_ok"])
        self.assertEqual(inventory["sections"]["wallpaper"], True)
        self.assertIn("Gamer", inventory["profiles"])

        # Corrompe um arquivo e confirma que a integridade é detectada.
        (self.package / "perfis_aparencia.json").write_text("{}", encoding="utf-8")
        self.assertFalse(migration_package.read_package()["_integrity_ok"])

    def test_apply_package_restores_only_selected_sections(self):
        sections = {"apps": False, "portable": False, "configs": False,
                    "wallpaper": False, "profiles": True, "shortcuts": False}
        migration_package.create_package({"hostname": "origem"}, sections=sections)
        inventory = migration_package.read_package()
        with patch.object(migration_package.personalization, "apply_settings",
                          return_value=[{"key": "theme", "ok": True, "applied": True, "message": "ok"}]) as apply:
            result = migration_package.apply_package(inventory, {"profiles": "Gamer"})
        self.assertTrue(apply.called)
        self.assertTrue((self.package / "relatorio_migracao_final.json").is_file())
        self.assertEqual(result["report_json"], str(Path(self.tmp.name) / "r.json"))

    def test_apply_package_refuses_corrupted_inventory(self):
        with self.assertRaises(ValueError):
            migration_package.apply_package({"_integrity_ok": False}, {"apps": True})

    def test_architecture_check(self):
        inventory = {"source_architecture": "aarch64"}
        with patch.object(migration_package.platform, "machine", return_value="x86_64"):
            ok, _ = migration_package.architecture_compatible(inventory)
        self.assertFalse(ok)

    def test_zip_pack_unpack_rejects_traversal(self):
        (self.package / "dados.json").write_text("{}", encoding="utf-8")
        target = migration_package.pack_to_zip(Path(self.tmp.name) / "pacote.zip")
        self.assertTrue(target.is_file())
        with zipfile.ZipFile(target) as archive:
            names = archive.namelist()
        self.assertIn("pacote_jarvis/dados.json", names)

        bad = Path(self.tmp.name) / "ruim.zip"
        with zipfile.ZipFile(bad, "w") as archive:
            archive.writestr("../fora.txt", "perigo")
        with self.assertRaises(ValueError):
            migration_package.unpack_from_zip(bad)


if __name__ == "__main__":
    unittest.main()
