from pathlib import Path
import hashlib, os
BLOCKED_PARTS={".."}
def safe_child(base, relative):
    base=Path(base).resolve()
    rel=Path(relative)
    if rel.is_absolute() or any(p in BLOCKED_PARTS for p in rel.parts):
        raise ValueError("Caminho relativo inválido.")
    target=(base/rel).resolve()
    if target != base and base not in target.parents:
        raise ValueError("Caminho fora do diretório autorizado.")
    return target
def sha256_file(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()
def is_excluded(path, patterns):
    import fnmatch
    return any(fnmatch.fnmatch(path.name,p) or p in path.parts for p in patterns)
def ensure_not_root():
    if hasattr(os,"geteuid") and os.geteuid()==0:
        raise PermissionError("Por segurança, inicie o J.A.R.V.I.S. como usuário normal, não como root.")
