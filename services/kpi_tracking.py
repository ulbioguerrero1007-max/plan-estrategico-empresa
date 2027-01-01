"""Reglas deterministas para evaluar el estado de indicadores del CMI."""
from math import isfinite


def parse_numero_cmi(value):
    """Convierte umbrales escritos como texto a número; devuelve None si están vacíos."""
    if value is None or value == "":
        return None
    try:
        number = float(value)
        return number if isfinite(number) else None
    except (TypeError, ValueError):
        pass

    text = str(value).strip().replace("$", "").replace("%", "").replace(" ", "")
    if not text:
        return None
    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "," in text:
        before, after = text.rsplit(",", 1)
        if len(after) <= 2:
            text = before + "." + after
        else:
            text = before + after
    try:
        number = float(text)
    except (TypeError, ValueError):
        return None
    return number if isfinite(number) else None


def clasificar_kpi(valor_actual, limite_inferior, limite_control, limite_superior, sentido):
    """
    Clasifica el KPI por umbrales configurados, no por opinión del modelo.

    Mayor es mejor: < LC rojo; LC..LS amarillo; >= LS verde.
    Menor es mejor: > LS rojo; LC<valor<=LS amarillo; <= LC verde.
    LI se conserva como piso de referencia y valida el orden LI <= LC <= LS.
    """
    try:
        actual, li, lc, ls = (
            float(valor_actual), float(limite_inferior),
            float(limite_control), float(limite_superior)
        )
    except (TypeError, ValueError) as exc:
        raise ValueError("El valor actual y los tres límites deben ser numéricos.") from exc
    if not all(isfinite(value) for value in (actual, li, lc, ls)):
        raise ValueError("El valor actual y los tres límites deben ser finitos.")
    if not li <= lc <= ls:
        raise ValueError("Los límites deben cumplir LI ≤ LC ≤ LS.")
    if sentido == "mayor_es_mejor":
        estado = "rojo" if actual < lc else "amarillo" if actual < ls else "verde"
    elif sentido == "menor_es_mejor":
        estado = "rojo" if actual > ls else "amarillo" if actual > lc else "verde"
    else:
        raise ValueError("El sentido debe ser mayor_es_mejor o menor_es_mejor.")
    return {
        "estado": estado,
        "etiqueta": {"rojo": "Crítico", "amarillo": "Atención", "verde": "En meta"}[estado],
        "valor_actual": actual,
    }
