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


def render_semaforizacion():
    ctx = get_active_context()
    empresa_id = ctx["empresa_id"]
    empresa_seleccionada = ctx["empresa_seleccionada"]
    empresa_data = ctx["empresa_data"]
    es_propietario = ctx["es_propietario"]
    es_editor = ctx["es_editor"]
    puede_editar = ctx["puede_editar"]
    permiso_actual = ctx["permiso_actual"]

            st.header("🚦 Análisis de Semaforización Estratégica")
            st.markdown("""
            *Análisis inteligente del estado de tus estrategias basado en el CMI, FODA y contexto empresarial*
            """)

            import re

            # Obtener todos los datos necesarios automáticamente
            df_cmi = get_datos_tabla('estrategias_generadas', empresa_id)
            df_foda = get_datos_tabla('foda_cruzado', empresa_id)
            df_pest = get_datos_tabla('matrices', empresa_id, tipo_matriz_filter='PEST')
            empresa_info = get_datos_empresa(empresa_id)

            # Verificar si hay datos suficientes
            if df_cmi.empty:
                st.warning("⚠️ No hay estrategias ni CMI configurado. Genera primero el CMI en la pestaña anterior.")
                st.stop()

            # Calcular métricas de contexto automáticamente
            analisis_foda_df, resumen_foda, estrategia_principal, puntajes_foda = analizar_foda(df_foda)
            pest_total = df_pest['valor_ponderado'].sum() if not df_pest.empty else 0

            # Contexto completo para la IA
            contexto_empresarial = {
                'nombre': empresa_info.get('nombre', 'La empresa'),
                'giro': empresa_info.get('giro', 'No especificado'),
                'estrategia_foda': estrategia_principal or 'No definida',
                'pest_score': pest_total,
                'num_estrategias': len(df_cmi),
                'postura': 'ofensiva' if 'Ofensiva' in str(estrategia_principal) else 
                          'defensiva' if 'Defensiva' in str(estrategia_principal) else 
                          'mixta'
            }

            # Mostrar contexto detectado
            with st.expander("📋 Contexto Estratégico Detectado (Automático)"):
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Estrategia Principal", contexto_empresarial['estrategia_foda'])
                with col2:
                    st.metric("Entorno PEST", f"{contexto_empresarial['pest_score']:.2f}")
                with col3:
                    st.metric("Estrategias a Analizar", contexto_empresarial['num_estrategias'])

            st.divider()

            # Botón para generar análisis completo con IA
            if st.button("🤖 Generar Análisis Completo de Semaforización", type="primary"):
                with st.spinner("Analizando todas las estrategias con IA... Esto puede tomar 1-2 minutos"):

                    resultados_semaforo = []

                    # Procesar cada estrategia del CMI
                    for idx, estrategia in df_cmi.iterrows():

                        # Preparar prompt enriquecido con TODO el contexto disponible
                        prompt_analisis = f"""Actúa como un Director de Planeación Estratégica senior analizando el desempeño de una estrategia específica.

    CONTEXTO EMPRESARIAL COMPLETO:
    - Empresa: {contexto_empresarial['nombre']} ({contexto_empresarial['giro']})
    - Postura Estratégica General: {contexto_empresarial['estrategia_foda']}
    - Entorno PEST: {'Favorable' if contexto_empresarial['pest_score'] > 2.5 else 'Desafiante'} ({contexto_empresarial['pest_score']:.2f})
    - Postura: {contexto_empresarial['postura']}

    ESTRATEGIA A ANALIZAR:
    - Nombre: {estrategia['estrategia']}
    - Cuadrante FODA: {estrategia['cuadrante']}
    - Importancia: {estrategia['importancia']}
    - Plan Funcional: {estrategia['plan_asignado']}
    - Actividades Clave: {estrategia['actividades']}

    INSTRUCCIÓN:
    Basándote ÚNICAMENTE en la información anterior (sin pedir datos adicionales), realiza un análisis experto que determine:

    1. COLOR DEL SEMÁFORO (🔴🟡🟢):
       - Analiza la coherencia entre la importancia de la estrategia, su cuadrante FODA y el plan asignado
       - Considera: ¿Es una estrategia crítica para la postura {contexto_empresarial['postura']} de la empresa?
       - Evalúa: ¿Las actividades propuestas son suficientes y coherentes?
       - Determina: Dado el contexto PEST, ¿esta estrategia está bien posicionada?

    2. JUSTIFICACIÓN DEL COLOR (máximo 150 palabras):
       Explica POR QUÉ cae en ese color considerando:
       - Alineación con la estrategia FODA principal
       - Factores PEST que afectan específicamente esta estrategia
       - Coherencia entre importancia y recursos asignados (plan funcional)
       - Viabilidad de las actividades propuestas
       - Riesgos implícitos en el cuadrante (FO=explotar, FA=defender, DO=reforzar, DA=sobrevivir)

    3. DIAGNÓSTICO PROFUNDO:
       - Fortalezas de esta estrategia específica
       - Debilidades o riesgos detectados
       - Oportunidades de mejora inmediata

    4. ACCIONES RECOMENDADAS:
       - Acción inmediata (esta semana)
       - Acción corto plazo (este mes)
       - Acción de seguimiento (trimestral)

    5. IMPACTO ESTRATÉGICO:
       - ¿Qué pasa si esta estrategia falla?
       - ¿Qué otras estrategias se ven afectadas?
       - ¿Es crítica para el éxito del plan {estrategia['plan_asignado']}?

    FORMATO DE RESPUESTA OBLIGATORIO:
    COLOR: [🔴 ROJO / 🟡 AMARILLO / 🟢 VERDE]

    JUSTIFICACIÓN:
    [Texto explicativo coherente y específico]

    DIAGNÓSTICO:
    - Fortalezas: [lista]
    - Debilidades: [lista]
    - Oportunidades: [lista]

    ACCIONES:
    - Inmediata: [acción específica]
    - Corto plazo: [acción específica]
    - Seguimiento: [acción específica]

    IMPACTO: [Alto/Medio/Bajo] - [explicación breve]

    Genera el análisis ahora:"""

                        # Llamar a la IA
                        respuesta_ia = generar_respuesta_ia(prompt_analisis, temperature=0.35)

                        # Parsear respuesta
                        color_detectado = '🟡'  # default
                        if 'COLOR:' in respuesta_ia or '🔴' in respuesta_ia or '🟢' in respuesta_ia or '🟡' in respuesta_ia:
                            if '🔴' in respuesta_ia or 'ROJO' in respuesta_ia.upper():
                                color_detectado = '🔴'
                            elif '🟢' in respuesta_ia or 'VERDE' in respuesta_ia.upper():
                                color_detectado = '🟢'
                            else:
                                color_detectado = '🟡'

                        resultados_semaforo.append({
                            'estrategia_id': estrategia.get('id', idx),
                            'cuadrante': estrategia['cuadrante'],
                            'estrategia_nombre': estrategia['estrategia'],
                            'plan_asignado': estrategia['plan_asignado'],
                            'importancia': estrategia['importancia'],
                            'color': color_detectado,
                            'analisis_completo': respuesta_ia
                        })

                    # Guardar en session state
                    st.session_state['resultados_semaforo'] = resultados_semaforo
                    st.success(f"✅ Análisis completado para {len(resultados_semaforo)} estrategias")
                    st.rerun()

            # Mostrar resultados si existen
            if 'resultados_semaforo' in st.session_state:
                resultados = st.session_state['resultados_semaforo']

                # Dashboard resumen
                st.subheader("📊 Dashboard de Semaforización")

                conteo_colores = {'🔴': 0, '🟡': 0, '🟢': 0}
                for r in resultados:
                    conteo_colores[r['color']] = conteo_colores.get(r['color'], 0) + 1

                total = len(resultados)

                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    st.metric("🟢 Óptimas", f"{conteo_colores['🟢']} ({conteo_colores['🟢']/total*100:.0f}%)")
                with col2:
                    st.metric("🟡 Atención", f"{conteo_colores['🟡']} ({conteo_colores['🟡']/total*100:.0f}%)")
                with col3:
                    st.metric("🔴 Críticas", f"{conteo_colores['🔴']} ({conteo_colores['🔴']/total*100:.0f}%)")
                with col4:
                    riesgo = "ALTO" if conteo_colores['🔴'] > total*0.3 else "MEDIO" if conteo_colores['🔴'] > total*0.1 else "BAJO"
                    st.metric("Nivel de Riesgo", riesgo)

                # Gráfico de distribución
                fig_colores = go.Figure(data=[go.Pie(
                    labels=['Óptimas', 'Atención', 'Críticas'],
                    values=[conteo_colores['🟢'], conteo_colores['🟡'], conteo_colores['🔴']],
                    marker_colors=['#2ecc71', '#f1c40f', '#e74c3c'],
                    hole=0.4
                )])
                fig_colores.update_layout(title="Distribución de Estrategias por Estado")
                st.plotly_chart(fig_colores, use_container_width=True)

                st.divider()

                # Detalle por estrategia
                st.subheader("📋 Análisis Detallado por Estrategia")

                # Filtros
                col_filtro1, col_filtro2 = st.columns(2)
                with col_filtro1:
                    filtro_color = st.multiselect("Filtrar por color", ['🔴', '🟡', '🟢'], default=['🔴', '🟡', '🟢'])
                with col_filtro2:
                    filtro_plan = st.multiselect("Filtrar por plan", 
                        df_cmi['plan_asignado'].unique().tolist() if not df_cmi.empty else [],
                        default=df_cmi['plan_asignado'].unique().tolist() if not df_cmi.empty else [])

                # Mostrar estrategias filtradas
                for resultado in resultados:
                    if resultado['color'] not in filtro_color:
                        continue
                    if resultado['plan_asignado'] not in filtro_plan:
                        continue

                    with st.container():
                        # Encabezado con color
                        color_bg = {'🔴': '#ffebee', '🟡': '#fffde7', '🟢': '#e8f5e9'}[resultado['color']]

                        st.markdown(f"""
                        <div style='background-color: {color_bg}; padding: 15px; border-radius: 10px; border-left: 5px solid {"#e74c3c" if resultado["color"]=="🔴" else "#f1c40f" if resultado["color"]=="🟡" else "#2ecc71"}; margin-bottom: 10px;'>
                            <h4>{resultado['color']} {resultado['cuadrante']} | {resultado['estrategia_nombre'][:60]}...</h4>
                            <p><strong>Plan:</strong> {resultado['plan_asignado']} | <strong>Importancia:</strong> {resultado['importancia']}</p>
                        </div>
                        """, unsafe_allow_html=True)

                        with st.expander("Ver análisis completo de IA"):
                            st.markdown(resultado['analisis_completo'])

                            # Botón para regenerar análisis específico
                            if st.button("🔄 Regenerar análisis", key=f"regen_{resultado['estrategia_id']}"):
                                # Eliminar este resultado específico y regenerar
                                st.session_state['regenerar_estrategia'] = resultado['estrategia_id']
                                st.rerun()

                        st.divider()

                # Análisis ejecutivo general
                with st.expander("📄 Ver Análisis Ejecutivo General"):
                    prompt_resumen = f"""Como Director Estratégico, genera un resumen ejecutivo de máximo 400 palabras basado en este análisis de semaforización:

    DISTRIBUCIÓN DE ESTRATEGIAS:
    - 🟢 Óptimas: {conteo_colores['🟢']} de {total}
    - 🟡 Atención: {conteo_colores['🟡']} de {total}  
    - 🔴 Críticas: {conteo_colores['🔴']} de {total}

    CONTEXTO: {contexto_empresarial['nombre']} con postura {contexto_empresarial['postura']}

    Incluye:
    1. Diagnóstico general del portafolio de estrategias
    2. Patrones detectados (¿algún plan funcional con problemas?)
    3. Prioridades de acción inmediatas
    4. Recomendación estratégica final

    Lenguaje ejecutivo y directo."""

                    # Botón para generar resumen
                    if st.button("📊 Generar Resumen Ejecutivo con IA", key="btn_gen_resumen_semaforo"):
                        with st.spinner("Generando..."):
                            try:
                                resumen_ejecutivo = generar_analisis(prompt_resumen)
                                st.session_state['resumen_semaforo_generado'] = resumen_ejecutivo
                                st.success("✅ Resumen generado")
                                st.rerun()
                            except Exception as e:
                                st.error(f"Error al generar: {e}")

                    # Mostrar resumen si existe en session state
                    if 'resumen_semaforo_generado' in st.session_state:
                        resumen_texto = st.session_state['resumen_semaforo_generado']
                        st.markdown("### 📋 Análisis Generado:")
                        st.info(resumen_texto)

                        # Botón para guardar (separado del botón de generar)
                        col_guardar, col_limpiar = st.columns(2)
                        with col_guardar:
                            if st.button("💾 Guardar Resumen en Empresa", key="btn_save_resumen_semaforo", type="primary"):
                                try:
                                    supabase.table('empresas').update({
                                        'analisis_semaforo_resumen': resumen_texto
                                    }).eq('id', empresa_id).execute()
                                    st.success("✅ Resumen guardado correctamente en la base de datos")
                                    # Limpiar el session state después de guardar exitosamente
                                    del st.session_state['resumen_semaforo_generado']
                                    st.rerun()
                                except Exception as e:
                                    st.error(f"❌ Error al guardar: {e}")

                        with col_limpiar:
                            if st.button("🗑️ Descartar", key="btn_clear_resumen_semaforo", type="secondary"):
                                del st.session_state['resumen_semaforo_generado']
                                st.rerun()

                # Mostrar ultimo analisis guardado
                st.divider()
                st.subheader("Ultimo Analisis Ejecutivo Guardado")

                analisis_guardado = empresa_data.get('analisis_semaforo_resumen', '')
                if analisis_guardado and str(analisis_guardado).strip():
                    with st.container():
                        st.info(analisis_guardado)
                        fecha_actualizacion = empresa_data.get('updated_at', '')
                        if fecha_actualizacion:
                            st.caption(f"Ultima actualizacion: {fecha_actualizacion}")
                else:
                    st.info("No hay analisis ejecutivo guardado todavia. Genera uno nuevo usando el boton de arriba.")

            else:
                # Vista previa/informativa antes de generar
                st.info("""
                ### 🎯 ¿Qué analizará la IA automáticamente?

                **Sin que tengas que ingresar nada más**, el sistema evaluará cada estrategia considerando:

                1. **🎯 Alineación FODA**: ¿La estrategia apoya la postura estratégica general?

                2. **🌍 Contexto PEST**: ¿El entorno externo favorece o dificulta esta estrategia?

                3. **⚖️ Coherencia**: ¿Hay coherencia entre la importancia declarada y el plan asignado?

                4. **📋 Viabilidad**: ¿Las actividades propuestas son suficientes y realistas?

                5. **⚠️ Riesgos implícitos**: Cada cuadrante FODA tiene riesgos característicos

                ### 📊 Output del análisis:
                - **Color del semáforo** para cada estrategia
                - **Justificación detallada** del por qué ese color
                - **Diagnóstico** de fortalezas/debilidades
                - **Acciones recomendadas** inmediatas
                - **Impacto estratégico** si falla

                Haz clic en **"Generar Análisis Completo"** arriba para comenzar.
                """)

                # ✅ ESTE CÓDIGO DEBE ESTAR DENTRO DEL else:, NO DESPUÉS
                # Mostrar preview de estrategias a analizar
                if not df_cmi.empty:
                    st.subheader("Estrategias que se analizarán:")
                    preview_df = df_cmi[['cuadrante', 'estrategia', 'plan_asignado', 'importancia']].copy()
                    preview_df.columns = ['Cuadrante', 'Estrategia', 'Plan', 'Importancia']
                    st.dataframe(preview_df, use_container_width=True, hide_index=True)

        # --- PESTAÑA 7: OPERATIVIZACIÓN/PRESUPUESTO ---
