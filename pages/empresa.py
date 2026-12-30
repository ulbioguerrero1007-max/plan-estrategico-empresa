"""Espacio de trabajo de información e identidad empresarial."""

import streamlit as st
from views.introduccion import render_introduccion


def render():
    st.session_state["_director_page_key"] = "introduccion"
    render_introduccion()
