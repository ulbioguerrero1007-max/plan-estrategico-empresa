import re
import unicodedata
import streamlit as st
import pandas as pd
import google.generativeai as genai
from services.supabase_service import get_datos_empresa

def get_ia_client():
    api_key = st.secrets.get("GEMINI_API_KEY")
    if not api_key:
        st.error("❌ No se encontró la API Key de Gemini en st.secrets")
        st.stop()
    genai.configure(api_key=api_key)
    return True

def generar_analisis_ia(tipo_matriz, datos_contexto):
    if not get_ia_client():
        return "Error: No se encontro la API Key de Gemini en st.secrets."
    prompt = f"Actua como un consultor senior de estrategia. Analiza la siguiente matriz {tipo_matriz} y proporciona conclusiones estrategicas clave, riesgos y recomendaciones. Datos: {datos_contexto}"
    return generar_analisis(prompt)

def generar_analisis(prompt, client=None):
    """
    Genera analisis con IA y sanitiza el texto para PDF seguro.
    """
    errores = []
    
    # Prompt mejorado que EXIGE estructura jerarquica clara Y texto plano
    prompt_estructurado = prompt + """

ESTRUCTURA OBLIGATORIA DEL ANALISIS:

Usa el siguiente formato EXACTO para organizar el contenido:

1. TITULO PRINCIPAL
   [Escribe aqui el titulo general del analisis]

2. RESUMEN EJECUTIVO
   [1-2 parrafos con los hallazgos mas importantes]

3. ANALISIS DETALLADO
   3.1 [Subtitulo especifico 1]
       - Punto clave 1: [Descripcion detallada]
       - Punto clave 2: [Descripcion detallada]
       
   3.2 [Subtitulo especifico 2]
       - Punto clave 1: [Descripcion detallada]
       - Punto clave 2: [Descripcion detallada]

4. CONCLUSIONES
   - Conclusion 1
   - Conclusion 2
   - Conclusion 3

5. RECOMENDACIONES
   5.1 Recomendacion prioritaria: [Descripcion]
   5.2 Recomendacion secundaria: [Descripcion]

REGLAS DE FORMATO ESTRICTAS:
- Usa NUMERALES (1., 2., 3.) para titulos principales
- Usa NUMERALES CON PUNTO (3.1, 3.2) para subtitulos
- Usa GUIONES MEDIOS (-) para listas de puntos clave. PROHIBIDO usar viñetas (•)
- Deja LINEAS EN BLANCO entre secciones
- NO uses Markdown (*, #, **, __)
- NO uses emojis ni caracteres especiales
- NO escribas todo seguido; respeta los saltos de linea entre parrafos
- Usa SOLO letras, numeros, puntos, comas, dos puntos, punto y coma, parentesis y guiones
"""
    
    try:
        modelos_disponibles = [m.name for m in genai.list_models() if 'generateContent' in m.supported_generation_methods]
        modelos_a_probar = []
        modelos_a_probar.extend([m for m in modelos_disponibles if 'flash' in m.lower()])
        modelos_a_probar.extend([m for m in modelos_disponibles if 'pro' in m.lower() and m not in modelos_a_probar])
        
        if not modelos_a_probar:
            return "No se encontraron modelos de Gemini disponibles."
            
        for nombre_modelo in modelos_a_probar:
            try:
                model = genai.GenerativeModel(
                    model_name=nombre_modelo,
                    system_instruction="""Eres un consultor senior de estrategia empresarial. 
                    
Tu especialidad es redactar informes ejecutivos con ESTRUCTURA JERARQUICA CLARA:
- Titulos numerados (1., 2., 3.)
- Subtitulos (3.1, 3.2)
- Listas con GUIONES MEDIOS (-), NUNCA viñetas (•)
- Saltos de linea entre secciones
- TEXTO PLANO: sin emojis, sin markdown, sin caracteres especiales

NUNCA escribas todo el texto seguido. Siempre organiza el contenido en secciones bien diferenciadas."""
                )
                
                response = model.generate_content(prompt_estructurado)
                texto = response.text
                
                # =========================================================================
                # SANITIZACION AGRESIVA PARA PDF SEGURO
                # =========================================================================
                
                # 1. Eliminar emojis y caracteres de control
                texto = ''.join(c for c in texto if unicodedata.category(c)[0] not in ['C', 'So'] or c in '\n\t')
                
                # 2. Eliminar markdown
                texto = re.sub(r'\*\*', '', texto)      # Negritas
                texto = re.sub(r'__', '', texto)        # Negritas alt
                texto = re.sub(r'\*', '', texto)        # Asteriscos sueltos
                texto = re.sub(r'_{1,2}', '', texto)    # Guiones bajos
                texto = re.sub(r'#{1,6}\s*', '', texto) # Almohadillas
                
                # 3. REEMPLAZAR viñetas problemáticas por guiones seguros
                texto = texto.replace('•', '-')         # Viñeta bullet → guion
                texto = texto.replace('●', '-')         # Circulo negro → guion
                texto = texto.replace('○', '-')         # Circulo blanco → guion
                texto = texto.replace('▪', '-')         # Cuadrado → guion
                texto = texto.replace('■', '-')         # Cuadrado negro → guion
                texto = texto.replace('‣', '-')         # Triangulo → guion
                texto = texto.replace('⁃', '-')         # Guion raro → guion normal
                texto = texto.replace('◦', '-')         # Circulo pequeño → guion
                
                # 4. Normalizar espacios y saltos de linea
                texto = re.sub(r' +', ' ', texto)       # Espacios multiples → uno
                texto = re.sub(r'\n{3,}', '\n\n', texto) # Saltos excesivos → doble
                texto = re.sub(r'\t+', '    ', texto)   # Tabs → 4 espacios
                
                # 5. Limpiar caracteres no latin-1 (para Helvetica/ReportLab)
                texto = texto.encode('latin-1', 'ignore').decode('latin-1')
                
                # 6. Asegurar saltos de linea despues de numerales para mejor legibilidad
                texto = re.sub(r'(\d+\.\s+[^\n]{50,})\s+(?=\d+\.)', r'\1\n\n', texto)
                
                return texto.strip()
                
            except Exception as e:
                errores.append(f"{nombre_modelo}: {str(e)}")
                continue
                
    except Exception as e:
        return f"Error de conexion: {str(e)}"
        
    return f"Error en analisis. Intentados: {', '.join(errores)}"

