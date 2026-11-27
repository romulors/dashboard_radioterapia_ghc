"""Desligar e reiniciar o servidor pela própria página (menu ⚙ do painel de indicadores).

Rotas (só POST, só do próprio computador e só com o cabeçalho ``X-RT-Comando``, que um site de fora não consegue
mandar sem autorização do navegador):
- ``/_servidor/desligar``: encerra o processo.
- ``/_servidor/reiniciar``: abre um processo novo com a mesma linha de comando e encerra este. O novo espera a porta
  ficar livre (``esperar_reinicio``) e não abre outra aba; a página se recarrega sozinha quando ele responde.
- ``/_servidor/status``: 200 enquanto o servidor responde (a página usa para saber quando recarregar).
"""

from __future__ import annotations

import logging
import os
import socket
import subprocess
import sys
import threading
import time

from flask import Flask, Response, request

log = logging.getLogger(__name__)

NOME = "Backend Painel Radioterapia"  # nome do serviço: título do console, log, linha de comando e menu ⚙
INICIO = time.time()
ROTA = "/_servidor"
CABECALHO = "X-RT-Comando"
VAR_REINICIO = "RT_DASH_REINICIO"  # presente no processo aberto por um reinício
LOCAIS = {"127.0.0.1", "::1", "localhost"}


def _porta_livre(host: str, porta: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1" if host in ("0.0.0.0", "") else host, porta)) != 0


def nomear_processo() -> None:
    """Dá o nome do serviço à janela de console (modo com console no Windows); sem console, não faz nada."""
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.kernel32.SetConsoleTitleW(NOME)
        except Exception:  # sem console (pythonw)
            pass


def esperar_reinicio(host: str, porta: int, limite: float = 20.0) -> bool:
    """No processo aberto por um reinício, espera o anterior soltar a porta. Devolve True se é um reinício."""
    if not os.environ.pop(VAR_REINICIO, None):
        return False
    fim = time.monotonic() + limite
    while time.monotonic() < fim and not _porta_livre(host, porta):
        time.sleep(0.2)
    return True


def _novo_processo() -> None:
    """Abre o dashboard de novo, com a mesma linha de comando (ex.: ``pythonw -m rt_dash.app.desktop``)."""
    args = [sys.executable, *sys.orig_argv[1:]]
    env = {**os.environ, VAR_REINICIO: "1"}
    opcoes: dict = {"env": env, "cwd": os.getcwd(), "close_fds": True}
    if sys.platform == "win32":
        # pythonw (sem console) segue sem janela; python.exe ganha um console novo, já que este vai fechar.
        sem_console = os.path.basename(sys.executable).lower().startswith("pythonw")
        opcoes["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | (
            0 if sem_console else subprocess.CREATE_NEW_CONSOLE
        )
    else:
        opcoes["start_new_session"] = True
    subprocess.Popen(args, **opcoes)


def _sair(motivo: str, reiniciar: bool) -> None:
    def fim() -> None:
        time.sleep(0.4)  # deixa a resposta chegar ao navegador
        log.warning("%s o dashboard: %s.", "Reiniciando" if reiniciar else "Desligando", motivo)
        try:
            if reiniciar:
                _novo_processo()
        except Exception:
            log.exception("Não foi possível abrir o novo processo; o servidor continua.")
            return
        logging.shutdown()
        os._exit(0)

    threading.Thread(target=fim, name="servidor-sair", daemon=True).start()


def instalar_controle(servidor: Flask) -> None:
    def permitido() -> bool:
        return request.remote_addr in LOCAIS and request.headers.get(CABECALHO) == "1"

    @servidor.route(f"{ROTA}/status")
    def servidor_status():
        return {"servico": NOME, "pid": os.getpid(), "inicio": time.strftime("%H:%M", time.localtime(INICIO))}

    @servidor.route(f"{ROTA}/desligar", methods=["POST"])
    def servidor_desligar():
        if not permitido():
            return Response("Só pelo próprio computador.", status=403)
        _sair("pedido na página", reiniciar=False)
        return Response(status=202)

    @servidor.route(f"{ROTA}/reiniciar", methods=["POST"])
    def servidor_reiniciar():
        if not permitido():
            return Response("Só pelo próprio computador.", status=403)
        _sair("pedido na página", reiniciar=True)
        return Response(status=202)
