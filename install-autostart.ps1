$ErrorActionPreference = 'Stop'
$exe = (Get-Command pythonw.exe).Source
$action = New-ScheduledTaskAction -Execute $exe -Argument 'gateway.py' -WorkingDirectory $PSScriptRoot
$user = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
$settings = New-ScheduledTaskSettingsSet -Hidden -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName 'RootCore Gateway' -User $user -Action $action -Trigger $trigger -Settings $settings -Force
