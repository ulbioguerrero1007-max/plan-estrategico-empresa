import streamlit as st
import pandas as pd
import sqlite3
import plotly.express as px
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
import io

# --- CONFIGURACIÓN DE PÁGINA ---
st.set_page_config(page_title="Generador Plan Estratégico", layout="wide")

# --- BASE DE DATOS ---
def get_connection():
    conn = sqlite3.connect('estrategia.db', check_same_thread=False)
    return conn

def create_tables():
    conn = get_connection()
    curr = conn.cursor()
    # Tabla Empresa
    curr.execute('''CREATE TABLE IF NOT EXISTS empresa (id INTEGER PRIMARY KEY, nombre TEXT, sector TEXT, 
                    actividad TEXT, anos_operacion INTEGER, ciudad TEXT, empleados INTEGER, 
                    capacidad TEXT, tecnologia TEXT, descripcion TEXT)''')
    # Tabla Finanzas
    curr.execute('''CREATE TABLE IF NOT EXISTS finanzas (id INTEGER PRIMARY KEY, ventas REAL, costos REAL, 
                    gastos REAL, activos REAL, pasivos REAL, inversion REAL, deuda REAL)''')
    # Tabla FODA
    curr.execute('''CREATE TABLE IF NOT EXISTS foda (id INTEGER PRIMARY KEY, tipo TEXT, descripcion TEXT)''')
    # Tablas EFI y EFE
    curr.execute('''CREATE TABLE IF NOT EXISTS efi (id INTEGER PRIMARY KEY, nombre TEXT, peso REAL, calificacion INTEGER)''')
    curr.execute('''CREATE TABLE IF NOT EXISTS efe (id INTEGER PRIMARY KEY, nombre TEXT, peso REAL, calificacion INTEGER)''')
    # Tabla Competidores
    curr.execute('''CREATE TABLE IF NOT EXISTS competidores (id INTEGER PRIMARY KEY, nombre TEXT, precio INTEGER, 
                    calidad INTEGER, servicio INTEGER, garantia INTEGER, tecnologia INTEGER)''")
    # Tabla Objetivos
    curr.execute('''CREATE TABLE IF NOT EXISTS objetivos (id INTEGER PRIMARY KEY, descripcion TEXT, tipo TEXT, meta TEXT)''')
    conn.commit()

create_tables()

# --- FUNCIONES DE AYUDA ---
def save_data(query, params):
    conn = get_connection()
    curr = conn.cursor()
    curr.execute(query, params)
    conn.commit()

def load_data(table):
    conn = get_connection()
    return pd.read_sql(f"SELECT * FROM {table}", conn)

# --- INTERFAZ DE USUARIO ---
st.title("🚀 Sistema de Planeación Estratégica Empresarial")
menu = ["Empresa & Finanzas", "Análisis FODA", "Matrices EFI/EFE", "Competencia & Objetivos", "Dashboard & Exportar"]
choice = st.sidebar.selectbox("Navegación", menu)

if choice == "Empresa & Finanzas":
    st.header("🏢 Información de la Empresa")
    col1, col2 = st.columns(2)
    with col1:
        nombre = st.text_input("Nombre de la Empresa")
        sector = st.selectbox("Sector", ["Industrial", "Servicios", "Comercial", "Tecnología"])
        actividad = st.text_area("Actividad Principal")
    with col2:
        anos = st.number_input("Años de Operación", min_value=0)
        empleados = st.number_input("Número de Empleados", min_value=0)
        ciudad = st.text_input("Ciudad")
    
    if st.button("Guardar Datos Empresa"):
        save_data("INSERT INTO empresa (nombre, sector, actividad, anos_operacion, ciudad, empleados) VALUES (?,?,?,?,?,?)", 
                  (nombre, sector, actividad, anos, ciudad, empleados))
        st.success("Datos guardados")

    st.divider()
    st.header("💰 Datos Financieros")
    f1, f2, f3 = st.columns(3)
    ventas = f1.number_input("Ventas Totales", min_value=0.0)
    costos = f2.number_input("Costos", min_value=0.0)
    gastos = f3.number_input("Gastos", min_value=0.0)
    if st.button("Guardar Finanzas"):
        save_data("INSERT INTO finanzas (ventas, costos, gastos) VALUES (?,?,?)", (ventas, costos, gastos))
        st.success("Finanzas actualizadas")

elif choice == "Análisis FODA":
    st.header("🔍 Matriz FODA")
    tipo = st.selectbox("Tipo", ["Fortaleza", "Oportunidad", "Debilidad", "Amenaza"])
    desc = st.text_input("Descripción del Factor")
    if st.button("Agregar a FODA"):
        save_data("INSERT INTO foda (tipo, descripcion) VALUES (?,?)", (tipo, desc))
    
    df_foda = load_data("foda")
    st.table(df_foda)

elif choice == "Matrices EFI/EFE":
    st.header("📊 Evaluación de Factores")
    tab1, tab2 = st.tabs(["Matriz EFI (Interna)", "Matriz EFE (Externa)"])
    
    with tab1:
        st.subheader("Factores Internos")
        f_nom = st.text_input("Factor Interno (Ej: Talento Humano)")
        f_pes = st.slider("Peso (0.0 a 1.0)", 0.0, 1.0, 0.1)
        f_cal = st.select_slider("Calificación EFI", options=[1, 2, 3, 4], help="1: Debilidad Mayor, 4: Fortaleza Mayor")
        if st.button("Añadir EFI"):
            save_data("INSERT INTO efi (nombre, peso, calificacion) VALUES (?,?,?)", (f_nom, f_pes, f_cal))
        
        df_efi = load_data("efi")
        if not df_efi.empty:
            df_efi['Ponderado'] = df_efi['peso'] * df_efi['calificacion']
            st.dataframe(df_efi)
            st.metric("Total Ponderado EFI", round(df_efi['Ponderado'].sum(), 2))

    with tab2:
        st.subheader("Factores Externos")
        e_nom = st.text_input("Factor Externo (Ej: Inflación)")
        e_pes = st.slider("Peso EFE", 0.0, 1.0, 0.1)
        e_cal = st.select_slider("Calificación EFE", options=[1, 2, 3, 4], help="1: Respuesta Pobre, 4: Respuesta Superior")
        if st.button("Añadir EFE"):
            save_data("INSERT INTO efe (nombre, peso, calificacion) VALUES (?,?,?)", (e_nom, e_pes, e_cal))
        
        df_efe = load_data("efe")
        if not df_efe.empty:
            df_efe['Ponderado'] = df_efe['peso'] * df_efe['calificacion']
            st.dataframe(df_efe)
            st.metric("Total Ponderado EFE", round(df_efe['Ponderado'].sum(), 2))

elif choice == "Competencia & Objetivos":
    st.header("⚔️ Perfil Competitivo")
    with st.expander("Agregar Competidor"):
        c_nom = st.text_input("Nombre Competidor")
        c_pre = st.slider("Precio", 1, 5)
        c_cal = st.slider("Calidad", 1, 5)
        if st.button("Guardar Competidor"):
            save_data("INSERT INTO competidores (nombre, precio, calidad) VALUES (?,?,?)", (c_nom, c_pre, c_cal))
    
    df_comp = load_data("competidores")
    if not df_comp.empty:
        fig = px.bar(df_comp, x="nombre", y=["precio", "calidad"], barmode="group", title="Comparativa de Competencia")
        st.plotly_chart(fig)

elif choice == "Dashboard & Exportar":
    st.header("📉 Resumen Ejecutivo")
    
    # Reporte PDF Simple
    def generate_pdf():
        buffer = io.BytesIO()
        p = canvas.Canvas(buffer, pagesize=letter)
        p.drawString(100, 750, "REPORTE ESTRATÉGICO GENERADO")
        p.drawString(100, 730, f"Empresa: {load_data('empresa')['nombre'].iloc[-1] if not load_data('empresa').empty else 'N/A'}")
        p.showPage()
        p.save()
        return buffer.getvalue()

    col_exp1, col_exp2 = st.columns(2)
    with col_exp1:
        if st.button("Generar PDF"):
            pdf_data = generate_pdf()
            st.download_button("Descargar PDF", data=pdf_data, file_name="plan_estrategico.pdf", mime="application/pdf")
    
    with col_exp2:
        if st.button("Exportar Excel"):
            df_efi = load_data("efi")
            output = io.BytesIO()
            with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
                df_efi.to_excel(writer, sheet_name='Matriz_EFI')
            st.download_button("Descargar Excel", data=output.getvalue(), file_name="estrategia.xlsx")