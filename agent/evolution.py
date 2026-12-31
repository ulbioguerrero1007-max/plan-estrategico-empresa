"""Agregaciones transparentes para la vista de inteligencia evolutiva."""

from datetime import datetime, timezone

ESTADOS = ("pendiente", "en_revision", "atendida", "descartada")


def _fecha(valor):
    if not valor:
        return None
    try:
        fecha = datetime.fromisoformat(str(valor).replace("Z", "+00:00"))
        if fecha.tzinfo is None:
            fecha = fecha.replace(tzinfo=timezone.utc)
        return fecha.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def resumir_evolucion(historial):
    """Resume registros de evidencia, estados declarados y recurrencias por hallazgo."""
    registros = [
        dict(item) for item in (historial or [])
        if isinstance(item, dict) and item.get("estado") in ESTADOS
    ]
    estados = {estado: 0 for estado in ESTADOS}
    por_hallazgo = {}
    por_mes = {}

    for item in registros:
        estados[item["estado"]] += 1
        codigo = str(item.get("hallazgo_id") or "").strip()
        huella = str(item.get("huella") or "").strip()
        if codigo and huella:
            grupo = por_hallazgo.setdefault(codigo, {
                "hallazgo_id": codigo,
                "titulo": str(item.get("titulo") or codigo),
                "modulo": str(item.get("modulo") or "Sin módulo"),
                "severidad": str(item.get("severidad") or "No especificada"),
                "huellas": set(),
                "ultima_deteccion": None,
                "estados": set(),
            })
            grupo["huellas"].add(huella)
            grupo["estados"].add(item["estado"])
            fecha = _fecha(item.get("ultima_deteccion") or item.get("primera_deteccion"))
            if fecha and (grupo["ultima_deteccion"] is None or fecha > grupo["ultima_deteccion"]):
                grupo["ultima_deteccion"] = fecha

        fecha_inicial = _fecha(item.get("primera_deteccion"))
        if fecha_inicial:
            mes = fecha_inicial.strftime("%Y-%m")
            por_mes[mes] = por_mes.get(mes, 0) + 1

    recurrentes = []
    for grupo in por_hallazgo.values():
        if len(grupo["huellas"]) > 1:
            recurrentes.append({
                "hallazgo_id": grupo["hallazgo_id"],
                "titulo": grupo["titulo"],
                "modulo": grupo["modulo"],
                "severidad": grupo["severidad"],
                "evidencias_distintas": len(grupo["huellas"]),
                "estados_declarados": sorted(grupo["estados"]),
                "ultima_deteccion": (
                    grupo["ultima_deteccion"].isoformat()
                    if grupo["ultima_deteccion"] else None
                ),
            })
    recurrentes.sort(
        key=lambda item: (item["evidencias_distintas"], item["ultima_deteccion"] or ""),
        reverse=True,
    )

    activos = estados["pendiente"] + estados["en_revision"] + estados["atendida"]
    return {
        "total_registros": len(registros),
        "estados": estados,
        "hallazgos_distintos": len(por_hallazgo),
        "reincidencias": len(recurrentes),
        "recurrentes": recurrentes,
        "evidencias_por_mes": [
            {"mes": mes, "registros": por_mes[mes]} for mes in sorted(por_mes)
        ],
        "tasa_atencion_declarada_pct": (
            round(estados["atendida"] / activos * 100, 1) if activos else None
        ),
        "muestra_suficiente": len(registros) >= 5,
    }
