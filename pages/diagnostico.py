"""Espacio de trabajo de diagnóstico empresarial."""

import streamlit as st
from views.diagnostico import render_diagnostico


def render():
    st.session_state["_director_page_key"] = "diagnostico"
    render_diagnostico()
