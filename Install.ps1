[CmdletBinding()]
param([Parameter(Mandatory=$true)][ValidatePattern('^[a-z][a-z0-9_-]{0,35}$')][string]$Agent,[ValidateSet('pr','jy','both')][string]$Edition,[switch]$PlanOnly,[switch]$NoAdobeChanges,[string]$DraftRoot,
 [ValidateRange(1025,65535)][int]$Port=18842,[string]$DataRoot,
 [ValidateSet('auto','cpu','cu128')][string]$Device='auto',[switch]$BindOnly)
$ErrorActionPreference='Stop'
if (!$Edition) {
 $answer=Read-Host 'AiDir.Cut studio 2.2 [1] Premiere + panel  [2] Jianying  [3] Both'
 $Edition=@{'1'='pr';'2'='jy';'3'='both'}[$answer]
 if (!$Edition) {throw 'Choose 1, 2 or 3'}
}
$targets=if($Edition -eq 'both') {@('pr','jy')} else {@($Edition)}
$targets=@($targets)
if ($PlanOnly) {Write-Output "Agent=$Agent DirectorStudio=Yes Hosts=$targets NoAdobeChanges=$NoAdobeChanges";return}
Set-Location -LiteralPath $PSScriptRoot
if (![Environment]::Is64BitProcess -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64') {throw 'Use x64 Windows PowerShell'}
$config=Join-Path $PSScriptRoot 'app\wip\installation.json'
if(Test-Path -LiteralPath $config){
 $old=Get-Content -LiteralPath $config -Raw -Encoding UTF8 | ConvertFrom-Json
 if (!$DataRoot) {$DataRoot=$old.tools}
 if (!$DraftRoot) {$DraftRoot=$old.drafts}
 if (!$PSBoundParameters.ContainsKey('Port')) {$Port=$old.port}
}
if (!$BindOnly) {
 foreach ($n in ($Port-1),$Port) {
  if ([Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners().Port -contains $n) {throw "Port $n already in use. Check the running installation or choose a different -Port."}
 }
}
if (!$DataRoot) {
 $id=[Guid]::NewGuid().ToString('N').Substring(0,12)
 $drives=[IO.DriveInfo]::GetDrives() | Where-Object {$_.DriveType -eq 'Fixed' -and $_.IsReady -and $_.AvailableFreeSpace -gt 35GB -and $_.DriveFormat -in 'NTFS','ReFS'} | Sort-Object @{Expression={$_.Name.StartsWith($env:SystemDrive)}},@{Expression='AvailableFreeSpace';Descending=$true}
 foreach($d in $drives){
  $candidate=Join-Path $d.Name "AiDir.Cut\Data\$id"
  if ($d.Name.StartsWith($env:SystemDrive)) {$candidate=Join-Path $env:LOCALAPPDATA "AiDir.Cut\Data\$id"}
  try {[void][IO.Directory]::CreateDirectory($candidate);$DataRoot=$candidate;break} catch {continue}
 }
 if (!$DataRoot) {throw 'No writable fixed disk with 35 GiB available. Set -DataRoot.'}
}
$tools=[IO.Path]::GetFullPath($DataRoot)
if ((Test-Path -LiteralPath $tools) -and !(Test-Path -LiteralPath "$tools\.aidir-owner") -and (Get-ChildItem -LiteralPath $tools -Force | Select-Object -First 1)) {throw 'Choose a new, empty DataRoot'}
if ((Test-Path -LiteralPath "$tools\.aidir-owner") -and (Get-Content "$tools\.aidir-owner" -Encoding UTF8 -Raw).Trim() -ne $PSScriptRoot) {throw 'DataRoot belongs to another installation'}
foreach ($sub in 'bin','cache','tmp','python','voice\tmp') {[void][IO.Directory]::CreateDirectory("$tools\$sub")}
[void][IO.Directory]::CreateDirectory("$PSScriptRoot\app\wip")
[IO.File]::WriteAllText("$tools\.aidir-owner",$PSScriptRoot)
if ($DraftRoot -and !(Test-Path -LiteralPath $DraftRoot -PathType Container)) {throw 'Select an existing draft folder'}
if ($DraftRoot) {$DraftRoot=(Resolve-Path -LiteralPath $DraftRoot).Path}
[IO.File]::WriteAllText($config,(@{tools=$tools;port=$Port;drafts=$DraftRoot} | ConvertTo-Json))
Write-Host "Private data: $tools   UI: $Port"
$env:AIDIR_TOOLS=$tools
$env:AIDIR_PORT="$Port"
$env:AICUT_BRIDGE="$tools\shared\bridge"
$env:UV_PYTHON_INSTALL_DIR="$tools\python"
$env:UV_CACHE_DIR="$tools\cache\uv"
$env:TEMP="$tools\tmp"
$env:TMP=$env:TEMP
$env:UV_CONCURRENT_DOWNLOADS='5'
$env:UV_HTTP_RETRIES='5'
$env:UV_HTTP_TIMEOUT='300'
$env:UV_LINK_MODE='copy'
$env:PYTHONUTF8='1'
$env:MPLCONFIGDIR="$tools\cache\matplotlib"
$env:NUMBA_CACHE_DIR="$tools\cache\numba"
$env:PATH="$tools\bin;$env:PATH"
$uv="$tools\bin\uv.exe"
function Get-AiDirChecksum([string]$FileName) {
 $stream=[IO.File]::OpenRead($FileName)
 $hasher=[Security.Cryptography.SHA256]::Create()
 try { return [BitConverter]::ToString($hasher.ComputeHash($stream)).Replace('-','') }
 finally { $stream.Dispose(); $hasher.Dispose() }
}
$wheel="$tools\cache\uv.zip"
$sha='bf2aa77b0798ddc74520593c4a89f37deca603761eec08a792587a934f42ecb3'
if (!(Test-Path $wheel) -or (Get-AiDirChecksum $wheel) -ne $sha) {
 & curl.exe -fLsS --retry 4 --connect-timeout 20 'https://files.pythonhosted.org/packages/bf/58/06a44d31faa6c149eb8ff52b5f8788a1a7ab49a99600d648c49c96d0f53d/uv-0.14.0-py3-none-win_amd64.whl' -o $wheel
 if ($LASTEXITCODE -or (Get-AiDirChecksum $wheel) -ne $sha) {throw 'uv download failed verification'}
}
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip=[IO.Compression.ZipFile]::OpenRead($wheel)
try {[IO.Compression.ZipFileExtensions]::ExtractToFile($zip.GetEntry('uv-0.14.0.data/scripts/uv.exe'),$uv,$true)} finally {$zip.Dispose()}
if (!(Test-Path "$tools\env\Scripts\python.exe")){
 & $uv --no-config venv --managed-python --python 3.12 "$tools\env"
 if ($LASTEXITCODE) {throw 'Managed Python installation failed'}
}
$python="$tools\env\Scripts\python.exe"
& $python -I -B bootstrap.py $Device
if ($LASTEXITCODE) {throw 'Setup incomplete. Run the same command to resume.'}
& $python -B app\agent_link.py --first-install $Agent
if ($LASTEXITCODE) {throw 'Agent binding failed'}
if ($NoAdobeChanges -and 'pr' -in $targets) {
 Write-Output 'Studio XML handoff only. Skipping Adobe changes.'
} elseif ('pr' -in $targets -and (Test-Path -LiteralPath "$env:APPDATA\Adobe\CEP\extensions\local.aicut.director\CSXS\manifest.xml")) {
 Write-Output 'Existing Premiere panel detected. Preserving current panel and installation.'
} elseif ('pr' -in $targets) {
 & "$PSScriptRoot\studioPR\bridge\runtime.cmd" --install --non-interactive --agent $Agent
 if ($LASTEXITCODE) {throw 'Premiere extension setup incomplete. Check Adobe and agent prerequisites.'}
}
[IO.File]::WriteAllText("$PSScriptRoot\app\wip\hosts.json",(ConvertTo-Json -InputObject $targets -Compress))
if (!$BindOnly) {
 & "$PSScriptRoot\Start.ps1" --quiet
 if ($LASTEXITCODE) {throw 'Startup failed. Check app\wip\start.log'}
 $url="http://127.0.0.1:$Port"
 $params=@{Method='Post';Headers=@{Origin=$url};ContentType='application/json';TimeoutSec=90}
 $inventory=Invoke-RestMethod -Uri "$url/dir/flow" @params -Body '{"op":"modelInventory"}'
 $health=Invoke-RestMethod -Uri "$url/dir/flow" @params -Body '{"op":"studioHealth","verify":true}'
 $projects=Invoke-RestMethod -Uri "$url/api/projects" -TimeoutSec 30
 if ($inventory.models.Count -ne 4 -or @($inventory.models | Where-Object {!$_.ready}).Count -gt 0) {throw 'Models missing in running application'}
 if (!$health.matches -or $health.controls -lt 1 -or $health.engines.Count -ne 1 -or $health.engines[0].id -ne 'qwen') {throw 'Workbench catalog or narration configuration mismatch'}
 Write-Output "Models=4 controls=$($health.controls) projects=$($projects.projects.Count) narration=qwen"
 $result=Invoke-RestMethod -Uri "$url/dir/agent" -Method Post -Headers @{Origin=$url} -ContentType 'application/json' -Body '{"key":"","force":true}' -TimeoutSec 60
 if (!$result.online) {Write-Warning 'Agent is offline. Check the installing client login or ACP adapter.'}
 Write-Output "Agent=$($result.agent) online=$($result.online) $url"
}
