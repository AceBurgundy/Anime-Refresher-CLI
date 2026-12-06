# Windows Task Scheduler Setup for Anime Refresher
# Schedules execution at 06:00, 12:00, and 22:00 daily

$TaskName = "AnimeRefresher"
$VbsPath = "C:\shortcuts\scripts\run_anime_silent.vbs"
$Action = New-ScheduledTaskAction -Execute "wscript.exe" -Argument "`"$VbsPath`"" -WorkingDirectory "D:\Documents\Programming\Languages\Python\Automation\anime-refresher-cli"
$Trigger1 = New-ScheduledTaskTrigger -Daily -At 6:00AM
$Trigger2 = New-ScheduledTaskTrigger -Daily -At 12:00PM
$Trigger3 = New-ScheduledTaskTrigger -Daily -At 10:00PM

$Settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -RunOnlyIfNetworkAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Hours 2) `
    -MultipleInstances IgnoreNew

# Unregister if already exists
Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue

# Register the new task
Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger @($Trigger1, $Trigger2, $Trigger3) -Settings $Settings -Description "Automated Anime Refresher Downloader & Episode Tracker"

Write-Host "Successfully registered scheduled task: $TaskName (Triggers: 06:00, 12:00, 22:00 daily)" -ForegroundColor Green
