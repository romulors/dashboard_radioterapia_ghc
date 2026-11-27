import pandas as pd
import pytest

from rt_dash.domain.cycles import construir_jornada, resumir_ciclos


@pytest.fixture
def jornada(tarefas):
    return construir_jornada(tarefas)


def test_so_concluidas_do_fluxo(jornada):
    assert "Revisar Imagens do Tratamento" not in set(jornada["atividade"])
    assert len(jornada) == 12  # 14 tarefas - 1 cancelada - 1 revisão


def test_ciclo_novo_a_cada_importacao_concluida(jornada):
    a = jornada[jornada["paciente_id"] == "A"]
    assert a.groupby("ciclo").size().to_dict() == {1: 6, 2: 3}
    # recepção (antes da 1ª importação) pertence ao ciclo 1
    assert a.loc[a["atividade"] == "Selecionar Fluxo Tratamento", "ciclo"].item() == 1


def test_espera_usa_maior_termino_anterior(jornada):
    a1 = jornada[jornada["ciclo_id"] == "A-1"].set_index("atividade")
    # PTV começa 12:00, OAR termina 13:00 -> paralelo: espera negativa de 60 min
    assert a1.loc["Contorno do PTV Eletivo", "espera_min"] == pytest.approx(-60)
    # Aprovação começa 09/01 09:00; maior término anterior = PTV 08/01 09:00 -> 24 h
    assert a1.loc["Aprovação Eletivo", "espera_min"] == pytest.approx(24 * 60)
    assert a1.loc["Aprovação Eletivo", "tempo_etapa_min"] == pytest.approx(24 * 60 + 30)


def test_atraso_e_prazo(jornada):
    ptv = jornada[jornada["atividade"] == "Contorno do PTV Eletivo"].iloc[0]
    assert ptv["atraso_min"] == pytest.approx(60)
    assert not ptv["no_prazo"]


def test_acumulado_conta_da_importacao(jornada):
    a1 = jornada[jornada["ciclo_id"] == "A-1"].set_index("atividade")
    assert a1.loc["Importar TC e Fusao", "acumulado_min"] == pytest.approx(10)


def test_tipo_de_fluxo_do_ciclo(jornada):
    tipos = jornada.groupby("ciclo_id")["tipo_fluxo"].first().to_dict()
    assert tipos == {"A-1": "Eletivo", "A-2": "Retomografado", "B-1": "Urgência"}


def test_resumo_de_ciclos(jornada):
    c = resumir_ciclos(jornada).set_index("ciclo_id")
    assert list(c.index) == ["A-1", "A-2", "B-1"]
    assert c.loc["A-1", "aprovacao"] == pd.Timestamp("2026-01-09 09:30")
    assert c.loc["B-1", "lead_time_dias"] == pytest.approx((4 * 60 + 5) / 1440)
    assert c.loc["A-2", "n_atrasadas"] == 1


def test_recepcao_vai_para_o_proximo_ciclo_e_resto_antigo_sai(tarefas):
    from tests.conftest import _t

    extra = pd.DataFrame(
        [
            # CQ de um ciclo anterior ao período exportado: fica de fora
            _t(20, "B", "Revisar CQ do Plano", "8 - Controle de Qualidade", "2026-01-02 08:00", "2026-01-02 09:00"),
            # nova recepção depois da última importação: abre um ciclo ainda sem planejamento
            _t(21, "B", "Confirmar Cadastro Paciente", "2 - Recepção", "2026-03-01 08:00", "2026-03-01 08:00"),
        ]
    )
    j = construir_jornada(pd.concat([tarefas, extra], ignore_index=True))
    b = j[j["paciente_id"] == "B"]
    assert "Revisar CQ do Plano" not in set(b["atividade"])
    assert b.loc[b["atividade"] == "Confirmar Cadastro Paciente", "ciclo"].item() == 2


