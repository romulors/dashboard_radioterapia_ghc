@echo off
title Backend Painel Radioterapia
rem O script fica em scripts\; a raiz do projeto e a pasta de cima.
cd /d "%~dp0.."
call .venv\Scripts\activate.bat
start http://127.0.0.1:8050/telas/
python -m rt_dash.app --servico "Backend Painel Radioterapia"
