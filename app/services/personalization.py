"""Personalização de aparência do J.A.R.V.I.S. 4.1.

Só oferece/aplica controles suportados pelo ambiente gráfico detectado.
Todas as alterações passam por ``gsettings`` com argumentos em lista (sem
shell), valores validados e confirmação na interface.

Perfis embutidos: Gamer, Trabalho, Minimalista e Pessoal.
Perfis do usuário ficam em ``catalogo/perfis_aparencia.json``.
"""
import json
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from app.core.paths import profiles_path
from app.core.diagnostics import desktop_environment
from app.core.security import safe_load_json, validate_https_url

VALUE_RE = re.compile(r"^[A-Za-z0-9À-ÿ ._+@-]{1,120}$")
ACCENTS = ("blue", "teal", "green", "yellow", "orange", "red", "purple", "pink", "slate")
SETTING_KEYS = (
    "theme", "accent", "icon_theme", "cursor", "font",
    "dock_autohide", "dock_icon_size", "wallpaper",
)


def _gsettings(args, timeout=8):
    if not shutil.which("gsettings"):
        return False, "gsettings não encontrado."
    try:
        p = subprocess.run(["gsettings", *args], capture_output=True, text=True, timeout=timeout)
        return p.returncode == 0, (p.stderr or p.stdout).strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)


def _safe_text(value):
    value = str(value or "").strip()
    if not VALUE_RE.match(value):
        raise ValueError(f"Valor inválido para configuração de aparência: {value!r}")
    return value


def validate_settings(settings):
    """Normaliza e valida um perfil de aparência (sem paths perigosos)."""
    if not isinstance(settings, dict):
        raise ValueError("Perfil inválido: esperado objeto.")
    clean = {}
    for key in SETTING_KEYS:
        if key not in settings:
            continue
        value = settings[key]
        if key == "theme":
            if str(value) not in ("dark", "light"):
                raise ValueError("theme deve ser 'dark' ou 'light'.")
            clean[key] = str(value)
        elif key == "accent":
            if str(value) not in ACCENTS:
                raise ValueError(f"accent deve ser um de: {', '.join(ACCENTS)}")
            clean[key] = str(value)
        elif key in ("dock_autohide",):
            clean[key] = bool(value)
        elif key == "dock_icon_size":
            size = int(value)
            if not 16 <= size <= 128:
                raise ValueError("dock_icon_size deve estar entre 16 e 128.")
            clean[key] = size
        elif key == "wallpaper":
            path = Path(str(value)).expanduser()
            if not path.is_file():
                raise ValueError("O arquivo de papel de parede do perfil não existe neste computador.")
            clean[key] = str(path)
        else:
            clean[key] = _safe_text(value)
    return clean


def load_profiles_file():
    path = profiles_path()
    if not path.exists():
        return {"version": 1, "builtin": {}, "custom": {}}
    data = safe_load_json(path)
    if not isinstance(data, dict):
        raise ValueError("Arquivo de perfis inválido.")
    return data


def list_profiles():
    data = load_profiles_file()
    result = {}
    for name, settings in (data.get("builtin") or {}).items():
        result[name] = {"settings": settings, "builtin": True}
    for name, settings in (data.get("custom") or {}).items():
        result[name] = {"settings": settings, "builtin": False}
    return result


def get_profile(name):
    profile = list_profiles().get(name)
    if not profile:
        raise ValueError(f"Perfil não encontrado: {name}")
    return profile["settings"]


def save_custom_profile(name, settings, overwrite=False):
    name = _safe_text(name)[:60]
    clean = validate_settings(settings)
    data = load_profiles_file()
    custom = data.setdefault("custom", {})
    if name in custom and not overwrite:
        raise ValueError(f"Já existe um perfil chamado '{name}'.")
    custom[name] = clean
    data["updated_at"] = datetime.now().astimezone().isoformat()
    profiles_path().parent.mkdir(parents=True, exist_ok=True)
    profiles_path().write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return clean


def delete_custom_profile(name):
    data = load_profiles_file()
    custom = data.setdefault("custom", {})
    if name not in custom:
        raise ValueError("Perfil personalizado não encontrado.")
    custom.pop(name)
    profiles_path().write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return True


