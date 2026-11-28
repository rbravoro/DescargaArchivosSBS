"""
Script de Verificación Automatizada del Dashboard SBS
"""

import sys
from pathlib import Path

# Agregar directorio raíz al path
BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from src.data_loader import load_financial_data, get_available_periods, filter_data
from src.kpis import compute_metric_summary, build_tipo_empresa_summary, get_monthly_evolution
from src.map_utils import load_geojson, prepare_territorial_summary, build_peru_choropleth
from src.charts import plot_evolution_lines, plot_top_ranking

def test_all():
    print("1. Probando carga de datos...")
    df = load_financial_data()
    assert not df.empty, "El DataFrame cargado está vacío"
    print(f"   [OK] Datos cargados correctamente: {len(df):,} filas, {len(df.columns)} columnas")
    
    periods = get_available_periods(df)
    assert len(periods) >= 2, f"Se esperaban al menos 2 periodos, encontrados: {len(periods)}"
    print(f"   [OK] Periodos detectados: {[p[0] for p in periods]}")
    
    print("2. Probando cálculo de KPIs (Corte Julio vs Junio 2026)...")
    df_curr = df[df["Periodo_Cod"] == "2026-07"]
    df_prev = df[df["Periodo_Cod"] == "2026-06"]
    
    kpis = compute_metric_summary(df_curr, df_prev)
    assert kpis["saldo_creditos"] > 0, "Saldo de créditos debe ser positivo"
    assert kpis["saldo_depositos"] > 0, "Saldo de depósitos debe ser positivo"
    assert kpis["delta_creditos"] is not None, "Delta créditos no debe ser None"
    assert kpis["delta_depositos"] is not None, "Delta depósitos no debe ser None"
    print(f"   [OK] Saldo Créditos: S/. {kpis['saldo_creditos']/1000:,.1f} M | Crec. Mensual: S/. {kpis['delta_creditos']/1000:+,.1f} M ({kpis['pct_creditos']:+.2f}%)")
    print(f"   [OK] Saldo Depósitos: S/. {kpis['saldo_depositos']/1000:,.1f} M | Crec. Mensual: S/. {kpis['delta_depositos']/1000:+,.1f} M ({kpis['pct_depositos']:+.2f}%)")
    
    print("3. Probando resumen por Tipo de Empresa...")
    summary_tipo = build_tipo_empresa_summary(df_curr, df_prev)
    assert not summary_tipo.empty, "Tabla por tipo de empresa está vacía"
    expected_cols = ["Tipo_Institucion", "Saldo_Creditos", "Var_Mensual_Creditos", "Var_Pct_Creditos", "Saldo_Depositos", "Var_Mensual_Depositos", "Var_Pct_Depositos"]
    for c in expected_cols:
        assert c in summary_tipo.columns, f"Columna {c} no encontrada"
    print(f"   [OK] Tabla por tipo generada con éxito ({len(summary_tipo)} tipos de instituciones)")
    
    print("4. Probando serie de evolución temporal...")
    evo = get_monthly_evolution(df)
    assert len(evo) == len(periods), f"Evolución debe tener {len(periods)} puntos"
    fig_evo = plot_evolution_lines(evo)
    assert len(fig_evo.data) == 2, "El gráfico debe contener 2 trazas (Créditos y Depósitos)"
    print("   [OK] Gráfico de evolución temporal construido con éxito")
    
    print("5. Probando carga de GeoJSON y mapas territoriales...")
    for lvl in ["departamental", "provincial", "distrital"]:
        geo = load_geojson(lvl)
        assert len(geo["features"]) > 0, f"GeoJSON {lvl} sin features"
        agg = prepare_territorial_summary(df_curr, level=lvl)
        assert not agg.empty, f"Agregación para {lvl} vacía"
        fig_map = build_peru_choropleth(agg, geo, level=lvl, metric_choice="Total Créditos Directos")
        assert len(fig_map.data) >= 1, f"Mapa para {lvl} sin datos"
        print(f"   [OK] Nivel {lvl.capitalize()}: {len(geo['features'])} polígonos, {len(agg)} zonas agregadas")
        
    print("\n=======================================================")
    print("¡TODAS LAS PRUEBAS UNITARIAS PASARON EXITOSAMENTE! (100%)")
    print("=======================================================")

if __name__ == "__main__":
    test_all()
