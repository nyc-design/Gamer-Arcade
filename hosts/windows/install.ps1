# Installs the Arcade Agent as a scheduled task of the current user, started at logon in the
# interactive desktop session, where the virtual machine can reach the GPU.
# Usage: install.ps1 <path of the agent binary>
param([Parameter(Mandatory)][string]$Agent)
$Agent = (Resolve-Path $Agent).Path
$action = New-ScheduledTaskAction -Execute $Agent -Argument 'run'
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive
# No time limit, start on battery too, and start again one minute after an exit.
$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
  -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName 'GamerArcadeAgent' -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null
Start-ScheduledTask -TaskName 'GamerArcadeAgent'
