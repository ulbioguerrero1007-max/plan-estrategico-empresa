"""Priorización explicable y contextual de observaciones del Director Virtual."""

ETAPAS_ESTRATEGICAS = {
    "company_identity_incomplete": "Direccionamiento",
    "strategies_without_execution": "Ejecución",
    "strategies_without_linked_execution": "Ejecución",
    "strategies_without_cmi_link": "Medición y control",
    "cmi_rows_without_kpi": "Medición y control",
    "activities_without_owner": "Ejecución",
    "activities_without_deadline": "Ejecución",
    "strategies_without_cmi": "Medición y control",
    "budget_without_pyg": "Evaluación financiera",
    "budget_without_cost_benefit": "Evaluación financiera",
}

ORDEN_ETAPAS = {
    "Direccionamiento": 1,
    "Ejecución": 2,
    "Medición y control": 3,
    "Evaluación financiera": 4,
    "Gestión transversal": 5,
}


def puntuar_observacion(item):
    impacto = max(1, min(5, int(item.get("impacto", 1))))
    urgencia = max(1, min(5, int(item.get("urgencia", 1))))
    severidad = {"alta": 3, "media": 2, "baja": 1}.get(
        str(item.get("severidad", "baja")).lower(), 1
    )
    return impacto * 2 + urgencia * 2 + severidad


def _confianza(item):
    evidencia = str(item.get("evidencia", "")).lower()
    if "no disponible" in evidencia or "sin datos" in evidencia:
        return "baja"
    if "muestra" in evidencia or "revisados" in evidencia:
        return "media"
    return "alta"


def _deduplicar(observaciones):
    """Conserva un hallazgo por ID y combina evidencias repetidas sin perder contexto."""
    unicos = {}
    for item in observaciones or []:
        if not isinstance(item, dict):
            continue
        copia = dict(item)
        codigo = str(copia.get("id") or "").strip()
        if not codigo:
            continue
        actual = unicos.get(codigo)
        if actual is None:
            unicos[codigo] = copia
            continue
        if puntuar_observacion(copia) > puntuar_observacion(actual):
            principal, secundario = copia, actual
        else:
            principal, secundario = actual, copia
        evidencias = []
        for evidencia in (principal.get("evidencia"), secundario.get("evidencia")):
            texto = str(evidencia or "").strip()
            if texto and texto not in evidencias:
                evidencias.append(texto)
        principal["evidencia"] = " | ".join(evidencias)
        unicos[codigo] = principal
    return list(unicos.values())


def priorizar_observaciones(observaciones, limite=3, page_key=None):
    """Ordena hallazgos, identifica su etapa y declara la confianza de la evidencia."""
    ordenadas = []
    for item in _deduplicar(observaciones):
        copia = dict(item)
        copia["prioridad"] = puntuar_observacion(copia)
        copia["etapa_estrategica"] = ETAPAS_ESTRATEGICAS.get(
            copia.get("id"), "Gestión transversal"
        )
        copia["confianza_evidencia"] = _confianza(copia)
        copia["criterio_prioridad"] = (
            f"Impacto {copia.get('impacto', 1)}/5, "
            f"urgencia {copia.get('urgencia', 1)}/5 y "
            f"severidad {str(copia.get('severidad', 'baja')).lower()}."
        )
        if page_key:
            copia["pantalla_origen"] = str(page_key)
        ordenadas.append(copia)
    ordenadas.sort(
        key=lambda x: (
            -x["prioridad"],
            ORDEN_ETAPAS.get(x["etapa_estrategica"], 5),
            -x.get("impacto", 0),
            -x.get("urgencia", 0),
        )
    )
    return ordenadas[:max(0, int(limite))]
