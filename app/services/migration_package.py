"""Pacote completo de migração entre computadores (Zorin J.A.R.V.I.S. 4.1).

O pacote pode conter: lista de aplicativos, aplicativos portáteis,
configurações selecionadas, papel de parede, perfis de aparência, atalhos e
relatório. No destino, cada seção é aplicada somente se explicitamente
selecionada e após validação de integridade (SHA-256) e compatibilidade.

Copiar arquivos NÃO substitui uma instalação correta: pacotes APT/Flatpak/Snap
são reinstalados pelos gerenciadores oficiais do computador de destino.
"""
import json
import platform
import shutil
import zipfile
from datetime import datetime
from pathlib import Path

from app.core.paths import (
    app_root, profile_dir, package_dir, shortcuts_path, reports_dir,
)
from app.core.security import safe_load_json, sha256_file, safe_child
from app.services import (
    migration_apps, migration, wallpaper, personalization, shortcuts, reports,
)

INVENTORY_NAME = "inventario.json"
PACKAGE_VERSION = 1


def _hash_files(root):
    """Cataloga todos os arquivos do perfil com tamanho e SHA-256."""
    rows = []
    root = Path(root)
    if not root.exists():
        return rows
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.name != INVENTORY_NAME:
            rows.append({
                "path": str(path.relative_to(root)).replace("\\", "/"),
                "size": path.stat().st_size,
                "sha256": sha256_file(path),
            })
    return rows


