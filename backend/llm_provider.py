"""Seam de LLM para relatórios (correção de texto e rascunho do prontuário).

Configuração por variáveis de ambiente (lidas a cada chamada, para testes e
rotação de chave sem reiniciar o processo):

- ``LLM_API_KEY``      chave do provedor. Fallbacks: ``OPENROUTER_API_KEY``
                       e ``GEMINI_API_KEY`` (já existentes no core/.env).
- ``LLM_BASE_URL``     base OpenAI-compatível. Padrão:
                       ``https://openrouter.ai/api/v1``; se a chave vier de
                       ``GEMINI_API_KEY`` e a base não for definida, usa o
                       endpoint OpenAI-compatível do Gemini.
- ``LLM_MODEL``        modelo. Padrão conforme o provedor
                       (``openai/gpt-4o-mini`` no OpenRouter,
                       ``gemini-2.0-flash`` no Gemini).

Sem chave — ou se a chamada falhar / devolver algo inválido — as funções
retornam ``None`` e quem chama usa o motor local (text_correction.py /
modelo estruturado), rotulando o motor honestamente. Nada aqui simula IA.
"""
import hashlib
import json
import os
import re
from typing import List, Optional, Tuple

import httpx

_OPENROUTER_BASE = "https://openrouter.ai/api/v1"
_GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta/openai"
_TIMEOUT_SECONDS = 60.0
_CATEGORIES = {"espacamento", "pontuacao", "capitalizacao", "ortografia",
               "gramatica", "reescrita"}


def llm_config() -> Optional[dict]:
    """Config efetiva do LLM ou None. Fail-closed LGPD: sem
    COPILOT_EXTERNAL_AI_ENABLED=true + provedor aprovado em
    COPILOT_APPROVED_PROVIDERS, nenhum texto sai (fallback local)."""
    from copilot_guardrails import external_ai_enabled
    if not external_ai_enabled():
        return None
    approved = {x.strip().lower() for x in os.getenv("COPILOT_APPROVED_PROVIDERS","").split(",") if x.strip()}
    key = os.getenv("LLM_API_KEY") or os.getenv("OPENROUTER_API_KEY")
    source = "openrouter" if key else None
    if not key:
        key = os.getenv("GEMINI_API_KEY")
        source = "gemini" if key else None
    if not key or source not in approved:
        return None
    base_url = (os.getenv("LLM_BASE_URL") or "").rstrip("/")
    if not base_url:
        base_url = _GEMINI_BASE if source == "gemini" else _OPENROUTER_BASE
    model = os.getenv("LLM_MODEL") or (
        "gemini-2.0-flash" if source == "gemini" else "meta-llama/llama-3.3-70b-instruct:free")
    if source == "openrouter" and not model.endswith(":free"):
        return None
    return {"api_key": key, "base_url": base_url, "model": model,
            "source": source}


def llm_available() -> bool:
    return llm_config() is not None


async def _chat_json(system: str, user: str, temperature: float = 0.0) -> Optional[dict]:
    """Uma chamada chat-completions pedindo JSON estrito; None em falha."""
    config = llm_config()
    if not config:
        return None
    payload = {
        "model": config["model"],
        "temperature": temperature,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "response_format": {"type": "json_object"},
    }
    headers = {"Authorization": f"Bearer {config['api_key']}",
               "Content-Type": "application/json"}
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT_SECONDS) as client:
            response = await client.post(
                f"{config['base_url']}/chat/completions",
                json=payload, headers=headers)
            if response.status_code == 400:
                # Alguns modelos/provedores recusam response_format.
                payload.pop("response_format", None)
                response = await client.post(
                    f"{config['base_url']}/chat/completions",
                    json=payload, headers=headers)
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
    except Exception:
        return None
    if not isinstance(content, str):
        return None
    content = content.strip()
    content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content)
    try:
        parsed = json.loads(content)
    except (ValueError, TypeError):
        return None
    return parsed if isinstance(parsed, dict) else None


