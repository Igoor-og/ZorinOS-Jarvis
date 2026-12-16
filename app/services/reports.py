import json, datetime
from pathlib import Path
from app.core.paths import app_root
def save_report(data):
    folder=app_root()/"relatorios"; folder.mkdir(exist_ok=True)
    stamp=datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    data={**data,"generated_at":datetime.datetime.now().astimezone().isoformat()}
    jp=folder/f"relatorio_{stamp}.json"; tp=folder/f"relatorio_{stamp}.txt"
    jp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
    lines=["ZORIN J.A.R.V.I.S. — RELATÓRIO", "="*38]
    for k,v in data.items(): lines.append(f"{k}: {v}")
    tp.write_text("\\n".join(lines),encoding="utf-8")
    return jp,tp
