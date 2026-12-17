"""Detecção e instalação segura de aplicativos no Zorin/Ubuntu."""
import json
import shutil
import subprocess
import tempfile
import urllib.request
import os
import platform
import re
import tarfile
from pathlib import Path

from app.core.paths import app_root


def load_catalog():
    path = app_root() / "catalogo" / "catalogo.json"
    return json.loads(path.read_text(encoding="utf-8"))["applications"]


def _run(args, timeout=30):
    """Executa sem shell e devolve código, saída e erro sem ocultar falhas."""
    try:
        proc = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except subprocess.TimeoutExpired:
        return 124, "", f"Tempo limite excedido ao executar: {args[0]}"
    except OSError as exc:
        return 127, "", str(exc)


def _flatpak_ids():
    if not shutil.which("flatpak"):
        return set()
    code, out, _ = _run(["flatpak", "list", "--app", "--columns=application"])
    return set(out.splitlines()) if code == 0 else set()


def installed_status(item):
    method = item.get("method")
    if method in ("apt", "apt_repo") and item.get("package"):
        if not shutil.which("dpkg-query"):
            return "desconhecido"
        code, out, _ = _run(["dpkg-query", "-W", "-f=${Status}", item["package"]])
        return "instalado" if code == 0 and out.startswith("install ok installed") else "não instalado"
    if method == "flatpak" and item.get("flatpak_id"):
        if not shutil.which("flatpak"):
            return "desconhecido"
        return "instalado" if item["flatpak_id"] in _flatpak_ids() else "não instalado"
    if method == "appimage":
        path = Path.home() / ".local" / "opt" / "zorin-jarvis" / (item.get("id", "") + ".AppImage")
        return "instalado" if path.is_file() else "não instalado"
    if method == "snap" and item.get("snap_id"):
        if not shutil.which("snap"):
            return "desconhecido"
        code, out, _ = _run(["snap", "list", item["snap_id"]])
        return "instalado" if code == 0 and out.splitlines() else "não instalado"
    return "pendente / verificação manual"


def verify_package_sources():
    return {name: bool(shutil.which(name)) for name in ("apt-get", "pkexec", "flatpak", "snap", "dpkg-query", "brave-browser", "brave")}


def _install_flatpak(item):
    app_id = item["flatpak_id"]
    if not shutil.which("flatpak"):
        return {"ok": False, "message": "Flatpak não está instalado. Instale-o antes de continuar."}
    code, out, err = _run(["flatpak", "remotes", "--user", "--columns=name"])
    if code != 0:
        return {"ok": False, "message": f"Não foi possível verificar os repositórios Flatpak.\n{err or out}"}
    if "flathub" not in out.splitlines():
        # A inclusão do repositório ocorre somente após o usuário confirmar a instalação na GUI.
        code, out, err = _run(["flatpak", "remote-add", "--user", "--if-not-exists", "flathub", "https://dl.flathub.org/repo/flathub.flatpakrepo"], timeout=180)
        if code != 0:
            return {"ok": False, "message": f"Não foi possível adicionar o Flathub.\n{err or out}"}
    code, out, err = _run(["flatpak", "install", "--user", "--noninteractive", "-y", "flathub", app_id], timeout=1800)
    return {"ok": code == 0, "message": (out + "\n" + err).strip() or ("Instalação concluída." if code == 0 else "Falha no Flatpak."), "returncode": code}


