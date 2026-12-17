"""Assistente de IA para montagem do catálogo do J.A.R.V.I.S. 4.1.

Duas modalidades:
  A) Prompt pronto: o usuário copia o texto e cola em qualquer IA generativa,
     depois importa o JSON produzido.
  B) Integração direta opcional com API compatível com OpenAI.

SEGURANÇA: a IA nunca executa comandos. O fluxo é sempre
solicitação -> sugestão -> validação -> revisão -> aprovação -> importação.
A resposta é tratada como dado passivo e validada campo a campo.
"""
import json
import urllib.error
import urllib.request

from app.services import ai_config, catalog

MAX_APPS_PER_RESPONSE = 100

PROMPT_TEMPLATE = """Você é um assistente de configuração do Zorin J.A.R.V.I.S. 4.1 (Zorin OS / Ubuntu).
Sua tarefa: transformar a lista de aplicativos abaixo em um JSON compatível com o catálogo do J.A.R.V.I.S.

REGRAS OBRIGATÓRIAS:
1. Retorne SOMENTE um objeto JSON válido, sem texto antes ou depois, sem markdown.
2. Não invente comandos de terminal, scripts, pacotes ou identificadores. Se não tiver certeza, use method="assisted" e explique em install_note.
3. Priorize fontes oficiais e repositórios confiáveis. Toda URL deve começar com https://.
4. Nunca inclua campos de comando, execução, script ou shell.
5. Identifique compatibilidade com Zorin OS e Ubuntu e dependências conhecidas.

ESQUEMA (um objeto por aplicativo):
{
  "applications": [
    {
      "id": "slug-minusculas-com-hifen",
      "name": "Nome oficial",
      "category": "Categoria",
      "method": "apt | apt_repo | flatpak | snap | appimage | assisted",
      "description": "Descrição curta",
      "package": "nome-do-pacote (somente para apt/apt_repo)",
      "flatpak_id": "org.exemplo.App (somente para flatpak)",
      "snap_id": "nome (somente para snap)",
      "download_url": "https://... (somente para appimage)",
      "github_latest": "https://api.github.com/repos/.../releases/latest (alternativa para appimage)",
      "download_page": "https://... (página oficial, opcional)",
      "install_note": "observações de instalação",
      "source_url": "https://... (página oficial do projeto)",
      "dependencies": ["identificador"],
      "compatibility": "Zorin OS 17 / Ubuntu 22.04 x86_64",
      "notes": "observações gerais"
    }
  ]
}

APLICATIVOS DESEJADOS:
{user_request}
"""


def build_prompt(user_request):
    """Monta o prompt pronto para copiar."""
    request = str(user_request or "").strip()
    if not request:
        request = "(descreva aqui os aplicativos desejados)"
    return PROMPT_TEMPLATE.replace("{user_request}", request)


def extract_json(text):
    """Extrai um objeto/lista JSON de uma resposta, removendo cercas markdown."""
    raw = str(text or "").strip()
    if raw.startswith("```"):
        raw = raw.split("```", 2)[1] if raw.count("```") >= 2 else raw.lstrip("`")
        if raw.lower().startswith("json\n"):
            raw = raw.split("\n", 1)[1]
    starts = [i for i in (raw.find("{"), raw.find("[")) if i >= 0]
    if not starts:
        raise ValueError("A resposta da IA não continha JSON.")
    start = min(starts)
    end_candidates = [i for i in (raw.rfind("}"), raw.rfind("]")) if i > start]
    if not end_candidates:
        raise ValueError("JSON incompleto na resposta da IA.")
    return json.loads(raw[start:max(end_candidates) + 1])


def validate_ai_response(payload):
    """Valida a resposta da IA como dados passivos.

    Retorna ``{"accepted": [...], "rejected": [...], "warnings": [...]}``.
    Nenhum campo de comando é aceito (catalog.validate_app barra isso).
    """
    if isinstance(payload, dict):
        apps = payload.get("applications")
    elif isinstance(payload, list):
        apps = payload
    else:
        raise ValueError("Formato de resposta inválido: esperado objeto com 'applications' ou lista.")
    if not isinstance(apps, list):
        raise ValueError("O campo 'applications' deve ser uma lista.")
    if len(apps) > MAX_APPS_PER_RESPONSE:
        raise ValueError(f"Limite de {MAX_APPS_PER_RESPONSE} aplicativos por resposta excedido.")

    accepted, rejected, warnings = [], [], []
    for index, raw in enumerate(apps, 1):
        label = raw.get("id") or raw.get("name") or f"item {index}"
        try:
            clean = catalog.validate_app(raw)
            if clean.get("method") == "assisted" and not clean.get("install_note"):
                warnings.append(f"{label}: modo assistido sem observações de instalação.")
            if not clean.get("source_url") and not clean.get("download_page"):
                warnings.append(f"{label}: sem página oficial informada (verifique a fonte antes de instalar).")
            accepted.append(clean)
        except ValueError as exc:
            rejected.append({"item": label, "reason": str(exc)})
    return {"accepted": accepted, "rejected": rejected, "warnings": warnings}


def validate_response_text(text):
    """Atalho: extrai JSON de texto e valida."""
    return validate_ai_response(extract_json(text))


def ask_ai(user_request, config=None):
    """Chama uma API compatível com OpenAI e devolve sugestões validadas.

    A chave nunca aparece em exceções; mensagens são redigidas via ai_config.redact.
    """
    config = config or ai_config.load_config()
    if not config.get("api_key"):
        raise RuntimeError("Integração direta não configurada. Use o modo prompt ou configure endpoint/modelo/chave.")
    endpoint = config.get("endpoint")
    if not ai_config.validate_endpoint(endpoint):
        raise ValueError("Endpoint inválido.")

    prompt = build_prompt(user_request)
    body = json.dumps({
        "model": config.get("model") or "gpt-4o-mini",
        "messages": [
            {"role": "system", "content": "Você retorna somente JSON válido e seguro, sem comandos."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
    }).encode("utf-8")
    request = urllib.request.Request(
        endpoint,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + str(config["api_key"]),
            "User-Agent": "Zorin-JARVIS/4.1",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            raw = response.read(8 * 1024 * 1024).decode("utf-8", errors="replace")
        data = json.loads(raw)
        content = data["choices"][0]["message"]["content"]
    except (urllib.error.URLError, OSError, ValueError, KeyError, IndexError) as exc:
        raise RuntimeError(ai_config.redact(
            f"Falha na comunicação com a API: {exc}", config.get("api_key"))) from None
    return validate_response_text(content)
