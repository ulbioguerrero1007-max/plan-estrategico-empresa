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


def render_estrategia():
    ctx = get_active_context()
    empresa_id = ctx["empresa_id"]
    empresa_seleccionada = ctx["empresa_seleccionada"]
    empresa_data = ctx["empresa_data"]
    es_propietario = ctx["es_propietario"]
    es_editor = ctx["es_editor"]
    puede_editar = ctx["puede_editar"]
    permiso_actual = ctx["permiso_actual"]

        st.header("🎯 Formulación de Estrategias")

        df_estrategias = get_datos_tabla('estrategias_generadas', empresa_id)
        df_foda_estrategia = get_datos_tabla('foda_cruzado', empresa_id)

        if df_estrategias.empty:
            st.info("No hay estrategias generadas. Utiliza el botón de abajo para generarlas automáticamente con IA basándote en el contexto de tu empresa y el análisis FODA.")

            enfoque_estrategias = st.text_input(
                "🎯 Enfoque o restricción opcional para la IA",
                placeholder="Ej: Priorizar estrategias de bajo presupuesto, ventas B2B o canales digitales...",
                key="enfoque_estrategias_input",
                disabled=not puede_editar,
            )

            if st.button("🤖 Generar Estrategias con IA (3 por cuadrante = 12 estrategias)", disabled=not puede_editar, type="primary"):
                if df_foda_estrategia.empty:
                    st.error("Primero debes cargar los datos del FODA Cruzado en la pestaña anterior.")
                else:
                    with st.spinner("Generando 12 estrategias realistas (3 por cuadrante) con 5 actividades cada una..."):
                        estrategias_list, resultado = generar_estrategias_ia(
                            df_foda_estrategia,
                            empresa_id,
                            instruccion_extra=enfoque_estrategias,
                        )

                        with st.expander("🔍 Ver respuesta cruda de la IA (debug)"):
                            st.text(resultado)

                        # Si tenemos estrategias, guardar
                        if len(estrategias_list) >= 4:  # Mínimo 4 estrategias (1 por cuadrante)
                            try:
                                # Asegurar distribución por cuadrante
                                cuadrantes_tiene = set([e['cuadrante'] for e in estrategias_list])

                                # Si faltan cuadrantes, duplicar algunas estrategias
                                for cuad in ['FO', 'FA', 'DO', 'DA']:
                                    if cuad not in cuadrantes_tiene:
                                        # Clonar una estrategia existente y cambiar cuadrante
                                        if estrategias_list:
                                            clon = estrategias_list[0].copy()
                                            clon['cuadrante'] = cuad
                                            clon['estrategia'] = f"[{cuad}] " + clon['estrategia']
                                            estrategias_list.append(clon)

                                # Guardar máximo 12
                                estrategias_list = estrategias_list[:12]

                                # Guardar en Supabase
                                supabase.table('estrategias_generadas').delete().eq('empresa_id', empresa_id).execute()
                                supabase.table('estrategias_generadas').insert(estrategias_list).execute()

                                total_actividades = sum([len([a for a in est['actividades'].split(';') if a.strip()]) for est in estrategias_list])
                                st.success(f"✅ {len(estrategias_list)} estrategias guardadas exitosamente.")
                                st.info(f"📋 Total de actividades: {total_actividades}")
                                st.rerun()
                            except Exception as e:
                                st.error(f"Error al guardar estrategias: {e}")
                                st.error(f"Detalle: {str(e)}")
                        else:
                            st.error(f"No se pudieron parsear suficientes estrategias. Solo se encontraron {len(estrategias_list)} válidas.")
                            st.write("Estrategias parseadas:")
                            for i, est in enumerate(estrategias_list):
                                st.write(f"{i+1}. {est['cuadrante']}: {est['estrategia'][:50]}...")

                            # Opción de fallback: crear estrategias genéricas
                            if st.button("⚠️ Crear estrategias de emergencia (genéricas)"):
                                estrategias_emergencia = []
                                planes_ciclo = ["Plan Operativo", "Plan Administrativo", "Plan Tecnológico", "Plan Financiero"]

                                for cuad in ['FO', 'FA', 'DO', 'DA']:
                                    for i in range(3):
                                        estrategias_emergencia.append({
                                            'empresa_id': empresa_id,
                                            'cuadrante': cuad,
                                            'estrategia': f"Estrategia {cuad}-{i+1}: Implementar acciones prioritarias del cuadrante {cuad}",
                                            'importancia': 'Alta' if i == 0 else 'Media',
                                            'actividades': 'Análisis inicial;Planificación detallada;Implementación phase 1;Monitoreo de resultados;Ajustes y optimización',
                                            'plan_asignado': planes_ciclo[i % 4]
                                        })

                                try:
                                    supabase.table('estrategias_generadas').delete().eq('empresa_id', empresa_id).execute()
                                    supabase.table('estrategias_generadas').insert(estrategias_emergencia).execute()
                                    st.success("✅ Estrategias de emergencia creadas. Edítalas manualmente.")
                                    st.rerun()
                                except Exception as e2:
                                    st.error(f"Error al crear emergencia: {e2}")
        else:
            # ESTE BLOQUE ES CRUCIAL - Aquí se muestran las estrategias existentes
            # Mostrar estrategias existentes en editor
            st.success(f"Se encontraron {len(df_estrategias)} estrategias generadas.")

            # Calcular total de actividades
            total_actividades = 0
            for _, est in df_estrategias.iterrows():
                acts = str(est.get('actividades', ''))
                total_actividades += len([a for a in acts.split(';') if a.strip()])

            st.info(f"📋 Total de actividades: {total_actividades} (objetivo: 60 actividades = 12 estrategias × 5 actividades)")

            st.write("**Editar Estrategias:**")

            edited_df = st.data_editor(
                df_estrategias.drop(columns=['id', 'empresa_id'], errors='ignore'), 
                num_rows="dynamic", 
                key="editor_estrategias", 
                use_container_width=True,
                disabled=not puede_editar,
                column_config={
                    "cuadrante": st.column_config.SelectboxColumn("Cuadrante", options=["FO", "FA", "DO", "DA"]),
                    "importancia": st.column_config.SelectboxColumn("Importancia", options=["Alta", "Media Alta", "Media Baja", "Baja"]),
                    "plan_asignado": st.column_config.SelectboxColumn("Plan Asignado", 
                        options=["Plan Administrativo", "Plan Operativo", "Plan Tecnológico", "Plan Financiero", 
                                "Plan de Monitoreo y control", "Plan de Mejora", "Plan de Contingencia"]),
                    "estrategia": st.column_config.TextColumn("Estrategia", width="large"),
                    "actividades": st.column_config.TextColumn("Actividades (separar con ;)", width="large")
                }
            )

            col1, col2, col3 = st.columns(3)
            with col1:
                if st.button("💾 Guardar Cambios", disabled=not puede_editar):
                    try:
                        supabase.table('estrategias_generadas').delete().eq('empresa_id', empresa_id).execute()
                        if not edited_df.empty:
                            df_to_save = edited_df.copy()
                            df_to_save['empresa_id'] = empresa_id
                            supabase.table('estrategias_generadas').insert(df_to_save.to_dict(orient='records')).execute()
                        st.success("Estrategias actualizadas."); 
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error al guardar estrategias: {e}")
            with col2:
                if st.button("🗑️ Eliminar Todas", type="secondary", disabled=not puede_editar):
                    try:
                        supabase.table('estrategias_generadas').delete().eq('empresa_id', empresa_id).execute()
                        st.success("Estrategias eliminadas."); 
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error al eliminar: {e}")
            with col3:
                if st.button("🔄 Regenerar con IA", disabled=not puede_editar):
                    # Eliminar actuales y regenerar
                    try:
                        supabase.table('estrategias_generadas').delete().eq('empresa_id', empresa_id).execute()
                        st.rerun()
                    except:
                        pass

    # --- PESTAÑA 4: PLANES ESTRATÉGICOS ---
