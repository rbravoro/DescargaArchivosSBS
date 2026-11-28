"""
Módulo de Normalización y Consolidación de Reportes SBS
Extrae la jerarquía geográfica y variables financieras de depósitos y créditos por oficina.
"""

import os
import re
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional

import openpyxl
import xlrd
import pandas as pd

from config import (
    DATA_RAW_DIR,
    DATA_PROCESSED_DIR,
    ENTIDADES,
    MESES,
)

logger = logging.getLogger("sbs_processor")


def to_float(val: Any) -> float:
    """Convierte de forma segura cualquier celda a float numérico."""
    if val is None or val == "":
        return 0.0
    try:
        if isinstance(val, (int, float)):
            return float(val)
        val_str = str(val).strip().replace(",", "")
        return float(val_str)
    except (ValueError, TypeError):
        return 0.0


def to_oficina_cod(val: Any) -> Optional[str]:
    """Convierte el código de oficina a string limpio (ej. '12', '185')."""
    if val is None or val == "":
        return None
    try:
        f = float(val)
        return str(int(f))
    except (ValueError, TypeError):
        s = str(val).strip()
        return s if s else None


def read_file_rows(file_path: Path) -> List[List[Any]]:
    """Lee las filas de un archivo ya sea OpenXML (.xlsx) o binario BIFF8 (.xls)."""
    rows = []
    # Determinar formato por extensión y firma de bytes
    with open(file_path, "rb") as f:
        sig = f.read(4)

    is_xlsx = sig.startswith(b"PK\x03\x04") or file_path.suffix.lower() == ".xlsx"

    if is_xlsx:
        wb = openpyxl.load_workbook(file_path, data_only=True)
        ws = wb[wb.sheetnames[0]]
        for r in range(1, ws.max_row + 1):
            row_vals = [ws.cell(row=r, column=c).value for c in range(1, 26)]
            rows.append(row_vals)
    else:
        book = xlrd.open_workbook(file_path)
        sh = book.sheet_by_index(0)
        for r in range(sh.nrows):
            row_vals = [sh.cell_value(r, c) for c in range(min(26, sh.ncols))]
            rows.append(row_vals)

    return rows


