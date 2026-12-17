"""Regras de migração de configurações do J.A.R.V.I.S. 4.1.

Separa as regras de fábrica das regras criadas pelo usuário e fornece a
análise de estado usada pela tela "Copiar configurações".

Nunca se copia a HOME inteira: somente caminhos explícitos e relativos, e
sempre aplicando as exclusões sensíveis globais (senhas, cookies, tokens,
credenciais, chaves privadas, sessões etc.).
"""
import json
import os
import shutil
from datetime import datetime
from pathlib import Path

from app.core.paths import home, rules_path, custom_rules_path
from app.core.security import safe_child, safe_load_json, is_excluded

MAX_PATHS_PER_RULE = 20
MAX_EXCLUDES_PER_RULE = 100
RESERVED_KEYS = {"version", "updated_at", "_doc", "format", "configuracoes_permitidas_originais"}


def _app_rules(data):
    """Remove metadados de documentação do dicionário de regras."""
    return {k: v for k, v in data.items()
            if not k.startswith("_") and k not in RESERVED_KEYS and isinstance(v, dict)}


def load_original_rules():
    data = safe_load_json(rules_path())
    if not isinstance(data, dict):
        raise ValueError("Arquivo de regras de fábrica inválido.")
    return _app_rules(data)


def load_custom_rules():
    path = custom_rules_path()
    if not path.exists():
        return {}
    data = safe_load_json(path)
    if not isinstance(data, dict):
        raise ValueError("Arquivo de regras personalizadas inválido.")
    return _app_rules(data)


def get_rules():
    """Regras efetivas: fábrica + personalizadas (estas sobrescrevem)."""
    rules = dict(load_original_rules())
    rules.update(load_custom_rules())
    return rules


def _write_custom_rules(data):
    path = custom_rules_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = {
        "version": 1,
        "updated_at": datetime.now().astimezone().isoformat(),
        "_doc": "Regras do usuário. Caminhos relativos à HOME. Nada é copiado automaticamente.",
        **data,
    }
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def validate_rule(app_id, paths, excludes=None):
    """Valida e normaliza uma regra. Barra caminhos absolutos e sensíveis."""
    if not isinstance(app_id, str) or not app_id.strip():
        raise ValueError("Informe o ID do aplicativo.")
    app_id = app_id.strip()[:80]
    if not isinstance(paths, list) or not paths:
        raise ValueError("Informe ao menos uma pasta/arquivo relativo à HOME.")
    if len(paths) > MAX_PATHS_PER_RULE:
        raise ValueError(f"Máximo de {MAX_PATHS_PER_RULE} caminhos por regra.")
    clean_paths = []
    for raw in paths:
        if not isinstance(raw, str) or not raw.strip():
            raise ValueError("Caminho inválido na regra.")
        value = raw.strip().replace("\\", "/")
        parts = Path(value).parts
        if Path(value).is_absolute() or any(p in ("..", "~", "") for p in parts) or value.startswith("/"):
            raise ValueError(f"Caminho inválido (use relativo à HOME): {raw}")
        if value in (".", "~") or len(value) > 300:
            raise ValueError("Caminho inválido ou longo demais.")
        if is_excluded(home() / value, []):
            raise ValueError(f"Caminho sensível não pode ser regra de migração: {value}")
        clean_paths.append(value)
    clean_excludes = []
    for raw in (excludes or []):
        if isinstance(raw, str) and raw.strip():
            clean_excludes.append(raw.strip()[:200])
        if len(clean_excludes) > MAX_EXCLUDES_PER_RULE:
            raise ValueError(f"Máximo de {MAX_EXCLUDES_PER_RULE} exclusões por regra.")
    return app_id, {"paths": clean_paths, "exclude": clean_excludes}


def add_rule(app_id, paths, excludes=None):
    _, rule = validate_rule(app_id, paths, excludes)
    custom = load_custom_rules()
    custom[app_id] = rule
    _write_custom_rules(custom)
    return rule


def remove_rule(app_id):
    custom = load_custom_rules()
    if app_id not in custom:
        raise ValueError("Não é possível remover uma regra de fábrica. Ela permanece para segurança.")
    custom.pop(app_id)
    _write_custom_rules(custom)
    return True


def restore_original_rules():
    _write_custom_rules({})
    return True


