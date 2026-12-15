param([ValidateSet('Worker','Status','Enable','Disable','Stop','EmergencyStop')][string]$Component='Status',
      [switch]$AutomaticPublication,[switch]$AllowMaintenance,[switch]$Once)
$ErrorActionPreference='Stop'
$ProjectRoot=Split-Path $PSScriptRoot -Parent
$AppPython=Join-Path $ProjectRoot '.recovery-local\env\Scripts\python.exe'
Push-Location $ProjectRoot
try {
    $CommandName=@{Worker='worker';Status='status';Enable='enable';Disable='disable';Stop='stop';EmergencyStop='emergency-stop'}[$Component]
    $CadeArguments=@('-B','-m','phase6',$CommandName)
    if ($AutomaticPublication) { $CadeArguments+='--automatic-publication' }
    if ($AllowMaintenance) { $CadeArguments+='--allow-maintenance' }
    if ($Once) { $CadeArguments+='--once' }
    & $AppPython @CadeArguments
    if ($LASTEXITCODE -ne 0) { throw 'CADE operation failed; inspect owner-local journal.' }
} finally { Pop-Location }
