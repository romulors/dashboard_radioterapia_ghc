"""Desligar / reiniciar pelo menu ⚙ (app/servidor.py): só do próprio computador e com o cabeçalho do comando."""

from __future__ import annotations

from flask import Flask

from rt_dash.app import servidor


def _cliente(monkeypatch):
    chamadas = []
    monkeypatch.setattr(servidor, "_sair", lambda motivo, reiniciar: chamadas.append(reiniciar))
    app = Flask(__name__)
    servidor.instalar_controle(app)
    return app.test_client(), chamadas


def test_comando_exige_cabecalho(monkeypatch):
    cliente, chamadas = _cliente(monkeypatch)
    assert cliente.post("/_servidor/desligar").status_code == 403
    assert cliente.get("/_servidor/status").status_code == 200
    assert chamadas == []


def test_desligar_e_reiniciar_locais(monkeypatch):
    cliente, chamadas = _cliente(monkeypatch)
    cab = {servidor.CABECALHO: "1"}
    assert cliente.post("/_servidor/reiniciar", headers=cab).status_code == 202
    assert cliente.post("/_servidor/desligar", headers=cab).status_code == 202
    assert chamadas == [True, False]


def test_pedido_de_outro_computador_recusado(monkeypatch):
    cliente, chamadas = _cliente(monkeypatch)
    r = cliente.post("/_servidor/desligar", headers={servidor.CABECALHO: "1"}, environ_base={"REMOTE_ADDR": "10.0.0.5"})
    assert r.status_code == 403 and chamadas == []


def test_esperar_reinicio_so_no_processo_novo(monkeypatch):
    monkeypatch.delenv(servidor.VAR_REINICIO, raising=False)
    assert servidor.esperar_reinicio("127.0.0.1", 1) is False
    monkeypatch.setenv(servidor.VAR_REINICIO, "1")
    assert servidor.esperar_reinicio("127.0.0.1", 1, limite=1) is True
