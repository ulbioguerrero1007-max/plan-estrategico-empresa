"""Contexto funcional y datos de pantalla del Director Virtual."""
import math
import hashlib
import streamlit as st
from services.supabase_service import get_datos_tabla

PAGE_TABLES = {
    "centro": ["estrategias_generadas", "foda_cruzado", "operativizacion", "perdida_ganancia", "proyeccion_financiera", "analisis_costo_beneficio"],
    "introduccion": [],
    "diagnostico": ["matrices", "foda_cruzado", "matriz_marketing"],
    "estrategia": ["estrategias_generadas", "foda_cruzado", "operativizacion"],
    "planes": ["foda_cruzado", "estrategias_generadas", "matrices", "operativizacion"],
    "cmi": ["estrategias_generadas", "operativizacion"],
    "semaforizacion": ["estrategias_generadas", "foda_cruzado", "matrices"],
    "operativizacion": ["operativizacion", "perdida_ganancia", "proyeccion_financiera", "analisis_costo_beneficio"],
    "dashboard": ["estrategias_generadas", "foda_cruzado", "matrices", "operativizacion", "perdida_ganancia", "proyeccion_financiera"],
    "inteligencia": [],
    "exportacion": ["estrategias_generadas", "foda_cruzado", "operativizacion", "perdida_ganancia", "proyeccion_financiera"],
}


def build_live_data_snapshot(empresa_id, page_key):
    """Lee solo tablas del módulo activo y limita la muestra enviada al modelo."""
    snapshot = {}
    for table in PAGE_TABLES.get(page_key, []):
        try:
            df = get_datos_tabla(table, empresa_id, strict=True)
            if df is None or df.empty:
                snapshot[table] = {"registros": 0, "columnas": [], "muestra": []}
                continue
            columns = [
                col for col in df.columns
                if str(col).lower() not in {"id", "empresa_id", "user_id", "usuario_id"}
                and not any(word in str(col).lower() for word in ("imagen", "archivo", "documento", "base64"))
            ][:16]
            sample = []
            for _, row in df[columns].head(6).iterrows():
                item = {}
                for col in columns:
                    value = row[col]
                    if hasattr(value, "item"):
                        try:
                            value = value.item()
                        except Exception:
                            value = str(value)
                    if isinstance(value, float) and not math.isfinite(value):
                        value = None
                    if isinstance(value, str):
                        value = value[:350]
                    elif value is not None and not isinstance(value, (int, float, bool)):
                        value = str(value)[:350]
                    item[str(col)] = value
                sample.append(item)
            snapshot[table] = {
                "registros": int(len(df)),
                "columnas": [str(col) for col in columns],
                "muestra": sample,
                "muestra_limitada": len(df) > 6,
            }
        except Exception:
            snapshot[table] = {"disponibilidad": "no disponible"}
    return snapshot


PAGE_COMPANY_FIELDS = {
    "centro": ("analisis_cmi",),
    "planes": ("analisis_operativo",),
    "cmi": ("analisis_cmi",),
    "semaforizacion": ("analisis_cmi", "analisis_semaforizacion"),
}


