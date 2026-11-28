"""
Módulo de Verificación y Cuadre de Datos
Compara exhaustivamente los archivos RAW descargados contra la base PROCESADA consolidada.
"""

import os
import logging
from pathlib import Path
from typing import Dict, Any, List, Tuple, Optional

import openpyxl
import xlrd
import pandas as pd

from config import DATA_RAW_DIR, DATA_PROCESSED_DIR, ENTIDADES, MESES

logger = logging.getLogger("verificar_cuadres")


def get_raw_sheet_totals(file_path: Path, tipo: str) -> Dict[str, float]:
    """
    Calcula los totales directamente leyendo las celdas del archivo RAW.
    """
    rows = []
    with open(file_path, "rb") as f:
        sig = f.read(4)

    is_xlsx = sig.startswith(b"PK\x03\x04") or file_path.suffix.lower() == ".xlsx"

    if is_xlsx:
        wb = openpyxl.load_workbook(file_path, data_only=True)
        ws = wb[wb.sheetnames[0]]
        for r in range(1, ws.max_row + 1):
            rows.append([ws.cell(row=r, column=c).value for c in range(1, 26)])
    else:
        book = xlrd.open_workbook(file_path)
        sh = book.sheet_by_index(0)
        for r in range(sh.nrows):
            rows.append([sh.cell_value(r, c) for c in range(min(26, sh.ncols))])

    header_idx = -1
    for idx, r in enumerate(rows[:15]):
        text_row = " ".join(str(c or "") for c in r).lower()
        if "departamento" in text_row and "provincia" in text_row and "distrito" in text_row:
            header_idx = idx
            break

    if header_idx == -1:
        return {"error": "Cabecera no encontrada"}

    data_rows = rows[header_idx + 1:]

    raw_offices = 0
    raw_vista = 0.0
    raw_ahorro = 0.0
    raw_plazo = 0.0
    raw_dep = 0.0
    raw_cred = 0.0

    for r in data_rows:
        if len(r) < 25:
            r = r + [None] * (25 - len(r))

        row_str = " ".join(str(x or "") for x in r[:5]).upper()
        if any(w in row_str for w in ["TOTAL SISTEMA", "TOTAL GENERAL", "TOTAL BANCA", "TOTAL CAJAS", "FUENTE:", "NOTA:"]):
            continue

        c4 = r[4] # Código Oficina
        if c4 is not None and str(c4).strip() != "":
            # Es fila de oficina
            raw_offices += 1
            if tipo in ["Bancos", "Financieras", "Estatales"]:
                # c7: Vista Total, c10: Ahorro Total, c13: Plazo Total, c14: Total Depositos, c17: Total Creditos
                raw_vista += float(r[7] or 0.0)
                raw_ahorro += float(r[10] or 0.0)
                raw_plazo += float(r[13] or 0.0)
                raw_dep += float(r[14] or 0.0)
                raw_cred += float(r[17] or 0.0)
            elif tipo in ["CMACs", "CRACs"]:
                # c7: Ahorro Total, c10: Plazo Total, c11: Total Depositos, c14: Total Creditos
                raw_ahorro += float(r[7] or 0.0)
                raw_plazo += float(r[10] or 0.0)
                raw_dep += float(r[11] or 0.0)
                raw_cred += float(r[14] or 0.0)
            elif tipo == "EDPYME":
                # c7: Total Creditos
                raw_cred += float(r[7] or 0.0)

    return {
        "oficinas": raw_offices,
        "vista": raw_vista,
        "ahorro": raw_ahorro,
        "plazo": raw_plazo,
        "depositos": raw_dep,
        "creditos": raw_cred,
    }


