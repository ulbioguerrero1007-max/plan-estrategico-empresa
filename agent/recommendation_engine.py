"""Motor local de recomendaciones; no invoca modelos generativos."""


def generar_recomendaciones(observaciones, limite=3):
    recomendaciones = []
    for item in observaciones or []:
        if item.get("id") == "strategies_without_execution":
            accion = "Abre Ejecución y vincula cada estrategia prioritaria con actividades, responsables y plazos."
        elif item.get("id") == "activities_without_owner":
            accion = "Revisa la lista completa de actividades y asigna un responsable cuando corresponda."
        elif item.get("id") == "strategies_without_linked_execution":
            accion = "Abre Operativización y vincula cada estrategia con sus actividades mediante la relación de estrategia correspondiente."
        elif item.get("id") == "strategies_without_cmi_link":
            accion = "Revisa el CMI y agrega una fila de medición para cada estrategia pendiente, manteniendo el nombre de referencia coherente."
        elif item.get("id") == "cmi_rows_without_kpi":
            accion = "Completa el KPI de cada fila del CMI y verifica que su fórmula y frecuencia permitan medirlo."
        elif item.get("id") == "strategies_without_cmi":
            accion = "Define indicadores, fórmulas, metas y frecuencia de medición en el CMI."
        elif item.get("id") == "company_identity_incomplete":
            accion = "Completa los campos de identidad pendientes en el espacio Empresa."
        elif item.get("id") == "activities_without_deadline":
            accion = "Define un plazo realista para cada actividad pendiente y revisa que sea coherente con la secuencia del plan."
        elif item.get("id") == "budget_without_pyg":
            accion = "Registra el Estado de Pérdidas y Ganancias del último año para contrastar el presupuesto con resultados reales."
        elif item.get("id") == "budget_without_cost_benefit":
            accion = "Completa la proyección y el análisis costo-beneficio antes de evaluar la conveniencia económica del presupuesto."
        else:
            accion = "Revisa la evidencia y define el siguiente paso con el equipo."
        recomendaciones.append({
            **item,
            "recomendacion": accion,
            "explicacion": (
                f"Se detectó en {item.get('modulo', 'el plan')}. "
                f"Evidencia: {item.get('evidencia', 'contexto disponible')}."
            ),
        })
    return recomendaciones[:max(0, int(limite))]
