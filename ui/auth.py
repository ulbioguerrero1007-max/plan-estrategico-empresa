from datetime import datetime, timezone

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


PRIVACY_VERSION = "2027-01-v1"


def guardar_preferencias_privacidad(acepta_privacidad, permite_ia, user=None):
    """Guarda aceptación del aviso y consentimiento IA en metadatos del usuario."""
    user = user or st.session_state.get("user")
    if not user:
        raise PermissionError("No existe una sesión autenticada.")
    if not acepta_privacidad:
        raise ValueError("Debes aceptar el aviso de privacidad para utilizar la cuenta.")

    metadata = dict(getattr(user, "user_metadata", {}) or {})
    now = datetime.now(timezone.utc).isoformat()
    version_changed = metadata.get("privacy_policy_version") != PRIVACY_VERSION
    metadata.update({
        "privacy_policy_accepted": True,
        "privacy_policy_version": PRIVACY_VERSION,
        "privacy_policy_accepted_at": now if version_changed else (
            metadata.get("privacy_policy_accepted_at") or now
        ),
        "ai_data_processing_consent": bool(permite_ia),
        "ai_data_processing_consent_updated_at": now,
        "ai_data_processing_consent_at": now if permite_ia else None,
    })
    response = supabase.auth.update_user({"data": metadata})
    return getattr(response, "user", None) or user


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

    with st.expander("Aviso de privacidad y procesamiento externo mediante IA"):
        st.markdown(
            "Estratega Pro utiliza Supabase para autenticación y almacenamiento. "
            "Cuando autorizas IA, los prompts y el contexto que la función incorpora se envían a Google Gemini; "
            "pueden incluir datos empresariales, estrategias e información financiera. "
            "No ingreses contraseñas, datos de tarjetas ni información sensible. "
            "El consentimiento de IA es opcional y revocable desde el apartado Privacidad y uso de IA. "
            "La política completa está en docs/PRIVACIDAD_Y_IA.md."
        )

    col1, col2 = st.columns([1.4, 1])
    with col1:
        if opcion == "Entrar":
            st.subheader("🔐 Iniciar Sesión")
            with st.form("login_form"):
                email = st.text_input("Correo Electrónico", placeholder="consultor@empresa.com")
                password = st.text_input("Contraseña", type="password")
                acepta_privacidad = st.checkbox(
                    "He leído y acepto el Aviso de privacidad y uso de IA."
                )
                permite_ia = st.checkbox(
                    "Autorizo el procesamiento externo de los datos que solicite analizar mediante Google Gemini (opcional).",
                    value=False,
                )
                st.caption("El consentimiento para IA es opcional. Sin él, las funciones generativas quedan bloqueadas.")
                if st.form_submit_button("Acceder", type="primary", use_container_width=True):
                    if not acepta_privacidad:
                        st.warning("Debes aceptar el Aviso de privacidad para continuar.")
                    elif supabase:
                        try:
                            res = supabase.auth.sign_in_with_password({"email": email, "password": password})
                            user = guardar_preferencias_privacidad(
                                acepta_privacidad, permite_ia, user=res.user
                            )
                            st.session_state.user = user
                            st.session_state.logged_in = True
                            st.rerun()
                        except Exception:
                            try:
                                supabase.clear_session()
                            except Exception:
                                pass
                            st.error(
                                "No se pudo completar el acceso o guardar las preferencias de privacidad. "
                                "Verifica tus datos e inténtalo nuevamente."
                            )
        else:
            st.subheader("📝 Registro de Nuevo Consultor")
            with st.form("signup_form"):
                nombre = st.text_input("Nombre Completo")
                email = st.text_input("Correo Electrónico", placeholder="consultor@empresa.com")
                password = st.text_input("Contraseña", type="password")
                acepta_privacidad = st.checkbox(
                    "He leído y acepto el Aviso de privacidad y uso de IA."
                )
                permite_ia = st.checkbox(
                    "Autorizo el procesamiento externo de datos empresariales mediante Gemini (opcional).",
                    value=False,
                )
                if st.form_submit_button("Finalizar Registro", type="primary", use_container_width=True):
                    if not acepta_privacidad:
                        st.warning("Debes aceptar el Aviso de privacidad para crear una cuenta.")
                    elif nombre and email and password and supabase:
                        try:
                            now = datetime.now(timezone.utc).isoformat()
                            metadata = {
                                "full_name": nombre,
                                "privacy_policy_accepted": True,
                                "privacy_policy_version": PRIVACY_VERSION,
                                "privacy_policy_accepted_at": now,
                                "ai_data_processing_consent": bool(permite_ia),
                                "ai_data_processing_consent_updated_at": now,
                                "ai_data_processing_consent_at": now if permite_ia else None,
                            }
                            res = supabase.auth.sign_up(
                                {"email": email, "password": password, "options": {"data": metadata}}
                            )
                            if res.user:
                                st.success("Registro recibido. Verifica tu correo si la confirmación está habilitada.")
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
