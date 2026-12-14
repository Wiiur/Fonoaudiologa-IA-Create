"""Fonte única de verdade da ficha do paciente (dedup 2026-12-14).

Campos canônicos e suas duplicatas históricas:

- ``birth_date`` é a fonte da idade; ``age`` é derivado na leitura.
  ``age`` gravado em registros antigos só é usado como fallback quando
  não há ``birth_date`` (nunca sobrescreve a idade derivada) e não é
  mais gravado em criações/edições.
- ``responsible`` (objeto) é a fonte do responsável legal;
  ``has_responsible`` é derivado de ``responsible.name`` na leitura e
  não é mais gravado. Um ``has_responsible`` antigo divergente do
  objeto não esconde nem inventa responsável.
- A nota privada canônica vive criptografada em ``private_notes``
  (``/patients/{id}/private-note``). O campo ``notes`` no documento do
  paciente é legado em texto puro: não é mais gravado nem devolvido
  nas respostas de lista/detalhe; continua legível pelo endpoint da
  nota privada quando ainda não existe nota criptografada.
- Aliases legados são dobrados no campo canônico na leitura e na
  escrita (o canônico vence quando preenchido) e não são regravados:
  ``diagnosis`` -> ``otorrhoea_diagnosis``, ``gender`` ->
  ``biological_sex``, ``cpf`` -> ``rg_cpf``.

Nada é apagado do banco: documentos antigos mantêm os campos legados;
``patient_view`` apenas apresenta cada dado uma vez, pelo campo
canônico, e ``normalize_patient_write`` impede gravar a duplicata.
"""
from datetime import date
from typing import Optional

from calculations import age_from_birth_date

LEGACY_ALIASES = {
    "diagnosis": "otorrhoea_diagnosis",
    "gender": "biological_sex",
    "cpf": "rg_cpf",
}

# Derivados na leitura ou guardados em outro lugar: nunca gravar na ficha.
NOT_STORED = ("age", "has_responsible", "notes")

OPTIONAL_TEXT_FIELDS = (
    "photo_url", "birth_date", "rg_cpf", "gender_identity", "email",
    "phone", "address", "profession_vocal_demand", "chief_complaint",
    "otorrhoea_diagnosis", "interests",
)

VALID_STATUS = ("active", "inactive", "discharged")

_SEX_ALIASES = {
    "m": "masculino", "masculino": "masculino", "male": "masculino",
    "homem": "masculino",
    "f": "feminino", "feminino": "feminino", "female": "feminino",
    "mulher": "feminino",
}


def _clean(value):
    """Texto aparado; vazio/ausente vira None (um só 'sem dado')."""
    if isinstance(value, str):
        return value.strip() or None
    return value


def normalize_biological_sex(value) -> Optional[str]:
    if not value:
        return None
    return _SEX_ALIASES.get(str(value).strip().lower())


def normalize_responsible(responsible) -> Optional[dict]:
    if not isinstance(responsible, dict):
        return None
    cleaned = {k: _clean(responsible.get(k))
               for k in ("name", "relationship", "cpf")}
    return cleaned if any(cleaned.values()) else None


def derived_age(doc: dict, today: Optional[date] = None) -> Optional[int]:
    """Idade de ``birth_date``; ``age`` legado só sem data de nascimento."""
    age = age_from_birth_date(doc.get("birth_date"), today)
    if age is not None:
        return age
    legacy = doc.get("age")
    try:
        legacy = int(legacy) if legacy is not None else None
    except (TypeError, ValueError):
        return None
    return legacy if legacy is not None and 0 <= legacy <= 130 else None


def _fold_aliases(data: dict) -> None:
    for alias, canonical in LEGACY_ALIASES.items():
        legacy_value = data.pop(alias, None)
        if not _clean(data.get(canonical)) and _clean(legacy_value):
            data[canonical] = legacy_value


def normalize_patient_write(payload: dict) -> dict:
    """Payload de criação/edição -> só campos canônicos graváveis.

    Levanta ValueError para valores inválidos de campos conhecidos.
    Campos desconhecidos (ex.: ``goals``, de outro fluxo) passam
    intactos; duplicatas conhecidas são descartadas, não gravadas.
    """
    data = dict(payload or {})
    _fold_aliases(data)
    for field in NOT_STORED:
        data.pop(field, None)

    if "name" in data:
        data["name"] = _clean(data["name"])
        if not data["name"]:
            raise ValueError("name não pode ser vazio")
    for field in OPTIONAL_TEXT_FIELDS:
        if field in data:
            data[field] = _clean(data[field])
    if data.get("birth_date") and age_from_birth_date(data["birth_date"]) is None:
        raise ValueError("birth_date inválida (esperado AAAA-MM-DD)")
    if "biological_sex" in data:
        sex = normalize_biological_sex(data["biological_sex"])
        if data["biological_sex"] and sex is None:
            raise ValueError("biological_sex deve ser 'masculino' ou 'feminino'")
        data["biological_sex"] = sex
    if "responsible" in data:
        data["responsible"] = normalize_responsible(data["responsible"])
    if "status" in data and data["status"] not in VALID_STATUS:
        raise ValueError(f"status deve ser um de {VALID_STATUS}")
    return data


def patient_view(doc: dict, today: Optional[date] = None) -> dict:
    """Documento gravado (novo ou legado) -> ficha com cada dado uma vez."""
    view = dict(doc or {})
    view.pop("_id", None)
    # Nota legada em texto puro não sai na ficha; ver /private-note.
    view.pop("notes", None)
    _fold_aliases(view)
    for field in OPTIONAL_TEXT_FIELDS:
        if field in view:
            view[field] = _clean(view[field])
    view["biological_sex"] = normalize_biological_sex(
        view.get("biological_sex"))
    view["responsible"] = normalize_responsible(view.get("responsible"))
    view["has_responsible"] = bool(
        view["responsible"] and view["responsible"].get("name"))
    view["age"] = derived_age(view, today)
    return view
