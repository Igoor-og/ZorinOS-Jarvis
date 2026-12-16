from pathlib import Path
import os
import subprocess


def app_root():
    return Path(__file__).resolve().parents[2]


def home():
    return Path.home()


def data_root():
    return app_root()


def desktop_dir():
    """Resolve a pasta Área de Trabalho conforme XDG, inclusive se ainda não existir."""
    try:
        proc = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True, timeout=5)
        if proc.returncode == 0 and proc.stdout.strip():
            candidate = Path(proc.stdout.strip()).expanduser()
            if candidate != home() and candidate.is_absolute():
                return candidate
    except (OSError, subprocess.TimeoutExpired):
        pass
    for name in ("Área de Trabalho", "Desktop"):
        candidate = home() / name
        if candidate.exists():
            return candidate
    return home() / "Área de Trabalho"
