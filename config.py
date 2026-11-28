"""
Módulo de Configuración Central
Descarga y Consolidación de Créditos Directos y Depósitos por Oficinas (SBS)
"""

import os
from pathlib import Path

# Directorios del proyecto
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_RAW_DIR = DATA_DIR / "raw"
DATA_PROCESSED_DIR = DATA_DIR / "procesado"
LOGS_DIR = BASE_DIR / "logs"

# Crear carpetas si no existen
for p in [DATA_RAW_DIR, DATA_PROCESSED_DIR, LOGS_DIR]:
    p.mkdir(parents=True, exist_ok=True)

# URL Base del servidor de estadísticas de la SBS
SBS_BASE_URL = "https://intranet2.sbs.gob.pe/estadistica/financiera"

# Parámetros por defecto
ANIO_INICIO_DEFECTO = 2026
REQUEST_TIMEOUT = 20
MAX_RETRIES = 3
RETRY_DELAY = 2

# Catálogo de entidades financieras a monitorear
ENTIDADES = {
    "Bancos": {
        "codigo": "B-2358",
        "descripcion": "Banca Múltiple",
        "url_portal": "https://www.sbs.gob.pe/app/stats_net/stats/EstadisticaSistemaFinancieroResultados.aspx?c=B-2358",
        "extension_real": "xlsx"  # Servido como OpenXML
    },
    "Estatales": {
        "codigo": "B-5215",
        "descripcion": "Banca Estatal",
        "url_portal": "https://www.sbs.gob.pe/app/stats_net/stats/EstadisticaSistemaFinancieroResultados.aspx?c=B-5215",
        "extension_real": "xls"   # Formato binario BIFF8
    },
    "Financieras": {
        "codigo": "B-3241",
        "descripcion": "Empresas Financieras",
        "url_portal": "https://www.sbs.gob.pe/app/stats_net/stats/EstadisticaSistemaFinancieroResultados.aspx?c=B-3241",
        "extension_real": "xlsx"  # Servido como OpenXML
    },
    "CMACs": {
        "codigo": "C-1234",
        "descripcion": "Cajas Municipales de Ahorro y Crédito",
        "url_portal": "https://www.sbs.gob.pe/app/stats_net/stats/EstadisticaSistemaFinancieroResultados.aspx?c=C-1234",
        "extension_real": "xls"   # Formato binario BIFF8
    },
    "CRACs": {
        "codigo": "C-2234",
        "descripcion": "Cajas Rurales de Ahorro y Crédito",
        "url_portal": "https://www.sbs.gob.pe/app/stats_net/stats/EstadisticaSistemaFinancieroResultados.aspx?c=C-2234",
        "extension_real": "xls"   # Formato binario BIFF8
    },
    "EDPYME": {
        "codigo": "C-4228",
        "descripcion": "Entidades de Desarrollo a la Pequeña y Microempresa",
        "url_portal": "https://www.sbs.gob.pe/app/stats_net/stats/EstadisticaSistemaFinancieroResultados.aspx?c=C-4228",
        "extension_real": "xls"   # Formato binario BIFF8
    }
}

# Catálogo mensual con nombres y sufijos utilizados por la SBS
MESES = [
    {"numero": 1,  "nombre": "Enero",      "abrev": "en"},
    {"numero": 2,  "nombre": "Febrero",    "abrev": "fe"},
    {"numero": 3,  "nombre": "Marzo",      "abrev": "ma"},
    {"numero": 4,  "nombre": "Abril",      "abrev": "ab"},
    {"numero": 5,  "nombre": "Mayo",       "abrev": "my"},
    {"numero": 6,  "nombre": "Junio",      "abrev": "jn"},
    {"numero": 7,  "nombre": "Julio",      "abrev": "jl"},
    {"numero": 8,  "nombre": "Agosto",     "abrev": "ag"},
    {"numero": 9,  "nombre": "Setiembre",  "abrev": "se"},
    {"numero": 10, "nombre": "Octubre",    "abrev": "oc"},
    {"numero": 11, "nombre": "Noviembre",  "abrev": "no"},
    {"numero": 12, "nombre": "Diciembre",  "abrev": "di"},
]

# Encabezados HTTP estándar para solicitudes directas
DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/vnd.ms-excel,*/*;q=0.8",
    "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
}
