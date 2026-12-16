"""Inventário e migração seletiva de aplicativos entre computadores Zorin/Ubuntu.

Pacotes APT/Flatpak/Snap são reinstalados pelo gerenciador correspondente; somente
aplicativos portáteis e pacotes .deb em cache são copiados fisicamente.
"""
import json
import os
import shutil
import subprocess
from pathlib import Path
from app.core.paths import app_root
from app.core.security import sha256_file

PROFILE = app_root() / "perfil_migracao"
MAX_PORTABLE_BYTES = 8 * 1024 * 1024 * 1024
MAX_CACHE_BYTES = 4 * 1024 * 1024 * 1024


def _run(args, timeout=120):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except subprocess.TimeoutExpired:
        return 124, "", f"Tempo limite excedido: {args[0]}"
    except OSError as exc:
        return 127, "", str(exc)


def _apt_manual_packages():
    if not shutil.which("apt-mark"):
        return [], "apt-mark não encontrado"
    code, out, err = _run(["apt-mark", "showmanual"])
    if code:
        return [], err or out or "não foi possível consultar APT"
    manual = set(x.strip() for x in out.splitlines() if x.strip())
    essential = set()
    if shutil.which("dpkg-query"):
        c, details, _ = _run(["dpkg-query", "-W", "-f=${binary:Package}\t${db:Status-Status}\t${Essential}\n"])
        if c == 0:
            for line in details.splitlines():
                cols = line.split("\t")
                if len(cols) >= 3 and cols[1] == "installed" and cols[2].lower() == "yes":
                    essential.add(cols[0].split(":", 1)[0])
    # Evita transportar o núcleo do sistema como se fosse aplicativo de usuário.
    excluded_prefixes = ("linux-", "grub", "shim", "systemd", "xserver-", "xorg-", "fonts-")
    excluded_exact = {"ubuntu-minimal", "ubuntu-standard", "ubuntu-desktop", "zorin-os-desktop", "zorin-os-core", "snapd", "apt", "base-files", "network-manager", "gnome-shell"}
    packages = sorted(x for x in manual if x.split(":", 1)[0] not in essential
                      and x not in excluded_exact and not x.startswith(excluded_prefixes))
    return packages, None


def _flatpak_apps():
    if not shutil.which("flatpak"):
        return []
    c, out, _ = _run(["flatpak", "list", "--app", "--columns=application"])
    return sorted(set(x.strip() for x in out.splitlines() if x.strip())) if c == 0 else []


def _snap_apps():
    if not shutil.which("snap"):
        return []
    c, out, _ = _run(["snap", "list"])
    if c:
        return []
    rows = out.splitlines()[1:]
    return sorted(set(line.split()[0] for line in rows if line.split()))


def _copy_tree_limited(source, destination, max_bytes):
    source = Path(source)
    copied = []
    total = 0
    if not source.is_dir():
        return copied, total
    destination.mkdir(parents=True, exist_ok=True)
    for item in source.iterdir():
        target = destination / item.name
        if item.is_symlink():
            # Links simbólicos podem apontar para caminhos absolutos do PC antigo.
            continue
        try:
            if item.is_file():
                size = item.stat().st_size
                if total + size > max_bytes: continue
                shutil.copy2(item, target); total += size
                copied.append(str(target.relative_to(PROFILE)))
            elif item.is_dir():
                for root, dirs, files in os.walk(item, followlinks=False):
                    rootp = Path(root)
                    for filename in files:
                        src = rootp / filename
                        if src.is_symlink(): continue
                        size = src.stat().st_size
                        if total + size > max_bytes: continue
                        rel = src.relative_to(source)
                        dst = destination / rel
                        dst.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(src, dst); total += size
                        copied.append(str(dst.relative_to(PROFILE)))
        except (OSError, PermissionError):
            continue
    return copied, total


def collect_app_inventory(system_info=None):
    PROFILE.mkdir(parents=True, exist_ok=True)
    apt, apt_warning = _apt_manual_packages()
    flatpaks = _flatpak_apps()
    snaps = _snap_apps()
    portable_files, portable_bytes = [], 0
    portable_root = PROFILE / "aplicativos_portateis"
    for source, label in ((Path("/opt"), "opt"), (Path.home() / ".local" / "opt", "local_opt")):
        if source.is_dir():
            copied, size = _copy_tree_limited(source, portable_root / label, MAX_PORTABLE_BYTES - portable_bytes)
            portable_files.extend(copied); portable_bytes += size
    cache_files, cache_bytes = [], 0
    cache_src = Path("/var/cache/apt/archives")
    cache_dst = PROFILE / "pacotes_apt_cache"
    if cache_src.is_dir():
        cache_dst.mkdir(parents=True, exist_ok=True)
        for deb in sorted(cache_src.glob("*.deb")):
            try:
                size = deb.stat().st_size
                if cache_bytes + size > MAX_CACHE_BYTES: break
                dst = cache_dst / deb.name
                shutil.copy2(deb, dst); cache_bytes += size
                cache_files.append({"path": str(dst.relative_to(PROFILE)), "size": size, "sha256": sha256_file(dst)})
            except OSError:
                continue
    portable_records = []
    for rel in portable_files:
        f = PROFILE / rel
        if f.is_file():
            portable_records.append({"path": rel, "size": f.stat().st_size, "sha256": sha256_file(f)})
    data = {
        "format": 1,
        "source": system_info or {},
        "apt_manual": apt,
        "flatpak_ids": flatpaks,
        "snap_ids": snaps,
        "portable_files": portable_records,
        "apt_cached_debs": cache_files,
        "warnings": ([apt_warning] if apt_warning else []),
    }
    path = PROFILE / "inventario_aplicativos.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"path": str(path), "apt": apt, "flatpak": flatpaks, "snap": snaps,
            "portable_count": len(portable_records), "portable_bytes": portable_bytes,
            "cached_debs": len(cache_files), "warnings": data["warnings"]}


