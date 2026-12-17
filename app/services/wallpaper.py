import os
import shutil
from pathlib import Path
def process_image(source, destination, brightness=1.0, contrast=1.0, saturation=1.0, blur=0):
    try:
        from PIL import Image, ImageEnhance, ImageFilter
    except ImportError as e: raise RuntimeError("Pillow não instalado. Instale com: python3 -m pip install Pillow") from e
    src=Path(source); dst=Path(destination)
    if not src.is_file(): raise FileNotFoundError(src)
    image=Image.open(src).convert("RGB")
    image=ImageEnhance.Brightness(image).enhance(float(brightness))
    image=ImageEnhance.Contrast(image).enhance(float(contrast))
    image=ImageEnhance.Color(image).enhance(float(saturation))
    if float(blur)>0: image=image.filter(ImageFilter.GaussianBlur(float(blur)))
    dst.parent.mkdir(parents=True,exist_ok=True)
    image.save(dst,quality=94)
    return dst


def capture_current_wallpaper(profile_dir=None):
    """Copia o papel de parede ativo do GNOME para o perfil do pendrive."""
    import subprocess, shutil, json, urllib.parse
    from pathlib import Path
    from app.core.security import sha256_file
    profile = Path(profile_dir) if profile_dir else Path(__file__).resolve().parents[2] / "perfil_migracao"
    if not shutil.which("gsettings"):
        raise RuntimeError("gsettings não encontrado; não foi possível ler o papel de parede atual.")
    result = subprocess.run(["gsettings", "get", "org.gnome.desktop.background", "picture-uri"], capture_output=True, text=True, timeout=10)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "Não foi possível consultar o papel de parede.")
    raw = result.stdout.strip()
    import ast
    try:
        uri = ast.literal_eval(raw)
    except Exception:
        uri = raw.strip("'")
    parsed = urllib.parse.urlparse(uri)
    if parsed.scheme != "file":
        raise RuntimeError("O papel atual não é um arquivo local acessível (pode ser um wallpaper dinâmico).")
    raw_path = urllib.parse.unquote(parsed.path)
    # file:///C:/... (Windows) produz "/C:/..."; remove a barra inicial.
    if os.name == "nt" and len(raw_path) > 2 and raw_path[0] == "/" and raw_path[2] == ":":
        raw_path = raw_path[1:]
    source = Path(raw_path).expanduser()
    if not source.is_file():
        raise FileNotFoundError(f"Arquivo do papel de parede não encontrado: {source}")
    dest_dir = profile / "wallpapers"
    dest_dir.mkdir(parents=True, exist_ok=True)
    suffix = source.suffix.lower() or ".img"
    target = dest_dir / ("papel_atual" + suffix)
    shutil.copy2(source, target)
    metadata = {"source_uri": uri, "source_file_name": source.name, "profile_path": str(target.relative_to(profile)),
                "size": target.stat().st_size, "sha256": sha256_file(target)}
    (dest_dir / "wallpaper.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return target, metadata


def restore_profile_wallpaper(profile_dir=None):
    import json
    from pathlib import Path
    from app.core.security import sha256_file
    from app.services.customization import set_wallpaper
    profile = Path(profile_dir) if profile_dir else Path(__file__).resolve().parents[2] / "perfil_migracao"
    metadata_path = profile / "wallpapers" / "wallpaper.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    rel = Path(metadata["profile_path"])
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError("Caminho de papel de parede inválido.")
    source = (profile / rel).resolve()
    if profile.resolve() not in source.parents or not source.is_file() or sha256_file(source) != metadata["sha256"]:
        raise ValueError("A imagem do papel de parede está ausente ou foi alterada.")
    # O wallpaper deve permanecer no pendrive? Copia para pasta estável do usuário.
    destination = Path.home() / ".local" / "share" / "zorin-jarvis" / "wallpapers" / source.name
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not destination.exists():
        shutil.copy2(source, destination)
    return set_wallpaper(destination), destination
