"""Resolução centralizada de caminhos do Zorin J.A.R.V.I.S. 4.1.

Todos os módulos devem usar estas funções em vez de montar caminhos à mão.
Os dados do usuário (catálogo personalizado, regras e perfis) ficam dentro da
pasta ``catalogo`` para acompanhar o pendrive de migração. Já a configuração
de IA (que pode conter chave de API) fica no perfil do usuário, com permissão
restritiva, e nunca dentro do pacote portátil.
"""
from pathlib import Path
import os
import subprocess


def app_root():
    """Pasta raiz do projeto (onde está ``app/`` e ``catalogo/``)."""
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


# --- Catálogo e dados do projeto -------------------------------------------

def catalogo_dir():
    return app_root() / "catalogo"


def original_catalog_path():
    """Catálogo de fábrica. Nunca é modificado pelo aplicativo."""
    return catalogo_dir() / "catalogo.json"


def custom_catalog_path():
    """Catálogo do usuário (adições, edições e remoções)."""
    return catalogo_dir() / "catalogo_personalizado.json"


def rules_path():
    """Regras de migração de configurações de fábrica."""
    return catalogo_dir() / "configuracoes_permitidas.json"


def custom_rules_path():
    """Regras de migração criadas pelo usuário."""
    return catalogo_dir() / "configuracoes_personalizadas.json"


def profiles_path():
    """Perfis de aparência (embutidos + personalizados)."""
    return catalogo_dir() / "perfis_aparencia.json"


def shortcuts_path():
    return catalogo_dir() / "atalhos.json"


def prompt_path():
    return catalogo_dir() / "prompt_ia.txt"


# --- Dados do usuário fora do pacote portátil -------------------------------

def user_config_dir():
    base = os.environ.get("XDG_CONFIG_HOME")
    root = Path(base).expanduser() if base else (home() / ".config")
    return root / "zorin-jarvis"


def ai_config_path():
    """Arquivo com endpoint/modelo/chave de IA (permissão 0600 no POSIX)."""
    return user_config_dir() / "ai_config.json"


def user_data_dir():
    base = os.environ.get("XDG_DATA_HOME")
    root = Path(base).expanduser() if base else (home() / ".local" / "share")
    return root / "zorin-jarvis"


# --- Saídas do aplicativo ---------------------------------------------------

def profile_dir():
    """Pasta de perfil de migração (pendrive/disco selecionado)."""
    return app_root() / "perfil_migracao"


def package_dir():
    """Pacote completo de migração entre computadores."""
    return profile_dir() / "pacote_jarvis"


def reports_dir():
    return app_root() / "relatorios"


def wallpapers_dir():
    return app_root() / "wallpapers"
