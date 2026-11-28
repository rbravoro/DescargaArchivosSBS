"""
Proceso Complementario SBS - Año 2025
Descarga, Consolidación y Cuadre Integral de Créditos y Depósitos por Oficinas 2025.
"""

import sys
import logging
import datetime
from pathlib import Path

from config import LOGS_DIR, DATA_PROCESSED_DIR, DATA_RAW_DIR
from sbs_downloader import download_reports
from sbs_processor import process_all_reports
from verificar_cuadres import auditar_cuadre_anio


def setup_logging_2025(verbose: bool = False):
    today_str = datetime.datetime.now().strftime("%Y%m%d")
    log_file = LOGS_DIR / f"sbs_proceso_2025_{today_str}.log"

    level = logging.DEBUG if verbose else logging.INFO
    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)

    return log_file


def run_proceso_2025():
    log_file = setup_logging_2025()
    logger = logging.getLogger("proceso_2025")

    print("\n" + "=" * 80)
    print(" INICIO DEL PROCESO COMPLEMENTARIO SBS: AÑO 2025")
    print(" Descarga, normalización y cuadre integral de las 6 entidades financieras")
    print("=" * 80 + "\n")

    # 1. FASE DE DESCARGA (12 meses x 6 entidades = 72 reportes)
    logger.info(">>> FASE 1: DESCARGA INCREMENTAL DE REPORTES SBS 2025 <<<")
    dl_summary = download_reports(
        start_year=2025,
        end_year=2025,
        force=False
    )
    logger.info(
        f"Descarga 2025 finalizada: {dl_summary['descargados']} descargados, "
        f"{dl_summary['omitidos']} ya existentes, {dl_summary['errores']} errores."
    )

    # 2. FASE DE CONSOLIDACIÓN EXCLUSIVA 2025
    logger.info(">>> FASE 2: PROCESAMIENTO Y NORMALIZACIÓN EXCLUSIVA 2025 <<<")
    proc_summary_2025 = process_all_reports(
        start_year=2025,
        end_year=2025,
        output_prefix="creditos_depositos_oficinas_2025"
    )

    # 3. FASE DE CUADRE Y AUDITORÍA EXHAUSTIVA
    logger.info(">>> FASE 3: AUDITORÍA Y CUADRE MATEMÁTICO RAW VS PROCESADO 2025 <<<")
    parquet_2025 = Path(proc_summary_2025["parquet_path"])
    all_ok, detalle, reporte_texto = auditar_cuadre_anio(2025, path_parquet=parquet_2025)

    # Guardar reporte de cuadre en archivo
    reporte_file = LOGS_DIR / "cuadre_2025_reporte.txt"
    with open(reporte_file, "w", encoding="utf-8") as f:
        f.write(reporte_texto)
    logger.info(f"Reporte de cuadres guardado en: {reporte_file}")

    print("\n" + reporte_texto + "\n")

    # 4. FASE DE CONSOLIDACIÓN HISTÓRICA COMBINADA (2025-2026)
    logger.info(">>> FASE 4: GENERACIÓN DE BASE HISTÓRICA CONSOLIDADA (2025 - 2026) <<<")
    hist_summary = process_all_reports(
        start_year=2025,
        end_year=2026,
        output_prefix="creditos_depositos_oficinas_consolidado_2025_2026"
    )

    print("\n" + "=" * 80)
    print(" RESUMEN GENERAL DE ARCHIVOS PROCESADOS")
    print("=" * 80)
    print(f"Base Específica 2025:")
    print(f"  - Registros de oficina 2025 : {proc_summary_2025['total_registros']:,}")
    print(f"  - Excel 2025                 : {proc_summary_2025['excel_path']}")
    print(f"  - Parquet 2025               : {proc_summary_2025['parquet_path']}")
    print(f"  - CSV 2025                   : {proc_summary_2025['csv_path']}")
    print(f"\nBase Histórica Consolidada (2025 + 2026):")
    print(f"  - Total registros históricos : {hist_summary['total_registros']:,}")
    print(f"  - Excel Histórico            : {hist_summary['excel_path']}")
    print(f"  - Parquet Histórico          : {hist_summary['parquet_path']}")
    print(f"  - CSV Histórico              : {hist_summary['csv_path']}")
    print(f"\nEstado de Cuadres 2025         : {'100% CUADRADO Y VERIFICADO' if all_ok else 'REVISAR DIFERENCIAS'}")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    run_proceso_2025()
