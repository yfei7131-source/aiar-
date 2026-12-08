param(
    [Parameter(Mandatory=$true)]
    [string]$Package,
    [string]$OutDir = "",
    [string]$Baseline = "",
    [int]$Timeout = 180,
    [switch]$NoNativeExec,
    [switch]$NoZip
)

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Runner = Join-Path $ScriptDir "run_qa_oneclick.py"

$ArgsList = @($Runner, "validate", "--package", $Package, "--timeout", "$Timeout")
if ($OutDir -ne "") { $ArgsList += @("--out-dir", $OutDir) }
if ($Baseline -ne "") { $ArgsList += @("--baseline", $Baseline) }
if ($NoNativeExec) { $ArgsList += "--no-native-exec" }
if ($NoZip) { $ArgsList += "--no-zip" }

& python @ArgsList
exit $LASTEXITCODE
