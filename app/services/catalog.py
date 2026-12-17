"""Gerenciamento do catálogo de aplicativos do J.A.R.V.I.S. 4.1.

O catálogo de fábrica (``catalogo/catalogo.json``) NUNCA é alterado.
Adições, edições, remoções e importações vivem em
``catalogo/catalogo_personalizado.json``, de modo que atualizações do
projeto não apaguem os cadastros do usuário.

Remover um aplicativo daqui **não desinstala** nada do computador.
"""
from datetime import datetime
import json
import re
from pathlib import Path

from app.core.paths import original_catalog_path, custom_catalog_path, catalogo_dir
from app.core.security import safe_load_json, validate_https_url

ALLOWED_METHODS = {"apt", "apt_repo", "flatpak", "snap", "appimage", "assisted", "component", "portable"}
ALLOWED_FIELDS = {
    "id", "name", "category", "method", "description", "status", "package",
    "flatpak_id", "snap_id", "download_url", "download_page", "github_latest",
    "install_note", "desktop_id", "no_desktop", "source_url", "dependencies",
    "notes", "compatibility", "icon", "sha256", "sha256_url",
}
FORBIDDEN_FIELDS = {
    "command", "cmd", "exec", "execute", "exec_command", "script", "shell",
    "bash", "powershell", "payload", "preinst", "postinst", "run", "system",
}


def _forbidden_key(key):
    """Detecta campos de comando sem confundir 'description' com 'script'."""
    normalized = re.sub(r"[^a-z0-9]+", "_", str(key).casefold()).strip("_")
    if normalized in FORBIDDEN_FIELDS:
        return True
    return (normalized.startswith(("exec_", "shell_", "bash_", "run_", "system_"))
            or normalized.endswith(("_command", "_script", "_shell")))

ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,79}$")
PACKAGE_RE = re.compile(r"^[a-z0-9][a-z0-9+.-]{1,79}$")
FLATPAK_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,150}$")
SNAP_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,60}$")


def _empty_custom():
    return {"version": 1, "applications": [], "removed_ids": [], "updated_at": None}


def _read_catalog_file(path):
    data = safe_load_json(path)
    apps = data.get("applications", []) if isinstance(data, dict) else data
    if not isinstance(apps, list):
        raise ValueError("Catálogo inválido: 'applications' deve ser uma lista.")
    return [app for app in apps if isinstance(app, dict)]


def load_original():
    """Lista de aplicativos de fábrica (somente leitura)."""
    return _read_catalog_file(original_catalog_path())


def load_custom():
    """Dicionário com adições/edições e ids removidos pelo usuário."""
    path = custom_catalog_path()
    if not path.exists():
        return _empty_custom()
    data = safe_load_json(path)
    if not isinstance(data, dict):
        raise ValueError("Catálogo personalizado inválido.")
    apps = data.get("applications", [])
    removed = data.get("removed_ids", [])
    if not isinstance(apps, list) or not isinstance(removed, list):
        raise ValueError("Catálogo personalizado inválido.")
    return {
        "version": 1,
        "applications": [a for a in apps if isinstance(a, dict)],
        "removed_ids": [str(r) for r in removed],
        "updated_at": data.get("updated_at"),
    }


def _write_custom(data):
    path = custom_catalog_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = {
        "version": 1,
        "updated_at": datetime.now().astimezone().isoformat(),
        "applications": data.get("applications", []),
        "removed_ids": data.get("removed_ids", []),
        "_doc": "Catálogo do usuário. Não editar 'catalogo.json'. Remover daqui NÃO desinstala o programa.",
    }
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_all():
    """Catálogo efetivo = original (menos removidos) + personalizado."""
    custom = load_custom()
    removed = set(custom["removed_ids"])
    result = {app["id"]: app for app in load_original() if app.get("id") and app["id"] not in removed}
    # Entradas personalizadas substituem entradas de fábrica com o mesmo id.
    for app in custom["applications"]:
        if app.get("id"):
            result[app["id"]] = app
    return list(result.values())


