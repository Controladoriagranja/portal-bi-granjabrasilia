$ErrorActionPreference = 'Stop'
$aiRoot = 'C:\BI_Granja\IA_Local'
New-Item -ItemType File -Force -Path (Join-Path $aiRoot 'stop.request') | Out-Null
$ownProcesses = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and ($_.Name -like 'python*' -or $_.Name -like 'py.exe' -or $_.Name -like 'cloudflared.exe') -and ( $_.CommandLine -like '*IA_Local*gateway.py*' -or ($_.CommandLine -like '*127.0.0.1:11436*' -and $_.CommandLine -like '*IA_Local*')) }
foreach ($ownProcess in $ownProcesses) { Stop-Process -Id $ownProcess.ProcessId -ErrorAction SilentlyContinue }
Write-Output 'Parada solicitada apenas para o teste local. Serviços dos dashboards permanecem em execução.'