def export_rules(path):
    target = Path(path).expanduser()
    if target.suffix.lower() != ".json":
        target = target.with_suffix(".json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({
        "version": 1, "format": "zorin-jarvis-rules",
        "exported_at": datetime.now().astimezone().isoformat(),
        "rules": get_rules(),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def import_rules(path):
    data = safe_load_json(path)
    rules = data.get("rules", data) if isinstance(data, dict) else None
    if not isinstance(rules, dict):
        raise ValueError("JSON de regras inválido.")
    custom = load_custom_rules()
    errors, count = [], 0
    for app_id, raw in rules.items():
        try:
            if not isinstance(raw, dict):
                raise ValueError("Regra deve ser um objeto.")
            _, rule = validate_rule(str(app_id), raw.get("paths", []), raw.get("exclude", []))
            custom[str(app_id)] = rule
            count += 1
        except ValueError as exc:
            errors.append(f"{app_id}: {exc}")
    _write_custom_rules(custom)
    return {"imported": count, "errors": errors}


def iter_config_files(app_id, rule):
    """Gera (caminho_absoluto, relativo_HOME) para arquivos seguros da regra."""
    seen = set()
    for rel in rule.get("paths", []):
        try:
            source = safe_child(home(), rel)
        except ValueError:
            continue
        if not source.exists():
            continue
        candidates = [source] if source.is_file() else source.rglob("*")
        for candidate in candidates:
            try:
                if not candidate.is_file() or candidate.is_symlink():
                    continue
                if is_excluded(candidate, rule.get("exclude", [])):
                    continue
                # Resolve a HOME para garantir que a raiz e o arquivo usem a
                # mesma forma de caminho (importante no Windows).
                try:
                    rel_home = candidate.resolve().relative_to(Path(home()).resolve())
                except ValueError:
                    continue
                key = str(rel_home)
                if key in seen:
                    continue
                seen.add(key)
                yield candidate, rel_home
            except (OSError, ValueError):
                continue


def estimate_size(app_id=None, rule=None):
    """Tamanho aproximado em bytes dos arquivos que seriam copiados."""
    if rule is None:
        rule = get_rules().get(app_id)
    if not rule:
        return 0
    return sum(path.stat().st_size for path, _ in iter_config_files(app_id or "", rule))


def app_installed(app_id, catalog_apps=None):
    """Tenta determinar se o aplicativo está instalado neste computador."""
    from app.services.applications import installed_status  # import tardio evita ciclo
    apps = catalog_apps if catalog_apps is not None else []
    item = next((a for a in apps if a.get("id") == app_id), None)
    if item:
        return installed_status(item) == "instalado"
    return bool(shutil.which(app_id))


def analyze_all(catalog_apps=None):
    """Analisa todas as regras e devolve cartões prontos para a interface.

    Estados: DISPONIVEL, NAO_INSTALADO, SEM_CONFIGURACOES, NAO_SUPORTADO.
    """
    rules = get_rules()
    cards = []
    for app_id, rule in rules.items():
        files = list(iter_config_files(app_id, rule))
        size = sum(path.stat().st_size for path, _ in files)
        installed = app_installed(app_id, catalog_apps)
        if files:
            status = "DISPONIVEL"
        elif installed:
            status = "SEM_CONFIGURACOES"
        else:
            status = "NAO_INSTALADO"
        cards.append({
            "app_id": app_id,
            "name": next((a.get("name") for a in (catalog_apps or []) if a.get("id") == app_id), app_id),
            "status": status,
            "installed": installed,
            "paths": list(rule.get("paths", [])),
            "exclude": list(rule.get("exclude", [])),
            "files": len(files),
            "size": size,
        })
    # Inclui aplicativos do catálogo SEM regra como NÃO SUPORTADO, para que o
    # usuário possa cadastrar uma regra pelo botão "Adicionar regra".
    supported = set(rules)
    for app in (catalog_apps or []):
        if app.get("id") and app["id"] not in supported:
            cards.append({
                "app_id": app["id"], "name": app.get("name", app["id"]),
                "status": "NAO_SUPORTADO", "installed": False,
                "paths": [], "exclude": [], "files": 0, "size": 0,
            })
    cards.sort(key=lambda c: (c["status"] != "DISPONIVEL", c["name"].casefold()))
    return cards