def _install_sublime_text(item):
    """Configura o repositório APT oficial do Sublime HQ e instala a versão estável."""
    if not all(shutil.which(x) for x in ("pkexec", "apt-get", "install")):
        return {"ok": False, "message": "Não encontrei pkexec/apt-get/install para instalar o Sublime Text."}
    key_url = "https://download.sublimetext.com/sublimehq-pub.gpg"
    try:
        request = urllib.request.Request(key_url, headers={"User-Agent": "Zorin-JARVIS/3.0"})
        with urllib.request.urlopen(request, timeout=30) as response:
            key_data = response.read()
        if not key_data or len(key_data) > 1024 * 1024:
            raise ValueError("A chave GPG recebida é inválida ou grande demais.")
    except Exception as exc:
        return {"ok": False, "message": f"Não consegui baixar a chave oficial do Sublime HQ: {exc}"}

    source_data = ("Types: deb\nURIs: https://download.sublimetext.com/\n"
                   "Suites: apt/stable/\nSigned-By: /etc/apt/keyrings/sublimehq-pub.asc\n")
    try:
        with tempfile.NamedTemporaryFile(prefix="jarvis-sublime-key-", delete=False) as key_file:
            key_file.write(key_data); key_path = key_file.name
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", prefix="jarvis-sublime-source-", delete=False) as source_file:
            source_file.write(source_data); source_path = source_file.name
        for args in (
            ["pkexec", "install", "-d", "-m", "755", "/etc/apt/keyrings"],
            ["pkexec", "install", "-m", "644", key_path, "/etc/apt/keyrings/sublimehq-pub.asc"],
            ["pkexec", "install", "-m", "644", source_path, "/etc/apt/sources.list.d/sublime-text.sources"],
        ):
            code, out, err = _run(args, timeout=60)
            if code != 0:
                return {"ok": False, "message": "Não foi possível configurar o repositório oficial do Sublime Text.\n" + (err or out), "returncode": code}
    finally:
        for temp_path in (locals().get("key_path"), locals().get("source_path")):
            if temp_path:
                try: Path(temp_path).unlink(missing_ok=True)
                except OSError: pass

    update_code, update_out, update_err = _run(["pkexec", "apt-get", "update"], timeout=900)
    code, out, err = _run(["pkexec", "apt-get", "install", "-y", "--no-install-recommends", "sublime-text"], timeout=1800)
    message = (out + "\n" + err).strip()
    if code == 0 and update_code != 0:
        message += "\n\nAviso: o apt-get update retornou erro em alguma fonte, mas o APT concluiu a instalação.\n" + (update_err or update_out)
    elif code != 0 and update_code != 0:
        message += "\n\nFalha ao atualizar os repositórios: " + (update_err or update_out)
    return {"ok": code == 0, "message": message or ("Sublime Text instalado." if code == 0 else "Falha ao instalar Sublime Text."), "returncode": code}



def _download(url, target, max_bytes=1024 * 1024 * 1024, expected_hash=None, hash_name="sha256"):
    """Baixa com limite de tamanho e, se informado, valida o hash oficial."""
    from app.core.security import hash_file
    request = urllib.request.Request(url, headers={"User-Agent": "Zorin-JARVIS/4.1"})
    total = 0
    with urllib.request.urlopen(request, timeout=90) as response, open(target, "wb") as output:
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise ValueError("O arquivo baixado excedeu o limite de segurança.")
            output.write(chunk)
    if total == 0:
        raise ValueError("O servidor retornou um arquivo vazio.")
    if expected_hash:
        actual = hash_file(target, hash_name).lower()
        if actual != str(expected_hash).strip().lower():
            target.unlink(missing_ok=True)
            raise ValueError(f"{hash_name.upper()} não confere. Download descartado por segurança.")
    return total


def _install_github_deb(item, asset):
    """Instala um .deb oficial publicado em um release do GitHub."""
    url = str(asset.get("browser_download_url") or "")
    if not url.startswith("https://"):
        return {"ok": False, "message": "URL de download do .deb não é HTTPS."}
    digest = str(asset.get("digest") or "")
    expected_hash = digest.split(":", 1)[1].strip().lower() if digest.lower().startswith("sha256:") else None
    name = Path(str(asset.get("name") or "pacote.deb")).name
    install_dir = app_root() / "downloads"
    install_dir.mkdir(parents=True, exist_ok=True)
    target = install_dir / name
    temp = target.with_name(target.name + ".download")
    try:
        _download(url, temp, expected_hash=expected_hash)
        temp.replace(target)
    except Exception as exc:
        temp.unlink(missing_ok=True)
        return {"ok": False, "message": f"Falha ao baixar/validar o pacote oficial: {exc}"}
    result = install_local_file({"id": item.get("id", "")}, target)
    if result.get("ok") and expected_hash:
        result["message"] += "\nSHA-256 verificado pelo digest do GitHub."
    return result


