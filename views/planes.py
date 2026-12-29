import io
import re
import time
import unicodedata
from io import BytesIO, StringIO

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from exports.pdf_export import generar_pdf_completo_mejorado
from exports.word_export import generar_word_completo_mejorado
from services.ai_service import (
    construir_contexto_empresa,
    generar_analisis,
    generar_analisis_ia,
    generar_cuadro_de_mando_ia,
    generar_estrategias_ia,
    generar_planes_maestros_ia,
    generar_planes_por_plantilla,
    generar_respuesta_ia,
    get_ia_client,
)
from services.supabase_service import (
    get_datos_empresa,
    get_datos_tabla,
    guardar_analisis_db,
    mostrar_imagen_bd,
    reemplazar_filas_seguro,
    save_image,
    supabase,
)
from ui.components import (
    init_lista_session_state,
    mostrar_ultimo_analisis_guardado,
    render_lista_dinamica,
)
from ui.context import get_active_context
from ui.progress_tracker import cargar_plantilla_diagnostico_demo
from utils.charts import generar_grafico_foda_radar_peso
from utils.foda_utils import analizar_foda, analizar_foda_peso


def render_planes():
    ctx = get_active_context()
    empresa_id = ctx["empresa_id"]
    empresa_seleccionada = ctx["empresa_seleccionada"]
    empresa_data = ctx["empresa_data"]
    es_propietario = ctx["es_propietario"]
    es_editor = ctx["es_editor"]
    puede_editar = ctx["puede_editar"]
    permiso_actual = ctx["permiso_actual"]

        st.header("📋 Planes Estratégicos Funcionales")

        # Importar re al inicio de la pestaña para evitar UnboundLocalError
        import re

        # Obtener datos necesarios para contextualizar
        df_foda_temp = get_datos_tabla('foda_cruzado', empresa_id)
        analisis_df_temp, _, estrategia_principal, puntajes_foda = analizar_foda_peso(df_foda_temp)
        df_estrategias_planes = get_datos_tabla('estrategias_generadas', empresa_id)
        empresa_datos = get_datos_empresa(empresa_id)

        # Calcular puntaje PEST para contexto
        df_pest_temp = get_datos_tabla('matrices', empresa_id, tipo_matriz_filter='PEST')
        pest_total = df_pest_temp['valor_ponderado'].sum() if not df_pest_temp.empty else 0

        # Determinar contexto estratégico
        es_ofensiva = "Ofensiva" in str(estrategia_principal)
        es_adaptativa = "Adaptativa" in str(estrategia_principal)
        es_defensiva = "Defensiva" in str(estrategia_principal)
        es_supervivencia = "Supervivencia" in str(estrategia_principal)

        contexto_empresa = {
            'nombre': empresa_datos.get('nombre', 'La empresa'),
            'giro': empresa_datos.get('giro', 'su sector'),
            'estrategia_principal': estrategia_principal or 'No definida',
            'pest_total': pest_total,
            'postura': 'crecimiento' if (es_ofensiva or es_adaptativa) else 'consolidación/defensa'
        }

        st.info(f"""
        **Contexto Estratégico Detectado:**
        - Estrategia Principal: **{contexto_empresa['estrategia_principal']}**
        - Postura: **{contexto_empresa['postura'].upper()}**
        - Entorno PEST: **{'Favorable' if pest_total > 2.5 else 'Desafiante'}** ({pest_total:.2f})
        """)

        col1, col2 = st.columns([2, 1])
        with col1:
            enfoque_planes = st.text_input(
                "🎯 Enfoque o ajuste para los 7 planes (opcional)",
                placeholder="Ej: Presupuesto conservador, enfoque en automatización e IA, horizonte 12 meses...",
                key="enfoque_planes_input",
                disabled=not puede_editar,
            )
            if st.button("🤖 Generar 7 Planes Funcionales Profesionales", disabled=not puede_editar, type="primary"):
                with st.spinner("Elaborando planes estratégicos detallados con IA. Esto puede tomar 1-2 minutos..."):
                    contexto_estrategias = ""
                    if not df_estrategias_planes.empty:
                        for idx, row in df_estrategias_planes.iterrows():
                            contexto_estrategias += f"\n{idx+1}. [{row['cuadrante']}] {row['estrategia']} -> {row['plan_asignado']}"

                    planes_generados = generar_planes_maestros_ia(
                        contexto_empresa,
                        contexto_estrategias,
                        empresa_id=empresa_id,
                        instruccion_extra=enfoque_planes,
                    )
                    st.session_state['planes_maestros_generados'] = planes_generados
                    st.success("✅ Planes funcionales generados con éxito")
                    st.rerun()

        with col2:
            st.caption("""
            **Los 7 Planes Funcionales:**
            1. 📊 Administrativo
            2. ⚙️ Operativo
            3. 💻 Tecnológico
            4. 💰 Financiero
            5. 📈 Monitoreo y Control
            6. 🚀 Mejora
            7. 🛡️ Contingencia
            """)

        # Mostrar y editar planes
        planes_actuales = st.session_state.get('planes_maestros_generados', empresa_data.get('analisis_operativo', ''))

        if planes_actuales:
            st.divider()
            st.subheader("📄 Planes Estratégicos Funcionales - Documento Maestro")

            # Mostrar en tabs los 7 planes si se detectan en el texto
            planes_str = str(planes_actuales)
            if "===" in planes_str:
                # Intentar dividir por planes
                try:
                    # Patrón más flexible para detectar planes
                    patron_planes = r'={2,}\s*(PLAN\s+[A-ZÁÉÍÓÚÑa-záéíóúñ]+(?:\s+[A-ZÁÉÍÓÚÑa-záéíóúñ]+)*)\s*={2,}'
                    planes_secciones = re.split(patron_planes, planes_str, flags=re.IGNORECASE)

                    if len(planes_secciones) > 1:
                        # Crear tabs para cada plan detectado
                        nombres_planes = []
                        contenidos_planes = []

                        for i in range(1, len(planes_secciones), 2):
                            if i < len(planes_secciones):
                                nombre = planes_secciones[i].strip()
                                contenido = planes_secciones[i+1] if i+1 < len(planes_secciones) else ""
                                # Limpiar nombre
                                nombre_limpio = re.sub(r'[^\w\s-]', '', nombre).strip()
                                if nombre_limpio and len(nombre_limpio) < 60:
                                    nombres_planes.append(nombre_limpio)
                                    contenidos_planes.append(contenido)

                        if nombres_planes:
                            tabs_planes = st.tabs(nombres_planes)
                            for tab, nombre, contenido in zip(tabs_planes, nombres_planes, contenidos_planes):
                                with tab:
                                    st.markdown(f"### {nombre}")
                                    st.markdown(contenido)

                                    # Botón para copiar contenido específico
                                    key_segura = re.sub(r'[^\w]', '_', nombre)[:30]
                                    if st.button(f"📋 Copiar contenido", key=f"copy_{key_segura}"):
                                        st.code(contenido, language='markdown')
                        else:
                            st.info("Se generaron los planes pero no se pudieron separar automáticamente. Revisa el documento completo abajo.")
                    else:
                        st.info("No se detectaron separadores de planes. Mostrando documento completo.")

                except Exception as e:
                    st.warning(f"No se pudieron dividir los planes automáticamente: {e}")
                    st.info("Mostrando documento completo para edición manual.")

            # Editor completo
            with st.form("form_planes_maestros"):
                st.write("**Editar Documento Completo de Planes:**")
                planes_editados = st.text_area(
                    "Planes Estratégicos Funcionales", 
                    value=planes_str, 
                    height=800, 
                    disabled=not puede_editar,
                    help="Edite los 7 planes funcionales. Use === NOMBRE DEL PLAN === para separar secciones."
                )

                col_save, col_regen = st.columns(2)
                with col_save:
                    submitted_save = st.form_submit_button("💾 Guardar Planes Maestros", disabled=not puede_editar)
                    if submitted_save:
                        guardar_analisis_db(empresa_id, 'operativo', planes_editados)
                        st.session_state['planes_maestros_generados'] = planes_editados

                with col_regen:
                    submitted_regen = st.form_submit_button("🔄 Regenerar Todo", disabled=not puede_editar)
                    if submitted_regen:
                        if 'planes_maestros_generados' in st.session_state:
                            del st.session_state['planes_maestros_generados']
                        st.rerun()

            # Vista previa estructurada
            with st.expander("📊 Ver Resumen Estructurado de Planes"):
                try:
                    # Extraer KPIs mencionados
                    kpis_encontrados = re.findall(r'KPI\s*\d*[:.-]\s*([^\n|]+)', planes_str, re.IGNORECASE)
                    if kpis_encontrados:
                        st.write("**KPIs Detectados (primeros 20):**")
                        for i, kpi in enumerate(kpis_encontrados[:20], 1):
                            texto_kpi = kpi.strip()[:100]
                            st.write(f"{i}. {texto_kpi}...")

                    # Contar estrategias
                    estrategias_count = len(re.findall(r'^[A-Z][.-]\s+', planes_str, re.MULTILINE))
                    col_m1, col_m2, col_m3 = st.columns(3)
                    with col_m1:
                        st.metric("Estrategias Detectadas", estrategias_count)

                    # Contar planes
                    planes_count = len(re.findall(r'={2,}\s*PLAN', planes_str, re.IGNORECASE))
                    with col_m2:
                        st.metric("Planes Detectados", planes_count if planes_count > 0 else "No detectado")

                    # Contar objetivos
                    objetivos_count = len(re.findall(r'^\s*[-•]\s*Objetivo', planes_str, re.MULTILINE | re.IGNORECASE))
                    with col_m3:
                        st.metric("Objetivos Detectados", objetivos_count)

                except Exception as e:
                    st.error(f"Error al analizar el contenido: {e}")

        else:
            st.info("""
            👆 **Haz clic en "Generar 7 Planes Funcionales Profesionales"** para crear:

            **Plan Administrativo**: Estructura organizacional, gestión del talento, cultura corporativa

            **Plan Operativo**: Procesos productivos, cadena de suministro, calidad, logística

            **Plan Tecnológico**: Infraestructura digital, transformación digital, ciberseguridad, innovación

            **Plan Financiero**: Presupuesto, flujo de caja, inversión, rentabilidad, control financiero

            **Plan de Monitoreo y Control**: Dashboards, indicadores, auditorías, seguimiento estratégico

            **Plan de Mejora**: Metodologías (Kaizen, Six Sigma), optimización continua, capacitación

            **Plan de Contingencia**: Gestión de riesgos, continuidad del negocio, planes de respuesta
            """)

        # Mostrar último guardado
        mostrar_ultimo_analisis_guardado(empresa_data, 'operativo')        

    # --- PESTAÑA 5: CMI/INDICADORES ---