def load_app_inventory():
    path = PROFILE / "inventario_aplicativos.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("format") != 1:
        raise ValueError("Inventário de aplicativos inválido ou incompatível.")
    for key in ("apt_manual", "flatpak_ids", "snap_ids", "portable_files", "apt_cached_debs"):
        if not isinstance(data.get(key), list):
            raise ValueError(f"Campo inválido no inventário: {key}")
    # Valida os arquivos copiados antes de exibi-los como disponíveis.
    for record in data["portable_files"] + data["apt_cached_debs"]:
        rel = Path(record["path"])
        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError("Caminho inseguro no inventário.")
        f = (PROFILE / rel).resolve()
        if PROFILE.resolve() not in f.parents or not f.is_file() or sha256_file(f) != record["sha256"]:
            raise ValueError(f"Arquivo copiado ausente ou com integridade inválida: {rel}")
    return data


def restore_selected(apt_packages=(), flatpak_ids=(), snap_ids=(), restore_portable=True, cached_deb_paths=()):
    """Restaura somente os grupos/IDs explicitamente selecionados."""
    results = []
    apt_packages = sorted(set(apt_packages))
    flatpak_ids = sorted(set(flatpak_ids))
    snap_ids = sorted(set(snap_ids))
    if apt_packages:
        if not shutil.which("pkexec") or not shutil.which("apt-get"):
            results.append({"group": "APT", "ok": False, "message": "pkexec/apt-get indisponível."})
        else:
            c, out, err = _run([shutil.which("pkexec"), shutil.which("apt-get"), "install", "-y", "--no-install-recommends", *apt_packages], timeout=7200)
            results.append({"group": "APT", "ok": c == 0, "message": (out + "\n" + err).strip() or f"Código de saída: {c}", "returncode": c})
    if cached_deb_paths:
        valid_debs=[]
        data=load_app_inventory()
        allowed={record["path"] for record in data["apt_cached_debs"]}
        for rel in cached_deb_paths:
            if rel not in allowed: continue
            f=(PROFILE / rel).resolve()
            if PROFILE.resolve() in f.parents and f.is_file(): valid_debs.append(str(f))
        if valid_debs and shutil.which("pkexec") and shutil.which("apt-get"):
            c,out,err=_run([shutil.which("pkexec"),shutil.which("apt-get"),"install","-y",*valid_debs],timeout=7200)
            results.append({"group":"Pacotes .deb em cache","ok":c==0,"message":(out+"\n"+err).strip() or f"Código de saída: {c}","returncode":c})
        elif valid_debs:
            results.append({"group":"Pacotes .deb em cache","ok":False,"message":"pkexec/apt-get indisponível."})
    if flatpak_ids:
        if not shutil.which("flatpak"):
            results.append({"group": "Flatpak", "ok": False, "message": "Flatpak não está instalado."})
        else:
            c, out, err = _run(["flatpak", "remotes", "--user", "--columns=name"])
            if c == 0 and "flathub" not in out.splitlines():
                c, out, err = _run(["flatpak", "remote-add", "--user", "--if-not-exists", "flathub", "https://dl.flathub.org/repo/flathub.flatpakrepo"], timeout=300)
            if c == 0:
                c, out, err = _run(["flatpak", "install", "--user", "--noninteractive", "-y", "flathub", *flatpak_ids], timeout=7200)
            results.append({"group": "Flatpak", "ok": c == 0, "message": (out + "\n" + err).strip() or f"Código de saída: {c}", "returncode": c})
    if snap_ids:
        if not shutil.which("pkexec") or not shutil.which("snap"):
            results.append({"group": "Snap", "ok": False, "message": "pkexec/snap indisponível."})
        else:
            per_app = []
            for appid in snap_ids:
                c, out, err = _run(["pkexec", "snap", "install", appid], timeout=3600)
                per_app.append({"id": appid, "ok": c == 0, "message": (out + "\n" + err).strip() or f"Código {c}"})
            results.append({"group": "Snap", "ok": all(x["ok"] for x in per_app), "items": per_app})
    if restore_portable:
        destination = Path.home() / ".local" / "opt" / "zorin-jarvis-migrados"
        copied = 0
        for record in load_app_inventory()["portable_files"]:
            rel = Path(record["path"])
            # Mantém subpastas do conjunto portátil no destino do usuário.
            if rel.parts[0] != "aplicativos_portateis":
                continue
            source = PROFILE / rel
            target = destination / Path(*rel.parts[1:])
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                shutil.copy2(source, target); copied += 1
        results.append({"group": "Portáteis", "ok": True, "message": f"{copied} arquivo(s) portátil(is) copiado(s) para {destination}. Confira o executável antes de abrir."})
    return results