def _install_appimage(item):
    """Baixa AppImage de fonte oficial/confiável e instala no perfil do usuário."""
    if platform.machine().lower() not in ("x86_64", "amd64"):
        return {"ok": False, "message": "Este instalador foi configurado para Linux x86_64. A arquitetura deste computador não é compatível."}
    url = item.get("download_url")
    expected_hash = str(item.get("sha256") or "").strip().lower() or None
    hash_source = "catálogo" if expected_hash else None
    if item.get("github_latest"):
        api = item["github_latest"]
        request = urllib.request.Request(api, headers={"User-Agent": "Zorin-JARVIS/3.0", "Accept": "application/vnd.github+json"})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                release = json.loads(response.read().decode("utf-8"))
            assets = release.get("assets", [])
            asset = next((a for a in assets if a.get("name", "").lower().endswith(".appimage") and "arm" not in a.get("name", "").lower()), None)
            if not asset:
                # Lançamentos recentes podem trocar o AppImage por um .deb
                # oficial. Instalamos esse pacote com o mesmo hash do GitHub.
                deb = next((a for a in assets
                            if a.get("name", "").lower().endswith(("x86_64.deb", "amd64.deb"))
                            and "arm" not in a.get("name", "").lower()), None)
                if deb and str(deb.get("browser_download_url", "")).startswith("https://"):
                    return _install_github_deb(item, deb)
                return {"ok": False, "message": "A versão mais recente não publicou um AppImage x86_64 nem um .deb x86_64. Consulte a página oficial de downloads."}
            url = asset.get("browser_download_url")
            # A API do GitHub publica o digest SHA-256 do asset. Usamos esse
            # valor como fonte do hash, sem fixar uma versão específica.
            digest = str(asset.get("digest") or "")
            if digest.lower().startswith("sha256:"):
                candidate = digest.split(":", 1)[1].strip().lower()
                if len(candidate) == 64:
                    expected_hash = candidate
                    hash_source = "GitHub (digest do asset)"
                else:
                    return {"ok": False, "message": "O GitHub publicou um digest inválido para o AppImage. Download abortado."}
        except Exception as exc:
            return {"ok": False, "message": f"Não consegui consultar a versão oficial mais recente: {exc}"}
    if not url or not url.startswith("https://"):
        return {"ok": False, "message": "URL oficial de download não configurada."}
    if item.get("sha256_url") and not expected_hash:
        from app.core.security import validate_https_url
        sha_url = str(item["sha256_url"]).strip()
        if not validate_https_url(sha_url):
            return {"ok": False, "message": "sha256_url inválida (somente HTTPS)."}
        try:
            with urllib.request.urlopen(
                urllib.request.Request(sha_url, headers={"User-Agent": "Zorin-JARVIS/4.1"}), timeout=30
            ) as response:
                checksum_text = response.read(4096).decode("utf-8", errors="replace")
            match = re.search(r"[0-9a-fA-F]{64}", checksum_text)
            if not match:
                raise ValueError("Arquivo de checksum não contém um SHA-256 válido.")
            expected_hash = match.group(0).lower()
            hash_source = "arquivo SHA-256 oficial"
        except Exception as exc:
            return {"ok": False, "message": f"Não foi possível obter o SHA-256 oficial: {exc}"}
    install_dir = Path.home() / ".local" / "opt" / "zorin-jarvis"
    install_dir.mkdir(parents=True, exist_ok=True)
    target = install_dir / (item["id"] + ".AppImage")
    temp = target.with_suffix(".AppImage.download")
    try:
        size = _download(url, temp, expected_hash=expected_hash)
        with open(temp, "rb") as f:
            if f.read(4) != b"\x7fELF":
                raise ValueError("O download não parece ser um executável Linux válido (ELF).")
        temp.replace(target)
        target.chmod(0o755)
    except Exception as exc:
        temp.unlink(missing_ok=True)
        return {"ok": False, "message": f"Falha ao baixar/validar o instalador oficial: {exc}"}
    detail = f"\nSHA-256 verificado ({hash_source})." if expected_hash else "\nSem SHA-256 publicado: validado apenas o cabeçalho ELF."
    return {"ok": True, "message": f"Aplicativo baixado e instalado no perfil do usuário ({size // (1024*1024)} MB).\nArquivo: {target}{detail}", "appimage_path": str(target)}


