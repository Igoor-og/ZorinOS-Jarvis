"""Testes das regras de migração de configurações e exclusão de dados sensíveis."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.services import config_rules, migration


RULES = {
    "meu-app": {"paths": [".config/meu-app"], "exclude": ["*.log", "cache"]},
}


class ConfigMigrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.home = root / "home"
        self.profile = root / "perfil_migracao"
        base = self.home / ".config" / "meu-app"
        base.mkdir(parents=True)
        (base / "settings.conf").write_text("tema=escuro\n", encoding="utf-8")
        (base / "debug.log").write_text("log", encoding="utf-8")
        (base / "senhas.txt").write_text("senha secreta", encoding="utf-8")
        (base / "session.token").write_text("token", encoding="utf-8")
        (base / "chave.pem").write_text("PRIVATE KEY", encoding="utf-8")
        (base / "cache").mkdir()
        (base / "cache" / "tmp.bin").write_bytes(b"cache")
        self.rules_file = root / "regras.json"
        self.custom_rules = root / "regras_personalizadas.json"
        self.rules_file.write_text(json.dumps(RULES), encoding="utf-8")
        self.custom_rules.write_text(json.dumps({"version": 1}), encoding="utf-8")
        self.patches = [
            patch.object(config_rules, "home", return_value=self.home),
            patch.object(config_rules, "rules_path", return_value=self.rules_file),
            patch.object(config_rules, "custom_rules_path", return_value=self.custom_rules),
            patch.object(migration, "home", return_value=self.home),
            patch.object(migration, "profile_dir", return_value=self.profile),
        ]
        for item in self.patches:
            item.start()
        self.addCleanup(self.tmp.cleanup)
        for item in reversed(self.patches):
            self.addCleanup(item.stop)

    def test_rules_merge_and_reserved_metadata_is_ignored(self):
        rules = config_rules.get_rules()
        self.assertIn("meu-app", rules)
        self.assertNotIn("_doc", rules)
        self.assertNotIn("version", rules)

    def test_sensitive_files_are_never_collected(self):
        rule = config_rules.get_rules()["meu-app"]
        names = [path.name for path, _ in config_rules.iter_config_files("meu-app", rule)]
        self.assertIn("settings.conf", names)
        for banned in ("senhas.txt", "session.token", "chave.pem", "debug.log", "tmp.bin"):
            self.assertNotIn(banned, names)

    def test_status_available_when_config_files_exist(self):
        cards = config_rules.analyze_all([])
        card = next(c for c in cards if c["app_id"] == "meu-app")
        self.assertEqual(card["status"], "DISPONIVEL")
        self.assertEqual(card["files"], 1)
        self.assertGreater(card["size"], 0)

    def test_unsupported_apps_are_listed_for_rule_creation(self):
        cards = config_rules.analyze_all([{"id": "sem-regra", "name": "Sem Regra"}])
        card = next(c for c in cards if c["app_id"] == "sem-regra")
        self.assertEqual(card["status"], "NAO_SUPORTADO")

    def test_rule_validation_rejects_absolute_and_sensitive_paths(self):
        with self.assertRaises(ValueError):
            config_rules.validate_rule("x", ["/etc/passwd"])
        with self.assertRaises(ValueError):
            config_rules.validate_rule("x", ["../fora"])
        with self.assertRaises(ValueError):
            config_rules.validate_rule("x", [".ssh"])
        app_id, rule = config_rules.validate_rule("x", [".config/x"], ["Cache"])
        self.assertEqual(app_id, "x")
        self.assertEqual(rule["paths"], [".config/x"])

    def test_add_and_remove_custom_rule(self):
        config_rules.add_rule("outro", [".config/outro"], ["*.log"])
        self.assertIn("outro", config_rules.get_rules())
        config_rules.remove_rule("outro")
        self.assertNotIn("outro", config_rules.get_rules())

    def test_estimate_selection(self):
        estimate = migration.estimate_selection(["meu-app"])
        self.assertEqual(estimate["files"], 1)
        expected = (self.home / ".config" / "meu-app" / "settings.conf").stat().st_size
        self.assertEqual(estimate["bytes"], expected)

    def test_collect_inspect_and_restore_verify_sha256_and_keep_conflicts(self):
        collected = migration.collect(["meu-app"], {"hostname": "origem"})
        self.assertEqual(collected["count"], 1)
        data, checked = migration.inspect_restore()
        self.assertTrue(checked[0]["valid"])
        # Simula computador de destino: o arquivo de configuração ainda não existe.
        (self.home / ".config" / "meu-app" / "settings.conf").unlink()
        results = migration.restore(checked, {"meu-app"})
        self.assertEqual(results[0][1], "restaurado")
        self.assertTrue((self.home / ".config" / "meu-app" / "settings.conf").is_file())

        # Segunda restauração: conflito preservado, nada sobrescrito.
        (self.home / ".config" / "meu-app" / "settings.conf").write_text("editado", encoding="utf-8")
        _, checked2 = migration.inspect_restore()
        results2 = migration.restore(checked2, {"meu-app"})
        self.assertEqual(results2[0][1], "conflito: arquivo existente preservado")
        self.assertEqual((self.home / ".config" / "meu-app" / "settings.conf").read_text(encoding="utf-8"), "editado")

    def test_restore_refuses_invalid_integrity_and_uninstalled_app(self):
        collected = migration.collect(["meu-app"], {"hostname": "origem"})
        record = dict(collected["records"][0], valid=False)
        self.assertEqual(migration.restore([record], {"meu-app"})[0][1], "integridade inválida")
        _, checked = migration.inspect_restore()
        self.assertEqual(migration.restore(checked, set())[0][1], "aplicativo não instalado/selecionado")

    def test_export_configs(self):
        migration.collect(["meu-app"], {"hostname": "origem"})
        target = self.root_export = self.tmp.name + "/configs.json"
        path = migration.export_configs(target)
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
        self.assertEqual(doc["format"], "zorin-jarvis-configs")
        self.assertEqual(len(doc["records"]), 1)


if __name__ == "__main__":
    unittest.main()
