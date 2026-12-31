"""Aprendizaje operativo determinista a partir del seguimiento declarado del Director."""

ESTADOS_VALIDOS = {"pendiente", "en_revision", "atendida", "descartada"}


def construir_perfil_aprendizaje(historial):
    """Resume patrones históricos sin confundir estados declarados con resultados verificados."""
    registros = [
        item for item in (historial or [])
        if isinstance(item, dict) and item.get("estado") in ESTADOS_VALIDOS
    ]
    conteos = {estado: 0 for estado in ESTADOS_VALIDOS}
    por_hallazgo = {}
    for item in registros:
        estado = item["estado"]
        conteos[estado] += 1
        codigo = str(item.get("hallazgo_id") or "").strip()
        huella = str(item.get("huella") or "").strip()
        if codigo and huella:
            por_hallazgo.setdefault(codigo, set()).add(huella)

    recurrentes = sorted(
        codigo for codigo, huellas in por_hallazgo.items() if len(huellas) > 1
    )
    activos_declarados = conteos["pendiente"] + conteos["en_revision"] + conteos["atendida"]
    tasa_atencion = (
        round(conteos["atendida"] / activos_declarados * 100, 1)
        if activos_declarados else None
    )
    return {
        "registros_analizados": len(registros),
        "estados_declarados": conteos,
        "tasa_atencion_declarada_pct": tasa_atencion,
        "reincidencias_detectadas": len(recurrentes),
        "hallazgos_recurrentes": recurrentes[:10],
        "muestra_suficiente": len(registros) >= 5,
        "nota_metodologica": (
            "Los estados son declaraciones de seguimiento del usuario, no evidencia "
            "independiente de que una acción se haya ejecutado o haya producido resultados."
        ),
    }


def enriquecer_recomendaciones(recomendaciones, historial):
    """Añade contexto de recurrencia; nunca sustituye la prioridad basada en evidencia actual."""
    por_hallazgo = {}
    for item in historial or []:
        if not isinstance(item, dict):
            continue
        codigo = str(item.get("hallazgo_id") or "").strip()
        huella = str(item.get("huella") or "").strip()
        if codigo and huella:
            por_hallazgo.setdefault(codigo, {})[huella] = item

    enriquecidas = []
    for recomendacion in recomendaciones or []:
        if not isinstance(recomendacion, dict):
            continue
        copia = dict(recomendacion)
        codigo = str(copia.get("id") or "").strip()
        registros = list(por_hallazgo.get(codigo, {}).values())
        copia["apariciones_historicas"] = len(registros)
        copia["patron_recurrente"] = len(registros) > 1
        copia["estados_previos_declarados"] = sorted({
            item.get("estado") for item in registros
            if item.get("estado") in ESTADOS_VALIDOS
        })
        if copia["patron_recurrente"]:
            copia["contexto_historico"] = (
                f"Este tipo de hallazgo aparece en {len(registros)} registros de evidencia "
                "histórica. Verifica qué cambió antes de proponer la misma acción."
            )
        enriquecidas.append(copia)
    return enriquecidas
