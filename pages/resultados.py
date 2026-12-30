"""Espacio de análisis de resultados y entregables."""

import streamlit as st

from views.dashboard import render_dashboard
from views.exportacion import render_exportacion


def render():
    seccion = st.radio(
        "Área de resultados",
        ["Dashboard BI", "Informes y exportación"],
        horizontal=True,
        key="workspace_resultados_section",
        label_visibility="collapsed",
    )
    if seccion == "Dashboard BI":
        render_dashboard()
    else:
        render_exportacion()
