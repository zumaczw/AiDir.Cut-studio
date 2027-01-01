param([Parameter(Mandatory=$true)][string]$DraftName)
# Only invoke a uniquely named draft in the local editor's accessibility tree.
$ErrorActionPreference='Stop'
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$node=[System.Windows.Automation.AutomationElement]
$scope=[System.Windows.Automation.TreeScope]
$invoke=[System.Windows.Automation.InvokePattern]::Pattern
$nameFilter=New-Object System.Windows.Automation.PropertyCondition($node::NameProperty,$DraftName)
$limit=[DateTime]::UtcNow.AddSeconds(7)
$sent=$false
do {
    Start-Sleep -Milliseconds 400
    $matchesFound=@()
    $clients=Get-Process -Name JianyingPro,JianyingProMain -ErrorAction SilentlyContinue
    foreach($client in $clients) {
        if($client.MainWindowHandle -eq 0) { continue }
        if($client.MainWindowTitle.Contains($DraftName)) { Write-Output 'title'; exit 0 }
        if($sent) { continue }
        try {
            $root=$node::FromHandle($client.MainWindowHandle)
            $items=$root.FindAll($scope::Descendants,$nameFilter)
            foreach($item in $items) {
                if($item.Current.IsOffscreen -or !$item.Current.IsEnabled) { continue }
                $action=$null
                if($item.TryGetCurrentPattern($invoke,[ref]$action)) { $matchesFound += $action }
            }
        } catch { continue }
    }
    if(!$sent -and $matchesFound.Count -eq 1) {
        $matchesFound[0].Invoke()
        $sent=$true
    }
} while([DateTime]::UtcNow -lt $limit)
if($sent) { Write-Output 'invoked' }