def auditar_cuadre_anio(
    anio: int,
    df_procesado: Optional[pd.DataFrame] = None,
    path_parquet: Optional[Path] = None,
) -> Tuple[bool, List[Dict[str, Any]], str]:
    """
    Ejecuta el cuadre completo para todos los meses y tipos de institución del año especificado.
    Retorna: (todo_cuadra: bool, resultados_detalle: list, reporte_texto: str)
    """
    if df_procesado is None:
        if path_parquet is None:
            path_parquet = DATA_PROCESSED_DIR / f"creditos_depositos_oficinas_{anio}.parquet"
            if not path_parquet.exists():
                path_parquet = DATA_PROCESSED_DIR / f"creditos_depositos_oficinas_{anio}_adelante.parquet"
        if not path_parquet.exists():
            raise FileNotFoundError(f"No se encontró archivo procesado para el año {anio} en {path_parquet}")
        df = pd.read_parquet(path_parquet)
    else:
        df = df_procesado

    # Filtrar solo el año correspondiente
    df = df[df["Periodo_Anio"] == anio]

    year_dir = DATA_RAW_DIR / str(anio)
    if not year_dir.exists():
        raise FileNotFoundError(f"No existe el directorio raw: {year_dir}")

    report_lines = []
    report_lines.append("=" * 115)
    report_lines.append(f"INFORME DE AUDITORÍA Y CUADRE DE DATOS SBS - AÑO {anio}")
    report_lines.append("Comparación detallada: Archivos RAW originales vs. Base de datos PROCESADA")
    report_lines.append("=" * 115)

    header = f"{'Mes':<10} | {'Entidad':<12} | {'Ofic(R/P)':<12} | {'Depósitos RAW':>16} | {'Depósitos PROC':>16} | {'Dif.Dep':>9} | {'Créditos RAW':>16} | {'Créditos PROC':>16} | {'Dif.Cred':>9} | {'Estado':<7}"
    report_lines.append(header)
    report_lines.append("-" * 115)

    all_passed = True
    total_raw_oficinas = 0
    total_proc_oficinas = 0
    total_raw_dep = 0.0
    total_proc_dep = 0.0
    total_raw_cred = 0.0
    total_proc_cred = 0.0

    detalle_resultados = []

    for mes in MESES:
        m_num = mes["numero"]
        m_nom = mes["nombre"]
        m_abr = mes["abrev"]

        month_folder = f"{m_num:02d}_{m_nom}"
        folder_path = year_dir / month_folder
        if not folder_path.exists():
            continue

        for tipo, ent_info in ENTIDADES.items():
            code = ent_info["codigo"]
            prefix = f"{tipo}_{code}_{m_abr}{anio}"
            
            raw_files = list(folder_path.glob(f"{prefix}.*"))
            if not raw_files:
                continue
            raw_file = raw_files[0]

            # 1. Totales Raw
            raw_tot = get_raw_sheet_totals(raw_file, tipo)
            if "error" in raw_tot:
                all_passed = False
                continue

            # 2. Totales Procesados
            sub = df[(df["Periodo_Mes"] == m_num) & (df["Tipo_Institucion"] == tipo)]
            proc_oficinas = len(sub)
            proc_dep = sub["Total_Depositos"].sum()
            proc_cred = sub["Total_Creditos_Directos"].sum()

            dif_ofic = proc_oficinas - raw_tot["oficinas"]
            dif_dep = round(proc_dep - raw_tot["depositos"], 2)
            dif_cred = round(proc_cred - raw_tot["creditos"], 2)

            cuadra = (dif_ofic == 0 and abs(dif_dep) < 0.01 and abs(dif_cred) < 0.01)
            if not cuadra:
                all_passed = False

            estado_str = "OK" if cuadra else "ERROR"

            total_raw_oficinas += raw_tot["oficinas"]
            total_proc_oficinas += proc_oficinas
            total_raw_dep += raw_tot["depositos"]
            total_proc_dep += proc_dep
            total_raw_cred += raw_tot["creditos"]
            total_proc_cred += proc_cred

            row_line = (
                f"{m_nom:<10} | {tipo:<12} | {raw_tot['oficinas']:>5}/{proc_oficinas:<5} | "
                f"{raw_tot['depositos']:>16,.2f} | {proc_dep:>16,.2f} | {dif_dep:>9.2f} | "
                f"{raw_tot['creditos']:>16,.2f} | {proc_cred:>16,.2f} | {dif_cred:>9.2f} | {estado_str:<7}"
            )
            report_lines.append(row_line)

            detalle_resultados.append({
                "anio": anio,
                "mes": m_num,
                "mes_nombre": m_nom,
                "tipo": tipo,
                "raw_oficinas": raw_tot["oficinas"],
                "proc_oficinas": proc_oficinas,
                "raw_dep": raw_tot["depositos"],
                "proc_dep": proc_dep,
                "dif_dep": dif_dep,
                "raw_cred": raw_tot["creditos"],
                "proc_cred": proc_cred,
                "dif_cred": dif_cred,
                "cuadra": cuadra
            })

    report_lines.append("-" * 115)
    total_dif_dep = round(total_proc_dep - total_raw_dep, 2)
    total_dif_cred = round(total_proc_cred - total_raw_cred, 2)
    resumen_line = (
        f"{'TOTAL GENERAL':<25} | {total_raw_oficinas:>5}/{total_proc_oficinas:<5} | "
        f"{total_raw_dep:>16,.2f} | {total_proc_dep:>16,.2f} | {total_dif_dep:>9.2f} | "
        f"{total_raw_cred:>16,.2f} | {total_proc_cred:>16,.2f} | {total_dif_cred:>9.2f} | {'OK' if all_passed else 'ERROR':<7}"
    )
    report_lines.append(resumen_line)
    report_lines.append("=" * 115)

    # Validar integridad de jerarquía (nulos)
    null_empresa = df["Empresa"].isnull().sum()
    null_dpto = df["Departamento"].isnull().sum()
    null_prov = df["Provincia"].isnull().sum()
    null_dist = df["Distrito"].isnull().sum()
    null_ofic = df["Codigo_Oficina"].isnull().sum()

    report_lines.append(f"Verificación de valores nulos en jerarquía geográfica ({len(df):,} registros auditados):")
    report_lines.append(f"  - Empresa: {null_empresa} nulos | Departamento: {null_dpto} nulos | Provincia: {null_prov} nulos")
    report_lines.append(f"  - Distrito: {null_dist} nulos | Codigo_Oficina: {null_ofic} nulos")

    if null_empresa + null_dpto + null_prov + null_dist + null_ofic > 0:
        all_passed = False
        report_lines.append("  [ADVERTENCIA] Se detectaron valores nulos en campos obligatorios de jerarquía.")
    else:
        report_lines.append("  [EXITO] Integridad jerárquica 100% limpia sin valores nulos.")

    reporte_texto = "\n".join(report_lines)
    return all_passed, detalle_resultados, reporte_texto


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Auditoría de cuadre de datos SBS (RAW vs Procesado)")
    parser.add_argument("--anio", type=int, default=2025, help="Año a auditar (ej. 2025 o 2026)")
    parser.add_argument("--parquet", type=str, default=None, help="Ruta específica a archivo Parquet")
    args = parser.parse_args()

    p_path = Path(args.parquet) if args.parquet else None
    passed, _, txt = auditar_cuadre_anio(args.anio, path_parquet=p_path)
    print(txt)
    sys_exit_code = 0 if passed else 1
    exit(sys_exit_code)
