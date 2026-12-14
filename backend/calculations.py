"""Cálculos puros e testáveis (sem I/O). Valores monetários em reais, 2 casas."""
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

def money(value) -> float:
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

def pix_net_amount(gross: float, fee: float) -> float:
    if gross < 0 or fee < 0:
        raise ValueError("valores não podem ser negativos")
    return money(max(0.0, gross - fee))

def qvv_scores(answers: dict) -> dict:
    """QVV (V-RQOL): 10 itens 1-5; físico q1,2,3,6,7,9; socioemocional q4,5,8,10.
    Escore 0-100, maior = melhor qualidade de vida relacionada à voz."""
    def item(i):
        v = float(answers.get(f"q{i}", 1))
        if not 1 <= v <= 5:
            raise ValueError(f"q{i} fora do intervalo 1-5")
        return v
    fisico = sum(item(i) for i in (1, 2, 3, 6, 7, 9))
    socio = sum(item(i) for i in (4, 5, 8, 10))
    total = fisico + socio
    return {
        "fisico": round(100 - ((fisico - 6) / 24) * 100, 2),
        "socio_emocional": round(100 - ((socio - 4) / 16) * 100, 2),
        "total": round(100 - ((total - 10) / 40) * 100, 2),
    }

def evolution(old: Optional[float], new: Optional[float], lower_is_better: bool = True) -> dict:
    if old is None or new is None:
        return {"percentual": "N/A", "status": "neutro"}
    diff = new - old
    pct = (diff / abs(old)) * 100 if old != 0 else 0.0
    if diff == 0:
        status = "estavel"
    elif (diff < 0) == lower_is_better:
        status = "melhora"
    else:
        status = "piora"
    return {"percentual": f"{'+' if diff > 0 else ''}{pct:.1f}%", "status": status}

def age_from_birth_date(birth: Optional[str], today: Optional[date] = None) -> Optional[int]:
    if not birth:
        return None
    try:
        b = date.fromisoformat(str(birth)[:10])
    except ValueError:
        return None
    t = today or date.today()
    years = t.year - b.year - ((t.month, t.day) < (b.month, b.day))
    return years if 0 <= years <= 130 else None

def adherence_pct(days_completed) -> float:
    days = list(days_completed or [])
    if not days:
        return 0.0
    return round(100 * sum(1 for d in days if d) / len(days), 1)
