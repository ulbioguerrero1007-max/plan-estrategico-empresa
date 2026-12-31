"""Diagnóstico ejecutivo determinista del estado del plan estratégico."""

from agent.observations import detectar_observaciones
from agent.prioritization import priorizar_observaciones
from agent.recommendation_engine import generar_recomendaciones


def construir_diagnostico_ejecutivo(context, avance=None):
    """Resume señales, prioridades y límites de evidencia sin inventar métricas."""
    context = context or {}
    tables = context.get("datos_pantalla") or {}
    findings = detectar_observaciones(context)
    ranked = priorizar_observaciones(findings, limite=10, page_key=context.get("page_key"))
    recommendations = generar_recomendaciones(ranked, limite=3)

    available = []
    limited = []
    unavailable = []
    total_records = 0
    for name, data in tables.items():
        if not isinstance(data, dict):
            continue
        if data.get("disponibilidad") == "no disponible":
            unavailable.append(name)
            continue
        count = data.get("registros")
        if isinstance(count, int):
            available.append(name)
            total_records += count
            if data.get("muestra_limitada"):
                limited.append(name)

    high = sum(1 for item in findings if item.get("severidad") == "alta")
    medium = sum(1 for item in findings if item.get("severidad") == "media")
    if high:
        status = "Requiere atención prioritaria"
    elif findings:
        status = "Requiere seguimiento"
    elif unavailable or limited:
        status = "Información parcial: diagnóstico provisional"
    else:
        status = "Sin brechas detectadas en los datos revisados"

    if findings:
        headline = f"{status}. Se detectaron {len(findings)} hallazgos: {high} de prioridad alta y {medium} de prioridad media."
    elif available:
        headline = f"{status}. Se revisaron {len(available)} conjuntos de datos con {total_records} registros."
    else:
        headline = "Aún no hay información suficiente para emitir un diagnóstico ejecutivo."

    lines = [f"DIAGNÓSTICO EJECUTIVO · {context.get('modulo', 'Plan estratégico')}", headline]
    if avance is not None:
        try:
            lines.append(f"Avance registrado por la aplicación: {max(0, min(100, int(avance)))}%. Este porcentaje es el dato de progreso recibido, no una calificación de calidad.")
        except (TypeError, ValueError):
            pass
    if available:
        lines.append(f"Cobertura consultada: {len(available)} conjuntos de datos y {total_records} registros. No equivale necesariamente a una auditoría completa de toda la empresa.")
    if recommendations:
        lines.append("TRES PRIORIDADES RECOMENDADAS:")
        for index, item in enumerate(recommendations, 1):
            confidence = item.get("confianza_evidencia", "no determinada")
            lines.append(f"{index}. {item.get('titulo', 'Revisar hallazgo')} — {item.get('recomendacion', '')} Evidencia: {item.get('evidencia', 'No especificada')} Confianza: {confidence}.")
    else:
        lines.append("No se identificaron brechas con la información disponible. Esto no demuestra por sí solo que todos los componentes estén completos.")
    if limited:
        lines.append("Limitación: las muestras de estas tablas están limitadas a una selección de registros: " + ", ".join(limited) + ".")
    if unavailable:
        lines.append("No se pudieron consultar estas tablas: " + ", ".join(unavailable) + ".")
    if not available:
        lines.append("No hay tablas disponibles en el contexto actual; el diagnóstico es insuficiente.")

    return {
        "estado": status,
        "titular": headline,
        "texto": "\n".join(lines),
        "hallazgos": len(findings),
        "prioridades": recommendations,
        "tablas_consultadas": len(available),
        "registros_consultados": total_records,
        "muestras_limitadas": limited,
        "tablas_no_disponibles": unavailable,
    }
