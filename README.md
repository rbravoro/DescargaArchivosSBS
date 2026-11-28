# DescargaArchivosSBS: Descarga y Consolidación de Créditos Directos y Depósitos por Oficinas (SBS)

Descarga de archivos de la SBS para la elaboración de benchmarks y análisis integral del sistema financiero peruano. Sistema automatizado en Python para la extracción, normalización y consolidación de la información estadística mensual de **Créditos Directos y Depósitos por Oficinas** publicada por la Superintendencia de Banca, Seguros y AFP (SBS) del Perú para los años **2025 y 2026**.

---

## 1. Entidades Financieras Monitoreadas

El sistema consulta periódicamente y descarga los 6 reportes institucionales publicados por la SBS:

| Subsistema Financiero | Código SBS | Enlace Oficial de Consulta | Formato de Archivo |
| :--- | :---: | :--- | :---: |
| **Banca Múltiple (Bancos)** | `B-2358` | [Ver Portal](https://www.sbs.gob.pe/app/stats_net/stats/EstadisticaSistemaFinancieroResultados.aspx?c=B-2358) | OpenXML (`.xlsx`) |
| **Banca Estatal** | `B-5215` | [Ver Portal](https://www.sbs.gob.pe/app/stats_net/stats/EstadisticaSistemaFinancieroResultados.aspx?c=B-5215) | Binario BIFF8 (`.xls`) |
| **Empresas Financieras** | `B-3241` | [Ver Portal](https://www.sbs.gob.pe/app/stats_net/stats/EstadisticaSistemaFinancieroResultados.aspx?c=B-3241) | OpenXML (`.xlsx`) |
| **Cajas Municipales (CMACs)** | `C-1234` | [Ver Portal](https://www.sbs.gob.pe/app/stats_net/stats/EstadisticaSistemaFinancieroResultados.aspx?c=C-1234) | Binario BIFF8 (`.xls`) |
| **Cajas Rurales (CRACs)** | `C-2234` | [Ver Portal](https://www.sbs.gob.pe/app/stats_net/stats/EstadisticaSistemaFinancieroResultados.aspx?c=C-2234) | Binario BIFF8 (`.xls`) |
| **EDPYME (Empresas de Créditos)** | `C-4228` | [Ver Portal](https://www.sbs.gob.pe/app/stats_net/stats/EstadisticaSistemaFinancieroResultados.aspx?c=C-4228) | Binario BIFF8 (`.xls`) |

---

## 2. Estructura del Directorio

```text
Descarga Bases/
│
├── config.py                     # Configuración de URLs, entidades, rutas y períodos
├── sbs_downloader.py             # Descargador incremental (omite archivos ya descargados)
├── sbs_processor.py              # Normalización, forward-fill y consolidación de datos
├── verificar_cuadres.py          # Auditoría y cuadre celda por celda (RAW vs. Procesado)
├── main.py                       # Orquestador general y CLI (2026 en adelante)
├── proceso_2025.py               # Proceso complementario y cuadre del año 2025
├── ejecutar_tarea.bat            # Script para ejecutar tarea estándar con un solo clic
├── ejecutar_2025.bat             # Script para ejecutar proceso 2025 y cuadres con un solo clic
├── programar_tarea_windows.ps1   # Script para registrar la tarea en Windows Task Scheduler
│
├── data/
│   ├── raw/                      # Archivos originales de la SBS ordenados por Año / Mes
│   │   ├── 2025/                 # 12 meses x 6 entidades = 72 archivos originales
│   │   │   ├── 01_Enero/
│   │   │   └── ...
│   │   └── 2026/
│   │       ├── 01_Enero/
│   │       └── ...
│   └── procesado/                # Bases consolidadas listas para análisis
│       ├── creditos_depositos_oficinas_2025.{parquet,csv,xlsx}
│       ├── creditos_depositos_oficinas_2026_adelante.{parquet,csv,xlsx}
│       └── creditos_depositos_oficinas_consolidado_2025_2026.{parquet,csv,xlsx}
│
└── logs/                         # Registros de ejecución y reportes de cuadre
    ├── sbs_sync_YYYYMMDD.log
    ├── sbs_proceso_2025_YYYYMMDD.log
    └── cuadre_2025_reporte.txt   # Reporte detallado de cuadre matemático al 100%
```

---

## 3. Diccionario de Datos Consolidado

Cada fila de la base consolidada representa una **oficina/agencia individual** en un período específico:

| Campo | Tipo | Descripción |
| :--- | :---: | :--- |
| `Periodo_Anio` | Entero | Año de corte del reporte (ej. 2026) |
| `Periodo_Mes` | Entero | Número de mes (1 al 12) |
| `Periodo_Mes_Nombre` | Texto | Nombre del mes (ej. "Enero", "Febrero") |
| `Tipo_Institucion` | Texto | Tipo de entidad ("Bancos", "CRACs", "CMACs", "Financieras", "Estatales", "EDPYME") |
| `Codigo_Reporte` | Texto | Código oficial de reporte SBS (ej. "B-2358", "C-2234") |
| `Empresa` | Texto | Razón social de la entidad financiera (ej. "CRAC LOS ANDES", "BANCO DE CREDITO") |
| `Departamento` | Texto | Departamento geográfico de ubicación de la oficina |
| `Provincia` | Texto | Provincia geográfica de ubicación de la oficina |
| `Distrito` | Texto | Distrito de ubicación de la oficina |
| `Codigo_Oficina` | Texto | Código numérico asignado por la SBS a la oficina/agencia |
| `Depositos_Vista_MN` | Decimal | Depósitos a la Vista en Moneda Nacional (miles de soles) |
| `Depositos_Vista_ME` | Decimal | Depósitos a la Vista en Moneda Extranjera (miles de soles) |
| `Depositos_Vista_Total`| Decimal | Total Depósitos a la Vista (miles de soles) |
| `Depositos_Ahorro_MN` | Decimal | Depósitos de Ahorro en Moneda Nacional (miles de soles) |
| `Depositos_Ahorro_ME` | Decimal | Depósitos de Ahorro en Moneda Extranjera (miles de soles) |
| `Depositos_Ahorro_Total`| Decimal | Total Depósitos de Ahorro (miles de soles) |
| `Depositos_Plazo_MN` | Decimal | Depósitos a Plazo en Moneda Nacional (miles de soles) |
| `Depositos_Plazo_ME` | Decimal | Depósitos a Plazo en Moneda Extranjera (miles de soles) |
| `Depositos_Plazo_Total`| Decimal | Total Depósitos a Plazo (miles de soles) |
| `Total_Depositos` | Decimal | Total general de depósitos de la oficina (miles de soles) |
| `Creditos_Directos_MN`| Decimal | Créditos Directos en Moneda Nacional (miles de soles) |
| `Creditos_Directos_ME`| Decimal | Créditos Directos en Moneda Extranjera (miles de soles) |
| `Total_Creditos_Directos`| Decimal| Total general de créditos directos de la oficina (miles de soles) |

---

## 4. Modos de Ejecución

### Opción A: Ejecución Directa con 1 Clic (2026 en adelante)
Haz doble clic sobre el archivo **`ejecutar_tarea.bat`**.  
El script detectará automáticamente el Python configurado en el equipo, descargará los meses pendientes y actualizará las bases de datos en `data/procesado/`.

### Opción B: Proceso Complementario 2025 y Cuadre Integral
Haz doble clic sobre el archivo **`ejecutar_2025.bat`** o ejecuta:
```powershell
python proceso_2025.py
```
Este proceso:
1. Descarga los 72 reportes originales de 2025 (12 meses x 6 entidades).
2. Genera los archivos procesados de 2025 (`creditos_depositos_oficinas_2025.{parquet,csv,xlsx}`).
3. Ejecuta la auditoría matemática comparando fila por fila y celda por celda contra los archivos RAW originales, generando el reporte en `logs/cuadre_2025_reporte.txt`.
4. Produce la base histórica combinada **2025–2026** (`creditos_depositos_oficinas_consolidado_2025_2026.{parquet,csv,xlsx}`).

### Opción C: Auditoría y Verificación de Cuadres Independiente
Para verificar que los datos procesados cuadren 100% contra los reportes originales en cualquier momento:
```powershell
# Auditar año 2025
python verificar_cuadres.py --anio 2025

# Auditar año 2026
python verificar_cuadres.py --anio 2026
```

### Opción D: Ejecución Personalizada por Línea de Comandos (PowerShell / CMD)
```powershell
# Ejecución estándar (descarga 2026 en adelante y consolida todo)
python main.py

# Descargar y procesar a partir de otro año (ejemplo: 2025)
python main.py --anio 2025

# Filtrar solo por ciertas instituciones (ejemplo: Cajas Rurales y Bancos)
python main.py --tipo CRACs Bancos

# Solo descargar sin consolidar
python main.py --solo-descargar

# Solo procesar archivos locales existentes (sin conexión a red)
python main.py --solo-procesar

# Forzar la re-descarga de todos los archivos
python main.py --forzar
```

---

## 5. Automatización en el Programador de Tareas de Windows

Para que la tarea se ejecute automáticamente de forma recurrente sin intervención humana:

1. Abre **PowerShell** en esta carpeta.
2. Ejecuta el script de registro:
   ```powershell
   .\programar_tarea_windows.ps1
   ```
   *Por defecto, programa la tarea para ejecutarse todos los lunes a las 08:30 AM.*

3. Para cambiar la hora o personalizar:
   ```powershell
   .\programar_tarea_windows.ps1 -Hora "09:00"
   ```

4. Para desinstalar la tarea programada:
   ```powershell
   .\programar_tarea_windows.ps1 -Desinstalar
   ```

---

## 6. Aplicación Web y Dashboard Interactivo (Streamlit)

Se incluye una aplicación web analítica desarrollada con **Streamlit** y **Plotly** para explorar los saldos y evolución de Créditos Directos y Depósitos.

### Cómo Iniciar la Aplicación:
- **Doble clic** en el archivo:
  ```text
  ejecutar_dashboard.bat
  ```
- O por línea de comandos:
  ```powershell
  streamlit run app.py
  ```
  La aplicación se abrirá automáticamente en su navegador web (`http://localhost:8501`).

### Características Principales:
1. **Filtros en Cascada (Barra Lateral)**:
   - Fecha de corte / Periodo mensual (ej. 2026-07 Julio).
   - Tipo de empresa (Bancos, CMACs, CRACs, Financieras, etc.).
   - Nombre de empresa (institución específica).
   - Departamento, Provincia y Distrito con jerarquía dinámica.
2. **Página 1: Resumen y Evolución**:
   - Tarjetas superiores (KPI Cards): Saldo Total de Créditos, Crecimiento Mensual (S/.), Crecimiento % Créditos, Saldo Total de Depósitos, Crecimiento Mensual Depósitos (S/.), Crecimiento % Depósitos respecto al último mes.
   - Gráfico de líneas temporal con la evolución mes a mes de ambas variables.
   - Resumen en tabla por Tipo de Empresa con saldos, variaciones absolutas y porcentuales, cuota de mercado y total sistema.
   - Rankings interactivos de las 10 principales entidades.
3. **Página 2: Mapa Geográfico del Perú**:
   - Cartografía interactiva a nivel Departamental, Provincial y Distrital con GeoJSON local offline.
   - Selector de variable para mapa de calor (Créditos Directos o Depósitos).
   - Al seleccionar un territorio, se despliegan automáticamente sus métricas KPI y su gráfico de evolución mensual específico.