PAGE_CONTEXTS = {
    "centro": {
        "modulo": "Centro Estratégico",
        "objetivo": "interpretar el estado general del plan y priorizar el siguiente paso",
        "enfoque": "visión integral, prioridades, avance y coherencia entre módulos",
        "preguntas": [
            ("¿Qué debería priorizar?", "Analiza el avance general del plan y dime cuál debería ser mi prioridad, justificándola con la información disponible."),
            ("Revisar coherencia", "¿Qué aspectos del plan debería revisar para mejorar su coherencia? Distingue hallazgos de datos faltantes."),
            ("Explicar mi avance", "Explícame qué significa el avance actual del plan y qué información falta para completarlo."),
        ],
    },
    "introduccion": {
        "modulo": "Introducción y Cultura",
        "objetivo": "mejorar la definición de identidad, propósito y orientación de la empresa",
        "enfoque": "misión, visión, valores, objetivos y claridad organizacional",
        "preguntas": [
            ("Revisar misión y visión", "Revisa la misión y visión registradas e identifica cómo hacerlas más claras y coherentes."),
            ("Definir objetivos", "Ayúdame a formular objetivos empresariales claros y medibles según la información disponible."),
            ("Detectar vacíos", "¿Qué elementos de la cultura organizacional todavía debería completar?"),
        ],
    },
    "diagnostico": {
        "modulo": "Diagnóstico Situacional",
        "objetivo": "interpretar el entorno y la situación interna de la empresa",
        "enfoque": "FODA, PEST, factores internos y externos, evidencia y consistencia del diagnóstico",
        "preguntas": [
            ("Interpretar el diagnóstico", "Ayúdame a interpretar el diagnóstico actual y sus principales implicaciones."),
            ("Revisar factores", "¿Qué factores necesitan mayor sustento o precisión? No inventes información que no esté registrada."),
            ("Conectar FODA y PEST", "Explícame cómo relacionar los hallazgos FODA y PEST para orientar decisiones."),
        ],
    },
    "estrategia": {
        "modulo": "Formulación de Estrategias",
        "objetivo": "formular y evaluar estrategias coherentes con el diagnóstico",
        "enfoque": "FODA cruzado, priorización, viabilidad y alineación estratégica",
        "preguntas": [
            ("Evaluar estrategias", "Evalúa la coherencia y viabilidad de las estrategias registradas."),
            ("Proponer una estrategia", "Prepara una propuesta de estrategia alineada con el diagnóstico y explica sus supuestos."),
            ("Priorizar", "¿Qué criterios utilizarías para priorizar las estrategias actuales?"),
        ],
    },
    "planes": {
        "modulo": "Planes Funcionales",
        "objetivo": "convertir las estrategias en actividades, responsables, recursos y plazos",
        "enfoque": "ejecución, responsables, cronograma, recursos y seguimiento",
        "preguntas": [
            ("Revisar ejecución", "Revisa si los planes funcionales permiten ejecutar las estrategias definidas."),
            ("Definir responsables", "¿Qué criterios debo utilizar para asignar responsables y recursos?"),
            ("Detectar brechas", "Identifica qué información falta para que los planes sean ejecutables."),
        ],
    },
    "cmi": {
        "modulo": "CMI e Indicadores",
        "objetivo": "evaluar si los indicadores permiten medir el cumplimiento estratégico",
        "enfoque": "KPIs, fórmulas, metas, frecuencia y perspectivas del cuadro de mando",
        "preguntas": [
            ("Evaluar indicadores", "Evalúa si los indicadores registrados miden realmente los objetivos y estrategias."),
            ("Explicar un KPI", "Explícame cómo interpretar un indicador y qué información necesito para evaluarlo."),
            ("Detectar indicadores faltantes", "¿Qué aspectos del cuadro de mando necesitan indicadores o metas mejor definidas?"),
        ],
    },
    "semaforizacion": {
        "modulo": "Semaforización",
        "objetivo": "interpretar el estado de los indicadores y detectar desviaciones",
        "enfoque": "umbrales, tendencias, alertas y acciones correctivas",
        "preguntas": [
            ("Interpretar alertas", "Ayúdame a interpretar los estados de los indicadores y sus posibles causas."),
            ("Revisar umbrales", "¿Cómo puedo evaluar si los límites de control son adecuados?"),
            ("Acciones correctivas", "Sugiere criterios para definir acciones correctivas según las desviaciones."),
        ],
    },
    "operativizacion": {
        "modulo": "Operativización y Finanzas",
        "objetivo": "analizar la viabilidad operativa y financiera de las decisiones",
        "enfoque": "presupuestos, costos, ingresos, flujo de caja y viabilidad",
        "preguntas": [
            ("Revisar viabilidad", "Ayúdame a revisar la viabilidad financiera y operativa con los datos registrados."),
            ("Interpretar flujo de caja", "Explícame qué debo observar en el flujo de caja y qué datos faltan."),
            ("Detectar inconsistencias", "Busca posibles inconsistencias entre presupuesto, actividades y objetivos, sin asumir datos no registrados."),
        ],
    },
    "dashboard": {
        "modulo": "Dashboard BI",
        "objetivo": "interpretar los resultados y convertirlos en información para decidir",
        "enfoque": "indicadores clave, tendencias, comparaciones y lectura ejecutiva",
        "preguntas": [
            ("Leer resultados", "Dame una lectura ejecutiva de los indicadores disponibles y sus limitaciones."),
            ("Identificar señales", "¿Qué señales importantes debería observar en los resultados actuales?"),
            ("Preparar decisiones", "¿Qué preguntas de gestión debería responder antes de tomar decisiones con estos resultados?"),
        ],
    },
    "inteligencia": {
        "modulo": "Inteligencia Evolutiva",
        "objetivo": "interpretar la recurrencia de hallazgos y el historial de seguimiento",
        "enfoque": "patrones históricos, cambios de evidencia, estados declarados y límites de interpretación",
        "preguntas": [
            ("Interpretar reincidencias", "Analiza los hallazgos recurrentes del historial y explica qué evidencia nueva debería revisarse."),
            ("Revisar seguimiento", "Resume los estados declarados de seguimiento y aclara qué no puede concluirse de ellos."),
            ("Priorizar revisión", "¿Qué patrón recurrente merece revisión primero según la severidad y evidencia actual?"),
        ],
    },
    "exportacion": {
        "modulo": "Resumen y Exportación",
        "objetivo": "comprobar la integridad del plan antes de generar sus entregables",
        "enfoque": "completitud, consistencia, claridad y preparación del informe",
        "preguntas": [
            ("Revisar antes de exportar", "¿Qué debería revisar antes de generar el informe final?"),
            ("Detectar información faltante", "Identifica secciones incompletas o datos que podrían limitar el informe."),
            ("Mejorar el resumen", "¿Cómo puedo presentar los hallazgos del plan de manera ejecutiva y clara?"),
        ],
    },
}


