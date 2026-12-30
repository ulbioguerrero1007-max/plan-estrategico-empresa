"""Espacio de trabajo de ejecución y seguimiento."""

import streamlit as st

from views.operativizacion import render_operativizacion
from views.semaforizacion import render_semaforizacion


def render():
    seccion = st.radio(
        "Área de ejecución",
        ["Operativización y finanzas", "Semaforización"],
        horizontal=True,
        key="workspace_ejecucion_section",
        label_visibility="collapsed",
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
