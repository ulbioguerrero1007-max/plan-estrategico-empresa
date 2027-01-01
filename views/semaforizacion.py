"""Semaforización determinista de KPI: compara mediciones reales con umbrales del CMI."""
from io import StringIO

import pandas as pd
import streamlit as st

from services.kpi_tracking import clasificar_kpi, parse_numero_cmi
from services.supabase_service import get_datos_tabla, guardar_seguimiento_kpi
from ui.context import get_active_context
from ui.theme import render_page_header


def _clave(estrategia, indicador):
    return (str(estrategia or "").strip(), str(indicador or "").strip())


def render_semaforizacion():
    ctx = get_active_context()
    empresa_id = ctx["empresa_id"]
    empresa_data = ctx["empresa_data"]
    puede_editar = bool(ctx.get("puede_editar", False))

    render_page_header(
        "Seguimiento de indicadores",
        "Compara mediciones reales con los umbrales y metas definidos en el Cuadro de Mando Integral.",
        "MEDICIÓN Y CONTROL",
    )
    st.info(
        "El color se calcula con reglas deterministas. Gemini no decide el estado del KPI. "
        "Una medición solo se considera evaluada cuando existe un valor actual y límites válidos."
    )

    contenido_cmi = str((empresa_data or {}).get("analisis_cmi") or "").strip()
    if not contenido_cmi:
        st.warning("Primero guarda un Cuadro de Mando Integral con estrategias, KPI, fórmula y límites LI, LC y LS.")
        return

    try:
        cmi = pd.read_csv(StringIO(contenido_cmi), sep="|")
    except Exception as exc:
        st.error(f"No se pudo interpretar el CMI guardado: {exc}")
        return

    cmi.columns = [str(column).strip() for column in cmi.columns]
    required = {"Estrategia", "Perspectiva", "KPIs", "Formulas", "Frecuencia", "LI", "LC", "LS"}
    missing = sorted(required.difference(cmi.columns))
    if missing:
        st.error("El CMI no contiene todas las columnas necesarias: " + ", ".join(missing))
        return
    if cmi.empty:
        st.warning("El CMI no contiene indicadores para evaluar.")
        return

    try:
        registros_guardados = get_datos_tabla("seguimiento_kpi", empresa_id, strict=True)
    except Exception:
        st.error(
            "No se pudo cargar el seguimiento de KPI. Antes de usar este módulo, "
            "aplica la migración sql/06_seguimiento_kpi.sql en el proyecto Supabase."
        )
        return

    guardados = {
        _clave(row.get("estrategia"), row.get("indicador")): row
        for row in registros_guardados.to_dict(orient="records")
    }
    filas = []
    claves_cmi = set()
    for _, source in cmi.iterrows():
        estrategia = str(source.get("Estrategia") or "").strip()
        indicador = str(source.get("KPIs") or "").strip()
        if not estrategia or not indicador:
            continue
        key = _clave(estrategia, indicador)
        if key in claves_cmi:
            st.error(
                f"El CMI contiene el KPI duplicado '{indicador}' para la estrategia '{estrategia}'. "
                "Corrige el CMI antes de registrar mediciones."
            )
            return
        claves_cmi.add(key)
        previo = guardados.get(key, {})
        filas.append({
            "Estrategia": estrategia,
            "Perspectiva": str(source.get("Perspectiva") or ""),
            "KPI": indicador,
            "Fórmula": str(source.get("Formulas") or ""),
            "Frecuencia": str(source.get("Frecuencia") or ""),
            "LI": parse_numero_cmi(previo.get("limite_inferior", source.get("LI"))),
            "LC": parse_numero_cmi(previo.get("limite_control", source.get("LC"))),
            "LS": parse_numero_cmi(previo.get("limite_superior", source.get("LS"))),
            "Sentido": (
                "Menor es mejor"
                if previo.get("sentido") == "menor_es_mejor"
                else "Mayor es mejor"
            ),
            "Valor actual": parse_numero_cmi(previo.get("valor_actual")),
        })

    if not filas:
        st.warning("No hay filas del CMI con una estrategia y un KPI identificables.")
        return

    st.subheader("Mediciones y umbrales")
    st.caption(
        "LC separa la zona crítica de atención; LS marca la meta para indicadores donde un valor mayor es mejor. "
        "Para indicadores donde un valor menor es mejor se invierte la lectura. LI se conserva como límite inferior "
        "de referencia y los tres límites deben cumplir LI ≤ LC ≤ LS."
    )
    tabla = pd.DataFrame(filas)
    edited = st.data_editor(
        tabla,
        key=f"seguimiento_kpi_editor_{empresa_id}",
        use_container_width=True,
        hide_index=True,
        num_rows="fixed",
        disabled=["Estrategia", "Perspectiva", "KPI", "Fórmula", "Frecuencia"],
        column_config={
            "LI": st.column_config.NumberColumn("Límite inferior (LI)", format="%.2f"),
            "LC": st.column_config.NumberColumn("Límite de control (LC)", format="%.2f"),
            "LS": st.column_config.NumberColumn("Meta / límite superior (LS)", format="%.2f"),
            "Valor actual": st.column_config.NumberColumn("Valor actual medido", format="%.2f"),
            "Sentido": st.column_config.SelectboxColumn(
                "Regla de interpretación",
                options=["Mayor es mejor", "Menor es mejor"],
                required=True,
            ),
        },
    )

    if st.button("Guardar mediciones y evaluar", type="primary", disabled=not puede_editar):
        payload = []
        errores = []
        for _, row in edited.iterrows():
            actual = parse_numero_cmi(row.get("Valor actual"))
            if actual is None:
                continue
            li = parse_numero_cmi(row.get("LI"))
            lc = parse_numero_cmi(row.get("LC"))
            ls = parse_numero_cmi(row.get("LS"))
            if None in (li, lc, ls):
                errores.append(f"{row.get('KPI')}: faltan límites numéricos.")
                continue
            sentido = "menor_es_mejor" if row.get("Sentido") == "Menor es mejor" else "mayor_es_mejor"
            try:
                clasificar_kpi(actual, li, lc, ls, sentido)
            except ValueError as exc:
                errores.append(f"{row.get('KPI')}: {exc}")
                continue
            payload.append({
                "estrategia": str(row.get("Estrategia") or "").strip(),
                "perspectiva": str(row.get("Perspectiva") or "").strip(),
                "indicador": str(row.get("KPI") or "").strip(),
                "formula": str(row.get("Fórmula") or "").strip(),
                "frecuencia": str(row.get("Frecuencia") or "").strip(),
                "limite_inferior": li,
                "limite_control": lc,
                "limite_superior": ls,
                "sentido": sentido,
                "valor_actual": actual,
            })
        if errores:
            st.error("No se guardó ninguna medición porque hay datos inválidos: " + " | ".join(errores[:8]))
        elif not payload:
            st.warning("Ingresa al menos un valor actual para guardar una medición.")
        else:
            try:
                result = guardar_seguimiento_kpi(empresa_id, payload)
                st.success(f"{result['mediciones_guardadas']} mediciones guardadas y verificadas en Supabase.")
                st.rerun()
            except Exception as exc:
                st.error(f"No se pudieron confirmar las mediciones: {exc}")

    try:
        actuales = get_datos_tabla("seguimiento_kpi", empresa_id, strict=True)
    except Exception:
        actuales = pd.DataFrame()
    if actuales.empty:
        st.info("Todavía no hay mediciones guardadas. Completa los valores actuales para habilitar el semáforo.")
        return

    resultados = []
    registros_vigentes = [
        row for row in actuales.to_dict(orient="records")
        if _clave(row.get("estrategia"), row.get("indicador")) in claves_cmi
    ]
    registros_obsoletos = len(actuales) - len(registros_vigentes)
    for row in registros_vigentes:
        try:
            evaluacion = clasificar_kpi(
                row.get("valor_actual"), row.get("limite_inferior"),
                row.get("limite_control"), row.get("limite_superior"), row.get("sentido"),
            )
            resultados.append({
                "Estrategia": row.get("estrategia"),
                "KPI": row.get("indicador"),
                "Valor actual": evaluacion["valor_actual"],
                "Estado": evaluacion["etiqueta"],
                "Regla": "Mayor es mejor" if row.get("sentido") == "mayor_es_mejor" else "Menor es mejor",
                "Frecuencia": row.get("frecuencia"),
            })
        except (TypeError, ValueError):
            continue
    if not resultados:
        st.warning("Hay registros guardados, pero ninguno tiene umbrales válidos para evaluación.")
        return

    resultado_df = pd.DataFrame(resultados)
    rojos = sum(item["Estado"] == "Crítico" for item in resultados)
    amarillos = sum(item["Estado"] == "Atención" for item in resultados)
    verdes = sum(item["Estado"] == "En meta" for item in resultados)
    pendientes = max(len(claves_cmi) - len(resultados), 0)

    st.divider()
    st.subheader("Resultado calculado")
    metricas = st.columns(4)
    metricas[0].metric("Críticos", rojos)
    metricas[1].metric("En atención", amarillos)
    metricas[2].metric("En meta", verdes)
    metricas[3].metric("Sin evaluación", pendientes)
    st.dataframe(resultado_df, use_container_width=True, hide_index=True)
    if registros_obsoletos:
        st.caption(
            f"Se excluyeron {registros_obsoletos} mediciones anteriores que ya no corresponden al CMI vigente."
        )
    st.caption(
        "El color refleja únicamente el valor actual comparado con los límites capturados. "
        "No demuestra por sí solo que una actividad se ejecutó ni que una estrategia causó el resultado."
    )
