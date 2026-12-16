<#
.SYNOPSIS
  Windows -> WSL KiCad 9.0.9 seamless wrapper for ZYD HALO EDA Executor (Agent 0 entrypoint).
.EXAMPLE
  .\invoke_eda_exec.ps1 probe
  .\invoke_eda_exec.ps1 check-mech D:\path\to\PCB1.kicad_pcb
#>
param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$PassThruArgs
)

$ErrorActionPreference = "Stop"

function Convert-WinPathToWsl([string]$val) {
    if ($val -match '^[A-Za-z]:\\') {
        $drive = $val.Substring(0, 1).ToLower()
        $rest = $val.Substring(2).Replace('\', '/')
        return "/mnt/$drive$rest"
    }
    return $val
}

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ToolsDir = (Resolve-Path (Join-Path $ScriptDir "..\..\..\tools")).Path
$ExecPyWin = Join-Path $ToolsDir "halo_eda_exec.py"
$ExecPyWsl = Convert-WinPathToWsl $ExecPyWin

$MappedArgs = @()
foreach ($a in $PassThruArgs) {
    $MappedArgs += (Convert-WinPathToWsl $a)
}

& wsl python3 $ExecPyWsl @MappedArgs
exit $LASTEXITCODE