def find_by_id(app_id):
    return next((a for a in load_all() if a.get("id") == app_id), None)


def list_categories():
    return sorted({a.get("category", "Outros") for a in load_all()})


def is_custom(app_id):
    custom = load_custom()
    original_ids = {a["id"] for a in load_original() if a.get("id")}
    if app_id in original_ids:
        return any(a.get("id") == app_id for a in custom["applications"])
    return any(a.get("id") == app_id for a in custom["applications"])


def validate_app(app, existing_ids=None):
    """Valida e normaliza um aplicativo. Nunca aceita campos de comando.

    Levanta ``ValueError`` com mensagem legível se algo estiver inválido.
    """
    if not isinstance(app, dict):
        raise ValueError("O aplicativo deve ser um objeto JSON.")
    for key in app:
        if _forbidden_key(key):
            raise ValueError(f"Campo não permitido (comandos são proibidos): {key}")

    clean = {k: v for k, v in app.items() if k in ALLOWED_FIELDS}
    app_id = str(clean.get("id", "")).strip()
    if not ID_RE.match(app_id):
        raise ValueError("ID inválido. Use letras minúsculas, números, ponto, _ ou - (3 a 80 caracteres).")
    if existing_ids and app_id in existing_ids:
        raise ValueError(f"Já existe um aplicativo com o ID '{app_id}'.")

    for field in ("name", "category", "description"):
        value = clean.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Campo obrigatório ausente ou vazio: {field}")
        clean[field] = value.strip()[:300]

    method = str(clean.get("method", "")).strip()
    if method not in ALLOWED_METHODS:
        raise ValueError(f"Método de instalação inválido: {method}")
    clean["method"] = method
    clean.setdefault("status", "catalogued")

    if method in ("apt", "apt_repo"):
        package = str(clean.get("package", "")).strip()
        if not PACKAGE_RE.match(package):
            raise ValueError("Informe um nome de pacote APT válido (sem comandos).")
        clean["package"] = package
    elif method == "flatpak":
        flatpak_id = str(clean.get("flatpak_id", "")).strip()
        if not FLATPAK_RE.match(flatpak_id):
            raise ValueError("Informe um ID Flatpak válido (ex.: org.exemplo.App).")
        clean["flatpak_id"] = flatpak_id
    elif method == "snap":
        snap_id = str(clean.get("snap_id", "")).strip()
        if not SNAP_RE.match(snap_id):
            raise ValueError("Informe um ID Snap válido.")
        clean["snap_id"] = snap_id
    elif method == "appimage":
        url = clean.get("download_url") or clean.get("github_latest")
        if not url:
            raise ValueError("AppImage exige download_url ou github_latest.")
        if not validate_https_url(url):
            raise ValueError("URL de download inválida; somente https:// é aceito.")
        if clean.get("github_latest") and not validate_https_url(clean["github_latest"], {"api.github.com"}) and "github.com" not in str(clean["github_latest"]):
            raise ValueError("github_latest deve apontar para a API oficial do GitHub.")

    for url_field in ("download_url", "download_page", "github_latest", "source_url", "sha256_url"):
        if clean.get(url_field) and not validate_https_url(clean[url_field]):
            raise ValueError(f"{url_field} deve ser uma URL https:// válida.")

    if clean.get("sha256"):
        value = str(clean["sha256"]).strip().lower()
        if not re.fullmatch(r"[0-9a-f]{64}", value):
            raise ValueError("sha256 deve conter 64 caracteres hexadecimais.")
        clean["sha256"] = value

    for text_field in ("install_note", "notes", "compatibility", "icon"):
        if text_field in clean and not isinstance(clean[text_field], str):
            raise ValueError(f"{text_field} deve ser texto.")
    if "dependencies" in clean and not isinstance(clean["dependencies"], list):
        raise ValueError("dependencies deve ser uma lista de identificadores.")

    if "no_desktop" in clean and not isinstance(clean["no_desktop"], bool):
        clean.pop("no_desktop")
    return clean


