"""Tópico "Dados" das telas: planilhas em tabela, sem dados pessoais, com filtro, ordenação e páginas no servidor."""

import pandas as pd

from rt_dash.data import construir_dataset
from rt_dash.metrics import dados as md


def _tabelas(tarefas, consultas, settings):
    ds = construir_dataset(tarefas, consultas, settings)
    return ds, md.tabela_tarefas(ds), md.tabela_sessoes(ds)


def test_tabelas_tem_as_colunas_declaradas_e_nenhum_nome(tarefas, consultas, settings):
    ds, tt, ts = _tabelas(tarefas, consultas, settings)
    assert list(tt.columns) == [c.campo for c in md.COLUNAS_TAREFAS]
    assert list(ts.columns) == [c.campo for c in md.COLUNAS_SESSOES]
    assert len(tt) == len(ds.tarefas) and len(ts) == len(ds.sessoes)
    for df in (tt, ts):
        assert not any("nome" in c.lower() or "oncolog" in c.lower() for c in df.columns)


def test_pagina_filtra_ordena_e_corta(tarefas, consultas, settings):
    _, tt, _ = _tabelas(tarefas, consultas, settings)
    alvo = tt["atividade"].dropna().iloc[0]
    pedido = {
        "startRow": 0,
        "endRow": 2,
        "filterModel": {"atividade": {"filterType": "text", "type": "equals", "filter": alvo.upper()}},
        "sortModel": [{"colId": "termino", "sort": "asc"}],
    }
    r = md.pagina(tt, pedido, md.COLUNAS_TAREFAS)
    esperado = tt[tt["atividade"] == alvo]
    assert r["rowCount"] == len(esperado)
    assert len(r["rowData"]) == min(2, len(esperado))
    assert all(linha["atividade"] == alvo for linha in r["rowData"])
    primeira = esperado["termino"].min()
    assert r["rowData"][0]["termino"] == f"{primeira:%d/%m/%Y %H:%M}"


def test_filtro_de_data_e_numero():
    df = pd.DataFrame(
        {
            "paciente_id": ["1", "2", "3"],
            "atividade": ["A", "B", None],
            "agendado": pd.to_datetime(["2026-01-05 08:00", "2026-01-05 21:00", "2026-02-01 09:00"]),
            "duracao_min": [10.0, 70.0, None],
        }
    )
    cols = (
        md.Coluna("paciente_id", "ID", "texto"),
        md.Coluna("atividade", "Atividade", "texto"),
        md.Coluna("agendado", "Agendado", "data"),
        md.Coluna("duracao_min", "Duração", "numero"),
    )
    dia = {"agendado": {"filterType": "date", "type": "equals", "dateFrom": "2026-01-05 00:00:00"}}
    assert md.pagina(df, {"filterModel": dia}, cols)["rowCount"] == 2
    longo = {"duracao_min": {"filterType": "number", "type": "greaterThan", "filter": 60}}
    assert md.pagina(df, {"filterModel": longo}, cols)["rowData"][0]["paciente_id"] == "2"
    vazio = {"atividade": {"filterType": "text", "type": "blank"}}
    r = md.pagina(df, {"filterModel": vazio}, cols)
    assert r["rowCount"] == 1 and r["rowData"][0]["atividade"] is None and r["rowData"][0]["duracao_min"] is None
    ou = {
        "duracao_min": {
            "filterType": "number",
            "operator": "OR",
            "conditions": [{"type": "lessThan", "filter": 20}, {"type": "greaterThan", "filter": 60}],
        }
    }
    assert md.pagina(df, {"filterModel": ou}, cols)["rowCount"] == 2


def test_telas_de_dados_no_menu():
    from rt_dash.app.telas import dados as dt
    from rt_dash.app.telas import estrutura as es

    topico = next(t for t in es.TOPICOS if t.id == "dados")
    assert topico.telas == ("dados_tarefas", "dados_sessoes")
    for tid in topico.telas:
        assert es.TELAS[tid].especial == "dados" and tid in dt.FONTES
