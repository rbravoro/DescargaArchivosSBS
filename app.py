"""
Aplicación Web: Dashboard del Sistema Financiero Peruano (SBS)
Visualización y Seguimiento de Créditos Directos y Depósitos por Oficinas
"""

import streamlit as st
import pandas as pd
import numpy as np

from src.data_loader import (
    load_financial_data,
    get_available_periods,
    filter_data,
    normalize_geo_name,
)
from src.kpis import (
    compute_metric_summary,
    build_tipo_empresa_summary,
    get_monthly_evolution,
    format_currency,
)
from src.charts import (
    plot_evolution_lines,
    plot_top_ranking,
    plot_composition_donut,
)
from src.map_utils import (
    load_geojson,
    filter_geojson_by_scope,
    prepare_territorial_summary,
    build_peru_choropleth,
)

# -----------------------------------------------------------------------------
# 1. Configuración de la Página y Estilos
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="Dashboard SBS - Sistema Financiero",
    page_icon="🏦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Estilos CSS modernos para tarjetas y diseño corporativo
st.markdown(
    """
    <style>
    /* Estilo general y tipografía */
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2.5rem;
        padding-left: 2rem;
        padding-right: 2rem;
    }
    
    /* Encabezado principal */
    .header-box {
        background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
        color: white;
        padding: 1.2rem 1.8rem;
        border-radius: 12px;
        margin-bottom: 1.5rem;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
    }
    .header-title {
        font-size: 1.8rem;
        font-weight: 700;
        margin: 0;
        color: #f8fafc;
        display: flex;
        align-items: center;
        gap: 10px;
    }
    .header-subtitle {
        font-size: 0.95rem;
        color: #94a3b8;
        margin-top: 4px;
        margin-bottom: 0;
    }
    
    /* Tarjetas de Métricas (KPI Cards) */
    .kpi-container {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
        gap: 12px;
        margin-bottom: 1.5rem;
    }
    .kpi-card {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        padding: 14px 16px;
        box-shadow: 0 1px 3px rgba(0,0,0,0.05);
        transition: transform 0.15s ease, box-shadow 0.15s ease;
    }
    .kpi-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 12px rgba(0,0,0,0.08);
    }
    .kpi-card-credits {
        border-left: 5px solid #0066cc;
    }
    .kpi-card-deposits {
        border-left: 5px solid #00b074;
    }
    .kpi-label {
        font-size: 0.78rem;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #64748b;
        font-weight: 600;
        margin-bottom: 4px;
    }
    .kpi-value {
        font-size: 1.45rem;
        font-weight: 700;
        color: #0f172a;
        line-height: 1.2;
    }
    .kpi-delta-pos {
        color: #16a34a;
        font-size: 0.82rem;
        font-weight: 600;
        margin-top: 4px;
    }
    .kpi-delta-neg {
        color: #dc2626;
        font-size: 0.82rem;
        font-weight: 600;
        margin-top: 4px;
    }
    .kpi-delta-neutral {
        color: #64748b;
        font-size: 0.82rem;
        margin-top: 4px;
    }
    
    /* Sección destacada */
    .section-header {
        font-size: 1.15rem;
        font-weight: 600;
        color: #1e293b;
        margin-top: 1rem;
        margin-bottom: 0.8rem;
        display: flex;
        align-items: center;
        gap: 8px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# -----------------------------------------------------------------------------
# 2. Carga de Datos
# -----------------------------------------------------------------------------
try:
    df_raw = load_financial_data()
except Exception as e:
    st.error(f"Error al cargar la base de datos de la SBS: {e}")
    st.stop()

# Lista de periodos disponibles ordenados cronológicamente
available_periods = get_available_periods(df_raw)
period_codes = [p[0] for p in available_periods]
period_labels_dict = {p[0]: p[1] for p in available_periods}

# -----------------------------------------------------------------------------
# 3. Barra Lateral: Filtros Dinámicos
# -----------------------------------------------------------------------------
with st.sidebar:
    st.markdown("## 🧭 Navegación")
    selected_page = st.radio(
        "Seleccione la vista:",
        ["📊 Resumen y Evolución", "🗺️ Mapa Geográfico del Perú"],
        index=0,
        label_visibility="collapsed",
    )
    
    st.markdown("---")
    st.markdown("### ⚙️ Filtros del Dashboard")
    
    # 1. Filtro de Fecha de Corte / Periodo
    # Por defecto seleccionamos el periodo más reciente
    default_period_idx = len(period_codes) - 1
    selected_period_cod = st.selectbox(
        "📅 Fecha de Análisis (Periodo):",
        options=period_codes,
        index=default_period_idx,
        format_func=lambda x: period_labels_dict.get(x, x),
        help="Determina el mes actual de corte para evaluar los saldos y las variaciones mensuales respecto al mes previo.",
    )
    
    # Periodo previo para comparación mensual
    curr_idx = period_codes.index(selected_period_cod)
    prev_period_cod = period_codes[curr_idx - 1] if curr_idx > 0 else None
    
    # 2. Filtro Tipo de Empresa (Tipo_Institucion)
    tipos_disponibles = sorted(df_raw["Tipo_Institucion"].dropna().unique().tolist())
    selected_tipos = st.multiselect(
        "🏢 Tipo de Empresa:",
        options=["Todos"] + tipos_disponibles,
        default=["Todos"],
        help="Filtre por Banca Múltiple, Cajas Municipales, Financieras, etc.",
    )
    # Normalizar selección
    filtro_tipos = None if "Todos" in selected_tipos or not selected_tipos else selected_tipos
    
    # 3. Filtro Nombre de Empresa
    df_tipo_scope = df_raw if filtro_tipos is None else df_raw[df_raw["Tipo_Institucion"].isin(filtro_tipos)]
    empresas_disponibles = sorted(df_tipo_scope["Empresa"].dropna().unique().tolist())
    selected_empresas = st.multiselect(
        "🏦 Nombre de Empresa:",
        options=["Todos"] + empresas_disponibles,
        default=["Todos"],
        help="Seleccione una o varias entidades financieras específicas.",
    )
    filtro_empresas = None if "Todos" in selected_empresas or not selected_empresas else selected_empresas
    
    st.markdown("#### 📍 Filtro Geográfico")
    # 4. Filtro Departamento
    deptos_disponibles = sorted(df_raw["Departamento"].dropna().unique().tolist())
    selected_depto = st.selectbox(
        "Departamento:",
        options=["Todos"] + deptos_disponibles,
        index=0,
    )
    filtro_depto = None if selected_depto == "Todos" else selected_depto
    
    # 5. Filtro Provincia (en cascada)
    if filtro_depto:
        prov_scope = df_raw[df_raw["Departamento"] == filtro_depto]
    else:
        prov_scope = df_raw
    provs_disponibles = sorted(prov_scope["Provincia"].dropna().unique().tolist())
    selected_prov = st.selectbox(
        "Provincia:",
        options=["Todos"] + provs_disponibles,
        index=0,
    )
    filtro_prov = None if selected_prov == "Todos" else selected_prov
    
    # 6. Filtro Distrito (en cascada)
    if filtro_prov:
        dist_scope = prov_scope[prov_scope["Provincia"] == filtro_prov]
    else:
        dist_scope = prov_scope
    dists_disponibles = sorted(dist_scope["Distrito"].dropna().unique().tolist())
    selected_dist = st.selectbox(
        "Distrito:",
        options=["Todos"] + dists_disponibles,
        index=0,
    )
    filtro_dist = None if selected_dist == "Todos" else selected_dist
    
    st.markdown("---")
    st.caption("ℹ️ Datos oficiales de la SBS. Valores monetarios en Miles de Soles (S/. Miles) convertidos a Millones de Soles para análisis ejecutivo.")

# -----------------------------------------------------------------------------
# 4. Filtrado de DataFrames según Selección
# -----------------------------------------------------------------------------
# DataFrame para toda la evolución temporal con los filtros de entidad y territorio activos
df_filtered_all = filter_data(
    df=df_raw,
    periodo_cod=None,  # Conservar todos los meses para la evolución temporal
    tipo_institucion=filtro_tipos,
    empresa=filtro_empresas,
    departamento=filtro_depto,
    provincia=filtro_prov,
    distrito=filtro_dist,
)

# DataFrame para el periodo actual seleccionado
df_current = df_filtered_all[df_filtered_all["Periodo_Cod"] == selected_period_cod]

# DataFrame para el periodo inmediatamente anterior (mes t-1)
if prev_period_cod:
    df_prev = df_filtered_all[df_filtered_all["Periodo_Cod"] == prev_period_cod]
else:
    df_prev = None

# Cálculo de los 6 KPIs principales
kpis = compute_metric_summary(df_current, df_prev)

# Helper para renderizar deltas con colores
def get_delta_html(delta_val, pct_val):
    if delta_val is None or pct_val is None:
        return '<div class="kpi-delta-neutral">Primer mes disponible</div>'
    
    delta_m = delta_val / 1000.0  # Convertir S/. miles a Millones
    sign = "+" if delta_val > 0 else ""
    css_class = "kpi-delta-pos" if delta_val >= 0 else "kpi-delta-neg"
    icon = "▲" if delta_val >= 0 else "▼"
    return f'<div class="{css_class}">{icon} {sign}S/. {delta_m:,.1f} M ({sign}{pct_val:.2f}%)</div>'


# -----------------------------------------------------------------------------
# 5. PÁGINA 1: RESUMEN GENERAL Y EVOLUCIÓN
# -----------------------------------------------------------------------------
if selected_page == "📊 Resumen y Evolución":
    # Banner de Encabezado
    st.markdown(
        f"""
        <div class="header-box">
            <div class="header-title">🏦 Dashboard del Sistema Financiero Peruano</div>
            <div class="header-subtitle">
                Evolución y Desempeño de Créditos Directos y Depósitos | Periodo de Corte: <b>{period_labels_dict.get(selected_period_cod, selected_period_cod)}</b>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    
    # -------------------------------------------------------------------------
    # 5.1 Tarjetas Superiores de Métricas (6 KPIs solicitados)
    # -------------------------------------------------------------------------
    st.markdown('<div class="section-header">📈 Indicadores Financieros Clave (Mes de Corte vs Mes Anterior)</div>', unsafe_allow_html=True)
    
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    
    # Saldo total créditos
    with c1:
        st.markdown(
            f"""
            <div class="kpi-card kpi-card-credits">
                <div class="kpi-label">Saldo Total Créditos</div>
                <div class="kpi-value">{format_currency(kpis["saldo_creditos"], in_millions=True)}</div>
                <div class="kpi-delta-neutral">Corte: {selected_period_cod}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    
    # Crecimiento mensual saldo créditos
    with c2:
        val_delta_cred = kpis["delta_creditos"]
        if val_delta_cred is not None:
            sign = "+" if val_delta_cred > 0 else ""
            delta_str = f"{sign}S/. {val_delta_cred/1000.0:,.1f} M"
            cls = "kpi-delta-pos" if val_delta_cred >= 0 else "kpi-delta-neg"
        else:
            delta_str = "-"
            cls = "kpi-delta-neutral"
        
        st.markdown(
            f"""
            <div class="kpi-card kpi-card-credits">
                <div class="kpi-label">Crec. Mensual Créditos</div>
                <div class="kpi-value">{delta_str}</div>
                <div class="{cls}">Respecto al mes anterior</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    
    # Crecimiento porcentual saldo créditos
    with c3:
        val_pct_cred = kpis["pct_creditos"]
        if val_pct_cred is not None:
            sign = "+" if val_pct_cred > 0 else ""
            pct_str = f"{sign}{val_pct_cred:.2f}%"
            cls = "kpi-delta-pos" if val_pct_cred >= 0 else "kpi-delta-neg"
            arrow = "▲" if val_pct_cred >= 0 else "▼"
        else:
            pct_str = "-"
            cls = "kpi-delta-neutral"
            arrow = ""
        
        st.markdown(
            f"""
            <div class="kpi-card kpi-card-credits">
                <div class="kpi-label">Crec. % Créditos</div>
                <div class="kpi-value">{arrow} {pct_str}</div>
                <div class="{cls}">Variación mensual</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    
    # Saldo total depósitos
    with c4:
        st.markdown(
            f"""
            <div class="kpi-card kpi-card-deposits">
                <div class="kpi-label">Saldo Total Depósitos</div>
                <div class="kpi-value">{format_currency(kpis["saldo_depositos"], in_millions=True)}</div>
                <div class="kpi-delta-neutral">Corte: {selected_period_cod}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    
    # Crecimiento mensual depósitos
    with c5:
        val_delta_dep = kpis["delta_depositos"]
        if val_delta_dep is not None:
            sign = "+" if val_delta_dep > 0 else ""
            delta_dep_str = f"{sign}S/. {val_delta_dep/1000.0:,.1f} M"
            cls_dep = "kpi-delta-pos" if val_delta_dep >= 0 else "kpi-delta-neg"
        else:
            delta_dep_str = "-"
            cls_dep = "kpi-delta-neutral"
        
        st.markdown(
            f"""
            <div class="kpi-card kpi-card-deposits">
                <div class="kpi-label">Crec. Mensual Depósitos</div>
                <div class="kpi-value">{delta_dep_str}</div>
                <div class="{cls_dep}">Respecto al mes anterior</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    
    # Crecimiento porcentual depósitos
    with c6:
        val_pct_dep = kpis["pct_depositos"]
        if val_pct_dep is not None:
            sign = "+" if val_pct_dep > 0 else ""
            pct_dep_str = f"{sign}{val_pct_dep:.2f}%"
            cls_dep = "kpi-delta-pos" if val_pct_dep >= 0 else "kpi-delta-neg"
            arrow_dep = "▲" if val_pct_dep >= 0 else "▼"
        else:
            pct_dep_str = "-"
            cls_dep = "kpi-delta-neutral"
            arrow_dep = ""
        
        st.markdown(
            f"""
            <div class="kpi-card kpi-card-deposits">
                <div class="kpi-label">Crec. % Depósitos</div>
                <div class="kpi-value">{arrow_dep} {pct_dep_str}</div>
                <div class="{cls_dep}">Variación mensual</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    
    st.markdown("<br>", unsafe_allow_html=True)
    
    # -------------------------------------------------------------------------
    # 5.2 Gráfico de Líneas de Evolución Temporal
    # -------------------------------------------------------------------------
    st.markdown('<div class="section-header">📉 Evolución Temporal de Saldos Mensuales (Créditos Directos vs Depósitos)</div>', unsafe_allow_html=True)
    
    evo_df = get_monthly_evolution(df_filtered_all)
    fig_line = plot_evolution_lines(
        evo_df,
        title=f"Evolución Mensual (Enero 2026 - {period_labels_dict.get(selected_period_cod, selected_period_cod)})"
    )
    st.plotly_chart(fig_line, use_container_width=True)
    
    st.markdown("<br>", unsafe_allow_html=True)
    
    # -------------------------------------------------------------------------
    # 5.3 Resumen en Tabla por Tipo de Empresa
    # -------------------------------------------------------------------------
    st.markdown(
        f'<div class="section-header">📋 Resumen por Tipo de Empresa ({period_labels_dict.get(selected_period_cod, selected_period_cod)})</div>',
        unsafe_allow_html=True,
    )
    
    tipo_summary = build_tipo_empresa_summary(df_current, df_prev)
    
    if not tipo_summary.empty:
        # Formatear columnas para visualización clara y profesional
        display_df = tipo_summary.copy()
        
        # Convertir a Millones de Soles
        display_df["Saldo_Creditos_M"] = display_df["Saldo_Creditos"] / 1000.0
        display_df["Var_Mensual_Creditos_M"] = display_df["Var_Mensual_Creditos"] / 1000.0
        display_df["Saldo_Depositos_M"] = display_df["Saldo_Depositos"] / 1000.0
        display_df["Var_Mensual_Depositos_M"] = display_df["Var_Mensual_Depositos"] / 1000.0
        
        # Construir fila de Total Sistema
        tot_row = {
            "Tipo_Institucion": "TOTAL SISTEMA",
            "Saldo_Creditos_M": display_df["Saldo_Creditos_M"].sum(),
            "Var_Mensual_Creditos_M": display_df["Var_Mensual_Creditos_M"].sum(),
            "Var_Pct_Creditos": kpis["pct_creditos"],
            "Part_Pct_Creditos": 100.0,
            "Saldo_Depositos_M": display_df["Saldo_Depositos_M"].sum(),
            "Var_Mensual_Depositos_M": display_df["Var_Mensual_Depositos_M"].sum(),
            "Var_Pct_Depositos": kpis["pct_depositos"],
            "Part_Pct_Depositos": 100.0,
            "Num_Oficinas": display_df["Num_Oficinas"].sum(),
            "Num_Empresas": df_current["Empresa"].nunique(),
        }
        display_df_with_total = pd.concat([display_df, pd.DataFrame([tot_row])], ignore_index=True)
        
        # Seleccionar y renombrar columnas
        cols_table = [
            "Tipo_Institucion",
            "Saldo_Creditos_M",
            "Var_Mensual_Creditos_M",
            "Var_Pct_Creditos",
            "Part_Pct_Creditos",
            "Saldo_Depositos_M",
            "Var_Mensual_Depositos_M",
            "Var_Pct_Depositos",
            "Part_Pct_Depositos",
            "Num_Oficinas",
        ]
        
        st.dataframe(
            display_df_with_total[cols_table],
            use_container_width=True,
            hide_index=True,
            column_config={
                "Tipo_Institucion": st.column_config.TextColumn("Tipo de Empresa", width="medium"),
                "Saldo_Creditos_M": st.column_config.NumberColumn(
                    "Saldo Créditos",
                    format="S/. %,.1f M",
                    help="Saldo total de créditos directos en Millones de Soles",
                ),
                "Var_Mensual_Creditos_M": st.column_config.NumberColumn(
                    "Var. Mensual Créditos",
                    format="S/. %,.1f M",
                    help="Crecimiento absoluto mensual de créditos en Millones de Soles",
                ),
                "Var_Pct_Creditos": st.column_config.NumberColumn(
                    "Var % Créditos",
                    format="%+.2f%%",
                    help="Crecimiento porcentual respecto al mes anterior",
                ),
                "Part_Pct_Creditos": st.column_config.NumberColumn(
                    "Cuota Créditos",
                    format="%.1f%%",
                    help="Participación de mercado en créditos directos",
                ),
                "Saldo_Depositos_M": st.column_config.NumberColumn(
                    "Saldo Depósitos",
                    format="S/. %,.1f M",
                    help="Saldo total de depósitos en Millones de Soles",
                ),
                "Var_Mensual_Depositos_M": st.column_config.NumberColumn(
                    "Var. Mensual Depósitos",
                    format="S/. %,.1f M",
                    help="Crecimiento absoluto mensual de depósitos en Millones de Soles",
                ),
                "Var_Pct_Depositos": st.column_config.NumberColumn(
                    "Var % Depósitos",
                    format="%+.2f%%",
                    help="Crecimiento porcentual respecto al mes anterior",
                ),
                "Part_Pct_Depositos": st.column_config.NumberColumn(
                    "Cuota Depósitos",
                    format="%.1f%%",
                    help="Participación de mercado en depósitos",
                ),
                "Num_Oficinas": st.column_config.NumberColumn("N° Oficinas", format="%d"),
            },
        )
    else:
        st.info("No se encontraron registros con los filtros seleccionados.")

    # -------------------------------------------------------------------------
    # 5.4 Análisis Complementario: Rankings y Estructura
    # -------------------------------------------------------------------------
    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown('<div class="section-header">🏆 Rankings de Entidades y Composición</div>', unsafe_allow_html=True)
    
    col_r1, col_r2 = st.columns(2)
    with col_r1:
        fig_rank_cred = plot_top_ranking(
            df_current,
            metric_col="Total_Creditos_Directos",
            metric_label="Créditos Directos",
            top_n=10,
            color_hex="#0066cc",
        )
        st.plotly_chart(fig_rank_cred, use_container_width=True)
        
    with col_r2:
        fig_rank_dep = plot_top_ranking(
            df_current,
            metric_col="Total_Depositos",
            metric_label="Total Depósitos",
            top_n=10,
            color_hex="#00b074",
        )
        st.plotly_chart(fig_rank_dep, use_container_width=True)


# -----------------------------------------------------------------------------
# 6. PÁGINA 2: MAPA GEOGRÁFICO DEL PERÚ
# -----------------------------------------------------------------------------
else:
    st.markdown(
        f"""
        <div class="header-box">
            <div class="header-title">🗺️ Mapa Geográfico del Sistema Financiero (SBS)</div>
            <div class="header-subtitle">
                Distribución Territorial de Créditos y Depósitos por Departamentos, Provincias y Distritos | Periodo: <b>{period_labels_dict.get(selected_period_cod, selected_period_cod)}</b>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    
    # Controles del Mapa
    col_m1, col_m2, col_m3 = st.columns([1.5, 1.5, 2])
    
    with col_m1:
        map_level = st.selectbox(
            "📍 Nivel Geográfico del Mapa:",
            options=["Departamental", "Provincial", "Distrital"],
            index=0,
            help="Seleccione el grado de detalle territorial para el mapa coroplético.",
        )
        level_key = map_level.lower()
        
    with col_m2:
        map_metric = st.selectbox(
            "📊 Variable a Visualizar en el Mapa:",
            options=["Total Créditos Directos", "Total Depósitos"],
            index=0,
        )
        
    with col_m3:
        # Selector para enfocar un territorio específico en el análisis
        if level_key == "departamental":
            terr_options = ["Todos los Departamentos"] + sorted(
                df_current[df_current["Departamento_Norm"] != "EXTRANJERO"]["Departamento"].dropna().unique().tolist()
            )
        elif level_key == "provincial":
            terr_options = ["Todas las Provincias"] + sorted(
                df_current[df_current["Departamento_Norm"] != "EXTRANJERO"]["Provincia"].dropna().unique().tolist()
            )
        else:
            terr_options = ["Todos los Distritos"] + sorted(
                df_current[df_current["Departamento_Norm"] != "EXTRANJERO"]["Distrito"].dropna().unique().tolist()
            )
            
        selected_territory = st.selectbox(
            "🔍 Seleccionar Territorio para Detalle:",
            options=terr_options,
            index=0,
            help="Al seleccionar un territorio se actualizarán automáticamente las tarjetas resumen y el gráfico de evolución temporal específico.",
        )

    # -------------------------------------------------------------------------
    # 6.1 Preparación de Datos Geográficos y Renderizado del Mapa
    # -------------------------------------------------------------------------
    try:
        geojson_raw = load_geojson(level_key)
    except Exception as e:
        st.error(f"Error al cargar la cartografía GeoJSON: {e}")
        st.stop()
        
    # Filtrar scope de GeoJSON si el usuario ya tiene seleccionado un departamento en el sidebar
    dpto_norm_filter = normalize_geo_name(filtro_depto) if filtro_depto else None
    prov_norm_filter = normalize_geo_name(filtro_prov) if filtro_prov else None
    
    geojson_scoped, center_coords = filter_geojson_by_scope(
        geojson_raw,
        level=level_key,
        dpto_norm=dpto_norm_filter,
        prov_norm=prov_norm_filter,
    )
    
    # Preparar agregación territorial
    terr_summary = prepare_territorial_summary(df_current, level=level_key)
    
    # Zoom dinámico
    if dpto_norm_filter:
        zoom_val = 6.8 if level_key == "provincial" else (7.8 if level_key == "distrital" else 5.8)
    else:
        zoom_val = 4.3 if level_key == "departamental" else 5.2
    
    col_map, col_detail = st.columns([3, 2])
    
    with col_map:
        st.markdown(f"##### 🗺️ Mapa Coroplético: {map_metric} a Nivel {map_level}")
        fig_map = build_peru_choropleth(
            agg_df=terr_summary,
            geojson_data=geojson_scoped,
            level=level_key,
            metric_choice=map_metric,
            center_coords=center_coords,
            zoom_level=zoom_val,
        )
        st.plotly_chart(fig_map, use_container_width=True)
        
    with col_detail:
        st.markdown("##### 📌 Resumen Territorial del Periodo")
        if not terr_summary.empty:
            # Ordenar por la variable seleccionada
            sort_col = "Creditos_Millones" if "Creditos" in map_metric else "Depositos_Millones"
            top_territories = terr_summary.sort_values(sort_col, ascending=False).head(10)
            
            st.dataframe(
                top_territories[["Territorio", "Creditos_Millones", "Depositos_Millones", "Num_Oficinas", "Lider_Creditos"]],
                use_container_width=True,
                hide_index=True,
                column_config={
                    "Territorio": st.column_config.TextColumn("Localidad"),
                    "Creditos_Millones": st.column_config.NumberColumn("Créditos", format="S/. %,.1f M"),
                    "Depositos_Millones": st.column_config.NumberColumn("Depósitos", format="S/. %,.1f M"),
                    "Num_Oficinas": st.column_config.NumberColumn("Oficinas", format="%d"),
                    "Lider_Creditos": st.column_config.TextColumn("Líder Créditos"),
                },
                height=520,
            )
        else:
            st.info("No hay datos territoriales para la combinación actual.")

    # -------------------------------------------------------------------------
    # 6.2 Detalle del Territorio Seleccionado (KPIs + Gráfico de Líneas Temporal)
    # -------------------------------------------------------------------------
    st.markdown("---")
    
    # Determinar el subconjunto según el territorio seleccionado
    is_specific = (
        selected_territory
        and not selected_territory.startswith("Todos")
        and not selected_territory.startswith("Todas")
    )
    
    if is_specific:
        terr_title = f"Territorio Seleccionado: {selected_territory} ({map_level})"
        if level_key == "departamental":
            df_terr_all = df_filtered_all[df_filtered_all["Departamento"] == selected_territory]
        elif level_key == "provincial":
            df_terr_all = df_filtered_all[df_filtered_all["Provincia"] == selected_territory]
        else:
            df_terr_all = df_filtered_all[df_filtered_all["Distrito"] == selected_territory]
    else:
        terr_title = f"Nivel Consolidado: Todos los {map_level}es"
        df_terr_all = df_filtered_all
        
    df_terr_curr = df_terr_all[df_terr_all["Periodo_Cod"] == selected_period_cod]
    df_terr_prev = df_terr_all[df_terr_all["Periodo_Cod"] == prev_period_cod] if prev_period_cod else None
    terr_kpis = compute_metric_summary(df_terr_curr, df_terr_prev)
    
    st.markdown(f'<div class="section-header">📍 Métricas Detalladas: {terr_title}</div>', unsafe_allow_html=True)
    
    # Tarjetas de métricas territoriales
    tk1, tk2, tk3, tk4, tk5, tk6 = st.columns(6)
    
    with tk1:
        st.markdown(
            f"""
            <div class="kpi-card kpi-card-credits">
                <div class="kpi-label">Saldo Créditos</div>
                <div class="kpi-value">{format_currency(terr_kpis["saldo_creditos"], in_millions=True)}</div>
                <div class="kpi-delta-neutral">{selected_period_cod}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with tk2:
        vd = terr_kpis["delta_creditos"]
        s = f"{'+' if vd and vd > 0 else ''}S/. {(vd or 0)/1000.0:,.1f} M" if vd is not None else "-"
        cls = "kpi-delta-pos" if vd and vd >= 0 else ("kpi-delta-neg" if vd else "kpi-delta-neutral")
        st.markdown(
            f"""
            <div class="kpi-card kpi-card-credits">
                <div class="kpi-label">Var. Mensual Créditos</div>
                <div class="kpi-value">{s}</div>
                <div class="{cls}">Respecto al mes anterior</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with tk3:
        vp = terr_kpis["pct_creditos"]
        ps = f"{'+' if vp and vp > 0 else ''}{vp:.2f}%" if vp is not None else "-"
        cls = "kpi-delta-pos" if vp and vp >= 0 else ("kpi-delta-neg" if vp else "kpi-delta-neutral")
        st.markdown(
            f"""
            <div class="kpi-card kpi-card-credits">
                <div class="kpi-label">Crec. % Créditos</div>
                <div class="kpi-value">{ps}</div>
                <div class="{cls}">Variación mensual</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with tk4:
        st.markdown(
            f"""
            <div class="kpi-card kpi-card-deposits">
                <div class="kpi-label">Saldo Depósitos</div>
                <div class="kpi-value">{format_currency(terr_kpis["saldo_depositos"], in_millions=True)}</div>
                <div class="kpi-delta-neutral">{selected_period_cod}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with tk5:
        vdd = terr_kpis["delta_depositos"]
        sd = f"{'+' if vdd and vdd > 0 else ''}S/. {(vdd or 0)/1000.0:,.1f} M" if vdd is not None else "-"
        cls_d = "kpi-delta-pos" if vdd and vdd >= 0 else ("kpi-delta-neg" if vdd else "kpi-delta-neutral")
        st.markdown(
            f"""
            <div class="kpi-card kpi-card-deposits">
                <div class="kpi-label">Var. Mensual Depósitos</div>
                <div class="kpi-value">{sd}</div>
                <div class="{cls_d}">Respecto al mes anterior</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with tk6:
        vpd = terr_kpis["pct_depositos"]
        psd = f"{'+' if vpd and vpd > 0 else ''}{vpd:.2f}%" if vpd is not None else "-"
        cls_d = "kpi-delta-pos" if vpd and vpd >= 0 else ("kpi-delta-neg" if vpd else "kpi-delta-neutral")
        st.markdown(
            f"""
            <div class="kpi-card kpi-card-deposits">
                <div class="kpi-label">Crec. % Depósitos</div>
                <div class="kpi-value">{psd}</div>
                <div class="{cls_d}">Variación mensual</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        
    st.markdown("<br>", unsafe_allow_html=True)
    
    # -------------------------------------------------------------------------
    # 6.3 Gráfico de Líneas Temporal por Mes para el Territorio Seleccionado
    # -------------------------------------------------------------------------
    st.markdown(
        f'<div class="section-header">📉 Evolución Temporal de Saldos: {selected_territory}</div>',
        unsafe_allow_html=True,
    )
    
    evo_terr_df = get_monthly_evolution(df_terr_all)
    fig_terr_line = plot_evolution_lines(
        evo_terr_df,
        title=f"Evolución Mensual en {selected_territory} (Créditos Directos vs Depósitos)",
    )
    st.plotly_chart(fig_terr_line, use_container_width=True)
    
    # Top entidades en el territorio
    if not df_terr_curr.empty:
        col_t1, col_t2 = st.columns(2)
        with col_t1:
            fig_t_c = plot_top_ranking(
                df_terr_curr,
                metric_col="Total_Creditos_Directos",
                metric_label="Créditos Directos",
                top_n=8,
                color_hex="#0066cc",
            )
            st.plotly_chart(fig_t_c, use_container_width=True)
        with col_t2:
            fig_t_d = plot_top_ranking(
                df_terr_curr,
                metric_col="Total_Depositos",
                metric_label="Total Depósitos",
                top_n=8,
                color_hex="#00b074",
            )
            st.plotly_chart(fig_t_d, use_container_width=True)