def _install_vscodium(item):
    """Configura o repositório oficial VSCodium para Ubuntu 22.04 e instala codium."""
    if not all(shutil.which(x) for x in ("pkexec", "apt-get", "install")):
        return {"ok": False, "message": "São necessários pkexec e apt-get para instalar o VSCodium."}
    key_url = "https://repo.vscodium.dev/vscodium.gpg"
    try:
        with urllib.request.urlopen(urllib.request.Request(key_url, headers={"User-Agent":"Zorin-JARVIS/3.0"}), timeout=30) as r:
            key = r.read()
        if not key or len(key) > 1024*1024:
            raise ValueError("Chave GPG inválida")
        with tempfile.NamedTemporaryFile(delete=False) as f:
            f.write(key); key_path=f.name
        with tempfile.NamedTemporaryFile(delete=False) as f:
            f.write(b"deb [arch=amd64 signed-by=/usr/share/keyrings/vscodium-archive-keyring.gpg] https://repo.vscodium.dev/debs vscodium main\n"); source_path=f.name
        commands = [
            ["pkexec", "install", "-d", "-m", "755", "/usr/share/keyrings"],
            ["pkexec", "gpg", "--dearmor", "--yes", "--output", "/usr/share/keyrings/vscodium-archive-keyring.gpg", key_path],
            ["pkexec", "install", "-m", "644", source_path, "/etc/apt/sources.list.d/vscodium.list"],
        ]
        for command in commands:
            code,out,err=_run(command, timeout=90)
            if code: return {"ok":False,"message":err or out or "Falha ao configurar repositório VSCodium.","returncode":code}
    except Exception as exc:
        return {"ok":False,"message":f"Não consegui configurar o repositório oficial VSCodium: {exc}"}
    finally:
        for path in (locals().get("key_path"), locals().get("source_path")):
            if path:
                Path(path).unlink(missing_ok=True)
    _run(["pkexec", "apt-get", "update"], timeout=900)
    code,out,err=_run(["pkexec","apt-get","install","-y","--no-install-recommends","codium"], timeout=1800)
    return {"ok":code==0,"message":(out+"\n"+err).strip() or ("VSCodium instalado." if code==0 else "Falha ao instalar VSCodium."),"returncode":code}


def install_wine():
    """Instala Wine pelos repositórios configurados do sistema, mediante autorização."""
    if shutil.which("wine"):
        return {"ok": True, "already_installed": True, "message": "Wine já está disponível neste sistema."}
    if not shutil.which("pkexec") or not shutil.which("apt-get"):
        return {"ok": False, "message": "São necessários pkexec e apt-get para instalar Wine."}
    update_code, update_out, update_err = _run(["pkexec", "apt-get", "update"], timeout=900)
    code, out, err = _run(["pkexec", "apt-get", "install", "-y", "wine"], timeout=1800)
    details = (out + "\n" + err).strip()
    if code == 0 and not shutil.which("wine"):
        return {"ok": False, "message": details + "\nO APT terminou, mas o comando wine ainda não foi localizado. Verifique os pacotes instalados."}
    if update_code != 0:
        details += "\nAviso na atualização dos índices: " + (update_err or update_out)
    return {"ok": code == 0, "message": details or ("Wine instalado." if code == 0 else "Falha ao instalar Wine."), "returncode": code}