def generar_planes_por_plantilla(estrategia_foda, pest_total, empresa_id=None):
    """
    Genera los 7 planes funcionales usando exclusivamente IA.
    Si falla, devuelve mensaje de error en lugar de plantillas.
    """
    
    # Obtener contexto adicional si hay empresa_id
    contexto_empresa = ""
    if empresa_id:
        empresa = get_datos_empresa(empresa_id)
        if empresa:
            contexto_empresa = f"""
Nombre de la empresa: {empresa.get('nombre', 'La empresa')}
Giro: {empresa.get('giro', 'No especificado')}
Misión: {empresa.get('mision', 'No disponible')[:200]}
"""
    
    # Determinar contexto estratégico
    es_ofensiva = "Ofensiva" in str(estrategia_foda)
    es_adaptativa = "Adaptativa" in str(estrategia_foda)
    contexto_postura = "crecimiento agresivo" if (es_ofensiva or es_adaptativa) else "consolidación defensiva"
    
    # Prompt maestro para IA
    prompt_maestro = f"""Actúa como un consultor senior de estrategia empresarial con 20 años de experiencia.

CONTEXTO ESTRATÉGICO:
{contexto_empresa}
Estrategia FODA principal: {estrategia_foda}
Postura estratégica: {contexto_postura}
Entorno PEST score: {pest_total:.2f} ({'favorable' if pest_total > 2.5 else 'desafiante'})

GENERA LOS 7 PLANES FUNCIONALES ESTRATÉGICOS SIGUIENDO ESTA ESTRUCTURA EXACTA:

=== 1. PLAN ADMINISTRATIVO ===

1.1 FUNDAMENTO ESTRATÉGICO
    [2-3 párrafos explicando por qué este plan es crítico]

1.2 OBJETIVO GENERAL DEL PLAN
    [Objetivo SMART específico]

1.3 OBJETIVOS ESPECÍFICOS
    • Objetivo 1: [Descripción]
    • Objetivo 2: [Descripción]
    • Objetivo 3: [Descripción]

1.4 ESTRATEGIAS DE IMPLEMENTACIÓN
    A. [Nombre estrategia]
       - Descripción detallada
       - Recursos necesarios
       
    B. [Nombre estrategia]
       - Descripción detallada
       - Recursos necesarios

1.5 KPIs Y METAS
    • KPI 1: [Nombre] | Meta: [X] | Frecuencia: [mensual]

1.6 RECURSOS REQUERIDOS
    • Humanos: [Detalle]
    • Financieros: [Presupuesto]

1.7 RESPONSABLES Y GOBIERNO
    • Responsable: [Rol]

1.8 RIESGOS Y MITIGACIÓN
    • Riesgo: [Descripción] | Mitigación: [Acción]

1.9 ALINEACIÓN CON ESTRATEGIA FODA
    [Explicación]

=== 2. PLAN OPERATIVO ===
[Repetir estructura 2.1 a 2.9]

=== 3. PLAN TECNOLÓGICO ===
[Repetir estructura 3.1 a 3.9]

=== 4. PLAN FINANCIERO ===
[Repetir estructura 4.1 a 4.9]

=== 5. PLAN DE MONITOREO Y CONTROL ===
[Repetir estructura 5.1 a 5.9]

=== 6. PLAN DE MEJORA ===
[Repetir estructura 6.1 a 6.9]

=== 7. PLAN DE CONTINGENCIA ===
[Repetir estructura 7.1 a 7.9]

REGLAS:
- USA numeración X.Y para subtítulos
- USA viñetas (•) para listas
- DEJA líneas en blanco entre secciones
- Adapta contenido a: {contexto_postura} y PEST {pest_total:.2f}

Genera los 7 planes completos ahora:"""

    # Llamar a IA
    planes_generados = generar_analisis(prompt_maestro)
    
    return planes_generados

