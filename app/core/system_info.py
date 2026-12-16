import os, platform, shutil, subprocess
from pathlib import Path
def _read_os_release():
    data={}
    try:
        for line in Path("/etc/os-release").read_text().splitlines():
            if "=" in line:
                k,v=line.split("=",1); data[k]=v.strip().strip('"')
    except OSError: pass
    return data
def _cmd(args):
    try:
        p=subprocess.run(args,capture_output=True,text=True,timeout=5)
        return p.stdout.strip() if p.returncode==0 else ""
    except Exception: return ""
def inspect_system():
    rel=_read_os_release()
    usage=shutil.disk_usage(Path.home())
    mount=""
    try:
        # Prefer the removable mount containing this application, if any.
        here=Path(__file__).resolve()
        for part in here.parents:
            if part.exists() and str(part).startswith("/media/"):
                mount=str(part); break
    except Exception: pass
    return {
      "distribution":rel.get("PRETTY_NAME",platform.system()),
      "id":rel.get("ID","unknown"),
      "version":rel.get("VERSION_ID","unknown"),
      "architecture":platform.machine(),
      "hostname":platform.node(),
      "user":os.environ.get("USER") or os.environ.get("USERNAME","unknown"),
      "free_bytes":usage.free,
      "free_gb":round(usage.free/(1024**3),1),
      "usb_path":mount or "Não identificado automaticamente",
      "desktop":os.environ.get("XDG_CURRENT_DESKTOP","unknown"),
      "session":os.environ.get("XDG_SESSION_TYPE","unknown"),
      "python":platform.python_version(),
      "tkinter":True
    }
