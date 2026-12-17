"""Configuração opcional de integração com APIs compatíveis com OpenAI.

A chave de API é gravada em ``~/.config/zorin-jarvis/ai_config.json`` com
permissão 0600 em POSIX e NUNCA é incluída em logs, relatórios ou no pacote
de migração. O modo "prompt pronto" funciona sem qualquer configuração.
"""
import json
from pathlib import Path
from urllib.parse import urlparse

from app.core.paths import ai_config_path
from app.core.security import set_private_permissions

DEFAULTS = {
    "endpoint": "https://api.openai.com/v1/chat/completions",
    "model": "gpt-4o-mini",
    "api_key": "",
    "enabled": False,
    "updated_at": None,
}


def validate_endpoint(url):
    """Aceita https:// ou http:// somente para localhost/127.0.0.1."""
    if not isinstance(url, str) or not url.strip():
        return False
    url = url.strip()
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    if parsed.username or parsed.password:
        return False
    host = (parsed.hostname or "").casefold()
    if parsed.scheme == "https" and host:
        return True
    if parsed.scheme == "http" and host in ("localhost", "127.0.0.1", "::1"):
        return True
    return False


def load_config():
    path = ai_config_path()
    config = dict(DEFAULTS)
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                for key in DEFAULTS:
                    if key in data:
                        config[key] = data[key]
        except (OSError, ValueError):
            pass
    return config


def save_config(endpoint, model, api_key, enabled=False):
    endpoint = str(endpoint or "").strip()
    if not validate_endpoint(endpoint):
        raise ValueError("Endpoint inválido. Use https:// ou http://localhost para testes locais.")
    model = str(model or "").strip()[:120]
    if not model:
        raise ValueError("Informe o modelo.")
    path = ai_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = {
        "endpoint": endpoint,
        "model": model,
        "api_key": str(api_key or ""),
        "enabled": bool(enabled),
        "updated_at": __import__("datetime").datetime.now().astimezone().isoformat(),
        "_doc": "Chave privada. Não compartilhe este arquivo nem o inclua no pacote de migração.",
    }
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    set_private_permissions(path)
    return path


def clear_config():
    path = ai_config_path()
    if path.exists():
        path.unlink()
    return True


def is_configured():
    config = load_config()
    return bool(config.get("api_key")) and validate_endpoint(config.get("endpoint"))


def public_config():
    """Versão segura para exibição na interface (sem a chave completa)."""
    config = load_config()
    key = str(config.get("api_key") or "")
    config["api_key"] = ("*" * 8 + key[-4:]) if key else ""
    return config


def redact(text, secret=None):
    """Remove a chave de qualquer mensagem antes de exibi-la ou salva-la."""
    text = str(text or "")
    secrets = [secret] if secret else []
    secrets.append(str(load_config().get("api_key") or ""))
    for value in secrets:
        if value and len(value) >= 4:
            text = text.replace(value, "***REDACTED***")
    return text