def add_app(app):
    """Adiciona um aplicativo ao catálogo do usuário."""
    custom = load_custom()
    existing_ids = {a["id"] for a in load_all() if a.get("id")}
    clean = validate_app(app, existing_ids)
    custom["applications"] = [a for a in custom["applications"] if a.get("id") != clean["id"]]
    custom["applications"].append(clean)
    custom["removed_ids"] = [i for i in custom["removed_ids"] if i != clean["id"]]
    _write_custom(custom)
    return clean


def update_app(app_id, changes):
    """Edita um aplicativo. Para itens de fábrica, cria uma sobrescrita."""
    current = find_by_id(app_id)
    if not current:
        raise ValueError(f"Aplicativo não encontrado: {app_id}")
    merged = dict(current)
    merged.update(changes or {})
    merged["id"] = app_id
    other_ids = {a["id"] for a in load_all() if a.get("id") and a["id"] != app_id}
    clean = validate_app(merged, other_ids)
    custom = load_custom()
    custom["applications"] = [a for a in custom["applications"] if a.get("id") != app_id]
    custom["applications"].append(clean)
    custom["removed_ids"] = [i for i in custom["removed_ids"] if i != app_id]
    _write_custom(custom)
    return clean


def remove_app(app_id):
    """Remove do catálogo. NÃO desinstala nem apaga arquivos do sistema."""
    custom = load_custom()
    original_ids = {a["id"] for a in load_original() if a.get("id")}
    custom["applications"] = [a for a in custom["applications"] if a.get("id") != app_id]
    if app_id in original_ids:
        if app_id not in custom["removed_ids"]:
            custom["removed_ids"].append(app_id)
    _write_custom(custom)
    return True


def backups_dir():
    path = catalogo_dir() / "backups"
    path.mkdir(parents=True, exist_ok=True)
    return path


def restore_original_catalog():
    """Descarta adições/edições/remoções, mas guarda um backup antes.

    Nunca apaga o catálogo do usuário sem deixar uma cópia restaurável.
    """
    custom = load_custom()
    backup = None
    if custom["applications"] or custom["removed_ids"]:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup = backups_dir() / f"catalogo_personalizado_{stamp}.json"
        backup.parent.mkdir(parents=True, exist_ok=True)
        backup.write_text(json.dumps(custom, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_custom(_empty_custom())
    return backup


def export_catalog(path):
    """Exporta o catálogo efetivo para JSON."""
    target = Path(path).expanduser()
    if target.suffix.lower() != ".json":
        target = target.with_suffix(".json")
    target.parent.mkdir(parents=True, exist_ok=True)
    doc = {
        "version": 1,
        "format": "zorin-jarvis-catalog",
        "exported_at": datetime.now().astimezone().isoformat(),
        "applications": load_all(),
    }
    target.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def import_catalog(path, mode="merge"):
    """Importa aplicativos de um JSON. Nunca executa nada do arquivo.

    ``mode='replace'`` substitui o catálogo personalizado pelos itens importados;
    ``mode='merge'`` (padrão) adiciona/atualiza.
    """
    data = safe_load_json(path)
    apps = data.get("applications", []) if isinstance(data, dict) else data
    if not isinstance(apps, list):
        raise ValueError("JSON de catálogo inválido: 'applications' deve ser uma lista.")
    custom = _empty_custom() if mode == "replace" else load_custom()
    imported, errors = 0, []
    for raw in apps:
        try:
            clean = validate_app(raw)
            custom["applications"] = [a for a in custom["applications"] if a.get("id") != clean["id"]]
            custom["applications"].append(clean)
            custom["removed_ids"] = [i for i in custom["removed_ids"] if i != clean["id"]]
            imported += 1
        except ValueError as exc:
            errors.append(str(exc))
    _write_custom(custom)
    return {"imported": imported, "errors": errors, "total": len(apps)}
