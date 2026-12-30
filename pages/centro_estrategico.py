"""Vista principal del espacio de trabajo estratégico."""

import streamlit as st
from views.centro_estrategico import render_centro_estrategico


def render():
    st.session_state["_director_page_key"] = "centro"
    render_centro_estrategico()