def set_page_agent_context(app_context, page_key):
    """Construye y guarda el contexto de pantalla sin copiar datos sensibles."""
    page = PAGE_CONTEXTS.get(page_key, PAGE_CONTEXTS["centro"])
    empresa_id = app_context.get("empresa_id")
    datos_pantalla = build_live_data_snapshot(empresa_id, page_key) if empresa_id else {}
    empresa_data = app_context.get("empresa_data", {}) or {}
    campos_empresa = (
        "nombre",
        "sector",
        "industria",
        "actividad_economica",
        "mision",
        "vision",
        "objetivos",
    ) + PAGE_COMPANY_FIELDS.get(page_key, ())
    datos_empresa = {}
    for key in campos_empresa:
        value = empresa_data.get(key)
        if value in (None, ""):
            continue
        if isinstance(value, str):
            datos_empresa[key] = value[:2500]
        elif isinstance(value, (int, float, bool)):
            datos_empresa[key] = value
        else:
            datos_empresa[key] = str(value)[:2500]

    # Memoria local de navegación: continuidad entre módulos para esta sesión,
    # aislada por usuario y empresa. No se envía a servicios externos.
    usuario = st.session_state.get("user")
    usuario_id = str(getattr(usuario, "id", "") or app_context.get("user_id") or "sesion")
    scope = hashlib.sha256(
        f"{usuario_id}|{empresa_id or 'sin_empresa'}".encode("utf-8")
    ).hexdigest()[:20]
    route_key = f"_ep_director_route_{scope}"
    route = st.session_state.get(route_key, [])
    if not isinstance(route, list):
        route = []
    route = [
        item for item in route
        if isinstance(item, dict)
        and isinstance(item.get("page_key"), str)
        and isinstance(item.get("modulo"), str)
    ]
    if not route or route[-1].get("page_key") != page_key:
        route.append({"page_key": page_key, "modulo": page["modulo"]})
    route = route[-6:]
    st.session_state[route_key] = route
    previous_module = route[-2]["modulo"] if len(route) > 1 else None

    context = {
        "page_key": page_key,
        "ruta_reciente": [item["modulo"] for item in route],
        "modulo_anterior": previous_module,
        "transicion_modulo": bool(previous_module and previous_module != page["modulo"]),
        "datos_pantalla": datos_pantalla,
        "datos_empresa": datos_empresa,
        "modulo": page["modulo"],
        "objetivo": page["objetivo"],
        "enfoque": page["enfoque"],
        "preguntas_rapidas": page["preguntas"],
        "perfil_vista": app_context.get("perfil_vista", "Empresario"),
        "permiso": app_context.get("permiso_actual", "lector"),
        "puede_editar": bool(app_context.get("puede_editar", False)),
        "avance_plan": app_context.get("progreso_res", (0, [], ""))[0],
    }
    app_context["agent_page_context"] = context
    return context