def parse_report_file(
    file_path: Path,
    tipo_institucion: str,
    anio: int,
    mes: int,
    mes_nombre: str,
    codigo_reporte: str,
) -> List[Dict[str, Any]]:
    """
    Parsea un reporte individual resolviendo celdas combinadas mediante forward-fill
    y estandarizando las columnas financieras.
    """
    rows = read_file_rows(file_path)
    if not rows:
        logger.warning(f"Archivo vacío o sin datos: {file_path}")
        return []

    # Encontrar la fila de cabecera que contiene Departamento, Provincia, Distrito
    header_idx = -1
    for idx, r in enumerate(rows[:15]):
        text_row = " ".join(str(c or "") for c in r).lower()
        if "departamento" in text_row and "provincia" in text_row and "distrito" in text_row:
            header_idx = idx
            break

    if header_idx == -1:
        logger.error(f"No se detectó la cabecera estándar en {file_path}")
        return []

    data_rows = rows[header_idx + 1:]
    records = []

    curr_empresa = None
    curr_dpto = None
    curr_prov = None
    curr_distrito = None

    for r in data_rows:
        if len(r) < 25:
            r = r + [None] * (25 - len(r))

        c0 = str(r[0] or "").strip()  # Empresa (columna 1)
        c1 = str(r[1] or "").strip()  # Departamento (columna 2)
        c2 = str(r[2] or "").strip()  # Provincia (columna 3)
        c3 = str(r[3] or "").strip()  # Distrito (columna 4)
        c4 = r[4]                      # Código Oficina (columna 5)

        # Omitir filas de totales agregados o notas
        row_str = " ".join(str(x or "") for x in r[:5]).upper()
        if any(w in row_str for w in ["TOTAL SISTEMA", "TOTAL GENERAL", "TOTAL BANCA", "TOTAL CAJAS", "FUENTE:", "NOTA:"]):
            continue

        # Desempaque jerárquico (Forward-fill)
        if c0 != "" and not c0.isdigit() and not any(w in c0.upper() for w in ["TOTAL", "SUBTOTAL"]):
            curr_empresa = c0
            curr_dpto = None
            curr_prov = None
            curr_distrito = None

        if c1 != "" and not any(w in c1.upper() for w in ["TOTAL", "SUBTOTAL"]):
            curr_dpto = c1
            curr_prov = None
            curr_distrito = None

        if c2 != "" and not any(w in c2.upper() for w in ["TOTAL", "SUBTOTAL"]):
            curr_prov = c2
            curr_distrito = None

        if c3 != "" and not any(w in c3.upper() for w in ["TOTAL", "SUBTOTAL"]):
            curr_distrito = c3

        oficina_cod = to_oficina_cod(c4)

        # Fallback de inferencia geográfica si la SBS omitió Departamento/Provincia
        if (curr_dpto is None or curr_prov is None) and curr_distrito:
            dist_norm = curr_distrito.strip().upper()
            if dist_norm in ["SAN ISIDRO", "MIRAFLORES", "SAN BORJA", "SANTIAGO DE SURCO", "LA MOLINA", "LIMA", "MAGDALENA DEL MAR"]:
                curr_dpto = curr_dpto or "Lima"
                curr_prov = curr_prov or "Lima"

        # Si cuenta con código de oficina y distrito válido, es una fila de agencia/oficina
        if oficina_cod is not None and curr_distrito is not None and curr_distrito != "" and not any(w in curr_distrito.upper() for w in ["TOTAL", "SUBTOTAL"]):
            rec = {
                "Periodo_Anio": anio,
                "Periodo_Mes": mes,
                "Periodo_Mes_Nombre": mes_nombre,
                "Tipo_Institucion": tipo_institucion,
                "Codigo_Reporte": codigo_reporte,
                "Empresa": curr_empresa,
                "Departamento": curr_dpto,
                "Provincia": curr_prov,
                "Distrito": curr_distrito,
                "Codigo_Oficina": oficina_cod,
            }

            if tipo_institucion in ["Bancos", "Financieras", "Estatales"]:
                # Incluye columnas de Depósitos a la Vista
                rec["Depositos_Vista_MN"] = to_float(r[5])
                rec["Depositos_Vista_ME"] = to_float(r[6])
                rec["Depositos_Vista_Total"] = to_float(r[7])
                rec["Depositos_Ahorro_MN"] = to_float(r[8])
                rec["Depositos_Ahorro_ME"] = to_float(r[9])
                rec["Depositos_Ahorro_Total"] = to_float(r[10])
                rec["Depositos_Plazo_MN"] = to_float(r[11])
                rec["Depositos_Plazo_ME"] = to_float(r[12])
                rec["Depositos_Plazo_Total"] = to_float(r[13])
                rec["Total_Depositos"] = to_float(r[14])
                rec["Creditos_Directos_MN"] = to_float(r[15])
                rec["Creditos_Directos_ME"] = to_float(r[16])
                rec["Total_Creditos_Directos"] = to_float(r[17])

            elif tipo_institucion in ["CMACs", "CRACs"]:
                # No reporta Vista
                rec["Depositos_Vista_MN"] = 0.0
                rec["Depositos_Vista_ME"] = 0.0
                rec["Depositos_Vista_Total"] = 0.0
                rec["Depositos_Ahorro_MN"] = to_float(r[5])
                rec["Depositos_Ahorro_ME"] = to_float(r[6])
                rec["Depositos_Ahorro_Total"] = to_float(r[7])
                rec["Depositos_Plazo_MN"] = to_float(r[8])
                rec["Depositos_Plazo_ME"] = to_float(r[9])
                rec["Depositos_Plazo_Total"] = to_float(r[10])
                rec["Total_Depositos"] = to_float(r[11])
                rec["Creditos_Directos_MN"] = to_float(r[12])
                rec["Creditos_Directos_ME"] = to_float(r[13])
                rec["Total_Creditos_Directos"] = to_float(r[14])

            elif tipo_institucion == "EDPYME":
                # Solo reporta Créditos Directos
                rec["Depositos_Vista_MN"] = 0.0
                rec["Depositos_Vista_ME"] = 0.0
                rec["Depositos_Vista_Total"] = 0.0
                rec["Depositos_Ahorro_MN"] = 0.0
                rec["Depositos_Ahorro_ME"] = 0.0
                rec["Depositos_Ahorro_Total"] = 0.0
                rec["Depositos_Plazo_MN"] = 0.0
                rec["Depositos_Plazo_ME"] = 0.0
                rec["Depositos_Plazo_Total"] = 0.0
                rec["Total_Depositos"] = 0.0
                rec["Creditos_Directos_MN"] = to_float(r[5])
                rec["Creditos_Directos_ME"] = to_float(r[6])
                rec["Total_Creditos_Directos"] = to_float(r[7])

            records.append(rec)

    return records


