"""Vista de inteligencia evolutiva del seguimiento estratégico."""

import pandas as pd
import streamlit as st

from agent.evolution import resumir_evolucion
from services.supabase_service import obtener_historial_director


def _fecha_legible(valor):
    if not valor:
        return "Sin fecha"
    try:
        return pd.to_datetime(valor, utc=True).strftime("%d/%m/%Y")
    except (TypeError, ValueError):
        return "Sin fecha"


def render():
    st.title("Inteligencia evolutiva")
    st.caption(
        "Una lectura histórica de los hallazgos detectados y del seguimiento declarado "
        "para la empresa seleccionada."
    )

    usuario = st.session_state.get("user")
    ctx = st.session_state.get("_app_ctx", {})
    empresa_id = ctx.get("empresa_id")
    usuario_id = getattr(usuario, "id", None)
    if not empresa_id or not usuario_id:
        st.warning("No se pudo identificar la empresa o la sesión activa.")
        return

    try:
        historial = obtener_historial_director(empresa_id, usuario_id, limite=1000)
    except Exception as exc:
        st.error(
            "No se pudo consultar el historial. Verifica que la migración "
            "director_historial esté aplicada y que las políticas de acceso estén activas."
        )
        st.caption(str(exc)[:240])
        return

    resumen = resumir_evolucion(historial)
    if not resumen["total_registros"]:
        st.info(
            "Todavía no hay registros históricos para esta cuenta y empresa. "
            "El Director Virtual comenzará a construir la evolución cuando detecte "
            "y registre hallazgos."
        )
        st.caption(
            "El historial es privado por usuario. Otros colaboradores pueden tener "
            "su propio seguimiento."
        )
        return

    estados = resumen["estados"]
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Evidencias registradas", resumen["total_registros"])
    m2.metric("Tipos de hallazgo", resumen["hallazgos_distintos"])
    m3.metric("Patrones recurrentes", resumen["reincidencias"])
    tasa = resumen["tasa_atencion_declarada_pct"]
    m4.metric("Atención declarada", f"{tasa}%" if tasa is not None else "Sin datos")

    if not resumen["muestra_suficiente"]:
        st.caption(
            "Muestra inicial: los indicadores son descriptivos y todavía no permiten "
            "establecer una tendencia robusta."
        )

    st.divider()
    left, right = st.columns([1, 1])
    with left:
        st.subheader("Estado del seguimiento")
        estados_df = pd.DataFrame(
            [{"Estado": estado.replace("_", " ").title(), "Registros": cantidad}
             for estado, cantidad in estados.items()]
        )
        st.bar_chart(estados_df.set_index("Estado"), use_container_width=True)
    with right:
        st.subheader("Evolución de evidencias")
        if resumen["evidencias_por_mes"]:
            tendencia_df = pd.DataFrame(resumen["evidencias_por_mes"])
            st.bar_chart(tendencia_df.set_index("mes"), use_container_width=True)
            st.caption(
                "Cantidad de registros según su primera detección. No equivale a "
                "mejora o deterioro del desempeño empresarial."
            )
        else:
            st.info("Los registros no contienen fechas suficientes para construir la serie.")

    st.divider()
    st.subheader("Problemas que vuelven a aparecer")
    if resumen["recurrentes"]:
        st.caption(
            "Se considera recurrente un mismo tipo de hallazgo con más de una huella "
            "de evidencia. Revisa si la causa persiste o si cambió el contexto."
        )
        for item in resumen["recurrentes"]:
            with st.expander(
                f"{item['titulo']} · {item['evidencias_distintas']} evidencias"
            ):
                st.write(f"**Módulo:** {item['modulo']}")
                st.write(f"**Severidad registrada:** {item['severidad']}")
                st.write(
                    "**Estados declarados:** "
                    + ", ".join(item["estados_declarados"]).replace("_", " ")
                )
                st.write(
                    f"**Última detección:** {_fecha_legible(item['ultima_deteccion'])}"
                )
    else:
        st.success("No se identifican reincidencias con la evidencia disponible.")

    st.divider()
    st.subheader("Bitácora de seguimiento")
    opciones = ["Todos"] + [estado.replace("_", " ").title() for estado in estados]
    filtro = st.selectbox("Filtrar por estado", opciones, key="evolucion_filtro_estado")
    filas = []
    for item in historial:
        estado = str(item.get("estado") or "")
        etiqueta = estado.replace("_", " ").title()
        if filtro != "Todos" and etiqueta != filtro:
            continue
        filas.append({
            "Hallazgo": item.get("titulo") or item.get("hallazgo_id") or "Sin título",
            "Módulo": item.get("modulo") or "Sin módulo",
            "Estado declarado": etiqueta,
            "Severidad": item.get("severidad") or "—",
            "Primera detección": _fecha_legible(item.get("primera_deteccion")),
            "Última detección": _fecha_legible(item.get("ultima_deteccion")),
        })
    if filas:
        st.dataframe(pd.DataFrame(filas), use_container_width=True, hide_index=True)
    else:
        st.info("No hay registros para el estado seleccionado.")

    st.warning(
        "Importante: «Atendida» y «Descartada» son estados declarados por el usuario. "
        "La aplicación no verifica por sí sola que una acción se ejecutó ni que produjo "
        "un resultado. La evolución refleja registros históricos, no una auditoría de impacto."
    )
