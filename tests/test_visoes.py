import pandas as pd
import pytest

from rt_dash.data import construir_dataset
from rt_dash.io.plano_acao import ler_plano, salvar_plano
from rt_dash.metrics import gestao as gs


def test_visoes_usam_so_blocos_existentes_e_cobrem_todos_os_graficos(tarefas, consultas, settings):
    from rt_dash.app import visoes as vs
    from rt_dash.app.blocos import montar_blocos
    from rt_dash.app.context import AppContext

    blocos = montar_blocos(AppContext(settings, construir_dataset(tarefas, consultas, settings)))
    usados = set()
    for aba in vs.todas_as_abas():
        for kpi in vs.INVESTIGACAO:
            lista = [b for b, _ in vs.blocos_da_aba(aba.id, kpi)]
            assert len(lista) == len(set(lista)), aba.id
            assert set(lista) <= set(blocos), (aba.id, set(lista) - set(blocos))
            usados |= set(lista)
    # todo bloco aparece em alguma aba de alguma visão
    assert set(blocos) - usados == set()


def test_cada_visao_tem_jornada_e_guia():
    from rt_dash.app import visoes as vs

    for v in vs.VISOES:
        assert vs.localizar(v, "jornada")[0] is not None
        assert vs.localizar(v, "sobre")[0] is not None


def test_localizar_troca_o_indicador_em_analise():
    from rt_dash.app import visoes as vs

    # na Gestão mensal o calendário só aparece ao investigar ocupação ou sessões
    aba, kpi = vs.localizar("mensal", "g-nv-calendario", kpi="lead_time")
    assert aba in ("m-onde", "m-porque") and kpi in ("ocupacao_al", "sessoes", "duracao_sessao")
    assert vs.localizar("valor", "g-nv-calendario") == ("v-tratamento", None)
    assert vs.localizar("valor", "v-guia") == ("v-guia", None)


def test_filtros_e_opcoes_da_aba():
    from rt_dash.app import visoes as vs

    assert vs.filtros_da_aba("v-jornada") == {"periodo", "fluxo"}
    assert vs.filtros_da_aba("m-acao") == set()
    assert "atividades" in vs.opcoes_da_aba("v-planejamento")
    assert vs.opcoes_da_aba("v-jornada") == {"jornada"}


def test_desvio_e_situacao():
    assert gs.desvio_relativo(0.70, (0.80, 0.85), "faixa") == pytest.approx(0.125)
    assert gs.desvio_relativo(0.82, (0.80, 0.85), "faixa") == 0
    assert gs.desvio_relativo(12, 10, "abaixo") == pytest.approx(0.2)
    assert gs.pior_status(["ok", "atencao", "sem_meta"]) == "atencao"
    assert gs.pior_status(["sem_meta"]) == "sem_meta"


def test_situacao_indicadores(tarefas, consultas, settings):
    ds = construir_dataset(tarefas, consultas, settings)
    sit = gs.situacao_indicadores(ds, settings, pd.Timestamp("2026-01-01"))
    assert {s["chave"] for s in sit} == set(gs.INDICADORES)
    assert all(s["codigo"] in gs.ORDEM_STATUS for s in sit)
    assert len(gs.qualidade_dados(ds)) == 4


def test_plano_de_acao(tmp_path):
    agora = pd.Timestamp("2026-11-16 10:00")
    with pytest.raises(ValueError):
        gs.nova_acao(gs.plano_vazio(), {"o_que": "Revisar agenda"}, agora)
    plano = gs.nova_acao(
        gs.plano_vazio(),
        {
            "indicador": "lead_time",
            "o_que": "Revisar agenda",
            "por_que": "Fila na TC",
            "categoria": "Método",
            "quem": "Ana",
            "quando": "2026-11-01",
        },
        agora,
    )
    plano = gs.nova_acao(
        plano, {"o_que": "Treinar", "quem": "Bia", "quando": "2026-12-01", "situacao": "Concluída"}, agora
    )
    assert list(plano["id"]) == [1, 2]
    resumo = gs.resumo_plano(plano, agora)
    assert resumo == {"total": 2, "abertas": 1, "andamento": 0, "concluidas": 1, "atrasadas": 1}
    assert gs.causas_por_categoria(plano, "lead_time")["Método"] == ["Fila na TC"]

    caminho = tmp_path / "plano.csv"
    salvar_plano(plano, caminho)
    lido = ler_plano(caminho)
    assert lido["o_que"].tolist() == ["Revisar agenda", "Treinar"]
    assert gs.remover_acoes(lido, [1])["id"].tolist() == [2]
    assert ler_plano(tmp_path / "nao-existe.csv").empty
