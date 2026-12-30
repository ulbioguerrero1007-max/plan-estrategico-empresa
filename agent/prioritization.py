"""Priorización explicable de observaciones del Director Virtual."""


def puntuar_observacion(item):
    impacto = max(1, min(5, int(item.get("impacto", 1))))
    urgencia = max(1, min(5, int(item.get("urgencia", 1))))
    severidad = {"alta": 3, "media": 2, "baja": 1}.get(
        str(item.get("severidad", "baja")).lower(), 1
    )
    return impacto * 2 + urgencia * 2 + severidad


def priorizar_observaciones(observaciones, limite=3):
    """Ordena por impacto, urgencia y severidad; conserva la puntuación explicable."""
    ordenadas = []
    for item in observaciones or []:
        copia = dict(item)
        copia["prioridad"] = puntuar_observacion(copia)
        ordenadas.append(copia)
    ordenadas.sort(
        key=lambda x: (x["prioridad"], x.get("impacto", 0), x.get("urgencia", 0)),
        reverse=True,
    )
    return ordenadas[:max(0, int(limite))]
