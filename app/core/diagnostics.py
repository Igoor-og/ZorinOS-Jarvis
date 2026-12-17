"""Diagnóstico detalhado do computador para avaliar compatibilidade.

Todas as consultas são passivas (leitura de /proc, /etc e comandos locais
com ``capture_output``). Nenhuma informação é enviada para a rede.
"""
import os
import platform
import shutil
import subprocess
from pathlib import Path

from app.core.system_info import inspect_system


def _cmd(args, timeout=6):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return p.stdout.strip() if p.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _first_line(path, default="desconhecido"):
    try:
        line = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()[0].strip()
        return line or default
    except (OSError, IndexError):
        return default


def cpu_model():
    """Modelo do processador, lendo /proc/cpuinfo (Linux) ou platform."""
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="replace").splitlines():
            if line.lower().startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "desconhecido"


def memory_info():
    """Memória RAM total/disponível em bytes a partir de /proc/meminfo."""
    info = {}
    try:
        for line in Path("/proc/meminfo").read_text(encoding="utf-8", errors="replace").splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                parts = value.split()
                if parts and parts[0].isdigit():
                    info[key] = int(parts[0]) * 1024
    except OSError:
        pass
    total = info.get("MemTotal", 0)
    available = info.get("MemAvailable", info.get("MemFree", 0))
    return {
        "total_bytes": total,
        "available_bytes": available,
        "total_gb": round(total / (1024 ** 3), 1) if total else "desconhecido",
        "available_gb": round(available / (1024 ** 3), 1) if available else "desconhecido",
    }


def storage_info():
    """Espaço total/usado/livre do diretório pessoal."""
    usage = shutil.disk_usage(Path.home())
    return {
        "total_bytes": usage.total,
        "used_bytes": usage.used,
        "free_bytes": usage.free,
        "total_gb": round(usage.total / (1024 ** 3), 1),
        "used_gb": round(usage.used / (1024 ** 3), 1),
        "free_gb": round(usage.free / (1024 ** 3), 1),
        "path": str(Path.home()),
    }


def package_managers():
    """Gerenciadores de pacotes e ferramentas disponíveis no sistema."""
    names = ("apt-get", "apt", "dpkg-query", "apt-mark", "pkexec",
             "flatpak", "snap", "dnf", "pacman", "pip3")
    return {name: bool(shutil.which(name)) for name in names}


def desktop_environment():
    """Ambiente gráfico detectado e recursos que podem ser oferecidos."""
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "") or ""
    session = os.environ.get("XDG_SESSION_TYPE", "") or ""
    gnome_like = any(key in desktop.casefold() for key in ("gnome", "zorin", "ubuntu"))
    gsettings = bool(shutil.which("gsettings"))
    capabilities = {
        "wallpaper": gsettings and gnome_like,
        "dark_mode": gsettings and gnome_like,
        "accent_color": gsettings and gnome_like,
        "icon_theme": gsettings and gnome_like,
        "cursor": gsettings and gnome_like,
        "font": gsettings and gnome_like,
        "dock": gsettings and gnome_like,
    }
    return {
        "desktop": desktop or "desconhecido",
        "session": session or "desconhecido",
        "gsettings": gsettings,
        "gnome_like": gnome_like,
        "capabilities": capabilities,
    }


def inspect_diagnostics():
    """Retorna um dicionário completo usado pela tela de Diagnóstico."""
    base = inspect_system()
    dist = base["distribution"]
    return {
        **base,
        "distribution": dist,
        "version": base.get("version", "desconhecido"),
        "architecture": base["architecture"],
        "cpu": cpu_model(),
        "cpu_cores": os.cpu_count() or "desconhecido",
        "memory": memory_info(),
        "storage": storage_info(),
        "kernel": platform.release(),
        "desktop": desktop_environment(),
        "package_managers": package_managers(),
        "python": base.get("python", platform.python_version()),
        "tkinter": True,
        "compatibility": compatibility_assessment(base),
    }


def compatibility_assessment(base=None):
    """Avalia compatibilidade básica com Zorin/Ubuntu x86_64."""
    info = base or inspect_system()
    arch_ok = info.get("architecture") in ("x86_64", "amd64")
    distro_ok = info.get("id") in ("zorin", "ubuntu", "linuxmint", "pop")
    if distro_ok and arch_ok:
        return {"level": "alta", "ok": True,
                "message": "Ambiente alvo (Zorin/Ubuntu x86_64). Recursos completos disponíveis."}
    if arch_ok:
        return {"level": "parcial", "ok": True,
                "message": "Arquitetura compatível, mas a distribuição não é Zorin/Ubuntu. Alguns recursos podem ser limitados."}
    return {"level": "baixa", "ok": False,
            "message": "Arquitetura diferente de x86_64. Instalações AppImage/apt_repo podem não funcionar."}
