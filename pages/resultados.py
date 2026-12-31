"""Espacio de análisis de resultados y entregables."""

import streamlit as st

from ui.theme import render_workspace_navigation

from views.dashboard import render_dashboard
from views.exportacion import render_exportacion


def render():
    seccion = render_workspace_navigation(
        "Resultados · Inteligencia y entregables",
        ["Dashboard BI", "Informes y exportación"],
        key="workspace_resultados_section",
    )
    st.session_state["_director_page_key"] = (
        "dashboard" if seccion == "Dashboard BI" else "exportacion"
    )
    if seccion == "Dashboard BI":
        render_dashboard()
    else:
        render_exportacion()