def validate_suggestions(text: str, raw: object, mode: str) -> List[dict]:
    """Valida sugestões vindas do LLM contra o texto puro.

    Só sobrevivem itens cujo ``original`` existe literalmente no texto
    (offsets conferidos ou relocalizados), sem sobreposição, sem alterar
    números. O resto é descartado — nunca "consertado" na marra.
    """
    if not isinstance(raw, list):
        return []
    accepted: List[dict] = []
    occupied: List[Tuple[int, int]] = []
    for item in raw[:200]:
        if not isinstance(item, dict):
            continue
        original = item.get("original")
        suggestion = item.get("suggestion")
        if not isinstance(original, str) or not original:
            continue
        if not isinstance(suggestion, str) or suggestion == original:
            continue
        # Nunca alterar números/nomes: dígitos do trecho são intocáveis.
        if re.findall(r"\d+", original) != re.findall(r"\d+", suggestion):
            continue
        start, end = item.get("start"), item.get("end")
        if not (isinstance(start, int) and isinstance(end, int)
                and 0 <= start < end <= len(text)
                and text[start:end] == original):
            # Relocaliza: primeira ocorrência livre do trecho original.
            start = end = None
            pos = text.find(original)
            while pos != -1:
                if not any(pos < e and s < pos + len(original)
                           for s, e in occupied):
                    start, end = pos, pos + len(original)
                    break
                pos = text.find(original, pos + 1)
            if start is None:
                continue
        if any(start < e and s < end for s, e in occupied):
            continue
        category = item.get("category")
        if category not in _CATEGORIES:
            category = "reescrita" if mode == "reescrita" else "ortografia"
        if mode == "ortografia" and category == "reescrita":
            continue  # modo ortografia não reformula
        reason = item.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            reason = "Correção sugerida pelo modelo de linguagem."
        occupied.append((start, end))
        accepted.append({
            "id": hashlib.sha1(
                f"{start}:{original}:{suggestion}".encode("utf-8")
            ).hexdigest()[:16],
            "start": start, "end": end, "original": original,
            "suggestion": suggestion, "category": category,
            "reason": reason.strip(),
        })
    accepted.sort(key=lambda s: s["start"])
    return accepted


_CORRECT_SYSTEM = (
    "Você é um revisor de texto clínico em português brasileiro para "
    "relatórios de fonoaudiologia. Responda SOMENTE com JSON válido no "
    "formato {\"suggestions\": [{\"start\": int, \"end\": int, "
    "\"original\": str, \"suggestion\": str, \"category\": str, "
    "\"reason\": str}]}. Offsets são índices de caracteres (base 0) sobre o "
    "texto puro recebido e text[start:end] deve ser exatamente 'original'. "
    "Categorias permitidas: espacamento, pontuacao, capitalizacao, "
    "ortografia, gramatica, reescrita. Nunca altere números, datas, nomes "
    "próprios, diagnósticos ou o sentido clínico. Se não houver correções, "
    "retorne {\"suggestions\": []}."
)


async def llm_suggest_corrections(
        text: str, mode: str) -> Optional[Tuple[List[dict], str]]:
    """Sugestões via LLM ou None (sem chave/falha) para fallback local."""
    config = llm_config()
    if not config:
        return None
    if mode == "reescrita":
        instruction = (
            "Modo REESCRITA: corrija ortografia, acentuação, pontuação, "
            "espaçamento e capitalização E proponha melhorias de redação "
            "(redundâncias, registro informal -> formal clínico, construções "
            "prolixas), com category='reescrita' nas reformulações.")
    else:
        instruction = (
            "Modo ORTOGRAFIA: corrija apenas ortografia, acentuação, "
            "pontuação, espaçamento, capitalização e gramática. NÃO "
            "reformule frases nem troque palavras por sinônimos.")
    parsed = await _chat_json(
        _CORRECT_SYSTEM, f"{instruction}\n\nTexto:\n{text}", temperature=0.0)
    if parsed is None:
        return None
    return validate_suggestions(text, parsed.get("suggestions"), mode), \
        config["model"]


_DRAFT_SYSTEM = (
    "Você redige um RASCUNHO de relatório fonoaudiológico em português "
    "brasileiro a partir EXCLUSIVAMENTE dos dados estruturados do prontuário "
    "fornecidos em JSON. Regras rígidas: (1) não invente nenhum dado, "
    "diagnóstico, resultado, data ou conduta que não esteja nos dados; "
    "(2) onde faltar informação, escreva um marcador literal no formato "
    "[preencher: descrição do que falta]; (3) a seção de conclusão/conduta "
    "deve ser apenas o marcador [preencher: conclusão e conduta do(a) "
    "fonoaudiólogo(a)] — a decisão clínica é do profissional; "
    "(4) responda SOMENTE com JSON válido {\"title\": str, "
    "\"content_html\": str}, com HTML simples (h2, h3, p, ul, li, strong, "
    "em), sem scripts, sem estilos inline além de text-align."
)


async def llm_draft_report(
        record_data: dict, report_format: str,
        instructions: Optional[str] = None) -> Optional[Tuple[str, str, str]]:
    """(title, content_html, model) via LLM ou None para fallback local."""
    config = llm_config()
    if not config:
        return None
    user = (
        f"Formato do relatório: {report_format}\n"
        + (f"Instruções do profissional: {instructions}\n" if instructions else "")
        + "\nDados estruturados do prontuário (JSON):\n"
        + json.dumps(record_data, ensure_ascii=False, default=str))
    parsed = await _chat_json(_DRAFT_SYSTEM, user, temperature=0.3)
    if not parsed:
        return None
    title = parsed.get("title")
    content_html = parsed.get("content_html")
    if not isinstance(title, str) or not title.strip():
        return None
    if not isinstance(content_html, str) or not content_html.strip():
        return None
    return title.strip(), content_html, config["model"]