def export_profiles(path, names=None):
    profiles = list_profiles()
    if names:
        profiles = {k: v for k, v in profiles.items() if k in names}
    target = Path(path).expanduser()
    if target.suffix.lower() != ".json":
        target = target.with_suffix(".json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({
        "version": 1, "format": "zorin-jarvis-appearance",
        "exported_at": datetime.now().astimezone().isoformat(),
        "profiles": {k: v["settings"] for k, v in profiles.items()},
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def import_profiles(path):
    data = safe_load_json(path)
    profiles = data.get("profiles", data) if isinstance(data, dict) else None
    if not isinstance(profiles, dict):
        raise ValueError("JSON de perfis inválido.")
    custom = load_profiles_file().setdefault("custom", {})
    added, errors = [], []
    for name, raw in profiles.items():
        try:
            clean = validate_settings(raw)
            custom[_safe_text(name)[:60]] = clean
            added.append(name)
        except ValueError as exc:
            errors.append(f"{name}: {exc}")
    _save_custom_only(custom)
    return {"imported": added, "errors": errors}


def _save_custom_only(custom):
    data = load_profiles_file()
    data["custom"] = custom
    data["updated_at"] = datetime.now().astimezone().isoformat()
    profiles_path().write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def available_capabilities():
    """Somente os controles compatíveis com o ambiente atual."""
    return desktop_environment()["capabilities"]


def current_settings():
    """Lê o estado atual do GNOME para pré-preencher o editor."""
    values = {}

    def get(schema, key, name):
        ok, out = _gsettings(["get", schema, key])
        if ok:
            values[name] = out.strip().strip("'")

    get("org.gnome.desktop.interface", "color-scheme", "theme_raw")
    values["theme"] = "dark" if values.get("theme_raw") == "prefer-dark" else "light"
    get("org.gnome.desktop.interface", "icon-theme", "icon_theme")
    get("org.gnome.desktop.interface", "cursor-theme", "cursor")
    get("org.gnome.desktop.interface", "font-name", "font")
    get("org.gnome.desktop.interface", "accent-color", "accent")
    ok, out = _gsettings(["get", "org.gnome.shell.extensions.dash-to-dock", "autohide"])
    if ok:
        values["dock_autohide"] = out.strip().lower() == "true"
    return values


def _apply_one(key, value, caps):
    """Aplica uma única chave. Retorna (ok, mensagem, aplicado)."""
    if key == "theme":
        if not caps.get("dark_mode"):
            return False, "Tema não suportado neste ambiente.", False
        from app.services.customization import set_dark_mode
        ok, msg = set_dark_mode(value == "dark")
        return ok, msg, ok
    if key == "wallpaper":
        if not caps.get("wallpaper"):
            return False, "Papel de parede não suportado neste ambiente.", False
        from app.services.customization import set_wallpaper
        ok, msg = set_wallpaper(value)
        return ok, msg, ok
    mapping = {
        "accent": ("org.gnome.desktop.interface", "accent-color", "accent_color"),
        "icon_theme": ("org.gnome.desktop.interface", "icon-theme", "icon_theme"),
        "cursor": ("org.gnome.desktop.interface", "cursor-theme", "cursor"),
        "font": ("org.gnome.desktop.interface", "font-name", "font"),
        "dock_autohide": ("org.gnome.shell.extensions.dash-to-dock", "autohide", "dock"),
        "dock_icon_size": ("org.gnome.shell.extensions.dash-to-dock", "dash-max-icon-size", "dock"),
    }
    if key not in mapping:
        return False, f"Chave desconhecida: {key}", False
    schema, gkey, cap = mapping[key]
    if not caps.get(cap):
        return False, f"{key}: não suportado neste ambiente.", False
    text = str(value).lower() if isinstance(value, bool) else str(value)
    ok, msg = _gsettings(["set", schema, gkey, text])
    return ok, (msg or f"{key} atualizado." if ok else msg), ok


def apply_settings(settings, capabilities=None, confirm_callback=None):
    """Aplica um perfil. ``confirm_callback`` deve aprovar antes de cada mudança."""
    clean = validate_settings(settings)
    caps = capabilities or available_capabilities()
    results = []
    for key, value in clean.items():
        if confirm_callback is not None and not confirm_callback(key, value):
            results.append({"key": key, "ok": False, "applied": False, "message": "Não aprovado pelo usuário."})
            continue
        ok, message, applied = _apply_one(key, value, caps)
        results.append({"key": key, "ok": ok, "applied": applied, "message": message})
    return results
