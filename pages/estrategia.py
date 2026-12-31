"""Agrupa formulación, planes funcionales y cuadro de mando."""

import streamlit as st

from ui.theme import render_workspace_navigation

from views.estrategia import render_estrategia as render_formulacion
from views.planes import render_planes
from views.cmi import render_cmi


def render():
    seccion = render_workspace_navigation(
        "Estrategia · Formulación y medición",
        ["Formulación", "Planes funcionales", "CMI e indicadores"],
        key="workspace_estrategia_section",
    )
    page_keys = {
        "Formulación": "estrategia",
        "Planes funcionales": "planes",
        "CMI e indicadores": "cmi",
    }
    st.session_state["_director_page_key"] = page_keys[seccion]

    if seccion == "Formulación":
        render_formulacion()
    elif seccion == "Planes funcionales":
        render_planes()
    else:
        render_cmi()
