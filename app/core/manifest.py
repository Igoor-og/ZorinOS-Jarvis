import json, datetime
from pathlib import Path
from .security import sha256_file
MANIFEST="manifest.json"
def write_manifest(profile_dir, records, source_info):
    doc={"format":1,"created_at":datetime.datetime.now().astimezone().isoformat(),
         "source":source_info,"records":records}
    path=Path(profile_dir)/MANIFEST
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding="utf-8")
    return path
def load_manifest(profile_dir):
    p=Path(profile_dir)/MANIFEST
    data=json.loads(p.read_text(encoding="utf-8"))
    if data.get("format") != 1 or not isinstance(data.get("records"),list):
        raise ValueError("Manifesto inválido ou versão não suportada.")
    return data
