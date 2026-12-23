import pandas as pd

def analizar_foda(df_foda):
    """
    Análisis FODA tradicional usando puntajes (suma de impactos).
    Mantiene compatibilidad con código existente.
    """
    if df_foda.empty: 
        return None, None, None, pd.Series(dtype='float64')
    
    estrategias = {
        'FO': 'Ofensiva (F+O)', 
        'FA': 'Defensiva (F+A)', 
        'DO': 'Adaptativa (D+O)', 
        'DA': 'Supervivencia (D+A)'
    }
    
    puntajes = df_foda.groupby('cuadrante')['impacto'].sum().reindex(estrategias.keys(), fill_value=0)
    puntajes_ordenados = puntajes.sort_values(ascending=False)
    
    analisis_df = pd.DataFrame({
        'Estrategia': [estrategias[c] for c in puntajes_ordenados.index],
        'Puntaje Total': puntajes_ordenados.values
    }).reset_index(drop=True)
    
    estrategia_principal = analisis_df.iloc[0]['Estrategia']
    resumen = f"La estrategia principal recomendada es **{analisis_df.iloc[0]['Estrategia']}** ({analisis_df.iloc[0]['Puntaje Total']} puntos), seguida por **{analisis_df.iloc[1]['Estrategia']}** ({analisis_df.iloc[1]['Puntaje Total']} puntos)."
    
    return analisis_df, resumen, estrategia_principal, puntajes_ordenados

def analizar_foda_peso(df_foda):
    """
    Análisis FODA usando PESO EN PORCENTAJE calculado dinámicamente.
    Fórmula: peso = (impacto / suma_total_impactos) * 100
    """
    if df_foda.empty:
        return None, None, None, pd.Series(dtype='float64')
    
    # Calcular peso dinámicamente
    suma_total = pd.to_numeric(df_foda['impacto'], errors='coerce').sum()
    if suma_total == 0:
        return None, None, None, pd.Series(dtype='float64')
    
    df_foda = df_foda.copy()
    df_foda['peso_porcentaje'] = (df_foda['impacto'] / suma_total * 100)
    
    # Estrategias según cuadrante
    estrategias = {
        'FO': 'Ofensiva (F+O)', 
        'FA': 'Defensiva (F+A)', 
        'DO': 'Adaptativa (D+O)', 
        'DA': 'Supervivencia (D+A)'
    }
    
    # Agrupar por cuadrante y sumar PESOS
    pesos = df_foda.groupby('cuadrante')['peso_porcentaje'].sum().reindex(estrategias.keys(), fill_value=0)
    pesos_ordenados = pesos.sort_values(ascending=False)
    
    # Crear DataFrame de análisis
    analisis_df = pd.DataFrame({
        'Estrategia': [estrategias[c] for c in pesos_ordenados.index],
        'Peso % Total': pesos_ordenados.values.round(2)
    }).reset_index(drop=True)
    
    estrategia_principal = analisis_df.iloc[0]['Estrategia']
    
    resumen = f"La estrategia principal recomendada es **{analisis_df.iloc[0]['Estrategia']}** ({analisis_df.iloc[0]['Peso % Total']:.2f}% del peso total), seguida por **{analisis_df.iloc[1]['Estrategia']}** ({analisis_df.iloc[1]['Peso % Total']:.2f}%)."
    
    return analisis_df, resumen, estrategia_principal, pesos_ordenados
