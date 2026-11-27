"""Carga sob demanda (app/carga.py): cache, pré-carga em segundo plano e callbacks só da tela aberta."""

from __future__ import annotations

import threading
import time

import plotly.graph_objects as go
import plotly.io as pio
import pytest
from dash import Dash, Input, Output, dcc, html
from dash.exceptions import PreventUpdate

from rt_dash.app.carga import CacheSaidas, CargaSobDemanda, PreCarga, chave_de
from rt_dash.viz.theme import TEMPLATE, registrar_template


def test_chave_estavel_e_sensivel_aos_valores():
    assert chave_de("f", [{"b": 1, "a": 2}, [1]]) == chave_de("f", [{"a": 2, "b": 1}, [1]])
    assert chave_de("f", [1]) != chave_de("f", [2])
    assert chave_de("f", [1]) != chave_de("g", [1])


def test_cache_lru_descarta_o_mais_antigo():
    c = CacheSaidas(maximo=2)
    c.guardar("a", 1)
    c.guardar("b", 2)
    assert c.obter("a") == 1  # "a" passa a ser o mais recente
    c.guardar("c", 3)
    assert "b" not in c and c.obter("a") == 1 and c.obter("c") == 3


def test_precarga_espera_a_tela_aberta_terminar():
    p = PreCarga(espera_inicial=0, quieto=0.05)
    feitos: list[float] = []
    p.inicio_visivel()
    p.agendar([lambda: feitos.append(time.monotonic())])
    time.sleep(0.15)
    assert feitos == []  # a tela aberta ainda está calculando
    fim = time.monotonic()
    p.fim_visivel()
    time.sleep(0.3)
    assert len(feitos) == 1 and feitos[0] >= fim


def test_precarga_nova_abandona_a_antiga():
    p = PreCarga(espera_inicial=0.05, quieto=0)
    feitos: list[str] = []
    p.agendar([lambda: feitos.append("antiga")])
    p.agendar([lambda: feitos.append("nova")])
    time.sleep(0.3)
    assert feitos == ["nova"]


def test_precarga_ignora_erro_e_continua():
    p = PreCarga(espera_inicial=0, quieto=0)
    feitos: list[int] = []
    pronto = threading.Event()

    def falha():
        raise ValueError("teste")

    p.agendar([falha, lambda: (feitos.append(1), pronto.set())])
    assert pronto.wait(1) and feitos == [1]


def _app_de_teste():
    grade = html.Div(
        [
            html.Div(dcc.Graph(id="g-a"), id="bl-a"),
            html.Div([html.Span(id="t-b"), html.Div(id={"type": "cartao", "g": "x"})], id="bl-b"),
        ],
        id="grade-blocos",
    )
    app = Dash(__name__)
    app.layout = html.Div(
        [dcc.Store(id="filtro"), dcc.Store(id="plano-tela"), dcc.Store(id="carga-feito", data={}), grade]
    )
    return app, grade


def test_blocos_do_callback_vem_das_saidas():
    app, grade = _app_de_teste()
    carga = CargaSobDemanda(app, grade)
    chamadas = []

    @carga.callback(Output("g-a", "figure"), Output("t-b", "children"), Input("filtro", "data"))
    def f(filtro):
        chamadas.append(filtro)
        return {}, "ok"

    assert carga._registros[0]["blocos"] == {"a", "b"}
    assert carga._registros[0]["porteiro"] == "carga-vez-0"
    # o cálculo guarda o resultado achatado e não repete para as mesmas entradas
    assert carga._registros[0]["calcular"]([1]) == [{}, "ok"]
    assert carga._registros[0]["calcular"]([1]) == [{}, "ok"]
    assert chamadas == [1]


def test_saida_de_padrao_liga_aos_blocos_do_tipo():
    from dash import ALL

    app, grade = _app_de_teste()
    carga = CargaSobDemanda(app, grade)

    @carga.callback(Output({"type": "cartao", "g": ALL}, "children"), Input("filtro", "data"))
    def f(filtro):
        return [["x"]]

    assert carga._registros[0]["blocos"] == {"b"}


def test_callback_oculto_nao_roda_e_visivel_roda_uma_vez():
    app, grade = _app_de_teste()
    carga = CargaSobDemanda(app, grade)
    chamadas = []

    @carga.callback(Output("g-a", "figure"), Input("filtro", "data"))
    def f(filtro):
        chamadas.append(filtro)
        return {"data": []}

    carga.finalizar(app.layout)
    envoltorio = next(v["callback"] for k, v in app.callback_map.items() if "g-a.figure" in k)
    oculto = [{"b": "b", "s": 12}]
    visivel = [{"b": "a", "s": 12}]
    # argumentos: porteiro, entradas (State), plano-tela, carga-feito
    with pytest.raises(PreventUpdate):
        envoltorio.__wrapped__(1, "filtro-1", oculto, {})
    resultado = envoltorio.__wrapped__(1, "filtro-1", visivel, {})
    assert resultado[0] == {"data": []} and chamadas == ["filtro-1"]
    nome = carga._registros[0]["nome"]
    marca = chave_de(nome, ["filtro-1"])
    with pytest.raises(PreventUpdate):  # já desenhado com as mesmas entradas
        envoltorio.__wrapped__(2, "filtro-1", visivel, {nome: marca})
    assert any(isinstance(c, dcc.Store) and c.id == "carga-vez-0" for c in app.layout.children)


def test_template_pre_mesclado_e_o_padrao():
    registrar_template()
    assert pio.templates.default == TEMPLATE
    fig = go.Figure(go.Bar(x=[1], y=[1]))
    assert fig.layout.template.layout.font.family  # veio do template GHC
    assert fig.layout.template.layout.plot_bgcolor  # e do plotly_white