def extract_metadata_from_path(file_path: Path) -> Optional[Dict[str, Any]]:
    """Extrae año, mes, tipo y código a partir de la ruta del archivo."""
    # Ejemplo: data/raw/2026/01_Enero/CRACs_C-2234_en2026.xls
    try:
        parent_month = file_path.parent.name # '01_Enero'
        parent_year = file_path.parent.parent.name # '2026'

        m_num = int(parent_month.split("_")[0])
        m_name = parent_month.split("_")[1]
        year = int(parent_year)

        # Nombre archivo: CRACs_C-2234_en2026.xls
        stem = file_path.stem # CRACs_C-2234_en2026
        parts = stem.split("_")
        tipo = parts[0]
        codigo = parts[1]

        return {
            "anio": year,
            "mes": m_num,
            "mes_nombre": m_name,
            "tipo": tipo,
            "codigo": codigo,
        }
    except Exception as e:
        logger.debug(f"No se pudo extraer metadata estándar de {file_path}: {e}")
        return None


def process_all_reports(
    start_year: int = 2026,
    end_year: Optional[int] = None,
    output_prefix: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Procesa todos los archivos disponibles en data/raw dentro del rango de años especificado,
    los normaliza y los exporta a Parquet, CSV y Excel.
    """
    logger.info(f"Iniciando procesamiento de reportes desde {DATA_RAW_DIR} (Años: {start_year} a {end_year or 'actual'})")
    
    all_records = []
    files_processed = 0

    # Buscar archivos .xls y .xlsx
    for year_dir in sorted(DATA_RAW_DIR.iterdir()):
        if not year_dir.is_dir():
            continue
        try:
            year = int(year_dir.name)
            if year < start_year:
                continue
            if end_year is not None and year > end_year:
                continue
        except ValueError:
            continue

        for month_dir in sorted(year_dir.iterdir()):
            if not month_dir.is_dir():
                continue

            for report_file in sorted(month_dir.glob("*.*")):
                if report_file.suffix.lower() not in [".xls", ".xlsx"]:
                    continue

                meta = extract_metadata_from_path(report_file)
                if not meta:
                    continue

                try:
                    recs = parse_report_file(
                        file_path=report_file,
                        tipo_institucion=meta["tipo"],
                        anio=meta["anio"],
                        mes=meta["mes"],
                        mes_nombre=meta["mes_nombre"],
                        codigo_reporte=meta["codigo"],
                    )
                    all_records.extend(recs)
                    files_processed += 1
                    logger.info(
                        f"Procesado: [{meta['anio']}-{meta['mes_nombre']}] {meta['tipo']} -> {len(recs)} oficinas"
                    )
                except Exception as e:
                    logger.error(f"Error procesando {report_file}: {e}", exc_info=True)

    if not all_records:
        logger.warning("No se encontraron registros para consolidar.")
        return {"total_registros": 0, "archivos_procesados": 0}

    df = pd.DataFrame(all_records)

    # Ordenar lógicamente
    df.sort_values(
        by=["Periodo_Anio", "Periodo_Mes", "Tipo_Institucion", "Empresa", "Departamento", "Provincia", "Distrito"],
        inplace=True
    )

    DATA_PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    # Determinar nombre del archivo base
    if not output_prefix:
        if end_year is not None and start_year == end_year:
            file_base_name = f"creditos_depositos_oficinas_{start_year}"
        elif end_year is not None:
            file_base_name = f"creditos_depositos_oficinas_{start_year}_{end_year}"
        else:
            file_base_name = f"creditos_depositos_oficinas_{start_year}_adelante"
    else:
        file_base_name = output_prefix

    # Exportar a Parquet
    parquet_path = DATA_PROCESSED_DIR / f"{file_base_name}.parquet"
    df.to_parquet(parquet_path, index=False, engine="pyarrow")
    logger.info(f"Guardado Parquet en: {parquet_path}")

    # Exportar a CSV (UTF-8 con BOM para apertura inmediata en Excel / Power BI)
    csv_path = DATA_PROCESSED_DIR / f"{file_base_name}.csv"
    df.to_csv(csv_path, index=False, sep=";", encoding="utf-8-sig")
    logger.info(f"Guardado CSV en: {csv_path}")

    # Exportar a Excel (si el número de filas entra en Excel <= 1,048,576)
    excel_path = DATA_PROCESSED_DIR / f"{file_base_name}.xlsx"
    if len(df) <= 1000000:
        df.to_excel(excel_path, index=False, engine="openpyxl")
        logger.info(f"Guardado Excel en: {excel_path}")
    else:
        logger.warning(f"Dataset excede 1 millón de filas ({len(df)}), se omitió exportación a Excel individual.")

    summary = {
        "archivos_procesados": files_processed,
        "total_registros": len(df),
        "parquet_path": str(parquet_path),
        "csv_path": str(csv_path),
        "excel_path": str(excel_path) if len(df) <= 1000000 else None,
        "periodos": sorted(df["Periodo_Mes_Nombre"].unique().tolist())
    }

    logger.info(
        f"Consolidación completada exitosamente: {len(df):,} registros extraídos de {files_processed} archivos."
    )

    return summary
