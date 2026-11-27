@echo off
rem Encerra o Backend Painel Radioterapia (servidor do dashboard), inclusive versoes antigas sem o menu de configuracoes.
title Encerrar Backend Painel Radioterapia
powershell -NoProfile -Command "$p = @(Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -match '-m rt_dash[.]app' }); if ($p.Count) { $p | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }; Write-Host ('Backend Painel Radioterapia encerrado (PID ' + ($p.ProcessId -join ', ') + ').') } else { Write-Host 'Nenhum Backend Painel Radioterapia rodando.' }"
timeout /t 4 >nul
