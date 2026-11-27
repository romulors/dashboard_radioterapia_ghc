"""Telas de indicadores (rota /telas/): fábrica de gráficos compartilhada e montagem das telas."""

import pandas as pd
import plotly.graph_objects as go

from rt_dash.data import construir_dataset
from rt_dash.metrics import telas as mt
from rt_dash.viz import graficos as gr


def _estado(tarefas, consultas, settings, mes=None):
    from rt_dash.app.telas import estrutura as es

    ds = construir_dataset(tarefas, consultas, settings)
    meses = mt.meses_das_telas(ds) or [pd.Timestamp("2026-01-01")]
    ciclos = mt.ciclos_para_escolha(ds)
    ciclo = ciclos.iloc[0].ciclo_id if not ciclos.empty else None
    return es, [es.Estado(ds, settings, meses, m, ciclo=ciclo, cache={}) for m in (meses if mes is None else [mes])]


def test_cada_tela_gera_tres_visualizacoes_por_mes(tarefas, consultas, settings):
    es, estados = _estado(tarefas, consultas, settings)
    for e in estados:
        for tid, tela in es.TELAS.items():
            if tela.especial:
                continue
            for peca in (tela.principal, *tela.menores):
                grafico = peca.gerar(e)
                assert len(grafico) >= 3, tid
                for vis in grafico:
                    assert isinstance(vis.figura, go.Figure), tid
                    vis.figura.to_plotly_json()
            es.resumo_item(e, tela)


def test_como_figura_serve_ao_painel_classico():
    serie = pd.DataFrame({"mes": pd.to_datetime(["2026-01-01", "2026-02-01"]), "valor": [10.0, 20.0]})
    meses = list(serie["mes"])
    grafico = gr.serie_meta(serie, meses, meses[-1], meta=15, polaridade="acima")
    assert [v.nome for v in grafico][:2] == ["Barras", "Linha"]
    fig = gr.como_figura(grafico)
    assert isinstance(fig, go.Figure)
    assert gr.como_figura([]) is not None


def test_rotas_classica_e_telas(tarefas, consultas, settings):
    from rt_dash.app.main import criar_app

    app = criar_app(settings, construir_dataset(tarefas, consultas, settings))
    cliente = app.server.test_client()
    assert cliente.get("/").status_code == 200
    resp = cliente.get("/telas/")
    assert resp.status_code == 200
    assert b'lang="pt-BR"' in resp.data
    assert cliente.get("/telas/acelerador").status_code == 200


def test_filtro_de_fluxo_do_seletor_da_jornada(tarefas, consultas, settings):
    ds = construir_dataset(tarefas, consultas, settings)
    todos = mt.ciclos_para_escolha(ds)
    contagem = mt.fluxos_para_escolha(ds)
    assert contagem.sum() == len(todos)
    for fluxo, n in contagem.items():
        so = mt.ciclos_para_escolha(ds, fluxo)
        assert len(so) == n
        assert set(so["tipo_fluxo"].astype(object).fillna("Sem tipo")) == {fluxo}
    assert mt.ciclos_para_escolha(ds, "Fluxo inexistente").empty
