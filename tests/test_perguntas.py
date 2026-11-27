"""Tela "Perguntas de negócio" (Visão geral): catálogo, respostas e montagem."""

import json

import pandas as pd
from plotly.utils import PlotlyJSONEncoder

from rt_dash.data import construir_dataset
from rt_dash.metrics import telas as mt


def _estados(tarefas, consultas, settings):
    from rt_dash.app.telas import estrutura as es

    ds = construir_dataset(tarefas, consultas, settings)
    meses = mt.meses_das_telas(ds) or [pd.Timestamp("2026-01-01")]
    return [es.Estado(ds, settings, meses, m, cache={}) for m in meses]


def test_catalogo_aponta_para_telas_e_graficos_existentes():
    from rt_dash.app.telas import estrutura as es
    from rt_dash.app.telas import perguntas as pg

    numeros = [p.n for p in pg.PERGUNTAS]
    assert numeros == sorted(set(numeros))
    etapas = {et.id for et in pg.ETAPAS}
    for p in pg.PERGUNTAS:
        assert p.etapa in etapas, p.n
        tela = es.TELAS[p.tela]
        assert not tela.especial, p.n
        assert 0 <= p.peca <= len(tela.menores), p.n
    # pedido de 27/11: pacientes tratados e média de frações no acelerador
    rotulos = " ".join(p.rotulo.lower() for p in pg.PERGUNTAS)
    assert "pacientes tratados" in rotulos and "frações" in rotulos
    assert "perguntas" in es.topico_da_tela("metas").telas


def test_tela_monta_em_todos_os_meses(tarefas, consultas, settings):
    from rt_dash.app.telas import perguntas as pg

    for e in _estados(tarefas, consultas, settings):
        resp = pg.respostas(e)
        assert set(resp) == {p.n for p in pg.PERGUNTAS}
        assert all(r.codigo in ("ok", "atencao", "fora", "sem_meta") for r in resp.values())
        filhos = pg.conteudo(e)
        texto = json.dumps(filhos, cls=PlotlyJSONEncoder)
        sel = pg.escolhida_padrao(resp)
        assert f'"data-detalhe": "{sel}"' in texto
        assert texto.count('"tp-detalhe"') == len(pg.PERGUNTAS)
        # a pergunta visível é marcada só no navegador; marcas do servidor se misturariam no redesenho do React
        assert '"hidden"' not in texto and "aria-pressed" not in texto
        assert f'"data-padrao": "{sel}"' in texto


def test_rota_da_tela(tarefas, consultas, settings):
    from rt_dash.app.main import criar_app

    app = criar_app(settings, construir_dataset(tarefas, consultas, settings))
    assert app.server.test_client().get("/telas/perguntas").status_code == 200