def test_importacao_espera_desde_a_tomografia(tarefas):
    rec, sim, pla = "2 - Recepção", "3 - Simulacao", "4 - Planejamento"
    extra = pd.DataFrame(
        [
            {
                "linha": 20,
                "paciente_id": "C",
                "atividade": "Marcar Reserva de Horário",
                "categoria": rec,
                "status": "Concluído",
                "usuario": "u",
                "vencimento": pd.NaT,
                "inicio": pd.Timestamp("2026-03-02 08:00"),
                "termino": pd.Timestamp("2026-03-02 08:05"),
            },
            {
                "linha": 21,
                "paciente_id": "C",
                "atividade": "Tomografia Internado - 9. Urgência",
                "categoria": sim,
                "status": "Concluído",
                "usuario": "u",
                "vencimento": pd.NaT,
                "inicio": pd.Timestamp("2026-03-06 14:00"),
                "termino": pd.Timestamp("2026-03-06 14:30"),
            },
            {
                "linha": 22,
                "paciente_id": "C",
                "atividade": "Importar TC e Fusao",
                "categoria": pla,
                "status": "Concluído",
                "usuario": "u",
                "vencimento": pd.NaT,
                "inicio": pd.Timestamp("2026-03-07 09:30"),
                "termino": pd.Timestamp("2026-03-07 09:40"),
            },
        ]
    )
    j = construir_jornada(pd.concat([tarefas, extra], ignore_index=True)).set_index(["ciclo_id", "atividade"])
    imp = j.loc[("C-1", "Importar TC e Fusao")]
    assert imp["espera_min"] == pytest.approx(19 * 60)  # desde o fim da tomografia, não da recepção
    assert imp["tempo_etapa_min"] == pytest.approx(19 * 60 + 10)
    # sem tomografia registrada (paciente A): espera indefinida; recepção → importação fica à parte
    a = j.loc[("A-1", "Importar TC e Fusao")]
    assert pd.isna(a["espera_min"])
    assert a["espera_recepcao_min"] == pytest.approx(2 * 24 * 60 + 60)
    assert a["tempo_etapa_min"] == pytest.approx(10)


def test_espera_segue_a_precedencia_do_fluxo():
    from tests.conftest import _t

    pla, pre, qc = "4 - Planejamento", "5 - Pre-Tratamento", "8 - Controle de Qualidade"
    tarefas = pd.DataFrame(
        [
            _t(1, "D", "Importar TC e Fusao", pla, "2026-01-05 08:00", "2026-01-05 08:10"),
            # Prioridade: OAR e PTV em paralelo, os dois dependem da importação
            _t(2, "D", "Contorno de OAR Prioridade", pla, "2026-01-05 09:00", "2026-01-05 12:00"),
            _t(3, "D", "Contorno do PTV Prioridade", pla, "2026-01-05 13:00", "2026-01-05 14:00"),
            _t(4, "D", "Preparar a ficha - Prioridade", pre, "2026-01-06 08:00", "2026-01-06 08:00"),
            _t(5, "D", "Agendar CQ do Plano", qc, "2026-01-06 08:30", "2026-01-06 08:30"),
            # Revisão do Plano depende da ficha, não do agendamento do CQ que veio antes dela
            _t(6, "D", "Revisão do Plano", pre, "2026-01-06 10:00", "2026-01-06 10:10"),
            # ajuste de plano abre um fluxo próprio; a aprovação dele conta a partir do ajuste
            _t(7, "D", "Ajustar Plano", pla, "2026-01-20 08:00", "2026-01-20 09:00"),
            _t(8, "D", "Aprovação Replanejamento", pla, "2026-01-20 11:00", "2026-01-20 11:05"),
        ]
    )
    j = construir_jornada(tarefas).set_index("atividade")
    assert j.loc["Contorno do PTV Prioridade", "espera_min"] == pytest.approx(5 * 60 - 10)
    assert j.loc["Revisão do Plano", "espera_min"] == pytest.approx(120)
    assert pd.isna(j.loc["Ajustar Plano", "espera_min"])
    assert j.loc["Ajustar Plano", "tempo_etapa_min"] == pytest.approx(60)
    assert j.loc["Aprovação Replanejamento", "espera_min"] == pytest.approx(120)
