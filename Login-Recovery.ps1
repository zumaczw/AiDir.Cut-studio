[CmdletBinding()]
param([ValidateSet('Status','Enable','Disable')][string]$Action='Status',[switch]$Simulate)
$ErrorActionPreference='Stop'
$settings=Get-Content -LiteralPath "$PSScriptRoot\app\wip\installation.json" -Raw -Encoding UTF8 | ConvertFrom-Json
$port=[int]$settings.port
if ($port -lt 1025 -or $port -gt 65535) {throw 'Invalid installation port'}
$dir=if($Simulate){Join-Path $PSScriptRoot 'lab\startup'}else{[Environment]::GetFolderPath('Startup')}
if ($Simulate) {[void][IO.Directory]::CreateDirectory($dir)}
if (!(Test-Path -LiteralPath $dir -PathType Container)) {throw 'Startup folder unavailable'}
$file=Join-Path $dir "AiDir.Cut-$port.lnk"
$exe=Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$launch=Join-Path $PSScriptRoot 'Start.ps1'
$args22='-NoProfile -WindowStyle Hidden -ExecutionPolicy RemoteSigned -File "'+$launch+'" --quiet'
$sh=New-Object -ComObject WScript.Shell
$link=$sh.CreateShortcut($file)
if(Test-Path -LiteralPath $file){
 if($link.TargetPath -ne $exe -or $link.Arguments -ne $args22){throw 'Shortcut belongs to another installation'}
 if($Action -eq 'Disable'){Remove-Item -LiteralPath $file}
}elseif($Action -eq 'Enable'){
 $link.TargetPath=$exe
 $link.Arguments=$args22
 $link.WorkingDirectory=$PSScriptRoot
 $link.Description='AiDir.Cut login recovery'
 $link.Save()
}
[pscustomobject]@{Port=$port;Enabled=(Test-Path -LiteralPath $file);Simulated=[bool]$Simulate}
