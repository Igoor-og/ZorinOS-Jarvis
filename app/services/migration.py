"""Coleta e restauração SEGURA de configurações entre computadores.

Usa somente as regras explicitamente autorizadas por ``config_rules`` e
aplica as exclusões sensíveis globais antes de copiar qualquer arquivo.
O manifesto registra SHA-256 de cada arquivo e a restauração nunca
sobrescreve arquivos existentes.
"""
import json
import shutil
from datetime import datetime
from pathlib import Path

from app.core.paths import home, app_root, profile_dir
from app.core.security import safe_child, sha256_file, is_excluded
from app.core.manifest import write_manifest, load_manifest
from app.services import config_rules


def allowed_catalog():
    """Compatibilidade com a versão 3.x: regras efetivas por app_id."""
    return config_rules.get_rules()


def estimate_selection(selected_ids):
    total, files = 0, 0
    rules = config_rules.get_rules()
    for app_id in selected_ids:
        rule = rules.get(app_id)
        if not rule:
            continue
        for path, _ in config_rules.iter_config_files(app_id, rule):
            try:
                total += path.stat().st_size
                files += 1
            except OSError:
                pass
    return {"files": files, "bytes": total}


def collect(selected_ids, system_info):
    """Copia somente arquivos autorizados para ``perfil_migracao/configuracoes``."""
    rules = config_rules.get_rules()
    # resolve() evita divergência entre caminhos curtos (8.3) e longos no Windows.
    profile = Path(profile_dir()).resolve()
    dest_root = profile / "configuracoes"
    records = []
    for app_id in selected_ids:
        rule = rules.get(app_id)
        if not rule:
            continue
        for source, rel_home in config_rules.iter_config_files(app_id, rule):
            if is_excluded(source, rule.get("exclude", [])):
                continue
            target = safe_child(dest_root, Path(app_id) / rel_home)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            records.append({
                "app_id": app_id,
                "relative_path": str(target.relative_to(profile)),
                "restore_path": str(rel_home),
                "size": target.stat().st_size,
                "sha256": sha256_file(target),
            })
    manifest = write_manifest(profile, records, system_info)
    return {"count": len(records), "manifest": str(manifest), "records": records}


def inspect_restore(profile=None):
    """Valida o manifesto e todos os arquivos copiados."""
    profile = Path(profile) if profile else profile_dir()
    data = load_manifest(profile)
    checked = []
    for rec in data["records"]:
        p = safe_child(profile, rec["relative_path"])
        valid = p.is_file() and sha256_file(p) == rec["sha256"]
        checked.append({**rec, "valid": valid})
    return data, checked


def restore(records, installed_app_ids, profile=None):
    """Restaura somente registros válidos, sem sobrescrever arquivos."""
    profile = Path(profile) if profile else profile_dir()
    results = []
    for rec in records:
        if not rec.get("valid"):
            results.append((rec, "integridade inválida"))
            continue
        if rec["app_id"] not in installed_app_ids:
            results.append((rec, "aplicativo não instalado/selecionado"))
            continue
        dest = safe_child(home(), rec["restore_path"])
        if dest.exists():
            results.append((rec, "conflito: arquivo existente preservado"))
            continue
        src = safe_child(profile, rec["relative_path"])
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        results.append((rec, "restaurado" if dest.exists() and sha256_file(dest) == rec["sha256"] else "falha na verificação"))
    return results


def export_configs(path, records=None, manifest_data=None):
    """Exporta o conjunto de configurações coletadas para um arquivo único."""
    profile = profile_dir()
    if records is None or manifest_data is None:
        manifest_data, checked = inspect_restore(profile)
        records = [r for r in checked if r["valid"]]
    target = Path(path).expanduser()
    if target.suffix.lower() != ".json":
        target = target.with_suffix(".json")
    target.parent.mkdir(parents=True, exist_ok=True)
    doc = {
        "version": 1,
        "format": "zorin-jarvis-configs",
        "exported_at": datetime.now().astimezone().isoformat(),
        "source": manifest_data.get("source", {}),
        "records": records,
        "_doc": "Arquivos sensíveis são excluídos. Revise antes de importar em outro computador.",
    }
    target.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    return target
