"""Agrupa formulación, planes funcionales y cuadro de mando."""

import streamlit as st

from views.estrategia import render_estrategia as render_formulacion
from views.planes import render_planes
from views.cmi import render_cmi


def render():
    seccion = st.radio(
        "Área de estrategia",
        ["Formulación", "Planes funcionales", "CMI e indicadores"],
        horizontal=True,
        key="workspace_estrategia_section",
        label_visibility="collapsed",
    )
    if seccion == "Formulación":
        render_formulacion()
    elif seccion == "Planes funcionales":
        render_planes()
    else:
        render_cmi()
