"""Criação de atalhos .desktop para aplicativos e páginas web."""
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlparse

from app.core.paths import desktop_dir, home


def _safe_name(name):
    name = re.sub(r"[^A-Za-z0-9._ -]", "", name).strip().strip(".")
    if not name:
        raise ValueError("Nome de atalho inválido.")
    return name[:80]


def _desktop_escape(value):
    return str(value).replace("\\", "\\\\").replace("\n", " ").replace("\r", " ").replace("%", "%%")


def _find_brave():
    for executable in ("brave-browser", "brave", "com.brave.Browser"):
        found = shutil.which(executable)
        if found:
            return [found]
    if shutil.which("flatpak"):
        try:
            proc = subprocess.run(["flatpak", "info", "com.brave.Browser"], capture_output=True, text=True, timeout=8)
            if proc.returncode == 0:
                return [shutil.which("flatpak"), "run", "com.brave.Browser"]
        except (OSError, subprocess.TimeoutExpired):
            pass
    raise FileNotFoundError("Brave não foi encontrado. Instale o Brave ou escolha outro navegador padrão.")


def _write_launcher(target, content):
    target.write_text(content, encoding="utf-8")
    target.chmod(0o755)
    gio = shutil.which("gio")
    if gio:
        try:
            subprocess.run([gio, "set", str(target), "metadata::trusted", "true"], capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            pass
    return target


def create_shortcut(name, command="", url="", icon="applications-internet", browser="brave"):
    name = _safe_name(name)
    if url:
        parsed = urlparse(url)
        if parsed.scheme != "https" or not parsed.netloc:
            raise ValueError("Informe um endereço válido começando com https://")
        if browser == "brave":
            parts = _find_brave() + ["--new-window", url]
        else:
            opener = shutil.which("xdg-open")
            if not opener:
                raise FileNotFoundError("O comando xdg-open não está disponível.")
            parts = [opener, url]
    else:
        if not command:
            raise ValueError("Informe um comando ou endereço de site.")
        import shlex
        parts = shlex.split(command)
        if not parts:
            raise ValueError("Comando vazio.")
        executable = parts[0]
        if ("/" in executable and not Path(executable).exists()) or ("/" not in executable and not shutil.which(executable)):
            raise FileNotFoundError(f"Executável não encontrado: {executable}")

    desktop = desktop_dir()
    desktop.mkdir(parents=True, exist_ok=True)
    target = desktop / (name + ".desktop")
    if target.exists():
        raise FileExistsError(f"Já existe um atalho chamado '{name}'.")
    def desktop_arg(part):
        part = str(part)
        if not part or re.search(r'[\s"\\\\`$]', part):
            return '"' + part.replace("\\", "\\\\").replace('"', '\\"').replace("`", "\\`").replace("$", "\\$") + '"'
        return part
    exec_line = " ".join(desktop_arg(part) for part in parts)
    content = (
        "[Desktop Entry]\nVersion=1.0\nType=Application\n"
        f"Name={_desktop_escape(name)}\nExec={_desktop_escape(exec_line)}\n"
        f"Icon={_desktop_escape(icon)}\nTerminal=false\nCategories=Network;\n"
    )
    return _write_launcher(target, content)


def create_shortcuts_bulk(items):
    """Cria vários atalhos de uma vez, reportando cada resultado.

    Um atalho já existente não é considerado falha e nunca é sobrescrito.
    """
    results = []
    for item in items or []:
        name = str(item.get("name", ""))
        url = str(item.get("url", ""))
        try:
            path = create_shortcut(name, "", url)
            results.append({"name": name, "ok": True, "path": str(path), "message": "criado"})
        except FileExistsError:
            results.append({"name": name, "ok": True, "path": "", "message": "já existia (mantido)"})
        except Exception as exc:
            results.append({"name": name, "ok": False, "path": "", "message": str(exc)})
    return results


def _desktop_candidates(item):
    candidates = []
    desktop_id = item.get("desktop_id")
    roots = [
        home() / ".local/share/applications",
        home() / ".local/share/flatpak/exports/share/applications",
        Path("/usr/local/share/applications"),
        Path("/usr/share/applications"),
        Path("/var/lib/flatpak/exports/share/applications"),
        Path("/var/lib/snapd/desktop/applications"),
    ]
    if desktop_id:
        for root in roots:
            candidate = root / desktop_id
            if candidate.is_file():
                return [candidate]
    package = item.get("package")
    if package and shutil.which("dpkg-query"):
        try:
            proc = subprocess.run(["dpkg-query", "-L", package], capture_output=True, text=True, timeout=15)
            if proc.returncode == 0:
                for raw in proc.stdout.splitlines():
                    p = Path(raw)
                    if p.suffix == ".desktop" and p.is_file():
                        candidates.append(p)
        except (OSError, subprocess.TimeoutExpired):
            pass
    app_id = item.get("flatpak_id")
    if app_id:
        for root in roots:
            p = root / f"{app_id}.desktop"
            if p.is_file():
                candidates.append(p)
    snap_id = item.get("snap_id")
    if snap_id:
        for p in Path("/var/lib/snapd/desktop/applications").glob(f"*{snap_id}*.desktop"):
            candidates.append(p)
    # Busca por nome no campo Name como último recurso.
    if not candidates:
        wanted = item.get("name", "").casefold()
        for root in roots:
            if not root.is_dir():
                continue
            try:
                for p in root.glob("*.desktop"):
                    try:
                        text = p.read_text(encoding="utf-8", errors="replace")
                        if re.search(rf"(?m)^Name(?:\[[^]]+\])?={re.escape(item.get('name',''))}$", text, re.I):
                            candidates.append(p)
                    except OSError:
                        continue
            except OSError:
                continue
    return candidates


def create_application_shortcut(item):
    """Copia o lançador oficial ou cria um para um AppImage instalado pelo JARVIS."""
    if item.get("appimage_path"):
        executable = Path(item["appimage_path"])
        if not executable.is_file():
            raise FileNotFoundError("O AppImage instalado não foi encontrado.")
        desktop = desktop_dir()
        desktop.mkdir(parents=True, exist_ok=True)
        target = desktop / (_safe_name(item.get("name", item["id"])) + ".desktop")
        if target.exists():
            return target
        content = ("[Desktop Entry]\nVersion=1.0\nType=Application\n"
                   f"Name={_desktop_escape(item.get('name', item['id']))}\n"
                   f"Exec=\"{_desktop_escape(str(executable))}\"\n"
                   "Terminal=false\nCategories=Development;\n")
        return _write_launcher(target, content)
    candidates = _desktop_candidates(item)
    if not candidates:
        raise FileNotFoundError("O aplicativo não forneceu um lançador .desktop. Não criei um ícone falso.")
    source = candidates[0]
    desktop = desktop_dir()
    desktop.mkdir(parents=True, exist_ok=True)
    target = desktop / source.name
    if target.exists():
        return target
    shutil.copy2(source, target)
    target.chmod(0o755)
    gio = shutil.which("gio")
    if gio:
        try:
            subprocess.run([gio, "set", str(target), "metadata::trusted", "true"], capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            pass
    return target
