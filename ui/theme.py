import base64
import html
import streamlit as st


def inject_custom_css():
    """Inyecta el sistema de diseño ejecutivo moderno en Streamlit."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        :root {
            --ep-navy: #0f1f33;
            --ep-primary: #1e3a5f;
            --ep-accent: #2563eb;
            --ep-gold: #c9a227;
            --ep-success: #059669;
            --ep-bg: #f4f7fb;
            --ep-card: #ffffff;
            --ep-border: #e2e8f0;
            --ep-text: #1e293b;
            --ep-muted: #64748b;
        }

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
        }

        .stApp {
            background-color: var(--ep-bg);
        }

        /* Sidebar refinado */
        section[data-testid="stSidebar"] {
            background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
            border-right: 1px solid var(--ep-border);
        }

        /* Títulos con jerarquía ejecutiva */
        h1, h2 {
            color: var(--ep-navy) !important;
            font-weight: 700 !important;
            letter-spacing: -0.02em;
        }
        h3 {
            color: var(--ep-primary) !important;
            font-weight: 600 !important;
        }

        /* Tarjetas de métricas elevadas */
        div[data-testid="stMetric"] {
            background: var(--ep-card);
            border: 1px solid var(--ep-border);
            border-radius: 12px;
            padding: 14px 16px;
            box-shadow: 0 2px 8px rgba(15, 31, 51, 0.04);
            transition: transform 0.15s ease, box-shadow 0.15s ease;
        }
        div[data-testid="stMetric"]:hover {
            transform: translateY(-2px);
            box-shadow: 0 6px 16px rgba(15, 31, 51, 0.08);
        }
        div[data-testid="stMetricLabel"] {
            color: var(--ep-muted) !important;
            font-size: 0.82rem !important;
            font-weight: 600 !important;
        }
        div[data-testid="stMetricValue"] {
            color: var(--ep-navy) !important;
            font-weight: 700 !important;
        }

        /* Pestañas estilo cápsula moderna */
        .stTabs [data-baseweb="tab-list"] {
            gap: 6px;
            background: var(--ep-card);
            padding: 6px;
            border-radius: 12px;
            border: 1px solid var(--ep-border);
            box-shadow: 0 1px 4px rgba(15, 31, 51, 0.04);
            overflow-x: auto;
        }
        .stTabs [data-baseweb="tab"] {
            border-radius: 8px;
            padding: 8px 14px;
            font-weight: 500;
            color: var(--ep-muted);
            border: none !important;
            background: transparent;
            transition: all 0.15s ease;
        }
        .stTabs [data-baseweb="tab"]:hover {
            background: #eef2f7;
            color: var(--ep-navy);
        }
        .stTabs [aria-selected="true"] {
            background: var(--ep-primary) !important;
            color: #ffffff !important;
            font-weight: 600 !important;
            box-shadow: 0 2px 6px rgba(30, 58, 95, 0.25);
        }
        .stTabs [data-baseweb="tab-highlight"] {
            display: none !important;
        }

        /* Botones modernos */
        .stButton > button {
            border-radius: 8px !important;
            font-weight: 600 !important;
            min-height: 2.6rem;
            transition: all 0.15s ease !important;
        }
        .stButton > button[kind="primary"] {
            background: linear-gradient(135deg, #1e3a5f 0%, #2563eb 100%) !important;
            border: none !important;
            box-shadow: 0 3px 10px rgba(37, 99, 235, 0.22);
        }
        .stButton > button[kind="primary"]:hover {
            box-shadow: 0 5px 14px rgba(37, 99, 235, 0.32);
            transform: translateY(-1px);
        }

        /* Expanders y formularios como tarjetas limpias */
        div[data-testid="stExpander"] {
            background: var(--ep-card);
            border: 1px solid var(--ep-border) !important;
            border-radius: 12px !important;
            box-shadow: 0 1px 4px rgba(15, 31, 51, 0.03);
        }
        div[data-testid="stForm"] {
            background: var(--ep-card);
            border: 1px solid var(--ep-border);
            border-radius: 12px;
            padding: 18px;
            box-shadow: 0 2px 8px rgba(15, 31, 51, 0.04);
        }

        /* Banner Hero corporativo */
        .ep-hero {
            background: linear-gradient(135deg, #0f1f33 0%, #1e3a5f 65%, #2c5282 100%);
            color: #ffffff;
            padding: 20px 24px;
            border-radius: 14px;
            margin-bottom: 14px;
            box-shadow: 0 8px 24px rgba(15, 31, 51, 0.14);
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 16px;
            flex-wrap: wrap;
        }
        .ep-hero-left {
            display: flex;
            align-items: center;
            gap: 16px;
        }
        .ep-hero-logo {
            width: 56px;
            height: 56px;
            border-radius: 12px;
            object-fit: cover;
            background: #ffffff;
            padding: 4px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.2);
        }
        .ep-hero-monogram {
            width: 56px;
            height: 56px;
            border-radius: 12px;
            background: rgba(255,255,255,0.14);
            border: 1px solid rgba(255,255,255,0.25);
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 24px;
            font-weight: 700;
            color: #facc15;
        }
        .ep-hero-title {
            margin: 0;
            font-size: 1.45rem;
            font-weight: 700;
            color: #ffffff !important;
            line-height: 1.2;
        }
        .ep-hero-sub {
            margin: 4px 0 0 0;
            font-size: 0.9rem;
            color: #cbd5e1;
        }
        .ep-badges {
            display: flex;
            gap: 8px;
            align-items: center;
            flex-wrap: wrap;
        }
        .ep-badge {
            padding: 5px 12px;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 600;
            background: rgba(255,255,255,0.14);
            color: #ffffff;
            border: 1px solid rgba(255,255,255,0.22);
        }
        .ep-badge-gold {
            background: rgba(201, 162, 39, 0.22);
            border-color: rgba(201, 162, 39, 0.55);
            color: #fde68a;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_company_header(empresa_data, empresa_nombre, es_propietario, permiso_actual, porcentaje_plan):
    """Renderiza el encabezado ejecutivo superior con logo, giro y rol."""
    nombre_safe = html.escape(str(empresa_nombre or (empresa_data or {}).get("nombre") or "Empresa"))
    giro_safe = html.escape(str((empresa_data or {}).get("giro") or "Sector no especificado"))

    if es_propietario:
        rol_badge = "👑 Propietario"
    elif permiso_actual == "editor":
        rol_badge = "✏️ Editor"
    else:
        rol_badge = "👁️ Lector"

    logo_html = None
    logo_b64 = (empresa_data or {}).get("logo")
    if isinstance(logo_b64, str) and logo_b64.strip():
        try:
            base64.b64decode(logo_b64, validate=True)
            logo_html = f'<img class="ep-hero-logo" src="data:image/png;base64,{logo_b64}" alt="Logo" />'
        except Exception:
            logo_html = None

    if not logo_html:
        inicial = html.escape((nombre_safe[:1] or "E").upper())
        logo_html = f'<div class="ep-hero-monogram">{inicial}</div>'

    st.markdown(
        f"""
        <div class="ep-hero">
            <div class="ep-hero-left">
                {logo_html}
                <div>
                    <div class="ep-hero-title">{nombre_safe}</div>
                    <div class="ep-hero-sub">🏢 {giro_safe}</div>
                </div>
            </div>
            <div class="ep-badges">
                <span class="ep-badge">{rol_badge}</span>
                <span class="ep-badge ep-badge-gold">📈 Avance: {int(porcentaje_plan)}%</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
