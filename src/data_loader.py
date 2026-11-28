"""
Módulo de Carga y Transformación de Datos Financieros SBS
"""

import unicodedata
from pathlib import Path
from typing import Optional, List, Dict, Tuple
import pandas as pd
import streamlit as st

from config import DATA_PROCESSED_DIR, MESES

# Mapa de normalización de distritos para consistencia cartográfica
DISTRICT_ALIASES = {
    "CORONEL GREGORIO ALBARRACIN L": "CORONEL GREGORIO ALBARRACIN LANCHIPA",
    "PUEBLO LIBRE (MAGDALENA VIEJA)": "PUEBLO LIBRE",
    "ANCO-HUALLO": "ANCO_HUALLO",
}


def normalize_geo_name(val: Optional[str]) -> str:
    """Normaliza nombres geográficos: mayúsculas, sin tildes ni caracteres especiales."""
    if not val or pd.isna(val):
        return ""
    text = str(val).strip().upper()
    # Descomponer caracteres con tilde/diacríticos
    text = unicodedata.normalize("NFD", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    # Limpiezas específicas
    text = text.replace("PROV. CONST. DEL CALLAO", "CALLAO")
    text = text.replace("PROVINCIA CONSTITUCIONAL DEL CALLAO", "CALLAO")
    return text.strip()


def normalize_district_name(val: Optional[str]) -> str:
    """Normaliza nombre de distrito aplicando alias si corresponde."""
    norm = normalize_geo_name(val)
    return DISTRICT_ALIASES.get(norm, norm)


@st.cache_data(show_spinner="Cargando base de datos financiera...")
def load_financial_data(custom_path: Optional[str] = None) -> pd.DataFrame:
    """
    Carga el consolidado de créditos y depósitos SBS desde Parquet o CSV.
    Retorna un DataFrame optimizado con columnas de ordenamiento y jerarquía.
    """
    if custom_path:
        base_file = Path(custom_path)
    else:
        # Priorizar archivo parquet si existe por velocidad de lectura
        parquet_file = DATA_PROCESSED_DIR / "creditos_depositos_oficinas_2026_adelante.parquet"
        csv_file = DATA_PROCESSED_DIR / "creditos_depositos_oficinas_2026_adelante.csv"

        if parquet_file.exists():
            base_file = parquet_file
        elif csv_file.exists():
            base_file = csv_file
        else:
            # Buscar cualquier archivo procesado en el directorio
            matches = list(DATA_PROCESSED_DIR.glob("creditos_depositos_oficinas_*.parquet")) or \
                      list(DATA_PROCESSED_DIR.glob("creditos_depositos_oficinas_*.csv"))
            if not matches:
                raise FileNotFoundError(f"No se encontró archivo de datos en {DATA_PROCESSED_DIR}")
            base_file = matches[0]

    # Cargar según extensión
    if base_file.suffix.lower() == ".parquet":
        df = pd.read_parquet(base_file)
    else:
        # El CSV usa delimitador punto y coma ';'
        try:
            df = pd.read_csv(base_file, sep=";", encoding="utf-8", low_memory=False)
        except Exception:
            df = pd.read_csv(base_file, sep=";", encoding="latin-1", low_memory=False)

    # Asegurar tipos de columnas de periodo
    df["Periodo_Anio"] = pd.to_numeric(df["Periodo_Anio"], errors="coerce").fillna(2026).astype(int)
    df["Periodo_Mes"] = pd.to_numeric(df["Periodo_Mes"], errors="coerce").fillna(1).astype(int)

    # Crear identificador ordenable y etiqueta amigable
    df["Periodo_Cod"] = df["Periodo_Anio"].astype(str) + "-" + df["Periodo_Mes"].astype(str).str.zfill(2)
    df["Periodo_Fecha"] = pd.to_datetime(
        df["Periodo_Anio"].astype(str) + "-" + df["Periodo_Mes"].astype(str).str.zfill(2) + "-01"
    )

    # Mapear nombre de mes si viene nulo
    mes_dict = {m["numero"]: m["nombre"] for m in MESES}
    if "Periodo_Mes_Nombre" not in df.columns or df["Periodo_Mes_Nombre"].isna().any():
        df["Periodo_Mes_Nombre"] = df["Periodo_Mes"].map(mes_dict).fillna("Mes")
    
    df["Periodo_Label"] = df["Periodo_Cod"] + " (" + df["Periodo_Mes_Nombre"].astype(str) + ")"

    # Columnas numéricas principales
    numeric_cols = [
        "Total_Creditos_Directos",
        "Total_Depositos",
        "Creditos_Directos_MN",
        "Creditos_Directos_ME",
        "Depositos_Ahorro_Total",
        "Depositos_Plazo_Total",
        "Depositos_Vista_Total",
        "Depositos_Ahorro_MN",
        "Depositos_Ahorro_ME",
        "Depositos_Plazo_MN",
        "Depositos_Plazo_ME",
        "Depositos_Vista_MN",
        "Depositos_Vista_ME",
    ]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
        else:
            df[col] = 0.0

    # Limpieza de textos y normalización geográfica
    df["Tipo_Institucion"] = df["Tipo_Institucion"].fillna("Otros").astype(str).str.strip()
    df["Empresa"] = df["Empresa"].fillna("Sin Nombre").astype(str).str.strip()
    df["Departamento"] = df["Departamento"].fillna("No Especificado").astype(str).str.strip()
    df["Provincia"] = df["Provincia"].fillna("No Especificado").astype(str).str.strip()
    df["Distrito"] = df["Distrito"].fillna("No Especificado").astype(str).str.strip()

    df["Departamento_Norm"] = df["Departamento"].apply(normalize_geo_name)
    df["Provincia_Norm"] = df["Provincia"].apply(normalize_geo_name)
    df["Distrito_Norm"] = df["Distrito"].apply(normalize_district_name)

    return df


def get_available_periods(df: pd.DataFrame) -> List[Tuple[str, str]]:
    """
    Retorna lista ordenada de tuplas (Periodo_Cod, Periodo_Label).
    Ejemplo: [('2026-01', '2026-01 (Enero)'), ..., ('2026-07', '2026-07 (Julio)')]
    """
    unique_periods = (
        df[["Periodo_Cod", "Periodo_Label", "Periodo_Fecha"]]
        .drop_duplicates()
        .sort_values("Periodo_Fecha")
    )
    return list(zip(unique_periods["Periodo_Cod"], unique_periods["Periodo_Label"]))


def filter_data(
    df: pd.DataFrame,
    periodo_cod: Optional[str] = None,
    tipo_institucion: Optional[List[str]] = None,
    empresa: Optional[List[str]] = None,
    departamento: Optional[str] = None,
    provincia: Optional[str] = None,
    distrito: Optional[str] = None,
) -> pd.DataFrame:
    """Filtra el DataFrame según las opciones seleccionadas."""
    mask = pd.Series(True, index=df.index)

    if periodo_cod and periodo_cod != "Todos":
        mask &= (df["Periodo_Cod"] == periodo_cod)

    if tipo_institucion and "Todos" not in tipo_institucion and len(tipo_institucion) > 0:
        mask &= df["Tipo_Institucion"].isin(tipo_institucion)

    if empresa and "Todos" not in empresa and len(empresa) > 0:
        mask &= df["Empresa"].isin(empresa)

    if departamento and departamento != "Todos":
        mask &= (df["Departamento"] == departamento)

    if provincia and provincia != "Todos":
        mask &= (df["Provincia"] == provincia)

    if distrito and distrito != "Todos":
        mask &= (df["Distrito"] == distrito)

    return df[mask]
