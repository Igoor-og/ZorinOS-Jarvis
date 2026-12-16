import json, shutil, os
from pathlib import Path
from app.core.paths import home, app_root
from app.core.security import safe_child, sha256_file, is_excluded
from app.core.manifest import write_manifest, load_manifest
def allowed_catalog():
    return json.loads((app_root()/"catalogo/configuracoes_permitidas.json").read_text(encoding="utf-8"))
def collect(selected_ids, system_info):
    rules=allowed_catalog(); profile=app_root()/"perfil_migracao"
    dest_root=profile/"configuracoes"; records=[]
    for appid in selected_ids:
        if appid not in rules: continue
        rule=rules[appid]
        for rel in rule["paths"]:
            src=safe_child(home(),rel)
            if not src.exists(): continue
            for f in ([src] if src.is_file() else src.rglob("*")):
                if not f.is_file() or is_excluded(f,rule.get("exclude",[])): continue
                rel_file=f.relative_to(home())
                target=safe_child(dest_root,Path(appid)/rel_file)
                target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(f,target)
                records.append({"app_id":appid,"relative_path":str(target.relative_to(profile)),
                                "restore_path":str(rel_file),"size":target.stat().st_size,
                                "sha256":sha256_file(target)})
    manifest=write_manifest(profile,records,system_info)
    return {"count":len(records),"manifest":str(manifest),"records":records}
def inspect_restore():
    profile=app_root()/"perfil_migracao"
    data=load_manifest(profile)
    checked=[]
    for rec in data["records"]:
        p=safe_child(profile,rec["relative_path"])
        valid=p.is_file() and sha256_file(p)==rec["sha256"]
        checked.append({**rec,"valid":valid})
    return data,checked
def restore(records, installed_app_ids):
    profile=app_root()/"perfil_migracao"; results=[]
    for rec in records:
        if not rec.get("valid"): results.append((rec,"integridade inválida")); continue
        if rec["app_id"] not in installed_app_ids: results.append((rec,"aplicativo não instalado/selecionado")); continue
        dest=safe_child(home(),rec["restore_path"])
        if dest.exists(): results.append((rec,"conflito: arquivo existente preservado")); continue
        src=safe_child(profile,rec["relative_path"])
        dest.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(src,dest)
        results.append((rec,"restaurado" if dest.exists() and sha256_file(dest)==rec["sha256"] else "falha na verificação"))
    return results