def install_local_file(item, file_path):
    """Instala/abre mídia fornecida pelo usuário, sem executar arquivos silenciosamente."""
    source = Path(file_path).expanduser().resolve()
    if not source.is_file():
        return {"ok": False, "message": "O arquivo selecionado não existe ou não é um arquivo regular."}
    suffix = source.suffix.lower()
    if source.name.lower().endswith(".tar.gz"):
        if not shutil.which("pkexec") or not shutil.which("apt-get"):
            return {"ok": False, "message": "São necessários pkexec e apt-get para instalar os pacotes .deb do arquivo."}
        try:
            with tempfile.TemporaryDirectory(prefix="jarvis-debs-") as temp_dir:
                extracted = []
                total = 0
                with tarfile.open(source, "r:gz") as archive:
                    for member in archive.getmembers():
                        relative = Path(member.name)
                        if relative.is_absolute() or ".." in relative.parts or not member.isfile() or not member.name.lower().endswith(".deb"):
                            continue
                        if not any(part.lower() in ("debs", "desktop-integration") for part in relative.parts):
                            continue
                        total += member.size
                        if total > 1024 * 1024 * 1024:
                            raise ValueError("Os pacotes .deb extraídos excederiam o limite de 1 GB.")
                        stream = archive.extractfile(member)
                        if stream is None:
                            continue
                        target = Path(temp_dir) / f"package-{len(extracted):03d}.deb"
                        with stream, target.open("wb") as output:
                            shutil.copyfileobj(stream, output)
                        extracted.append(str(target))
                if not extracted:
                    return {"ok": False, "message": "Não encontrei pacotes .deb nas pastas DEBS/desktop-integration deste arquivo. Verifique se o pacote Linux correto foi baixado."}
                code, out, err = _run(["pkexec", "apt-get", "install", "-y", *extracted], timeout=1800)
                return {"ok": code == 0, "message": (out + "\n" + err).strip() or ("Pacotes do arquivo instalados." if code == 0 else "O APT não concluiu a instalação."), "returncode": code, "local_file": str(source)}
        except Exception as exc:
            return {"ok": False, "message": f"Não foi possível processar o arquivo .tar.gz com segurança: {exc}"}
    if suffix == ".deb":
        if not shutil.which("pkexec") or not shutil.which("apt-get"):
            return {"ok": False, "message": "São necessários pkexec e apt-get para instalar um pacote .deb."}
        code, out, err = _run(["pkexec", "apt-get", "install", "-y", str(source)], timeout=1800)
        return {"ok": code == 0, "message": (out + "\n" + err).strip() or ("Pacote .deb instalado." if code == 0 else "O APT não concluiu a instalação."), "returncode": code, "local_file": str(source)}
    if suffix == ".appimage":
        try:
            with source.open("rb") as stream:
                if stream.read(4) != b"\x7fELF":
                    raise ValueError("O arquivo não possui cabeçalho ELF válido.")
            target_dir = Path.home() / ".local" / "opt" / "zorin-jarvis"
            target_dir.mkdir(parents=True, exist_ok=True)
            target = target_dir / (item.get("id", source.stem) + ".AppImage")
            shutil.copy2(source, target)
            target.chmod(0o755)
            result = {"ok": True, "message": f"AppImage preparado no perfil do usuário: {target}", "appimage_path": str(target), "local_file": str(source)}
            try:
                from app.services.shortcuts import create_application_shortcut
                shortcut = create_application_shortcut(dict(item, appimage_path=str(target)))
                result["shortcut"] = str(shortcut)
                result["message"] += f"\nAtalho criado na Área de Trabalho: {shortcut.name}"
            except Exception as exc:
                result["shortcut_error"] = str(exc)
                result["message"] += f"\nAppImage preparado, mas não foi possível criar o atalho: {exc}"
            return result
        except Exception as exc:
            return {"ok": False, "message": f"Não foi possível preparar o AppImage: {exc}"}
    if suffix == ".exe":
        wine = shutil.which("wine")
        if not wine:
            return {"ok": False, "message": "Wine não está instalado. Instale Wine pelo gerenciador de pacotes e tente novamente."}
        try:
            subprocess.Popen([wine, str(source)], cwd=str(source.parent), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            return {"ok": True, "launched": True, "message": "Instalador Windows aberto pelo Wine. Conclua o assistente que apareceu na tela; o J.A.R.V.I.S. não presume que o programa foi instalado."}
        except OSError as exc:
            return {"ok": False, "message": f"Não foi possível iniciar o Wine: {exc}"}
    if suffix == ".run":
        try:
            source.chmod(source.stat().st_mode | 0o100)
            subprocess.Popen([str(source)], cwd=str(source.parent), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            return {"ok": True, "launched": True, "message": "Instalador .run iniciado. Confira a janela aberta e só prossiga se reconhecer a origem e confiar no arquivo; a instalação ainda precisa ser concluída no assistente."}
        except OSError as exc:
            return {"ok": False, "message": f"Não foi possível iniciar o instalador .run: {exc}"}
    return {"ok": False, "message": "Formato não suportado. Selecione um arquivo .deb, .AppImage, .exe ou .run."}


def _install_assisted(item):
    url = item.get("download_page")
    note = item.get("install_note", "Este programa exige uma etapa manual por não haver um instalador Linux automático confiável configurado.")
    return {"ok": False, "assisted": True, "message": note + ("\\n\\nPágina oficial: " + url if url else "")}


def install(item, confirm_callback=None):
    """Instala o item selecionado e cria o ícone quando houver lançador gráfico."""
    from app.services.shortcuts import create_application_shortcut

    current = installed_status(item)
    if current == "instalado":
        result = {"ok": True, "already_installed": True, "message": "O aplicativo já estava instalado."}
        if item.get("method") == "appimage":
            existing_appimage = Path.home() / ".local" / "opt" / "zorin-jarvis" / (item.get("id", "") + ".AppImage")
            item = dict(item, appimage_path=str(existing_appimage))
    else:
        method = item.get("method")
        if method == "appimage":
            result = _install_appimage(item)
        elif method == "apt_repo" and item.get("id") == "sublime-text":
            result = _install_sublime_text(item)
        elif method == "apt_repo" and item.get("id") == "codium":
            result = _install_vscodium(item)
        elif method == "apt" and item.get("package"):
            if not shutil.which("pkexec") or not shutil.which("apt-get"):
                return {"ok": False, "message": "Não encontrei pkexec ou apt-get. Verifique o gerenciador de pacotes do sistema."}
            # Não executar apt-get update a cada aplicativo: isso adicionava uma
            # etapa de rede desnecessária e podia bloquear instalações que antes
            # funcionavam com os índices já presentes no computador.
            apt = shutil.which("apt-get")
            pkexec = shutil.which("pkexec")
            code, out, err = _run([pkexec, apt, "install", "-y", "--no-install-recommends", item["package"]], timeout=1800)
            details = (out + "\n" + err).strip()
            if code != 0 and ("Unable to locate package" in details or "não foi possível localizar" in details.lower()):
                details += "\n\nO pacote não aparece nos índices APT locais. Atualize as listas de programas em Software/Atualizações e tente novamente."
            result = {"ok": code == 0, "message": details or ("Instalação concluída." if code == 0 else "O APT não concluiu a instalação."), "returncode": code}
        elif method == "flatpak" and item.get("flatpak_id"):
            result = _install_flatpak(item)
        elif method == "snap" and item.get("snap_id"):
            if not shutil.which("pkexec") or not shutil.which("snap"):
                return {"ok": False, "message": "Não encontrei pkexec ou snap. Verifique se o Snap está instalado."}
            code, out, err = _run(["pkexec", "snap", "install", item["snap_id"]], timeout=1800)
            result = {"ok": code == 0, "message": (out + "\n" + err).strip() or ("Instalação concluída." if code == 0 else "O Snap não concluiu a instalação."), "returncode": code}
        elif method in ("assisted", "component", "portable"):
            return _install_assisted(item)
        else:
            return {"ok": False, "message": "Método de instalação não configurado para este aplicativo. Nenhum comando foi executado."}

    if not result["ok"]:
        return result

    # Confirma o estado real após o comando; não confia apenas no código de saída.
    verified = installed_status(item)
    if verified != "instalado":
        return {"ok": False, "message": result.get("message", "") + "\n\nO comando terminou, mas a verificação não encontrou o aplicativo instalado. Confira o log e tente novamente."}

    if result.get("appimage_path"):
        item = dict(item, appimage_path=result["appimage_path"])
    if item.get("method") == "component" or item.get("no_desktop"):
        result["message"] += "\n\nComponente de servidor/web: não é esperado um ícone de aplicativo desktop."
        return result
    try:
        shortcut = create_application_shortcut(item)
        result["shortcut"] = str(shortcut)
        result["message"] += f"\n\nÍcone criado na Área de Trabalho: {shortcut.name}"
    except Exception as exc:
        result["shortcut_error"] = str(exc)
        result["message"] += f"\n\nATENÇÃO: o aplicativo foi instalado, mas não consegui criar o ícone na Área de Trabalho: {exc}"
    return result
