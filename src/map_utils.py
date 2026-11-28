"""
Módulo de Gestión Cartográfica y Mapas de Perú (SBS)
"""

import json
from pathlib import Path
from typing import Dict, Any, Optional, Tuple, List
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from config import BASE_DIR
from src.data_loader import normalize_geo_name

GEOJSON_DIR = BASE_DIR / "data" / "geojson"


@st.cache_data(show_spinner=False)
def load_geojson(level: str = "departamental") -> Dict[str, Any]:
    """Carga el archivo GeoJSON local según el nivel territorial."""
    files = {
        "departamental": GEOJSON_DIR / "peru_departamental_simple.geojson",
        "provincial": GEOJSON_DIR / "peru_provincial_simple.geojson",
        "distrital": GEOJSON_DIR / "peru_distrital_simple.geojson",
    }
    file_path = files.get(level.lower(), files["departamental"])
    if not file_path.exists():
        raise FileNotFoundError(f"No se encontró archivo GeoJSON en {file_path}")

    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)


def compute_geometry_center(feature: Dict[str, Any]) -> Tuple[float, float]:
    """Calcula el centroide aproximado (lat, lon) de una feature GeoJSON."""
    coords = feature.get("geometry", {}).get("coordinates", [])
    pts = []

    def extract(c):
        if len(c) == 2 and isinstance(c[0], (int, float)):
            pts.append(c)
        else:
            for sub in c:
                extract(sub)

    extract(coords)
    if not pts:
        return (-9.19, -75.01)
    lons = [p[0] for p in pts]
    lats = [p[1] for p in pts]
    return (sum(lats) / len(lats), sum(lons) / len(lons))


def get_feature_name(properties: Dict[str, Any], level: str) -> str:
    """Extrae el nombre normalizado según el nivel."""
    if level == "departamental":
        return normalize_geo_name(properties.get("NOMBDEP", ""))
    elif level == "provincial":
        return normalize_geo_name(properties.get("NOMBPROV", ""))
    else:
        return normalize_geo_name(properties.get("NOMBDIST", ""))


def filter_geojson_by_scope(
    geojson: Dict[str, Any],
    level: str,
    dpto_norm: Optional[str] = None,
    prov_norm: Optional[str] = None,
) -> Tuple[Dict[str, Any], Optional[Tuple[float, float]]]:
    """
    Filtra las features del GeoJSON si el usuario acotó a un departamento o provincia,
    y retorna las features filtradas junto con el centroide sugerido.
    """
    if not dpto_norm or dpto_norm == "TODOS":
        return geojson, (-9.19, -75.01)

    filtered_features = []
    for feat in geojson.get("features", []):
        props = feat.get("properties", {})
        # Identificar departamento en las propiedades
        feat_dpto = normalize_geo_name(props.get("NOMBDEP", props.get("FIRST_NOMB", "")))
        feat_prov = normalize_geo_name(props.get("NOMBPROV", ""))

        if level == "departamental":
            if feat_dpto == dpto_norm:
                filtered_features.append(feat)
        elif level == "provincial":
            if feat_dpto == dpto_norm:
                if prov_norm and prov_norm != "TODOS":
                    if feat_prov == prov_norm:
                        filtered_features.append(feat)
                else:
                    filtered_features.append(feat)
        elif level == "distrital":
            if feat_dpto == dpto_norm:
                if prov_norm and prov_norm != "TODOS":
                    if feat_prov == prov_norm:
                        filtered_features.append(feat)
                else:
                    filtered_features.append(feat)

    if not filtered_features:
        return geojson, (-9.19, -75.01)

    # Calcular centro promedio de las features seleccionadas
    centers = [compute_geometry_center(f) for f in filtered_features]
    avg_lat = sum(c[0] for c in centers) / len(centers)
    avg_lon = sum(c[1] for c in centers) / len(centers)

    return {"type": "FeatureCollection", "features": filtered_features}, (avg_lat, avg_lon)


