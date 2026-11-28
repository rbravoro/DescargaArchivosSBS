"""
Orquestador Principal - Descarga y Procesamiento SBS
Créditos Directos y Depósitos por Oficinas (2026 en adelante)
"""

import sys
import argparse
import logging
import datetime
from pathlib import Path

from config import (
    LOGS_DIR,
    ANIO_INICIO_DEFECTO,
    ENTIDADES,
    DATA_PROCESSED_DIR,
    DATA_RAW_DIR,
)
from sbs_downloader import download_reports
from sbs_processor import process_all_reports


def setup_logging(verbose: bool = False):
    """Configura el logging para consola y archivo diario."""
    today_str = datetime.datetime.now().strftime("%Y%m%d")
    log_file = LOGS_DIR / f"sbs_sync_{today_str}.log"

    level = logging.DEBUG if verbose else logging.INFO
    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # File handler
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)

    return log_file


def parse_arguments():
    parser = argparse.ArgumentParser(
        description="Descarga y consolidación de Créditos Directos y Depósitos por Oficinas de la SBS (a partir de 2026)."
    )
    parser.add_argument(
        "--anio",
        type=int,
        default=ANIO_INICIO_DEFECTO,
        help=f"Año inicial a procesar (por defecto: {ANIO_INICIO_DEFECTO})."
    )
    parser.add_argument(
        "--anio-fin",
        type=int,
        default=None,
        help="Año final a procesar (por defecto: año actual)."
    )
    parser.add_argument(
        "--tipo",
        nargs="+",
        choices=list(ENTIDADES.keys()) + [v["codigo"] for v in ENTIDADES.values()],
        default=None,
        help="Filtrar por uno o más tipos de entidad (ej: Bancos CRACs CMACs)."
    )
    parser.add_argument(
        "--solo-descargar",
        action="store_true",
        help="Ejecuta exclusivamente la fase de descarga sin procesar los datos."
    )
    parser.add_argument(
        "--solo-procesar",
        action="store_true",
        help="Ejecuta exclusivamente la fase de consolidación sin descargar archivos nuevos."
    )
    parser.add_argument(
        "--forzar",
        action="store_true",
        help="Fuerza la re-descarga de archivos incluso si ya existen localmente."
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Habilita mensajes de depuración detallados (DEBUG)."
    )
    parser.add_argument(
        "--silent",
        action="store_true",
        help="Modo silencioso desatendido."
    )
    args, unknown = parser.parse_known_args()
    return args


def main():
    args = parse_arguments()
    log_file = setup_logging(args.verbose)

    logger = logging.getLogger("main")
    logger.info("=" * 70)
    logger.info("INICIO DE TAREA: EXTRACCIÓN Y CONSOLIDACIÓN SBS")
    logger.info(f"Registro de ejecución en: {log_file}")
    logger.info(f"Año inicio: {args.anio} | Tipo filtro: {args.tipo or 'Todas las entidades'}")
    logger.info("=" * 70)

    # 1. FASE DE DESCARGA
    if not args.solo_procesar:
        logger.info(">>> FASE 1: DESCARGA INCREMENTAL DE REPORTES SBS <<<")
        dl_summary = download_reports(
            start_year=args.anio,
            end_year=args.anio_fin,
            entity_filter=args.tipo,
            force=args.forzar
        )
    else:
        logger.info("Fase de descarga omitida por argumento (--solo-procesar).")

    # 2. FASE DE CONSOLIDACIÓN
    if not args.solo_descargar:
        logger.info(">>> FASE 2: NORMALIZACIÓN Y CONSOLIDACIÓN DE DATOS <<<")
        proc_summary = process_all_reports(start_year=args.anio, end_year=args.anio_fin)

        print("\n" + "=" * 70)
        print("RESUMEN DE CONSOLIDACIÓN EXITOSA")
        print("=" * 70)
        print(f"Total archivos procesados : {proc_summary.get('archivos_procesados', 0)}")
        print(f"Total registros de oficina : {proc_summary.get('total_registros', 0):,}")
        print(f"Archivo Parquet            : {proc_summary.get('parquet_path')}")
        print(f"Archivo CSV                : {proc_summary.get('csv_path')}")
        if proc_summary.get('excel_path'):
            print(f"Archivo Excel              : {proc_summary.get('excel_path')}")
        print("=" * 70 + "\n")
    else:
        logger.info("Fase de procesamiento omitida por argumento (--solo-descargar).")

    logger.info("TAREA FINALIZADA SATISFACTORIAMENTE.")


if __name__ == "__main__":
    main()
