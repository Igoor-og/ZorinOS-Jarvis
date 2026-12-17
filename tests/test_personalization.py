"""Testes de personalização, perfis e detecção de ambiente."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.core import diagnostics
from app.services import personalization


class PersonalizationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "perfis_aparencia.json"
        self.patcher = patch.object(personalization, "profiles_path", return_value=self.path)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
        self.addCleanup(self.tmp.cleanup)
        self.path.write_text(json.dumps({
            "version": 1, "builtin": {
                "Gamer": {"theme": "dark", "accent": "purple", "dock_autohide": True},
                "Trabalho": {"theme": "light", "accent": "blue"},
                "Minimalista": {"theme": "light", "accent": "slate"},
                "Pessoal": {"theme": "dark", "accent": "teal"},
            }, "custom": {},
        }, ensure_ascii=False), encoding="utf-8")

    def test_builtin_profiles_exist_and_are_valid(self):
        names = set(personalization.list_profiles())
        self.assertEqual({"Gamer", "Trabalho", "Minimalista", "Pessoal"}, names)
        for name in names:
            settings = personalization.get_profile(name)
            self.assertTrue(personalization.validate_settings(settings))

    def test_validate_settings_rejects_injection_and_bad_values(self):
        with self.assertRaises(ValueError):
            personalization.validate_settings({"font": "Ubuntu; rm -rf /"})
        with self.assertRaises(ValueError):
            personalization.validate_settings({"accent": "verde"})
        with self.assertRaises(ValueError):
            personalization.validate_settings({"dock_icon_size": 9999})

    def test_save_custom_profile_export_and_import(self):
        personalization.save_custom_profile("Meu Perfil", {"theme": "dark", "accent": "orange"})
        self.assertIn("Meu Perfil", personalization.list_profiles())
        with self.assertRaises(ValueError):
            personalization.save_custom_profile("Meu Perfil", {"theme": "light"})
        export = Path(self.tmp.name) / "exportado.json"
        personalization.export_profiles(export)
        personalization.delete_custom_profile("Meu Perfil")
        self.assertNotIn("Meu Perfil", personalization.list_profiles())
        result = personalization.import_profiles(export)
        self.assertIn("Meu Perfil", result["imported"])
        self.assertIn("Meu Perfil", personalization.list_profiles())

    def test_apply_settings_never_applies_unsupported_capabilities(self):
        caps = {"dark_mode": True, "accent_color": False, "font": False,
                "icon_theme": False, "cursor": False, "dock": False, "wallpaper": False}
        with patch("app.services.customization.set_dark_mode", return_value=(True, "ok")) as dark:
            results = personalization.apply_settings(
                {"theme": "dark", "accent": "orange", "font": "Ubuntu 11"},
                capabilities=caps, confirm_callback=None)
        self.assertTrue(dark.called)
        applied = {r["key"] for r in results if r["applied"]}
        self.assertEqual(applied, {"theme"})

    def test_apply_settings_respects_user_approval(self):
        with patch("app.services.customization.set_dark_mode", return_value=(True, "ok")) as dark:
            personalization.apply_settings(
                {"theme": "dark"}, capabilities={"dark_mode": True},
                confirm_callback=lambda key, value: False)
        self.assertFalse(dark.called)

    def test_environment_detection_disables_gnome_controls(self):
        with patch.object(diagnostics.shutil, "which", return_value=None), \
             patch.dict("os.environ", {"XDG_CURRENT_DESKTOP": "KDE", "XDG_SESSION_TYPE": "x11"}):
            env = diagnostics.desktop_environment()
        self.assertFalse(env["gnome_like"])
        self.assertFalse(any(env["capabilities"].values()))
        self.assertEqual(env["desktop"], "KDE")

    def test_diagnostics_reports_cpu_memory_storage_and_managers(self):
        diag = diagnostics.inspect_diagnostics()
        for key in ("cpu", "memory", "storage", "package_managers", "desktop", "compatibility", "architecture"):
            self.assertIn(key, diag)
        self.assertIn("total_gb", diag["memory"])
        self.assertIn("free_gb", diag["storage"])


if __name__ == "__main__":
    unittest.main()