def prepare_territorial_summary(
    df_period: pd.DataFrame,
    level: str = "departamental",
) -> pd.DataFrame:
    """
    Agrupa los datos del periodo seleccionado a nivel geográfico.
    """
    # Excluir agencias en el extranjero para el mapa nacional
    df_map = df_period[df_period["Departamento_Norm"] != "EXTRANJERO"].copy()
    if df_map.empty:
        return pd.DataFrame()

    if level == "departamental":
        geo_col = "Departamento_Norm"
        display_col = "Departamento"
        id_key = "properties.NOMBDEP"
    elif level == "provincial":
        geo_col = "Provincia_Norm"
        display_col = "Provincia"
        id_key = "properties.NOMBPROV"
    else:
        geo_col = "Distrito_Norm"
        display_col = "Distrito"
        id_key = "properties.NOMBDIST"

    # Top entidad por zona
    top_entities = (
        df_map.groupby([geo_col, "Empresa"])["Total_Creditos_Directos"]
        .sum()
        .reset_index()
        .sort_values([geo_col, "Total_Creditos_Directos"], ascending=[True, False])
        .drop_duplicates(subset=[geo_col])
        .rename(columns={"Empresa": "Lider_Creditos"})
    )

    agg = (
        df_map.groupby(geo_col)
        .agg(
            Territorio=(display_col, "first"),
            Departamento=("Departamento", "first"),
            Provincia=("Provincia", "first"),
            Total_Creditos=("Total_Creditos_Directos", "sum"),
            Total_Depositos=("Total_Depositos", "sum"),
            Num_Oficinas=("Codigo_Oficina", "count"),
            Num_Empresas=("Empresa", "nunique"),
        )
        .reset_index()
    )

    agg = pd.merge(agg, top_entities[[geo_col, "Lider_Creditos"]], on=geo_col, how="left")
    agg["Creditos_Millones"] = agg["Total_Creditos"] / 1000.0
    agg["Depositos_Millones"] = agg["Total_Depositos"] / 1000.0
    agg["Geo_Key"] = agg[geo_col]

    return agg


def build_peru_choropleth(
    agg_df: pd.DataFrame,
    geojson_data: Dict[str, Any],
    level: str,
    metric_choice: str = "Total Créditos Directos",
    center_coords: Optional[Tuple[float, float]] = None,
    zoom_level: Optional[float] = None,
) -> go.Figure:
    """
    Genera el mapa coroplético interactivo del Perú según el nivel y la métrica seleccionada.
    """
    if agg_df.empty:
        fig = go.Figure()
        fig.update_layout(annotations=[dict(text="No hay datos geográficos disponibles", showarrow=False)])
        return fig

    # Determinar columna y escala de color
    if "Creditos" in metric_choice or "Créditos" in metric_choice:
        val_col = "Creditos_Millones"
        val_label = "Créditos Directos (S/. M)"
        color_scale = "Blues"
    else:
        val_col = "Depositos_Millones"
        val_label = "Depósitos (S/. M)"
        color_scale = "Tealgrn"

    # Identificador de la propiedad GeoJSON
    if level == "departamental":
        feature_key = "properties.NOMBDEP"
    elif level == "provincial":
        feature_key = "properties.NOMBPROV"
    else:
        feature_key = "properties.NOMBDIST"

    # Coordenadas y zoom por defecto
    if center_coords is None:
        center_coords = (-9.19, -75.01)
    if zoom_level is None:
        zoom_level = 4.3 if level == "departamental" else 5.8

    # Construir mapa con compatibilidad para Plotly 7 (px.choropleth_map) y anteriores
    map_func = getattr(px, "choropleth_map", None) or getattr(px, "choropleth_mapbox", None)
    style_param = "map_style" if hasattr(px, "choropleth_map") else "mapbox_style"

    kwargs = {
        "geojson": geojson_data,
        "locations": "Geo_Key",
        "featureidkey": feature_key,
        "color": val_col,
        "color_continuous_scale": color_scale,
        "hover_name": "Territorio",
        "hover_data": {
            "Geo_Key": False,
            val_col: ":,.1f",
            "Creditos_Millones": ":,.1f",
            "Depositos_Millones": ":,.1f",
            "Num_Oficinas": True,
            "Num_Empresas": True,
            "Lider_Creditos": True,
        },
        "labels": {
            val_col: "Saldo (S/. M)",
            "Creditos_Millones": "Créditos (S/. M)",
            "Depositos_Millones": "Depósitos (S/. M)",
            "Num_Oficinas": "N° Oficinas",
            "Num_Empresas": "N° Entidades",
            "Lider_Creditos": "Líder en Créditos",
        },
        "center": {"lat": center_coords[0], "lon": center_coords[1]},
        "zoom": zoom_level,
        "opacity": 0.75,
    }
    kwargs[style_param] = "carto-positron"

    fig = map_func(agg_df, **kwargs)

    fig.update_layout(
        margin=dict(l=0, r=0, t=10, b=0),
        height=580,
        coloraxis_colorbar=dict(
            title=dict(text="<b>" + val_label + "</b>", font=dict(size=12, color="#334155")),
            tickformat=",.0f",
            ticksuffix=" M",
            thickness=15,
            len=0.75,
            yanchor="middle",
            y=0.5,
            xanchor="right",
            x=0.98,
        ),
    )

    return fig
