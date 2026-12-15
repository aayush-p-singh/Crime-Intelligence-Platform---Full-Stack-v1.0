param([ValidateSet('Install','Remove','Status')][string]$Action='Status')
$ErrorActionPreference='Stop'
$ProjectRoot=Split-Path $PSScriptRoot -Parent
$TaskName='Crime-Intel CADE (owner-local)'
if ($Action -eq 'Status') { Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue; return }
if ($Action -eq 'Remove') { Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false; return }
# Explicit owner action only: current interactive user, limited privileges, no stored password.
$PowerShellPath=(Get-Command powershell.exe).Source
$WorkerPath=Join-Path $PSScriptRoot 'start.ps1'
$TaskAction=New-ScheduledTaskAction -Execute $PowerShellPath -Argument ('-NoProfile -WindowStyle Hidden -File "'+$WorkerPath+'" -Component Worker') -WorkingDirectory $ProjectRoot
$Identity=[System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$Trigger=New-ScheduledTaskTrigger -AtLogOn -User $Identity
$Principal=New-ScheduledTaskPrincipal -UserId $Identity -LogonType Interactive -RunLevel Limited
$Settings=New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 5)
Register-ScheduledTask -TaskName $TaskName -Action $TaskAction -Trigger $Trigger -Principal $Principal -Settings $Settings -Description 'Owner-local CADE worker; source cadence and publication policy remain explicit in its durable journal.'
