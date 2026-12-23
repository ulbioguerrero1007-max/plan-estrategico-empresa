import io
from io import BytesIO
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

def generar_grafico_foda_radar_peso(pesos):
    """
    Genera gráfico de radar FODA usando PESOS EN PORCENTAJE.
    NUEVA FUNCIÓN.
    """
    if pesos is None or pesos.empty:
        return None
    
    labels = ['Ofensiva\n(FO)', 'Defensiva\n(FA)', 
              'Adaptativa\n(DO)', 'Supervivencia\n(DA)']
    
    stats = pesos.reindex(['FO', 'FA', 'DO', 'DA']).fillna(0).values
    
    plt.style.use('default')
    
    fig, ax = plt.subplots(figsize=(7, 7), subplot_kw=dict(polar=True))
    
    angles = np.linspace(0, 2 * np.pi, len(labels), endpoint=False).tolist()
    stats = np.concatenate((stats, [stats[0]]))
    angles += angles[:1]
    
    color_fill = (30/255, 58/255, 95/255)
    color_line = (201/255, 162/255, 39/255)
    
    ax.fill(angles, stats, color=color_fill, alpha=0.25)
    ax.plot(angles, stats, color=color_line, linewidth=3, marker='o', 
            markersize=8, markerfacecolor='white', markeredgewidth=2)
    
    ax.set_yticklabels([])
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(labels, fontsize=11, fontweight='bold', color='#1f2937')
    
    ax.set_title("Posicionamiento Estratégico FODA\n(Peso %)", 
                fontsize=14, fontweight='bold', color='#1e3a5f', pad=20)
    
    ax.grid(True, linestyle='--', alpha=0.5, color='gray')
    ax.spines['polar'].set_color('#e2e8f0')
    
    plt.tight_layout()
    buf = BytesIO()
    plt.savefig(buf, format='PNG', dpi=200, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    buf.seek(0)
    return buf

def generar_grafico_proyeccion_mejorado(df_proy):
    """Genera gráfico de proyección financiera con diseño profesional"""
    if df_proy.empty:
        return None
    
    fig, ax = plt.subplots(figsize=(10, 6))
    
    # Colores profesionales
    color_ingresos = '#059669'  # Verde éxito
    color_costos = '#dc2626'    # Rojo peligro
    color_utilidad = '#1e3a5f'  # Azul primario
    
    ax.plot(df_proy['anio'], df_proy['ingresos_proyectados'], 
            marker='o', linewidth=2.5, label='Ingresos Proyectados', 
            color=color_ingresos, markersize=8)
    ax.plot(df_proy['anio'], df_proy['costos_proyectados'], 
            marker='s', linewidth=2.5, label='Costos Proyectados', 
            color=color_costos, markersize=8)
    ax.plot(df_proy['anio'], df_proy['utilidad_neta_proyectada'], 
            marker='^', linewidth=3, label='Utilidad Neta', 
            color=color_utilidad, markersize=10, markerfacecolor='white',
            markeredgewidth=2)
    
    ax.set_title('Proyección Financiera a 5 Años', 
                fontsize=14, fontweight='bold', color='#1e3a5f', pad=15)
    ax.set_xlabel('Año', fontsize=11, color='#4b5563')
    ax.set_ylabel('Monto ($)', fontsize=11, color='#4b5563')
    ax.legend(loc='best', framealpha=0.9, fontsize=10)
    ax.grid(True, alpha=0.3, linestyle='--', color='gray')
    ax.set_axisbelow(True)
    
    # Formato de ejes
    ax.yaxis.set_major_formatter(plt.FuncFormatter(
        lambda x, p: f'${x/1e6:.1f}M' if x >= 1e6 else f'${x/1e3:.0f}K'
    ))
    
    # Estilo limpio
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_color('#e2e8f0')
    ax.spines['bottom'].set_color('#e2e8f0')
    ax.tick_params(colors='#4b5563')
    
    plt.tight_layout()
    buf = BytesIO()
    plt.savefig(buf, format='PNG', dpi=200, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    buf.seek(0)
    return buf

def generar_grafico_foda_radar_mejorado(puntajes):
    """
    Genera gráfico de radar FODA con diseño profesional mejorado.
    FUNCIÓN ORIGINAL - usa puntajes (no pesos).
    """
    if puntajes is None or puntajes.empty:
        return None
    
    labels = ['Ofensiva\n(FO)', 'Defensiva\n(FA)', 
              'Adaptativa\n(DO)', 'Supervivencia\n(DA)']
    stats = puntajes.reindex(['FO', 'FA', 'DO', 'DA']).fillna(0).values
    
    # Configurar estilo
    plt.style.use('default')
    
    fig, ax = plt.subplots(figsize=(7, 7), subplot_kw=dict(polar=True))
    
    # Ángulos
    angles = np.linspace(0, 2 * np.pi, len(labels), endpoint=False).tolist()
    stats = np.concatenate((stats, [stats[0]]))
    angles += angles[:1]
    
    # Colores profesionales convertidos a RGB
    color_fill = (30/255, 58/255, 95/255)  # PRIMARY #1e3a5f
    color_line = (201/255, 162/255, 39/255)  # SECONDARY #c9a227
    
    # Dibujar área
    ax.fill(angles, stats, color=color_fill, alpha=0.25)
    ax.plot(angles, stats, color=color_line, linewidth=3, marker='o', 
            markersize=8, markerfacecolor='white', markeredgewidth=2)
    
    # Configurar ejes
    ax.set_yticklabels([])
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(labels, fontsize=11, fontweight='bold', color='#1f2937')
    
    # Título
    ax.set_title("Posicionamiento Estratégico FODA", 
                fontsize=14, fontweight='bold', color='#1e3a5f', pad=20)
    
    # Grid mejorado
    ax.grid(True, linestyle='--', alpha=0.5, color='gray')
    ax.spines['polar'].set_color('#e2e8f0')
    
    plt.tight_layout()
    buf = BytesIO()
    plt.savefig(buf, format='PNG', dpi=200, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    buf.seek(0)
    return buf

def generar_grafico_barras_pest_mejorado(df_pest):
    """Genera gráfico de barras PEST con diseño profesional"""
    if df_pest.empty:
        return None
    
    pest_scores = df_pest.groupby('categoria')['valor_ponderado'].sum().sort_values(ascending=True)
    
    # Colores por categoría
    colores_categoria = {
        'Político': '#dc2626',
        'Económico': '#059669',
        'Social': '#2563eb',
        'Tecnológico': '#c9a227'
    }
    
    colores = [colores_categoria.get(cat, '#1e3a5f') for cat in pest_scores.index]
    
    fig, ax = plt.subplots(figsize=(8, 5))
    
    bars = ax.barh(pest_scores.index, pest_scores.values, 
                   color=colores, edgecolor='white', linewidth=2)
    
    # Valores en las barras
    for i, (bar, val) in enumerate(zip(bars, pest_scores.values)):
        ax.text(val + 0.5, i, f'{val:.1f}', va='center', 
               fontsize=10, fontweight='bold', color='#1f2937')
    
    # Título y etiquetas
    ax.set_title('Análisis PEST - Impacto por Categoría', 
                fontsize=14, fontweight='bold', color='#1e3a5f', pad=15)
    ax.set_xlabel('Puntuación Ponderada', fontsize=11, color='#4b5563')
    
    # Estilo limpio
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_color('#e2e8f0')
    ax.spines['bottom'].set_color('#e2e8f0')
    ax.tick_params(colors='#4b5563')
    
    # Grid
    ax.grid(axis='x', alpha=0.3, linestyle='--', color='gray')
    ax.set_axisbelow(True)
    
    plt.tight_layout()
    buf = BytesIO()
    plt.savefig(buf, format='PNG', dpi=200, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    buf.seek(0)
    return buf
