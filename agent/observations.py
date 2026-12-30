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

    return findings
