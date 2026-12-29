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


def render_exportacion():
    ctx = get_active_context()
    empresa_id = ctx["empresa_id"]
    empresa_seleccionada = ctx["empresa_seleccionada"]
    empresa_data = ctx["empresa_data"]
    es_propietario = ctx["es_propietario"]
    es_editor = ctx["es_editor"]
    puede_editar = ctx["puede_editar"]
    permiso_actual = ctx["permiso_actual"]

    st.header("Resumen, Conclusiones y Exportación")

    st.subheader("📄 Generar Documento Final (Formato APA)")
    
    with st.form("pdf_form"):
        col1, col2 = st.columns(2)
        with col1:
            pdf_version = st.text_input("Versión del Plan", value="1.0")
            pdf_elaborado = st.text_input("Elaborado por", value="Consultor Estratégico")
        with col2:
            pdf_revisado = st.text_input("Revisado por", value="Director de Planeación")
            pdf_aprobado = st.text_input("Aprobado por", value="Director General")
        
        st.info(
            "**Estructura del documento generado:**\n\n"
            "- **Resumen Ejecutivo** "
            "- **Plan Estratégico** "
            "- **Anexos** "
        )
        
        submitted_pdf = st.form_submit_button("🚀 Generar PDF Profesional")
    
    # El procesamiento va FUERA del with st.form()
    if submitted_pdf:
        with st.spinner("Generando documento con formato APA. Esto puede tomar un momento..."):
            # Generar PDF con formato profesional
            pdf_buffer = generar_pdf_completo_mejorado(
                empresa_id, 
                pdf_version, 
                pdf_elaborado, 
                pdf_revisado, 
                pdf_aprobado
            )

            if pdf_buffer:
                # Guardar PDF
                st.session_state['pdf_bytes'] = pdf_buffer.getvalue()
                st.session_state['pdf_nombre'] = f"Plan_Estrategico_{empresa_data.get('nombre', 'Empresa')}_V{pdf_version}.pdf"

                st.session_state['pdf_generado'] = True
                st.success("✅ Documento PDF generado correctamente.")
    
    # Mostrar botones de descarga si el documento fue generado
    if st.session_state.get('pdf_generado', False) and 'pdf_bytes' in st.session_state:
        col1, col2, col3 = st.columns([1, 1, 2])
        with col1:
            # Botón descargar PDF
            download_buffer = BytesIO(st.session_state['pdf_bytes'])
            st.download_button(
                label="⬇️ Descargar PDF", 
                data=download_buffer, 
                file_name=st.session_state.get('pdf_nombre', 'plan_estrategico.pdf'), 
                mime="application/pdf",
                type="primary"
            )
        with col2:
            # Botón descargar Word
            if st.button("📄 Generar Word Editable", type="primary"):
                with st.spinner("Generando documento Word con formato profesional..."):
                    word_buffer = generar_word_completo_mejorado(
                        empresa_id, 
                        pdf_version, 
                        pdf_elaborado, 
                        pdf_revisado, 
                        pdf_aprobado
                    )
                    if word_buffer:
                        st.session_state['word_bytes'] = word_buffer.getvalue()
                        st.session_state['word_nombre'] = f"Plan_Estrategico_{empresa_data.get('nombre', 'Empresa')}_V{pdf_version}.docx"
                        st.success("✅ Documento Word generado")
                        st.rerun()
                    else:
                        st.error("Error al generar Word")
            
            if 'word_bytes' in st.session_state:
                st.download_button(
                    label="⬇️ Descargar Word", 
                    data=BytesIO(st.session_state['word_bytes']), 
                    file_name=st.session_state.get('word_nombre', 'plan_estrategico.docx'), 
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    type="secondary"
                )
        with col3:
            # Mensaje actualizado que refleja ambos formatos
            if 'word_bytes' in st.session_state:
                st.success("✅ Ambos documentos listos")
                st.caption("📄 PDF para presentación final | 📝 Word para ediciones")
            else:
                st.success("✅ PDF generado")
                st.caption("Formato APA profesional. Genera el Word si necesitas editar.")
        
        # Botón para generar nuevo documento (FUERA de los columns)
        if st.button("🔄 Generar Nuevo", type="secondary"):
            if 'pdf_bytes' in st.session_state:
                del st.session_state['pdf_bytes']
            if 'pdf_nombre' in st.session_state:
                del st.session_state['pdf_nombre']
            if 'word_bytes' in st.session_state:
                del st.session_state['word_bytes']
            if 'word_nombre' in st.session_state:
                del st.session_state['word_nombre']
            st.session_state['pdf_generado'] = False
            st.rerun()


