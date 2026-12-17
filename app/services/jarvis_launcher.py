"""Criação de um ícone clicável para abrir o Zorin J.A.R.V.I.S. 4.1.

No Linux/Zorin/Ubuntu cria um lançador ``.desktop`` na Área de Trabalho que
chama ``iniciar_jarvis.sh`` (que por sua vez recusa root e valida o ambiente).
No Windows cria um atalho ``.lnk`` com o ícone do projeto que chama um pequeno
``.bat`` — útil apenas para pré-visualizar a interface.
"""
import os
import shutil
import subprocess
from pathlib import Path

from app.core.paths import app_root, desktop_dir, catalogo_dir
from app.services.shortcuts import _desktop_escape, _write_launcher

ICON_PNG = catalogo_dir() / "jarvis_icon.png"
ICON_ICO = catalogo_dir() / "jarvis_icon.ico"
DESKTOP_NAME = "J.A.R.V.I.S. 4.1"


def icon_path(ico=False):
    """Caminho do ícone do projeto, se o arquivo existir."""
    path = ICON_ICO if ico else ICON_PNG
    return path if path.is_file() else None


def _posix_launcher():
    script = app_root() / "iniciar_jarvis.sh"
    if not script.is_file():
        raise FileNotFoundError("iniciar_jarvis.sh não encontrado na raiz do projeto.")
    try:
        script.chmod(script.stat().st_mode | 0o111)
    except OSError:
        pass
    desktop = desktop_dir()
    desktop.mkdir(parents=True, exist_ok=True)
    target = desktop / (DESKTOP_NAME + ".desktop")
    icon = icon_path()
    lines = [
        "[Desktop Entry]", "Version=1.0", "Type=Application",
        f"Name={_desktop_escape(DESKTOP_NAME)}",
        f"Exec=\"{_desktop_escape(str(script.resolve()))}\"",
        f"Icon={_desktop_escape(str(icon)) if icon else 'applications-system'}",
        "Terminal=false", "Categories=Utility;System;",
        "Comment=Assistente desktop Zorin J.A.R.V.I.S. 4.1",
    ]
    return _write_launcher(target, "\n".join(lines) + "\n")


def _ps_quote(value):
    return str(value).replace("'", "''")


def _windows_launcher():
    desktop = desktop_dir()
    desktop.mkdir(parents=True, exist_ok=True)
    root = app_root()
    bat = desktop / "iniciar_jarvis.bat"
    bat.write_text(
        "@echo off\r\n"
        f'cd /d "{root}"\r\n'
        "python -m app.main\r\n"
        "if errorlevel 1 pause\r\n",
        encoding="ascii",
    )
    link = desktop / (DESKTOP_NAME + ".lnk")
    powershell = shutil.which("powershell")
    if not powershell:
        return bat
    icon = icon_path(ico=True)
    icon_location = f"'{_ps_quote(icon)},0'" if icon else "''"
    script = (
        "$s = New-Object -ComObject WScript.Shell; "
        f"$l = $s.CreateShortcut('{_ps_quote(link)}'); "
        f"$l.TargetPath = '{_ps_quote(bat)}'; "
        f"$l.WorkingDirectory = '{_ps_quote(root)}'; "
        f"$l.IconLocation = {icon_location}; "
        f"$l.Description = 'Zorin J.A.R.V.I.S. 4.1'; $l.Save()"
    )
    try:
        result = subprocess.run([powershell, "-NoProfile", "-Command", script],
                                capture_output=True, text=True, timeout=30)
        if result.returncode != 0:
            return bat
    except (OSError, subprocess.TimeoutExpired):
        return bat
    return link


def _is_posix():
    """Isolado para permitir testes sem alterar os.name globalmente."""
    return os.name == "posix"


def create_launcher():
    """Cria/atualiza o ícone de abertura do J.A.R.V.I.S. na Área de Trabalho."""
    target = _posix_launcher() if _is_posix() else _windows_launcher()
    return {
        "ok": True,
        "path": str(target),
        "message": f"Ícone clicável criado na Área de Trabalho:\n{target}",
    }