def create_package(system_info, sections=None, config_records=None, selected_config_ids=None):
    """Coleta as seções solicitadas e grava o inventário do pacote.

    ``sections``: dict com chaves apps, portable, configs, wallpaper, profiles,
    shortcuts. ``config_records`` pode vir de migration.collect; se ausente,
    as configurações são coletadas para ``selected_config_ids``.
    """
    sections = sections or {}
    profile = profile_dir()
    package = package_dir()
    profile.mkdir(parents=True, exist_ok=True)
    package.mkdir(parents=True, exist_ok=True)
    steps = []

    inventory = {
        "format": PACKAGE_VERSION,
        "version": "4.1",
        "created_at": datetime.now().astimezone().isoformat(),
        "source": system_info or {},
        "source_architecture": platform.machine(),
        "sections": {key: bool(value) for key, value in sections.items()},
        "applications": {},
        "config_records": [],
        "wallpaper": None,
        "profiles": {},
        "shortcuts": [],
        "warnings": [],
    }

    if sections.get("apps") or sections.get("portable"):
        result = migration_apps.collect_app_inventory(system_info)
        inventory["applications"] = {
            "apt_manual": result["apt"],
            "flatpak_ids": result["flatpak"],
            "snap_ids": result["snap"],
            "portable_files": migration_apps.load_app_inventory()["portable_files"],
            "apt_cached_debs": migration_apps.load_app_inventory()["apt_cached_debs"],
        }
        inventory["warnings"].extend(result.get("warnings", []))
        steps.append({"section": "aplicativos", "ok": True, "count": len(result["apt"]) + len(result["flatpak"]) + len(result["snap"])})

    if sections.get("configs"):
        if config_records is None:
            ids = selected_config_ids or []
            collected = migration.collect(ids, system_info)
            config_records = collected["records"]
        inventory["config_records"] = config_records
        steps.append({"section": "configurações", "ok": True, "count": len(config_records)})

    if sections.get("wallpaper"):
        try:
            target, metadata = wallpaper.capture_current_wallpaper(profile)
            inventory["wallpaper"] = metadata
            steps.append({"section": "papel de parede", "ok": True, "path": metadata["profile_path"]})
        except Exception as exc:
            inventory["warnings"].append(f"Papel de parede não copiado: {exc}")
            steps.append({"section": "papel de parede", "ok": False, "message": str(exc)})

    if sections.get("profiles"):
        profiles = personalization.list_profiles()
        destination = package / "perfis_aparencia.json"
        destination.write_text(json.dumps({
            "version": 1, "format": "zorin-jarvis-appearance",
            "exported_at": datetime.now().astimezone().isoformat(),
            "profiles": {name: data["settings"] for name, data in profiles.items()},
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        inventory["profiles"] = {name: data["settings"] for name, data in profiles.items()}
        steps.append({"section": "perfis", "ok": True, "count": len(profiles)})

    if sections.get("shortcuts"):
        data = safe_load_json(shortcuts_path())
        custom = data.get("custom", []) if isinstance(data, dict) else []
        online = data.get("online", []) if isinstance(data, dict) else []
        inventory["shortcuts"] = list(custom) + list(online)
        (package / "atalhos.json").write_text(json.dumps({"shortcuts": inventory["shortcuts"]}, ensure_ascii=False, indent=2), encoding="utf-8")
        steps.append({"section": "atalhos", "ok": True, "count": len(inventory["shortcuts"])})

    inventory["files"] = _hash_files(profile)
    path = package / INVENTORY_NAME
    path.write_text(json.dumps(inventory, ensure_ascii=False, indent=2), encoding="utf-8")
    report = {"operation": "create_migration_package", "sections": sections, "steps": steps,
              "files": len(inventory["files"]), "warnings": inventory["warnings"]}
    reports.save_report(report)
    return {"path": str(path), "inventory": inventory, "report": report}


def read_package(path=None):
    """Lê e valida a integridade de todos os arquivos do pacote."""
    profile = profile_dir()
    package = package_dir()
    inventory_path = Path(path) if path else (package / INVENTORY_NAME)
    data = safe_load_json(inventory_path)
    if data.get("format") != PACKAGE_VERSION:
        raise ValueError("Pacote de migração incompatível ou inválido.")
    for key in ("applications", "config_records", "shortcuts", "profiles", "files"):
        if not isinstance(data.get(key), (dict, list)):
            raise ValueError(f"Campo inválido no pacote: {key}")
    invalid = []
    for record in data["files"]:
        rel = Path(record["path"])
        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError("Caminho inseguro no pacote de migração.")
        target = (profile / rel).resolve()
        if profile.resolve() not in target.parents or not target.is_file() or sha256_file(target) != record["sha256"]:
            invalid.append(record["path"])
    data["_integrity_ok"] = not invalid
    data["_invalid_files"] = invalid
    return data


def architecture_compatible(inventory, strict=True):
    source = str(inventory.get("source_architecture") or "")
    current = platform.machine()
    if source.lower() in (current.lower(), "unknown", ""):
        return True, "Arquiteturas compatíveis."
    if not strict:
        return True, f"Atenção: origem {source} e destino {current} diferem."
    return False, f"Arquitetura incompatível: origem {source}, destino {current}."


def apply_package(inventory, selections, installed_app_ids=None, confirm_callback=None):
    """Aplica no computador de destino somente as seções selecionadas.

    ``selections``: dict apps, portable, configs, wallpaper, profiles (nome ou
    None), shortcuts (bool). Retorna relatório com o resultado de cada etapa.
    """
    if not inventory.get("_integrity_ok", False):
        raise ValueError("Integridade do pacote inválida. Nada foi restaurado.")
    selections = selections or {}
    apps = inventory.get("applications", {})
    steps = []

    if selections.get("apps") or selections.get("portable"):
        ok, message = architecture_compatible(inventory)
        if not ok:
            steps.append({"section": "aplicativos", "ok": False, "message": message})
        else:
            apt = list(apps.get("apt_manual", [])) if selections.get("apps") else []
            flat = list(apps.get("flatpak_ids", [])) if selections.get("apps") else []
            snap = list(apps.get("snap_ids", [])) if selections.get("apps") else []
            cached = [x["path"] for x in apps.get("apt_cached_debs", [])] if selections.get("apps") else []
            portable = bool(selections.get("portable"))
            if confirm_callback and not confirm_callback("apps", {"apt": len(apt), "flatpak": len(flat), "snap": len(snap)}):
                steps.append({"section": "aplicativos", "ok": False, "message": "Não aprovado pelo usuário."})
            else:
                for result in migration_apps.restore_selected(apt, flat, snap, portable, cached):
                    steps.append({"section": result.get("group", "aplicativos"), "ok": bool(result.get("ok")),
                                  "message": result.get("message", "")})

    if selections.get("configs"):
        records = [dict(r, valid=True) for r in inventory.get("config_records", [])]
        ids = installed_app_ids if installed_app_ids is not None else set()
        for record, status in migration.restore(records, ids):
            steps.append({"section": "configurações", "ok": status == "restaurado",
                          "message": f"{record.get('restore_path')}: {status}"})

    if selections.get("wallpaper") and inventory.get("wallpaper"):
        try:
            (ok, message), destination = wallpaper.restore_profile_wallpaper(profile_dir())
            steps.append({"section": "papel de parede", "ok": ok, "message": f"{message} ({destination})"})
        except Exception as exc:
            steps.append({"section": "papel de parede", "ok": False, "message": str(exc)})

    if selections.get("profiles"):
        name = selections["profiles"] if isinstance(selections["profiles"], str) else None
        profiles = inventory.get("profiles", {})
        settings = profiles.get(name) if name else None
        if not settings:
            steps.append({"section": "perfil de aparência", "ok": False, "message": "Perfil não selecionado ou ausente no pacote."})
        else:
            try:
                personalization.save_custom_profile("Migrado_" + str(name)[:40], settings, overwrite=True)
            except Exception:
                pass
            results = personalization.apply_settings(settings, confirm_callback=None)
            for result in results:
                steps.append({"section": f"perfil/{result['key']}", "ok": bool(result["ok"]),
                              "message": result.get("message", "")})

    if selections.get("shortcuts"):
        for item in inventory.get("shortcuts", []):
            url = item.get("url", "") if isinstance(item, dict) else ""
            name = item.get("name", "") if isinstance(item, dict) else ""
            try:
                path = shortcuts.create_shortcut(name, "", url)
                steps.append({"section": "atalho", "ok": True, "message": str(path)})
            except Exception as exc:
                steps.append({"section": "atalho", "ok": False, "message": f"{name}: {exc}"})

    report = {
        "operation": "apply_migration_package",
        "applied_at": datetime.now().astimezone().isoformat(),
        "source": inventory.get("source", {}),
        "selections": selections,
        "steps": steps,
        "ok": all(s["ok"] for s in steps) if steps else False,
    }
    json_path, text_path = reports.save_report(report)
    (package_dir() / "relatorio_migracao_final.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": report["ok"], "steps": steps, "report_json": str(json_path), "report_txt": str(text_path)}


def pack_to_zip(zip_path):
    """Gera um ZIP portátil com todo o perfil de migração (para pendrive)."""
    target = Path(zip_path).expanduser()
    if target.suffix.lower() != ".zip":
        target = target.with_suffix(".zip")
    target.parent.mkdir(parents=True, exist_ok=True)
    root = profile_dir()
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(root.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(root))
    return target


def unpack_from_zip(zip_path):
    """Extrai um pacote ZIP para a pasta de perfil, com validação de caminhos."""
    source = Path(zip_path).expanduser()
    root = profile_dir()
    root.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(source, "r") as archive:
        for member in archive.namelist():
            rel = Path(member)
            if rel.is_absolute() or ".." in rel.parts:
                raise ValueError("ZIP de migração contém caminho inseguro.")
            target = safe_child(root, rel)
            if member.endswith("/"):
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(member) as stream, target.open("wb") as output:
                shutil.copyfileobj(stream, output)
    return root
