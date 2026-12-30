import base64
import html
import streamlit as st


def inject_custom_css():
    """Sistema visual premium para Estratega Pro."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');
        :root {
            --ep-ink: #142b35;
            --ep-deep: #102b35;
            --ep-primary: #176b68;
            --ep-accent: #16a394;
            --ep-lime: #c7e8a2;
            --ep-bg: #f3f7f6;
            --ep-card: #ffffff;
            --ep-border: #e1eae7;
            --ep-muted: #6b7f80;
            --ep-soft: #e9f4f1;
        }
        html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
        .stApp { background: var(--ep-bg); color: var(--ep-ink); }
        [data-testid="stHeader"] { background: rgba(243,247,246,.92); }
        .block-container { padding-top: 1.5rem; padding-bottom: 3rem; max-width: 1440px; }
        section[data-testid="stSidebar"] {
            background: linear-gradient(180deg,#102b35 0%,#163d43 100%);
            border-right: 0;
        }
        section[data-testid="stSidebar"] * { color: #e8f2ef; }
        section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color:#d3e3df; }
        section[data-testid="stSidebar"] [data-testid="stRadio"] label { color:#e8f2ef; }
        section[data-testid="stSidebar"] [data-testid="stSelectbox"] label,
        section[data-testid="stSidebar"] [data-testid="stTextInput"] label { color:#d3e3df; }
        section[data-testid="stSidebar"] hr { border-color:rgba(255,255,255,.14); }
        h1,h2,h3 { font-family:'Manrope',sans-serif !important; color:var(--ep-ink) !important; letter-spacing:-.035em; }
        h1 { font-weight:800 !important; }
        h2,h3 { font-weight:700 !important; }
        p,li { color:#40565b; }
        div[data-testid="stMetric"] {
            background:#fff; border:1px solid var(--ep-border); border-radius:16px;
            padding:16px 18px; box-shadow:0 5px 18px rgba(16,43,53,.045);
        }
        div[data-testid="stMetricLabel"] { color:var(--ep-muted) !important; font-weight:600 !important; }
        div[data-testid="stMetricValue"] { color:var(--ep-ink) !important; font-family:'Manrope',sans-serif; font-weight:800 !important; }
        div[data-testid="stMetricDelta"] { font-weight:600; }
        .stButton>button {
            border-radius:10px !important; border:1px solid #d7e4df !important;
            font-weight:700 !important; min-height:2.55rem; transition:all .18s ease;
        }
        .stButton>button[kind="primary"] {
            background:linear-gradient(135deg,#176b68,#159b8e) !important;
            border:0 !important; color:white !important; box-shadow:0 5px 14px rgba(23,107,104,.18);
        }
        .stButton>button:hover { border-color:#159b8e !important; transform:translateY(-1px); }
        .stTabs [data-baseweb="tab-list"] {
            gap:7px; background:#e8f0ed; padding:6px; border-radius:13px; border:1px solid #dce8e3;
        }
        .stTabs [data-baseweb="tab"] { border-radius:9px; padding:9px 15px; color:#557071; font-weight:700; }
        .stTabs [aria-selected="true"] { background:#176b68 !important; color:white !important; }
        .stTabs [data-baseweb="tab-highlight"] { display:none; }
        div[data-testid="stExpander"] { background:white; border:1px solid var(--ep-border); border-radius:13px; }
        div[data-testid="stForm"] { background:white; border:1px solid var(--ep-border); border-radius:14px; padding:18px; }
        .ep-hero {
            background:linear-gradient(112deg,#102b35 0%,#174b4d 64%,#176b68 100%);
            color:#fff; padding:25px 28px; border-radius:20px; margin:0 0 17px;
            box-shadow:0 12px 30px rgba(16,43,53,.13); display:flex; align-items:center;
            justify-content:space-between; gap:18px; flex-wrap:wrap; position:relative; overflow:hidden;
        }
        .ep-hero:after { content:""; position:absolute; width:250px;height:250px;border:1px solid rgba(255,255,255,.10);border-radius:50%;right:12%;top:-170px; }
        .ep-hero-left { display:flex;align-items:center;gap:17px;z-index:1; }
        .ep-hero-logo { width:58px;height:58px;border-radius:16px;object-fit:cover;background:white;padding:4px; }
        .ep-hero-monogram { width:58px;height:58px;border-radius:16px;background:rgba(199,232,162,.16);border:1px solid rgba(199,232,162,.4);display:flex;align-items:center;justify-content:center;font:800 25px 'Manrope';color:#c7e8a2; }
        .ep-hero-title { margin:0;font:800 1.55rem 'Manrope';color:white !important;letter-spacing:-.04em; }
        .ep-hero-sub { margin:5px 0 0;color:#c5d9d4;font-size:.9rem; }
        .ep-badges { display:flex;gap:8px;align-items:center;flex-wrap:wrap;z-index:1; }
        .ep-badge { padding:7px 12px;border-radius:999px;font-size:.78rem;font-weight:700;background:rgba(255,255,255,.12);color:white;border:1px solid rgba(255,255,255,.18); }
        .ep-badge-gold { background:rgba(199,232,162,.15);border-color:rgba(199,232,162,.4);color:#d8f3b7; }
        .ep-section-kicker { color:#16877c;text-transform:uppercase;letter-spacing:.12em;font-size:.68rem;font-weight:800;margin:0 0 5px; }
        .ep-panel { background:#fff;border:1px solid #e1eae7;border-radius:17px;padding:18px 20px;box-shadow:0 5px 18px rgba(16,43,53,.035);height:100%; }
        .ep-panel-title { color:#142f38;font:800 1.02rem 'Manrope';margin:0 0 5px; }
        .ep-panel-sub { color:#718586;font-size:.82rem;margin:0 0 14px; }
        .ep-step { display:flex;align-items:center;justify-content:space-between;gap:10px;padding:10px 0;border-bottom:1px solid #edf2f0; }
        .ep-step:last-child { border-bottom:0; }
        .ep-step-name { color:#304a4d;font-size:.86rem;font-weight:600; }
        .ep-status { font-size:.72rem;font-weight:800;padding:4px 9px;border-radius:999px;white-space:nowrap; }
        .ep-status-ok { background:#e5f5ed;color:#16734e; }
        .ep-status-pending { background:#f2f4f2;color:#718080; }
        .ep-callout { background:linear-gradient(120deg,#e8f5ef,#f3f8e9);border:1px solid #d9eadb;border-radius:15px;padding:15px 17px;color:#234b43; }
        .ep-callout-label { font-size:.69rem;font-weight:800;text-transform:uppercase;letter-spacing:.1em;color:#398174;margin-bottom:5px; }
        .ep-callout-text { font:700 .96rem 'Manrope';color:#1d4540;line-height:1.45; }
        .ep-number { font:800 1.65rem 'Manrope';color:#142f38; }
        .ep-muted { color:#718586;font-size:.8rem; }
        .st-key-ep-director-panel {
            position: sticky;
            top: 4.25rem;
            align-self: flex-start;
            max-height: calc(100vh - 5.25rem);
            overflow-y: auto;
            padding: 17px 18px;
            background: #ffffff;
            border: 1px solid var(--ep-border);
            border-radius: 17px;
            box-shadow: 0 7px 24px rgba(16,43,53,.055);
        }
        .st-key-ep-director-panel h3 {
            margin-top: 0;
            font-size: 1.08rem;
        }
        @media (max-width: 1050px) {
            .st-key-ep-director-panel {
                position: static;
                max-height: none;
                margin-top: 1rem;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_company_header(empresa_data, empresa_nombre, es_propietario, permiso_actual, porcentaje_plan):
    """Encabezado corporativo de la empresa activa."""
    nombre_safe = html.escape(str(empresa_nombre or (empresa_data or {}).get("nombre") or "Empresa"))
    giro_safe = html.escape(str((empresa_data or {}).get("giro") or "Sector no especificado"))
    if es_propietario:
        rol_badge = "♛ Propietario"
    elif permiso_actual == "editor":
        rol_badge = "✎ Editor"
    else:
        rol_badge = "◉ Lector"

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
                    <div class="ep-hero-sub">{giro_safe}</div>
                </div>
            </div>
            <div class="ep-badges">
                <span class="ep-badge">{rol_badge}</span>
                <span class="ep-badge ep-badge-gold">Avance del plan · {int(porcentaje_plan)}%</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
