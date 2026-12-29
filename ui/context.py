import streamlit as st


def set_active_context(ctx: dict):
    """Guarda el contexto de la empresa y perfil activo en session_state."""
    st.session_state["_app_ctx"] = ctx


def get_active_context() -> dict:
    """Obtiene el contexto activo para cualquier página de st.navigation."""
    ctx = st.session_state.get("_app_ctx")
    if not ctx:
        st.info("👈 Selecciona o crea una empresa en el menú lateral para comenzar.")
        st.stop()
    return ctx
