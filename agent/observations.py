"""Detección determinista de oportunidades y brechas del plan estratégico."""


def _table(context, name):
    value = (context.get("datos_pantalla") or {}).get(name, {})
    return value if isinstance(value, dict) else {}


def _sample(context, name):
    rows = _table(context, name).get("muestra", [])
    return rows if isinstance(rows, list) else []


def _count(context, name):
    try:
        return int(_table(context, name).get("registros", 0))
    except (TypeError, ValueError):
        return 0


def _has_value(row, keys):
    for key in keys:
        value = row.get(key)
        if value is not None and str(value).strip():
            return True
    return False



def _normalizar_referencia(value):
    """Normaliza nombres para comparar relaciones sin alterar los datos guardados."""
    import re
    import unicodedata
    texto = unicodedata.normalize("NFKD", str(value or ""))
    texto = "".join(char for char in texto if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", texto).strip().casefold()


def _muestra_completa(context, table_name):
    table = _table(context, table_name)
    rows = _sample(context, table_name)
    return bool(rows) and not table.get("muestra_limitada") and len(rows) >= _count(context, table_name)


def _cmi_rows(context):
    """Lee el CMI serializado en empresas. No presupone una tabla independiente."""
    import csv
    import io
    raw = (context.get("datos_empresa") or {}).get("analisis_cmi")
    if not isinstance(raw, str) or "|" not in raw:
        return []
    try:
        return list(csv.DictReader(io.StringIO(raw), delimiter="|"))
    except (csv.Error, TypeError, ValueError):
        return []


def detectar_observaciones(context):
    """Devuelve hechos comprobables; no interpreta datos ausentes como errores."""
    context = context or {}
    page = context.get("page_key", "")
    company = context.get("datos_empresa") or {}
    findings = []

    def add(code, title, detail, severity, impact, urgency, module, evidence):
        findings.append({
            "id": code,
            "titulo": title,
            "detalle": detail,
            "severidad": severity,
            "impacto": impact,
            "urgencia": urgency,
            "modulo": module,
            "evidencia": evidence,
            "tipo": "hallazgo",
        })

    if page in ("centro", "introduccion"):
        missing = [name for name in ("mision", "vision") if not str(company.get(name) or "").strip()]
        if missing:
            add(
                "company_identity_incomplete",
                "Completar identidad empresarial",
                "No se encontró " + " ni ".join(missing) + " en los datos disponibles.",
                "media", 3, 2, "Empresa",
                "Campos de identidad empresarial recibidos en el contexto.",
            )

    if page in ("centro", "estrategia", "planes", "operativizacion"):
        strategies = _count(context, "estrategias_generadas")
        operations = _count(context, "operativizacion")
        if strategies and not operations:
            add(
                "strategies_without_execution",
                "Conectar estrategias con actividades",
                f"Hay {strategies} estrategias registradas y no aparecen actividades operativas en la tabla consultada.",
                "alta", 5, 4, "Ejecución",
                f"estrategias_generadas: {strategies}; operativizacion: 0.",
            )

    if page in ("centro", "operativizacion"):
        rows = _sample(context, "operativizacion")
        if rows:
            responsibility_keys = ("responsable", "responsable_asignado", "encargado", "owner")
            has_responsibility_column = any(
                isinstance(row, dict)
                and any(key in row for key in responsibility_keys)
                for row in rows
            )
            missing_owner = (
                sum(
                    1 for row in rows
                    if isinstance(row, dict) and not _has_value(row, responsibility_keys)
                )
                if has_responsibility_column
                else 0
            )
            if missing_owner:
                add(
                    "activities_without_owner",
                    "Revisar responsables de actividades",
                    f"{missing_owner} de las {len(rows)} actividades de la muestra no muestran un responsable asignado.",
                    "media", 4, 3, "Ejecución",
                    "Muestra limitada de la tabla operativizacion; revisar el total antes de concluir.",
                )

    if page in ("centro", "cmi", "semaforizacion"):
        cmi = str(company.get("analisis_cmi") or "").strip()
        if not cmi and _count(context, "estrategias_generadas"):
            add(
                "strategies_without_cmi",
                "Definir medición de resultados",
                "Existen estrategias registradas, pero no se encontró un CMI guardado en los datos de empresa.",
                "alta", 4, 3, "CMI e Indicadores",
                "estrategias_generadas con registros y analisis_cmi vacío.",
            )

    if page in ("centro", "operativizacion"):
        rows = _sample(context, "operativizacion")
        if rows:
            deadline_keys = ("plazo", "fecha_limite", "fecha_inicio", "fecha_fin")
            has_deadline_column = any(
                isinstance(row, dict) and any(key in row for key in deadline_keys)
                for row in rows
            )
            missing_deadline = (
                sum(
                    1 for row in rows
                    if isinstance(row, dict) and not _has_value(row, deadline_keys)
                )
                if has_deadline_column else 0
            )
            if missing_deadline:
                total = _count(context, "operativizacion")
                qualifier = " en la muestra revisada" if _table(context, "operativizacion").get("muestra_limitada") else ""
                add(
                    "activities_without_deadline",
                    "Completar plazos de actividades",
                    f"{missing_deadline} de {len(rows)} actividades{qualifier} no muestran un plazo o fecha.",
                    "media", 3, 3, "Ejecución",
                    f"Campo de plazo presente; {missing_deadline} registros sin valor entre {len(rows)} revisados; total de actividades: {total}.",
                )

    if page in ("centro", "operativizacion"):
    # Comparaciones cruzadas: solo con muestras completas para evitar falsos positivos.
    if page in ("centro", "estrategia", "planes", "operativizacion"):
        strategy_rows = _sample(context, "estrategias_generadas")
        operation_rows = _sample(context, "operativizacion")
        if _muestra_completa(context, "estrategias_generadas") and _muestra_completa(context, "operativizacion"):
            strategy_ids = {str(row.get("id")).strip() for row in strategy_rows if isinstance(row, dict) and row.get("id") not in (None, "")}
            linked_ids = {str(row.get("estrategia_id")).strip() for row in operation_rows if isinstance(row, dict) and row.get("estrategia_id") not in (None, "")}
            if strategy_ids and linked_ids:
                missing_links = strategy_ids - linked_ids
                if missing_links:
                    add(
                        "strategies_without_linked_execution",
                        "Vincular estrategias con su ejecución",
                        f"{len(missing_links)} de {len(strategy_ids)} estrategias no tienen actividades vinculadas mediante estrategia_id.",
                        "alta", 5, 4, "Estrategia y ejecución",
                        "Comparación completa de estrategias_generadas.id con operativizacion.estrategia_id.",
                    )

    if page in ("centro", "cmi", "semaforizacion", "estrategia"):
        strategy_rows = _sample(context, "estrategias_generadas")
        cmi_rows = _cmi_rows(context)
        if _muestra_completa(context, "estrategias_generadas") and cmi_rows:
            strategy_names = {_normalizar_referencia(row.get("estrategia")) for row in strategy_rows if isinstance(row, dict) and _normalizar_referencia(row.get("estrategia"))}
            cmi_names = {_normalizar_referencia(row.get("Estrategia")) for row in cmi_rows if isinstance(row, dict) and _normalizar_referencia(row.get("Estrategia"))}
            if strategy_names and cmi_names:
                not_measured = strategy_names - cmi_names
                if not_measured:
                    add(
                        "strategies_without_cmi_link",
                        "Alinear estrategias con el CMI",
                        f"{len(not_measured)} de {len(strategy_names)} estrategias no aparecen vinculadas por nombre en el CMI guardado.",
                        "alta", 4, 3, "Estrategia y medición",
                        "Comparación de estrategias_generadas.estrategia con analisis_cmi.Estrategia; coincidencia exacta tras normalizar texto.",
                    )
        if cmi_rows and all("KPIs" in row for row in cmi_rows):
            missing_kpis = sum(1 for row in cmi_rows if not str(row.get("KPIs") or "").strip())
            if missing_kpis:
                add(
                    "cmi_rows_without_kpi",
                    "Completar indicadores del CMI",
                    f"{missing_kpis} de {len(cmi_rows)} filas del CMI no tienen un KPI definido.",
                    "media", 4, 3, "CMI e Indicadores",
                    "Campo KPIs presente en las filas del CMI guardado.",
                )

        budget = _table(context, "operativizacion")
        pg = _table(context, "perdida_ganancia")
        cb = _table(context, "analisis_costo_beneficio")
        budget_rows = _sample(context, "operativizacion")
        has_positive_cost = any(
            isinstance(row, dict)
            and isinstance(row.get("costo"), (int, float))
            and row.get("costo") > 0
            for row in budget_rows
        )
        if _count(context, "operativizacion") and not _count(context, "perdida_ganancia") and has_positive_cost:
            add(
                "budget_without_pyg",
                "Contrastar presupuesto con resultados reales",
                "La muestra contiene costos positivos, pero no se encontró un Estado de Pérdidas y Ganancias registrado.",
                "media", 4, 3, "Finanzas",
                "operativizacion con costos positivos y perdida_ganancia con cero registros.",
            )
        if _count(context, "operativizacion") and not _count(context, "analisis_costo_beneficio") and has_positive_cost:
            add(
                "budget_without_cost_benefit",
                "Completar evaluación costo-beneficio",
                "Hay actividades con costos positivos, pero no se encontró un análisis costo-beneficio guardado.",
                "media", 4, 2, "Finanzas",
                "operativizacion con costos positivos y analisis_costo_beneficio con cero registros.",
            )

    return findings
