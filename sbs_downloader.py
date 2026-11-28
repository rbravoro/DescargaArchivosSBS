"""
Módulo de Descarga Automatizada de Reportes SBS
Descarga incremental de archivos de Créditos Directos y Depósitos por Oficinas.
"""

import os
import time
import logging
import datetime
import requests
import urllib3
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from config import (
    SBS_BASE_URL,
    ENTIDADES,
    MESES,
    DATA_RAW_DIR,
    LOGS_DIR,
    REQUEST_TIMEOUT,
    MAX_RETRIES,
    RETRY_DELAY,
    DEFAULT_HEADERS,
)

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Configurar logger
logger = logging.getLogger("sbs_downloader")


def get_current_year() -> int:
    return datetime.datetime.now().year


def build_sbs_url(year: int, month_name: str, code: str, month_abbrev: str) -> str:
    """
    Construye la URL directa de descarga según la nomenclatura de la SBS:
    https://intranet2.sbs.gob.pe/estadistica/financiera/{Año}/{Mes}/{Código}-{mes_abrev}{Año}.XLS
    """
    return f"{SBS_BASE_URL}/{year}/{month_name}/{code}-{month_abbrev}{year}.XLS"


def download_single_report(
    url: str,
    target_dir: Path,
    file_prefix: str,
    expected_ext: str,
    force: bool = False,
    max_retries: int = MAX_RETRIES,
) -> Tuple[bool, Optional[Path], str]:
    """
    Descarga un archivo individual con verificación de integridad y lógica incremental.
    Retorna: (éxito, ruta_archivo, mensaje)
    """
    target_dir.mkdir(parents=True, exist_ok=True)
    
    # Determinar ruta final del archivo
    target_file = target_dir / f"{file_prefix}.{expected_ext}"
    
    # Omitir si ya existe y no se fuerza la recarga
    if not force and target_file.exists() and target_file.stat().st_size > 1024:
        return True, target_file, "Ya descargado previamente (omitiendo)."

    for attempt in range(1, max_retries + 1):
        try:
            response = requests.get(
                url,
                headers=DEFAULT_HEADERS,
                timeout=REQUEST_TIMEOUT,
                verify=False,
                stream=True
            )
            
            if response.status_code == 404:
                return False, None, "No publicado aún (HTTP 404)."
            
            if response.status_code == 200:
                content = response.content
                # Validar contenido mínimo
                if len(content) < 500:
                    return False, None, f"Respuesta recibida demasiado pequeña ({len(content)} bytes)."

                # Detección inteligente de formato binario
                is_zip = content.startswith(b"PK\x03\x04")
                is_biff = content.startswith(b"\xd0\xcf\x11\xe0")

                # Asignar la extensión adecuada según la firma real
                if is_zip:
                    actual_ext = "xlsx"
                elif is_biff:
                    actual_ext = "xls"
                else:
                    actual_ext = expected_ext

                target_file = target_dir / f"{file_prefix}.{actual_ext}"
                
                # Escritura atómica
                temp_file = target_file.with_suffix(".tmp")
                with open(temp_file, "wb") as f:
                    f.write(content)
                temp_file.replace(target_file)

                return True, target_file, f"Descargado exitosamente ({len(content):,} bytes)."
            
            logger.warning(f"Intento {attempt}: HTTP {response.status_code} al descargar {url}")
            
        except requests.RequestException as e:
            logger.warning(f"Intento {attempt}: Error de conexión en {url}: {e}")

        if attempt < max_retries:
            time.sleep(RETRY_DELAY)

    return False, None, f"Fallo tras {max_retries} intentos."


def download_reports(
    start_year: int = 2026,
    end_year: Optional[int] = None,
    entity_filter: Optional[List[str]] = None,
    force: bool = False
) -> Dict[str, any]:
    """
    Descarga los reportes de las entidades financieras especificadas para el rango de años.
    """
    if end_year is None:
        end_year = get_current_year()

    selected_entities = {
        k: v for k, v in ENTIDADES.items()
        if not entity_filter or k in entity_filter or v["codigo"] in entity_filter
    }

    logger.info(f"Iniciando descarga de reportes SBS desde {start_year} hasta {end_year}")
    logger.info(f"Entidades a procesar: {list(selected_entities.keys())}")

    summary = {
        "descargados": 0,
        "omitidos": 0,
        "no_publicados": 0,
        "errores": 0,
        "archivos": []
    }

    for year in range(start_year, end_year + 1):
        for mes in MESES:
            m_num = mes["numero"]
            m_nom = mes["nombre"]
            m_abr = mes["abrev"]

            # Si ya pasamos la fecha actual con margen, no consultar innecesariamente
            now = datetime.datetime.now()
            if year > now.year or (year == now.year and m_num > now.month):
                continue

            folder_name = f"{m_num:02d}_{m_nom}"
            target_folder = DATA_RAW_DIR / str(year) / folder_name

            consecutive_not_found = 0

            for ent_name, ent_info in selected_entities.items():
                code = ent_info["codigo"]
                ext = ent_info["extension_real"]
                prefix = f"{ent_name}_{code}_{m_abr}{year}"
                url = build_sbs_url(year, m_nom, code, m_abr)

                success, file_path, msg = download_single_report(
                    url=url,
                    target_dir=target_folder,
                    file_prefix=prefix,
                    expected_ext=ext,
                    force=force
                )

                if success:
                    if "omitid" in msg.lower():
                        summary["omitidos"] += 1
                        logger.debug(f"[{year}-{m_nom}] {ent_name}: {msg}")
                    else:
                        summary["descargados"] += 1
                        logger.info(f"[{year}-{m_nom}] {ent_name}: {msg}")
                    summary["archivos"].append(str(file_path))
                else:
                    if "404" in msg or "no publicado" in msg.lower():
                        summary["no_publicados"] += 1
                        consecutive_not_found += 1
                        logger.debug(f"[{year}-{m_nom}] {ent_name}: {msg}")
                    else:
                        summary["errores"] += 1
                        logger.error(f"[{year}-{m_nom}] {ent_name}: {msg}")

            # Si ninguna entidad tiene publicado este mes en el año actual, los meses posteriores tampoco estarán
            if year == now.year and consecutive_not_found == len(selected_entities):
                logger.info(f"El período {year}-{m_nom} aún no ha sido publicado por la SBS. Deteniendo búsqueda para meses posteriores de {year}.")
                break

    logger.info(
        f"Descarga finalizada. Descargados: {summary['descargados']}, "
        f"Omitidos (ya existían): {summary['omitidos']}, "
        f"No publicados: {summary['no_publicados']}, Errores: {summary['errores']}"
    )

    return summary
