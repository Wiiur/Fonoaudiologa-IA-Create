"""Cadeia de IAs gratuitas do Copiloto — blindada e fail-closed.

Ordem (COPILOT_AI_PROVIDERS, padrão): gemini, openrouter, groq, cerebras.
Um provedor SÓ é chamado se TODAS as travas passarem:
1. COPILOT_EXTERNAL_AI_ENABLED=true (opt-in do operador pós-validação LGPD);
2. provedor listado em COPILOT_APPROVED_PROVIDERS (DPA/subprocessador/
   transferência internacional validados POR provedor — fallback silencioso
   para subprocessador não aprovado é proibido);
3. chave presente no ambiente (nunca no código/chat).
Modelos gratuitos por padrão; OpenRouter exige sufixo ':free' (senão o
provedor é ignorado — nada de cobrança surpresa). Resposta é coletada
inteira e passa por check_output antes de chegar ao usuário; saída fora
do escopo é descartada e tenta o próximo provedor. Se todos falharem,
retorna None e quem chama usa fallback local determinístico.
Logs: só provedor/modelo/erro resumido — nunca prompt/resposta.
"""
import asyncio
import os

import httpx

from copilot_guardrails import check_output, external_ai_enabled

_PROVIDERS = {
    "gemini": {
        "key_env": "GEMINI_API_KEY",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "model_env": "GEMINI_MODEL", "default_model": "gemini-2.0-flash",
    },
    "openrouter": {
        "key_env": "OPENROUTER_API_KEY",
        "base_url": "https://openrouter.ai/api/v1",
        "model_env": "OPENROUTER_MODEL",
        "default_model": "meta-llama/llama-3.3-70b-instruct:free",
        "require_free_suffix": True,
    },
    "groq": {
        "key_env": "GROQ_API_KEY",
        "base_url": "https://api.groq.com/openai/v1",
        "model_env": "GROQ_MODEL", "default_model": "llama-3.3-70b-versatile",
    },
    "cerebras": {
        "key_env": "CEREBRAS_API_KEY",
        "base_url": "https://api.cerebras.ai/v1",
        "model_env": "CEREBRAS_MODEL", "default_model": "llama-3.3-70b",
    },
}
_DEFAULT_ORDER = "gemini,openrouter,groq,cerebras"
_TIMEOUT = 25.0


def _csv_env(name, default=""):
    return [p.strip().lower() for p in os.getenv(name, default).split(",") if p.strip()]


def provider_chain():
    """Provedores utilizáveis agora (todas as travas). [] = fail-closed."""
    if not external_ai_enabled():
        return []
    approved = set(_csv_env("COPILOT_APPROVED_PROVIDERS"))
    chain = []
    for name in _csv_env("COPILOT_AI_PROVIDERS", _DEFAULT_ORDER):
        cfg = _PROVIDERS.get(name)
        if not cfg or name not in approved:
            continue
        key = os.getenv(cfg["key_env"], "").strip()
        if not key:
            continue
        model = os.getenv(cfg["model_env"], cfg["default_model"]).strip()
        if cfg.get("require_free_suffix") and not model.endswith(":free"):
            continue
        chain.append({"name": name, "api_key": key,
                      "base_url": cfg["base_url"], "model": model})
    return chain


async def _call(provider, system, user):
    async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
        resp = await client.post(
            f"{provider['base_url']}/chat/completions",
            headers={"Authorization": f"Bearer {provider['api_key']}",
                     "Content-Type": "application/json"},
            json={"model": provider["model"], "temperature": 0.2,
                  "messages": [{"role": "system", "content": system},
                               {"role": "user", "content": user}]})
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
    if not isinstance(content, str) or not content.strip():
        raise ValueError("resposta vazia")
    return content.strip()


async def ai_complete(system, user):
    """(texto, provedor, modelo) do primeiro provedor aprovado que
    responder dentro do escopo; None se nenhum (fallback local)."""
    for provider in provider_chain():
        try:
            text = await asyncio.wait_for(
                _call(provider, system, user), timeout=_TIMEOUT + 5)
        except Exception as exc:  # timeout/HTTP/JSON: próximo provedor
            print(f"ai_provider {provider['name']} falhou: {type(exc).__name__}")
            continue
        if not check_output(text)["allowed"]:
            print(f"ai_provider {provider['name']} saída fora do escopo, descartada")
            continue
        return text, provider["name"], provider["model"]
    return None
