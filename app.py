import streamlit as st
import pandas as pd
import sqlite3
import plotly.express as px
import io

# --- CONFIGURACIÓN DE PÁGINA ---
st.set_page_config(page_title="Sistema Estratégico", layout="wide")

# --- CONEXIÓN BASE DE DATOS ---
def get_connection():
    return sqlite3.connect('estrategia_v2.db', check_same_thread=False)

def create_tables():
    conn = get_connection()
    curr = conn.cursor()
    # Empresa
    curr.execute('''CREATE TABLE IF NOT EXISTS empresa 
                    (id INTEGER PRIMARY KEY, nombre TEXT, sector TEXT, actividad TEXT, 
                    anos INTEGER, ciudad TEXT, empleados INTEGER)''')
    # Finanzas
    curr.execute('''CREATE TABLE IF NOT EXISTS finanzas 
                    (id INTEGER PRIMARY KEY, ventas REAL, costos REAL, gastos REAL)''')
    # FODA
    curr.execute('''CREATE TABLE IF NOT EXISTS foda 
                    (id INTEGER PRIMARY KEY, tipo TEXT, descripcion TEXT)''')
    # EFI
    curr.execute('''CREATE TABLE IF NOT EXISTS efi 
                    (id INTEGER PRIMARY KEY, nombre TEXT, peso REAL, calificacion INTEGER)''')
    # EFE
    curr.execute('''CREATE TABLE IF NOT EXISTS efe 
                    (id INTEGER PRIMARY KEY, nombre TEXT, peso REAL, calificacion INTEGER)''')
    # Competidores
    curr.execute('''CREATE TABLE IF NOT EXISTS competidores 
                    (id INTEGER PRIMARY KEY, nombre TEXT, precio INTEGER, calidad INTEGER)''')
    # Objetivos
    curr.execute('''CREATE TABLE IF NOT EXISTS objetivos 
                    (id INTEGER PRIMARY KEY, descripcion TEXT, tipo TEXT, meta TEXT)''')
    conn.commit()

create_tables()

# --- FUNCIONES ---
def save_data(query, params):
    conn = get_connection()
    curr = conn.cursor()
    curr.execute(query, params)
    conn.commit()

def load_data(table):
    conn = get_connection()
    return pd.read_sql(f"SELECT * FROM {table}", conn)

# --- INTERFAZ ---
st.title("🚀 Generador de Plan Estratégico")
menu = ["Datos Empresa", "Análisis FODA", "Matrices EFI/EFE", "Competencia", "Exportar"]
choice = st.sidebar.radio("Menú Principal", menu)

if choice == "Datos Empresa":
    st.header("🏢 Perfil Corporativo")
    with st.form("form_empresa"):
        col1, col2 = st.columns(2)
        nombre = col1.text_input("Nombre Empresa")
        sector = col1.selectbox("Sector", ["Industrial", "Servicios", "Comercial"])
        anos = col2.number_input("Años", 0)
        ciudad = col2.text_input("Ciudad")
        enviar = st.form_submit_button("Guardar Datos")
        if enviar:
            save_data("INSERT INTO empresa (nombre, sector, anos, ciudad) VALUES (?,?,?,?)", (nombre, sector, anos, ciudad))
            st.success("Guardado correctamente")

elif choice == "Análisis FODA":
    st.header("🔍 Factores FODA")
    with st.form("form_foda"):
        tipo = st.selectbox("Tipo", ["Fortaleza", "Oportunidad", "Debilidad", "Amenaza"])
        desc = st.text_input("Descripción")
        if st.form_submit_button("Agregar"):
            save_data("INSERT INTO foda (tipo, descripcion) VALUES (?,?)", (tipo, desc))
    
    st.table(load_data("foda"))

elif choice == "Matrices EFI/EFE":
    st.header("📊 Evaluación de Factores")
    m_tipo = st.selectbox("Seleccione Matriz", ["EFI (Interna)", "EFE (Externa)"])
    
    with st.form("form_matrices"):
        f_nom = st.text_input("Nombre del Factor")
        f_pes = st.number_input("Peso (ej: 0.10)", 0.0, 1.0, 0.05)
        f_cal = st.slider("Calificación", 1, 4)
        if st.form_submit_button("Añadir Factor"):
            tabla = "efi" if "EFI" in m_tipo else "efe"
            save_data(f"INSERT INTO {tabla} (nombre, peso, calificacion) VALUES (?,?,?)", (f_nom, f_pes, f_cal))

    df = load_data("efi" if "EFI" in m_tipo else "efe")
    if not df.empty:
        df['Ponderado'] = df['peso'] * df['calificacion']
        st.dataframe(df)
        st.metric("Resultado Total", round(df['Ponderado'].sum(), 2))

elif choice == "Competencia":
    st.header("⚔️ Análisis de Competidores")
    with st.form("form_comp"):
        c_nom = st.text_input("Competidor")
        c_pre = st.slider("Precio (1-5)", 1, 5)
        c_cal = st.slider("Calidad (1-5)", 1, 5)
        if st.form_submit_button("Guardar"):
            save_data("INSERT INTO competidores (nombre, precio, calidad) VALUES (?,?,?)", (c_nom, c_pre, c_cal))
    
    df_c = load_data("competidores")
    if not df_c.empty:
        fig = px.bar(df_c, x="nombre", y=["precio", "calidad"], barmode="group")
        st.plotly_chart(fig)

elif choice == "Exportar":
    st.header("📥 Descargar Datos")
    df_efi = load_data("efi")
    if st.button("Preparar Excel"):
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
            df_efi.to_excel(writer, sheet_name='EFI')
        st.download_button("Descargar Excel", data=output.getvalue(), file_name="plan.xlsx")
