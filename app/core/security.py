"""Utilitários de segurança compartilhados pelo Zorin J.A.R.V.I.S. 4.1.

Nenhuma resposta de IA e nenhum JSON importado podem executar comandos.
Aqui ficam apenas validações passivas: caminhos, URLs, hashes, permissões e
a lista de dados sensíveis que nunca devem ser copiados entre PCs.
"""
from pathlib import Path
from urllib.parse import urlparse
import fnmatch
import hashlib
import json
import os
import stat

BLOCKED_PARTS = {".."}

# Padrões que identificam dados sensíveis. Aplicados em ADIÇÃO às regras
# específicas de cada aplicativo, tanto na coleta quanto na restauração.
SENSITIVE_PATTERNS = (
    "*password*", "*senha*", "*passwd*", "*secret*", "*token*",
    "*credential*", "*credencial*", "*cookie*", "*session*", "*sessao*",
    "*auth*", "*autenticacao*", "*.pem", "*.key", "*.p12", "*.pfx",
    "id_rsa*", "id_dsa*", "id_ecdsa*", "id_ed25519*", "*.kdbx",
    "keyring", "login.keychain", ".gnupg", ".ssh", "known_hosts",
    "Cookies", "Cookies-journal", "Local Storage", "Login Data",
    "Local State", "*.sqlite-wal", "*.sqlite-shm",
)

MAX_JSON_BYTES = 16 * 1024 * 1024


def safe_child(base, relative):
    """Garante que ``relative`` permaneça dentro de ``base``."""
    base = Path(base).resolve()
    rel = Path(relative)
    if rel.is_absolute() or any(p in BLOCKED_PARTS for p in rel.parts):
        raise ValueError("Caminho relativo inválido.")
    target = (base / rel).resolve()
    if target != base and base not in target.parents:
        raise ValueError("Caminho fora do diretório autorizado.")
    return target


def hash_file(path, algorithm="sha256"):
    """Calcula o hash de um arquivo com o algoritmo informado."""
    h = hashlib.new(algorithm)
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_file(path):
    return hash_file(path, "sha256")


def is_excluded(path, patterns):
    """Verifica exclusões do usuário + exclusões sensíveis globais."""
    p = Path(path)
    all_patterns = list(patterns or []) + list(SENSITIVE_PATTERNS)
    name = p.name.casefold()
    for pattern in all_patterns:
        low = str(pattern).casefold()
        if fnmatch.fnmatch(name, low):
            return True
        # Correspondência por parte do caminho (ex.: "cache", ".ssh").
        if any(fnmatch.fnmatch(part.casefold(), low) for part in p.parts):
            return True
    return False


def is_sensitive(path):
    """Retorna True somente para os padrões sensíveis globais."""
    p = Path(path)
    name = p.name.casefold()
    for pattern in SENSITIVE_PATTERNS:
        low = str(pattern).casefold()
        if fnmatch.fnmatch(name, low) or any(fnmatch.fnmatch(part.casefold(), low) for part in p.parts):
            return True
    return False


def validate_https_url(url, allowed_hosts=None):
    """Aceita somente URLs https:// com host válido (ou hosts explícitos)."""
    if not isinstance(url, str) or not url.startswith("https://"):
        return False
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
        return False
    host = (parsed.hostname or "").casefold()
    if not host or ".." in host:
        return False
    if allowed_hosts and host not in {h.casefold() for h in allowed_hosts}:
        return False
    return True


def safe_load_json(path, max_bytes=MAX_JSON_BYTES):
    """Lê JSON com limite de tamanho. Nunca executa conteúdo algum."""
    p = Path(path)
    if not p.is_file() or p.stat().st_size > max_bytes:
        raise ValueError("Arquivo JSON ausente ou grande demais para leitura segura.")
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, (dict, list)):
        raise ValueError("JSON inválido: a raiz deve ser objeto ou lista.")
    return data


def set_private_permissions(path):
    """Restringe permissões do arquivo (0600 em sistemas POSIX)."""
    p = Path(path)
    if os.name == "posix":
        try:
            p.chmod(stat.S_IRUSR | stat.S_IWUSR)
        except OSError:
            return False
    return True


def ensure_not_root():
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        raise PermissionError("Por segurança, inicie o J.A.R.V.I.S. como usuário normal, não como root.")
