<#
.SYNOPSIS
    Registra la tarea de descarga y consolidación de la SBS en el Programador de Tareas de Windows.

.DESCRIPTION
    Crea una tarea programada para ejecutarse automáticamente de forma recurrente
    (por defecto: cada lunes a las 08:30 AM o los días 15 y 28 de cada mes),
    asegurando la descarga oportuna de los nuevos reportes publicados por la SBS.
#>

param(
    [string]$NombreTarea = "SBS_Descarga_Creditos_Depositos_Oficinas",
    [string]$Hora = "08:30",
    [switch]$Semanal = $true,
    [switch]$Desinstalar = $false
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BatPath = Join-Path $ScriptDir "ejecutar_tarea.bat"

if ($Desinstalar) {
    Write-Host "Eliminando tarea programada '$NombreTarea'..." -ForegroundColor Yellow
    Unregister-ScheduledTask -TaskName $NombreTarea -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "Tarea eliminada exitosamente." -ForegroundColor Green
    return
}

if (-not (Test-Path $BatPath)) {
    Write-Error "No se encontró el archivo 'ejecutar_tarea.bat' en: $BatPath"
}

Write-Host "========================================================================" -ForegroundColor Cyan
Write-Host "  PROGRAMADOR DE TAREAS WINDOWS: DESCARGA AUTOMATICA SBS" -ForegroundColor Cyan
Write-Host "========================================================================" -ForegroundColor Cyan
Write-Host "Ruta del ejecutable : $BatPath"
Write-Host "Nombre de la tarea  : $NombreTarea"
Write-Host "Hora de ejecucion   : $Hora"
Write-Host ""

# Definir la acción (ejecutar el .bat en su directorio de trabajo sin pausas interactivas)
$Action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c `"$BatPath`" /silent" -WorkingDirectory $ScriptDir

# Definir el desencadenador (trigger semanal los lunes por la mañana)
$Trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At $Hora

# Configuraciones adicionales: reintentar en caso de fallo, permitir ejecución a demanda
$Settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Hours 2)

# Registrar o actualizar la tarea
try {
    # Eliminar si ya existe para actualizarla
    Unregister-ScheduledTask -TaskName $NombreTarea -Confirm:$false -ErrorAction SilentlyContinue

    Register-ScheduledTask `
        -TaskName $NombreTarea `
        -Action $Action `
        -Trigger $Trigger `
        -Settings $Settings `
        -Description "Descarga y consolida automáticamente la información mensual de Créditos Directos y Depósitos por Oficinas de la SBS (Bancos, Financieras, Estatales, CMACs, CRACs, EDPYME)."

    Write-Host "[EXITO] Tarea registrada correctamente en el Programador de Tareas de Windows." -ForegroundColor Green
    Write-Host "Proxima ejecucion programada: Cada lunes a las $Hora" -ForegroundColor White
    Write-Host "Tambien puedes ejecutarla manualmente en cualquier momento ejecutando:" -ForegroundColor Gray
    Write-Host "  Start-ScheduledTask -TaskName `"$NombreTarea`"" -ForegroundColor Yellow
} catch {
    Write-Host "[ERROR] No se pudo registrar la tarea programada: $_" -ForegroundColor Red
}
