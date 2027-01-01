import streamlit as st
from services.supabase_service import supabase


def _mensaje_error_auth(err):
    msg = str(err).lower()
    if "invalid login credentials" in msg:
        return "Correo o contraseña incorrectos."
    if "email not confirmed" in msg:
        return "Tu correo aún no ha sido confirmado. Revisa tu bandeja de entrada."
    if "user already registered" in msg or "already exists" in msg:
        return "Este correo ya está registrado. Intenta iniciar sesión."
    if "password" in msg and ("6" in msg or "short" in msg or "weak" in msg):
        return "La contraseña debe tener al menos 6 caracteres."
    return "No se pudo completar la operación. Verifica tus datos e inténtalo nuevamente. Si el problema continúa, contacta al soporte."


def pantalla_acceso():
    st.sidebar.title("♟️ Estratega Pro UG-UCE")
    st.sidebar.caption("Planificación Estratégica Inteligente")
    opcion = st.sidebar.radio("Acceso al Sistema", ["Entrar", "Crear Cuenta"])

    st.markdown(
        """
        <div class="ep-hero">
            <div class="ep-hero-left">
                <div class="ep-hero-monogram">♟️</div>
                <div>
                    <div class="ep-hero-title">Estratega Pro UG-UCE</div>
                    <div class="ep-hero-sub">Plataforma ejecutiva de diagnóstico, estrategia, CMI y proyección financiera con IA</div>
                </div>
            </div>
            <div class="ep-badges">
                <span class="ep-badge">📊 9 Módulos Integrados</span>
                <span class="ep-badge ep-badge-gold">🤖 Estratega Guía IA</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col1, col2 = st.columns([1.4, 1])
    with col1:
        if opcion == "Entrar":
            st.subheader("🔐 Iniciar Sesión")
            with st.form("login_form"):
                email = st.text_input("Correo Electrónico", placeholder="consultor@empresa.com")
                password = st.text_input("Contraseña", type="password")
                if st.form_submit_button("Acceder", type="primary", use_container_width=True):
                    if supabase:
                        try:
                            res = supabase.auth.sign_in_with_password({"email": email, "password": password})
                            st.session_state.user = res.user
                            st.session_state.logged_in = True
                            st.rerun()
                        except Exception as e:
                            st.error(_mensaje_error_auth(e))
        else:
            st.subheader("📝 Registro de Nuevo Consultor")
            with st.form("signup_form"):
                nombre = st.text_input("Nombre Completo")
                email = st.text_input("Correo Electrónico", placeholder="consultor@empresa.com")
                password = st.text_input("Contraseña", type="password")
                if st.form_submit_button("Finalizar Registro", type="primary", use_container_width=True):
                    if nombre and email and password and supabase:
                        try:
                            res = supabase.auth.sign_up(
                                {"email": email, "password": password, "options": {"data": {"full_name": nombre}}}
                            )
                            if res.user:
                                st.success("¡Registro exitoso! Ya puedes iniciar sesión.")
                            else:
                                st.error("No se pudo completar el registro.")
                        except Exception as e:
                            st.error(_mensaje_error_auth(e))
                    else:
                        st.warning("Por favor, llena todos los campos.")

    with col2:
        st.info(
            "**¿Qué incluye tu espacio de trabajo?**\n\n"
            "- 📋 Cultura organizacional y organigrama\n"
            "- 🔍 Matrices MADE, MADI, PEST y FODA Cruzado\n"
            "- 🎯 Estrategias, 7 Planes y CMI con IA contextualizada\n"
            "- 💰 Operativización, P&G y Análisis Costo-Beneficio\n"
            "- 📄 Exportación ejecutiva a PDF (APA) y Word"
        )
