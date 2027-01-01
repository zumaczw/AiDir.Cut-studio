$ErrorActionPreference="Stop"
$c=Get-Content -LiteralPath "$PSScriptRoot\app\wip\installation.json" -Raw -Encoding UTF8 | ConvertFrom-Json
if ($c.drafts) {$env:AICUT_DRAFTS=$c.drafts}
if (!$env:AICUT_DRAFTS -and !(Test-Path -LiteralPath "$env:LOCALAPPDATA\JianyingPro\User Data\Projects\com.lveditor.draft")) {
 $env:AICUT_DRAFTS="$PSScriptRoot\app\wip\offline-drafts"
 [void][IO.Directory]::CreateDirectory($env:AICUT_DRAFTS)
 Write-Warning 'Jianying folder not found. Using offline drafts only.'
}
$env:AIDIR_TOOLS=$c.tools
$env:AIDIR_PORT=[string]$c.port
$env:AICUT_BRIDGE="$($c.tools)\shared\bridge"
$env:AICUT_PYTHON="$($c.tools)\env\Scripts\python.exe"
$env:AICUT_REMOTION_HOME="$($c.tools)\remotion"
$env:REMOTION_DISABLE_TELEMETRY='1'
$env:PATH="$($c.tools)\bin;$($c.tools)\node;$env:PATH"
$env:PYTHONUTF8='1'
$env:PYTHONNOUSERSITE='1'
$env:TEMP="$($c.tools)\tmp"
$env:TMP=$env:TEMP
$env:MPLCONFIGDIR="$($c.tools)\cache\matplotlib"
& $env:AICUT_PYTHON -B "$PSScriptRoot\app\supervisor.py" @args
if ($LASTEXITCODE -ne 0) { throw 'Startup failed. Check app/wip/start.log' }
