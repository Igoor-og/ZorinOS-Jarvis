"""Downloads oficiais para aplicativos antes marcados como "assistidos".

Todas as URLs e hashes abaixo foram confirmados nas páginas oficiais dos
projetos (Apache OpenOffice, Apache Friends/XAMPP, VisuAlg/SourceForge).
Nenhum comando é executado a partir destes dados: o arquivo é baixado,
validado por hash e, quando é seguro (pacotes .deb), entregue ao instalador
já existente do J.A.R.V.I.S.

Aplicativos sem fonte oficial confirmada permanecem assistidos e apenas
abrem a página do projeto.
"""
from pathlib import Path

from app.core.paths import app_root
from app.core.security import validate_https_url, hash_file

SOURCES = {
    "openoffice": {
        "label": "Apache OpenOffice 4.1.17 — Linux x86-64 (DEB, pt-BR)",
        "url": ("https://downloads.apache.org/openoffice/4.1.17/binaries/pt-BR/"
                "Apache_OpenOffice_4.1.17_Linux_x86-64_install-deb_pt-BR.tar.gz"),
        "filename": "Apache_OpenOffice_4.1.17_Linux_x86-64_install-deb_pt-BR.tar.gz",
        "hash_name": "sha256",
        "hash": "34eb4335b062b44a3536840ff9a9d2d6408cd290a538d2643f5a619e0981d5e6",
        "hash_source": "https://downloads.apache.org/openoffice/4.1.17/binaries/pt-BR/Apache_OpenOffice_4.1.17_Linux_x86-64_install-deb_pt-BR.tar.gz.sha256",
        "official_page": "https://www.openoffice.org/pt-br/download/index.html",
        "kind": "deb_bundle",
        "max_bytes": 1024 * 1024 * 1024,
        "note": "Pacote oficial Apache com hash SHA-256 publicado. Após o download, os .deb da pasta DEBS são instalados via pkexec/apt-get.",
    },
    "xampp": {
        "label": "XAMPP 8.6.0 — Linux x86-64 (instalador oficial)",
        "url": ("https://downloads.sourceforge.net/project/xampp/XAMPP%20Linux/8.6.0/"
                "xampp-linux-x64-8.6.0-2-installer.run"),
        "filename": "xampp-linux-x64-8.6.0-2-installer.run",
        "hash_name": "sha1",
        "hash": "871e39c26154f40ff9ef7f221c9681773f64d2cf",
        "hash_source": "https://www.apachefriends.org/pt_br/download.html",
        "official_page": "https://www.apachefriends.org/pt_br/download.html",
        "kind": "run",
        "max_bytes": 1024 * 1024 * 1024,
        "note": "Instalador .run oficial. O J.A.R.V.I.S. baixa e valida o SHA-1 publicado, mas NÃO executa scripts como root: conclua a instalação manualmente no assistente do XAMPP.",
    },
    "visualg": {
        "label": "VisuAlg 3.0.7 — Windows (executável oficial para Wine)",
        "url": "https://sourceforge.net/projects/visualg30/files/visualg3.0.7.rar/download",
        "filename": "visualg3.0.7.rar",
        "hash_name": None,
        "hash": None,
        "official_page": "https://visualg.com.br/baixar-visualg/",
        "kind": "archive",
        "max_bytes": 512 * 1024 * 1024,
        "note": "Projeto oficial no SourceForge. É um programa Windows: extraia o arquivo e execute o .exe com o Wine instalado. Sem hash publicado, por isso a origem deve ser conferida.",
    },
    "bluegriffon": {
        "label": "BlueGriffon — repositório oficial (somente código-fonte)",
        "url": None,
        "filename": None,
        "official_page": "https://github.com/therealglazou/bluegriffon/releases",
        "kind": "none",
        "note": "O site antigo não publica binário atual e o repositório oficial só contém código-fonte. Não baixei instaladores de terceiros.",
    },
    "cisco-it-essentials": {
        "label": "Cisco IT Essentials Virtual Desktop v4.0",
        "url": None,
        "filename": None,
        "official_page": "https://www.cisco.com/",
        "kind": "none",
        "note": "Não encontrei distribuição oficial atual da Cisco. Cópias em arquivos públicos não são fontes oficiais e não foram usadas.",
    },
    "intel-defect-simulator": {
        "label": "Simulador de Defeitos da Intel",
        "url": None,
        "filename": None,
        "official_page": "https://www.intel.com/content/www/us/en/download-center/home.html",
        "kind": "none",
        "note": "Não encontrei um download oficial da Intel para este simulador. O similar oficial é o Intel Processor Diagnostic Tool; não substituí um pelo outro sem confirmação.",
    },
}


def downloads_dir():
    path = app_root() / "downloads"
    path.mkdir(parents=True, exist_ok=True)
    return path


def available_sources():
    """Resumo seguro para a interface (sem comandos)."""
    return {
        app_id: {
            "label": src["label"],
            "has_official_download": bool(src.get("url")),
            "hash_name": src.get("hash_name"),
            "official_page": src.get("official_page"),
            "kind": src.get("kind"),
        }
        for app_id, src in SOURCES.items()
    }


def _already_valid(source, path):
    if not path.is_file():
        return False
    if not source.get("hash"):
        return True
    try:
        return hash_file(path, source["hash_name"]).lower() == source["hash"].lower()
    except (OSError, ValueError):
        return False


def download(app_id):
    """Baixa o instalador oficial e valida o hash publicado."""
    source = SOURCES.get(app_id)
    if not source:
        raise ValueError("Aplicativo sem fonte de download cadastrada.")
    if not source.get("url"):
        raise ValueError(source.get("note", "Sem download oficial confirmado."))
    if not validate_https_url(source["url"]):
        raise ValueError("URL de download inválida (somente HTTPS).")
    target = downloads_dir() / Path(source["filename"]).name
    if _already_valid(source, target):
        return {"ok": True, "path": str(target), "already_downloaded": True,
                "hash_verified": bool(source.get("hash")),
                "message": f"Arquivo já presente e {'validado' if source.get('hash') else 'verificado por presença'}:\n{target}"}

    from app.services.applications import _download  # import tardio evita ciclo
    temp = target.with_name(target.name + ".download")
    try:
        size = _download(source["url"], temp,
                         max_bytes=source.get("max_bytes", 1024 ** 3),
                         expected_hash=source.get("hash"),
                         hash_name=source.get("hash_name") or "sha256")
        temp.replace(target)
    except Exception:
        temp.unlink(missing_ok=True)
        raise
    return {"ok": True, "path": str(target), "already_downloaded": False,
            "hash_verified": bool(source.get("hash")), "size": size,
            "sha256": hash_file(target, "sha256"),
            "message": f"Download oficial concluído e validado:\n{target}\n\n{source['note']}"}


def download_and_install(app_id):
    """Baixa e, quando seguro, aplica o instalador já existente no projeto."""
    source = SOURCES.get(app_id)
    if not source:
        raise ValueError("Aplicativo sem fonte de download cadastrada.")
    result = download(app_id)
    if source.get("kind") == "deb_bundle":
        from app.services.applications import install_local_file
        installed = install_local_file({"id": app_id}, result["path"])
        result["install"] = installed
        result["ok"] = bool(installed.get("ok"))
        result["message"] = installed.get("message") or result.get("message", "")
    return result
