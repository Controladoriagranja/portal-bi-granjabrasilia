$ErrorActionPreference = 'Stop'
$aiRoot = 'C:\BI_Granja\IA_Local'
$stateFile = Join-Path $aiRoot 'processes.json'
$running = $false
if (Test-Path -LiteralPath $stateFile) {
  $state = Get-Content -LiteralPath $stateFile -Raw | ConvertFrom-Json
  $process = Get-CimInstance Win32_Process -Filter "ProcessId = $($state.supervisor)" -ErrorAction SilentlyContinue
  $running = $process -and $process.CommandLine -like '*IA_Local*supervisor.py*'
}
if (-not $running) {
  Remove-Item -LiteralPath (Join-Path $aiRoot 'stop.request') -ErrorAction SilentlyContinue
  Start-Process -FilePath py -ArgumentList '-3',(Join-Path $aiRoot 'supervisor.py') -WindowStyle Hidden -RedirectStandardOutput (Join-Path $aiRoot 'logs\supervisor.stdout.log') -RedirectStandardError (Join-Path $aiRoot 'logs\supervisor.stderr.log')
}
if (-not (Get-NetTCPConnection -State Listen -LocalPort 11436 -ErrorAction SilentlyContinue)) {
  Start-Process -FilePath py -ArgumentList '-3',(Join-Path $aiRoot 'gateway.py') -WindowStyle Hidden -RedirectStandardOutput (Join-Path $aiRoot 'logs\gateway.stdout.log') -RedirectStandardError (Join-Path $aiRoot 'logs\gateway.stderr.log')
}
Write-Output 'Teste iniciado. A IA aguarda memória livre antes de carregar. O túnel temporário deve permanecer aberto.'
