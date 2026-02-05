@echo off
echo Stopping MediaCrawler Scheduler...
powershell -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*scheduler.py*' } | ForEach-Object { Write-Host 'Stopping process ID: ' $_.ProcessId; Stop-Process -Id $_.ProcessId -Force }"
echo Scheduler stopped.
pause
