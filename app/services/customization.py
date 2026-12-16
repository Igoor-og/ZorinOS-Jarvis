import subprocess, shutil
def set_dark_mode(enabled=True):
    if not shutil.which("gsettings"): return False,"gsettings não encontrado."
    value="prefer-dark" if enabled else "default"
    p=subprocess.run(["gsettings","set","org.gnome.desktop.interface","color-scheme",value],capture_output=True,text=True)
    return p.returncode==0,p.stderr.strip() or "Tema escuro atualizado."
def set_wallpaper(path, style="zoom"):
    import shutil
    if not shutil.which("gsettings"): return False,"gsettings não encontrado."
    from pathlib import Path
    p=Path(path).resolve()
    if not p.is_file(): return False,"Imagem não encontrada."
    uri=p.as_uri()
    r=subprocess.run(["gsettings","set","org.gnome.desktop.background","picture-uri",uri],capture_output=True,text=True)
    r2=subprocess.run(["gsettings","set","org.gnome.desktop.background","picture-uri-dark",uri],capture_output=True,text=True)
    # Em versões do GNOME sem picture-uri-dark, a configuração principal ainda pode funcionar.
    verify=subprocess.run(["gsettings","get","org.gnome.desktop.background","picture-uri"],capture_output=True,text=True)
    ok=r.returncode==0 and verify.returncode==0 and uri in verify.stdout
    details="\n".join(x for x in (r.stderr.strip(),r2.stderr.strip()) if x)
    return ok,details or ("Papel de parede aplicado e verificado." if ok else "O GNOME não confirmou a alteração do papel de parede.")
def current_theme():
    if not shutil.which("gsettings"): return "Indisponível"
    p=subprocess.run(["gsettings","get","org.gnome.desktop.interface","color-scheme"],capture_output=True,text=True)
    return p.stdout.strip() if p.returncode==0 else "Desconhecido"