def generar_cuadro_de_mando_ia(estrategias_df):
    if estrategias_df.empty:
        return pd.DataFrame(columns=['Estrategia', 'Perspectiva', 'KPIs', 'Formulas', 'Frecuencia', 'LI', 'LC', 'LS'])
    
    contexto_estrategias = ""
    for _, row in estrategias_df.iterrows():
        contexto_estrategias += f"- Estrategia: {row['estrategia']} (Plan: {row['plan_asignado']})\n"
    
    prompt = f"""Actúa como un experto en Balanced Scorecard. Basado en las siguientes estrategias:
{contexto_estrategias}
Genera una tabla de Cuadro de Mando Integral (CMI) con las siguientes columnas exactas:
1. (estrategia): La estrategia proporcionada.
2. (perspectiva): A qué perspectiva corresponde (Financiera, Cliente, Procesos, Aprendizaje y Control).
3. (KPIs): El indicador clave de desempeño que medirá la estrategia.
4. (Formulas): La fórmula de cálculo del KPI.
5. (Frecuencia): Cada cuánto se mide (Mensual, Trimestral, etc.).
6. (LI): Límite Inferior (Rojo/Crítico).
7. (LC): Límite de Control (Amarillo/Preventivo).
8. (LS): Límite Superior (Verde/Satisfactorio).
Formato de salida: ESTRATEGIA|PERSPECTIVA|KPI|FORMULA|FRECUENCIA|LI|LC|LS
No incluyas encabezados ni texto adicional, solo las líneas de datos separadas por pipe (|)."""
    
    resultado_ia = generar_analisis(prompt)
    cmi_rows = []
    
    for line in resultado_ia.strip().split("\n"):
        partes = line.split("|")
        if len(partes) >= 8:
            cmi_rows.append({
                "Estrategia": partes[0].strip(),
                "Perspectiva": partes[1].strip(),
                "KPIs": partes[2].strip(),
                "Formulas": partes[3].strip(),
                "Frecuencia": partes[4].strip(),
                "LI": partes[5].strip(),
                "LC": partes[6].strip(),
                "LS": partes[7].strip()
            })
    
    df_cmi = pd.DataFrame(cmi_rows)
    
    # VERIFICAR QUE LAS COLUMNAS NECESARIAS EXISTAN
    columnas_requeridas = ['Estrategia', 'Perspectiva', 'KPIs', 'Formulas', 'Frecuencia', 'LI', 'LC', 'LS']
    
    # Si el DataFrame está vacío o faltan columnas, retornar DataFrame vacío con columnas correctas
    if df_cmi.empty:
        return pd.DataFrame(columns=columnas_requeridas)
    
    # Asegurar que todas las columnas existan
    for col in columnas_requeridas:
        if col not in df_cmi.columns:
            df_cmi[col] = ''
    
    # Ordenar columnas
    df_cmi = df_cmi[columnas_requeridas]
    
    # Ordenar por perspectiva solo si la columna existe y tiene datos válidos
    perspectiva_orden = ['Financiera', 'Cliente', 'Procesos', 'Aprendizaje y Control']
    
    # Filtrar solo perspectivas válidas antes de ordenar
    df_cmi['Perspectiva'] = df_cmi['Perspectiva'].apply(
        lambda x: x if x in perspectiva_orden else 'Procesos'
    )
    
    try:
        df_cmi['Perspectiva'] = pd.Categorical(df_cmi['Perspectiva'], categories=perspectiva_orden, ordered=True)
        df_cmi = df_cmi.sort_values(by='Perspectiva').reset_index(drop=True)
    except Exception as e:
        # Si falla el ordenamiento, simplemente retornar el DataFrame sin ordenar
        pass
    
    return df_cmi
