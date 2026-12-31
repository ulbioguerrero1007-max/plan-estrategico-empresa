"""Espacio de trabajo de ejecución y seguimiento."""

import streamlit as st

from ui.theme import render_workspace_navigation

from views.operativizacion import render_operativizacion
from views.semaforizacion import render_semaforizacion


def render():
    seccion = render_workspace_navigation(
        "Ejecución · Seguimiento y control",
        ["Operativización y finanzas", "Semaforización"],
        key="workspace_ejecucion_section",
    )
    st.session_state["_director_page_key"] = (
        "operativizacion"
        if seccion == "Operativización y finanzas"
        else "semaforizacion"
    )
    if seccion == "Operativización y finanzas":
        render_operativizacion()
    else:
        render_semaforizacion()
