"""
Módulo de Cálculo de KPIs y Métricas Financieras
"""

from typing import Dict, Any, Optional
import pandas as pd
import numpy as np


def format_currency(val: float, in_millions: bool = True, decimals: int = 1) -> str:
    """Formatea valores monetarios en millones (M) o miles (K) de soles."""
    if pd.isna(val) or val is None:
        return "-"
    # Nota: Los datos de la SBS están en Miles de Soles (S/. Miles)
    # Por tanto, val / 1,000 representa Millones de Soles (S/. Millones)
    # y val / 1,000,000 representa Miles de Millones de Soles (S/. Mil Millones)
    if in_millions:
        val_m = val / 1000.0  # Convertir S/. Miles a S/. Millones
        return f"S/. {val_m:,.{decimals}f} M"
    else:
        return f"S/. {val:,.{decimals}f} mil"


def format_growth(diff: Optional[float], pct: Optional[float], in_millions: bool = True) -> str:
    """Formatea el crecimiento absoluto y relativo en una sola cadena legible."""
    if diff is None or pct is None or pd.isna(diff) or pd.isna(pct):
        return "N/A (Primer periodo)"
    
    diff_val = diff / 1000.0 if in_millions else diff
    sign = "+" if diff_val > 0 else ""
    unit = "M" if in_millions else "mil"
    return f"{sign}S/. {diff_val:,.1f} {unit} ({sign}{pct:+.2f}%)"


def compute_metric_summary(
    df_current: pd.DataFrame,
    df_prev: Optional[pd.DataFrame] = None,
) -> Dict[str, Any]:
    """
    Calcula los 6 KPIs principales a nivel resumen:
    1. Saldo total de créditos
    2. Crecimiento mensual del saldo de créditos
    3. Crecimiento porcentual del saldo de créditos
    4. Saldo total de depósitos
    5. Crecimiento mensual del saldo de depósitos
    6. Crecimiento porcentual del saldo de depósitos respecto al último mes
    """
    saldo_cred_actual = df_current["Total_Creditos_Directos"].sum() if not df_current.empty else 0.0
    saldo_dep_actual = df_current["Total_Depositos"].sum() if not df_current.empty else 0.0

    if df_prev is not None and not df_prev.empty:
        saldo_cred_prev = df_prev["Total_Creditos_Directos"].sum()
        saldo_dep_prev = df_prev["Total_Depositos"].sum()

        delta_cred = saldo_cred_actual - saldo_cred_prev
        pct_cred = (delta_cred / saldo_cred_prev * 100.0) if saldo_cred_prev > 0 else 0.0

        delta_dep = saldo_dep_actual - saldo_dep_prev
        pct_dep = (delta_dep / saldo_dep_prev * 100.0) if saldo_dep_prev > 0 else 0.0
    else:
        delta_cred = None
        pct_cred = None
        delta_dep = None
        pct_dep = None

    return {
        "saldo_creditos": saldo_cred_actual,
        "delta_creditos": delta_cred,
        "pct_creditos": pct_cred,
        "saldo_depositos": saldo_dep_actual,
        "delta_depositos": delta_dep,
        "pct_depositos": pct_dep,
    }


def build_tipo_empresa_summary(
    df_current: pd.DataFrame,
    df_prev: Optional[pd.DataFrame] = None,
) -> pd.DataFrame:
    """
    Genera el cuadro resumen consolidado por Tipo de Empresa con saldos y variaciones.
    """
    if df_current.empty:
        return pd.DataFrame()

    curr_grp = df_current.groupby("Tipo_Institucion").agg(
        Saldo_Creditos=("Total_Creditos_Directos", "sum"),
        Saldo_Depositos=("Total_Depositos", "sum"),
        Num_Oficinas=("Codigo_Oficina", "count"),
        Num_Empresas=("Empresa", "nunique"),
    ).reset_index()

    if df_prev is not None and not df_prev.empty:
        prev_grp = df_prev.groupby("Tipo_Institucion").agg(
            Saldo_Creditos_Prev=("Total_Creditos_Directos", "sum"),
            Saldo_Depositos_Prev=("Total_Depositos", "sum"),
        ).reset_index()
        merged = pd.merge(curr_grp, prev_grp, on="Tipo_Institucion", how="left").fillna(0.0)
    else:
        merged = curr_grp.copy()
        merged["Saldo_Creditos_Prev"] = np.nan
        merged["Saldo_Depositos_Prev"] = np.nan

    # Variaciones
    merged["Var_Mensual_Creditos"] = merged["Saldo_Creditos"] - merged["Saldo_Creditos_Prev"]
    merged["Var_Pct_Creditos"] = np.where(
        merged["Saldo_Creditos_Prev"] > 0,
        (merged["Var_Mensual_Creditos"] / merged["Saldo_Creditos_Prev"]) * 100.0,
        np.nan,
    )

    merged["Var_Mensual_Depositos"] = merged["Saldo_Depositos"] - merged["Saldo_Depositos_Prev"]
    merged["Var_Pct_Depositos"] = np.where(
        merged["Saldo_Depositos_Prev"] > 0,
        (merged["Var_Mensual_Depositos"] / merged["Saldo_Depositos_Prev"]) * 100.0,
        np.nan,
    )

    # Participaciones de mercado (%)
    total_cred = merged["Saldo_Creditos"].sum()
    total_dep = merged["Saldo_Depositos"].sum()

    merged["Part_Pct_Creditos"] = (merged["Saldo_Creditos"] / total_cred * 100.0) if total_cred > 0 else 0.0
    merged["Part_Pct_Depositos"] = (merged["Saldo_Depositos"] / total_dep * 100.0) if total_dep > 0 else 0.0

    # Ordenar por Saldo de Créditos descendente
    merged = merged.sort_values("Saldo_Creditos", ascending=False).reset_index(drop=True)

    return merged


def get_monthly_evolution(df_filtered: pd.DataFrame) -> pd.DataFrame:
    """
    Agrupa por periodo cronológico para alimentar el gráfico de líneas de evolución.
    """
    evo = (
        df_filtered.groupby(["Periodo_Cod", "Periodo_Label", "Periodo_Fecha"])
        .agg(
            Total_Creditos=("Total_Creditos_Directos", "sum"),
            Total_Depositos=("Total_Depositos", "sum"),
            Creditos_MN=("Creditos_Directos_MN", "sum"),
            Creditos_ME=("Creditos_Directos_ME", "sum"),
            Depositos_Ahorro=("Depositos_Ahorro_Total", "sum"),
            Depositos_Plazo=("Depositos_Plazo_Total", "sum"),
            Depositos_Vista=("Depositos_Vista_Total", "sum"),
            Num_Oficinas=("Codigo_Oficina", "count"),
        )
        .reset_index()
        .sort_values("Periodo_Fecha")
    )
    # Convertir a Millones de Soles para visualización gráfica limpia
    evo["Total_Creditos_Millones"] = evo["Total_Creditos"] / 1000.0
    evo["Total_Depositos_Millones"] = evo["Total_Depositos"] / 1000.0
    return evo
