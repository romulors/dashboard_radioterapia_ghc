"""Planilhas novas do Aria (2025/2026): formato agrupado, união por ano, complemento e início estimado."""

from datetime import time

import pandas as pd

from rt_dash.domain.cycles import construir_jornada
from rt_dash.domain.treatment import estimar_inicios, preparar_sessoes
from rt_dash.io.loaders import carregar_tarefas, combinar_consultas, combinar_tarefas

CATEGORIAS = {"Importar TC e Fusao": "4 - Planejamento", "Agendar Simulacao": "2 - Recepção"}
CAB_CONCLUIDAS = [
    "#",
    None,
    "ID do paciente",
    "Nome do paciente",
    "Oncologista primário",
    "Data de validade",
    "Data de conclusão",
    "Concluído por",
]


def _excel(caminho, linhas):
    largura = max(len(r) for r in linhas)
    linhas = [(list(r) + [None] * largura)[:largura] for r in linhas]
    with pd.ExcelWriter(caminho) as w:
        pd.DataFrame([["Document map"]]).to_excel(w, sheet_name="Document map", header=False, index=False)
        pd.DataFrame(linhas).to_excel(w, sheet_name="dados", header=False, index=False)
    return caminho


def _concluidas(caminho, grupos):
    """Imita 'Tarefas concluídas e data de vencimento': um bloco por atividade, cabeçalho repetido."""
    linhas = [["Tarefas concluídas e data de vencimento"], [None]]
    for atividade, tarefas in grupos.items():
        linhas.append([f"Nome da atividade : {atividade}"])
        linhas.append(CAB_CONCLUIDAS)
        for i, (paciente, validade, conclusao) in enumerate(tarefas, start=1):
            linhas.append([i, None, paciente, "FULANO, DE TAL", "Dr. X", validade, conclusao, "ad\\1"])
    linhas.append([None, None, "Nº de pacientes", 2])
    return _excel(caminho, linhas)


def test_le_formato_agrupado_sem_nomes_e_sem_pacientes_de_teste(tmp_path):
    caminho = _concluidas(
        tmp_path / "t.xlsx",
        {
            "Agendar Simulacao": [("44162936", "2026-02-23 16:53", "2026-02-23 15:09")],
            "Importar TC e Fusao": [
                ("44162936", "2026-02-25 12:00", "2026-02-25 09:00"),
                ("T12345", "2026-02-25 12:00", "2026-02-25 09:30"),
            ],
        },
    )
    t = carregar_tarefas(caminho, CATEGORIAS)
    assert list(t["atividade"]) == ["Agendar Simulacao", "Importar TC e Fusao"]
    assert set(t["paciente_id"]) == {"44162936"}  # paciente de teste descartado
    assert not any("FULANO" in str(v) for v in t.to_numpy().ravel())  # nome do paciente não é lido
    assert (t["status"] == "Concluído").all()
    assert (t["inicio"] == t["termino"]).all() and not t["inicio_registrado"].any()
    assert list(t["categoria"]) == ["2 - Recepção", "4 - Planejamento"]


def test_une_anos_e_completa_com_exportacao_detalhada(tmp_path):
    a = _concluidas(tmp_path / "2025.xlsx", {"Importar TC e Fusao": [("1", "2025-12-30 12:00", "2025-12-30 09:00")]})
    b = _concluidas(
        tmp_path / "2026.xlsx",
        {
            "Importar TC e Fusao": [
                ("1", "2025-12-30 12:00", "2025-12-30 09:00"),  # repetida nos dois anos
                ("2", "2026-01-05 12:00", "2026-01-05 10:10"),
            ]
        },
    )
    cab = ["#", "Id do Paciente", "Nome da Atividade", "Categoria da Atividade", "Status", "Ultima edição por"]
    cab += ["Hora Vencimento", "Hora de Inicio", "Hora de Termino"]
    detalhe = _excel(
        tmp_path / "antiga.xlsx",
        [
            ["Relatório"],
            cab,
            [
                1,
                "2",
                "Importar TC e Fusao",
                "4 - Planejamento",
                "Concluído",
                "u",
                "2026-01-05 12:00",
                "2026-01-05 10:00",
                "2026-01-05 10:10",
            ],
            [2, "2", "Importar TC e Fusao", "4 - Planejamento", "Cancelado", "u", "2026-01-20 12:00", None, None],
        ],
    )
    t = combinar_tarefas([a, b], detalhe, CATEGORIAS)
    assert len(t) == 3  # 2 concluídas (sem duplicar o ano) + 1 cancelada do complemento
    p2 = t[(t["paciente_id"] == "2") & (t["status"] == "Concluído")].iloc[0]
    assert p2["inicio"] == pd.Timestamp("2026-01-05 10:00") and p2["inicio_registrado"]
    assert (t["status"] == "Cancelado").sum() == 1
    assert list(t["linha"]) == [1, 2, 3]


def _consultas(caminho, linhas):
    cab = [
        "#",
        None,
        "Nome do paciente",
        None,
        "ID do paciente",
        None,
        "Atividade ",
        "Data ",
        "Horário do agendamento (SC)",
        None,
        None,
        "Horário do check in (CK)",
        "Hora de início (ST)",
        None,
        "Hora de término (ET)",
        "Duração (AD)",
    ]
    corpo = [
        [i, None, "FULANO", None, p, None, atv, ag, ag, None, None, ag, ag, None, ag, 12]
        for i, (p, atv, ag) in enumerate(linhas, start=1)
    ]
    return _excel(caminho, [["Tempo de aguardo"], cab, *corpo, [None, None, "Máx:"]])


def test_consultas_novas_com_complemento_sem_duplicar_internado(tmp_path):
    nova = _consultas(tmp_path / "n.xlsx", [("1", "Mama", "2026-03-02 10:00"), ("1", "Mama", "2026-03-03 10:00")])
    antiga = _consultas(
        tmp_path / "a.xlsx",
        [("1", "Internado - Mama", "2026-03-02 10:00"), ("1", "Início do Tratamento", "2026-03-01 10:00")],
    )
    c = combinar_consultas([nova], antiga)
    assert len(c) == 3
    assert "Internado - Mama" in set(c["atividade"])  # o complemento prevalece
    assert "Nome do paciente" not in c.columns


def _sessao(p, atividade, dia):
    ag = pd.Timestamp(dia)
    return {
        "linha": 0,
        "paciente_id": p,
        "atividade": atividade,
        "agendado": ag,
        "checkin": ag,
        "inicio": ag,
        "termino": ag,
        "duracao_min": 12,
    }


def test_estima_inicio_pela_primeira_sessao_do_curso():
    linhas = [_sessao("9", "Mama", "2026-01-02")]  # curso no começo do período: começou antes
    linhas += [_sessao("1", "Mama", d) for d in ("2026-03-02", "2026-03-03", "2026-03-04")]
    linhas += [_sessao("1", "Mama", d) for d in ("2026-06-01", "2026-06-02")]  # novo curso (> 30 dias)
    linhas += [_sessao("2", "Início do Tratamento", "2026-03-09"), _sessao("2", "Mama", "2026-03-10")]
    s = preparar_sessoes(pd.DataFrame(linhas), time(19))
    estimados = s[s["inicio_estimado"]]
    assert list(zip(estimados["paciente_id"], estimados["agendado"].dt.strftime("%m-%d"), strict=True)) == [
        ("1", "03-02"),
        ("1", "06-01"),
    ]
    assert (s["tipo_agendamento"] == "Início").sum() == 3  # 2 estimados + 1 registrado
    assert estimar_inicios(s.iloc[0:0])["inicio_estimado"].empty


def test_recepcao_fechada_logo_apos_a_importacao_fica_no_mesmo_ciclo(tarefas):
    extra = tarefas.iloc[[1]].copy()  # Importar TC do paciente A em 07/01
    extra["linha"] = 99
    extra["atividade"] = "Marcar Reserva de Horário"
    extra["categoria"] = "2 - Recepção"
    extra["inicio"] = extra["termino"] = pd.Timestamp("2026-01-07 15:00")
    j = construir_jornada(pd.concat([tarefas, extra], ignore_index=True))
    reserva = j[j["linha"] == 99].iloc[0]
    importacao = j[(j["linha"] == 2)].iloc[0]
    assert reserva["ciclo_id"] == importacao["ciclo_id"]


def test_duracao_indefinida_sem_hora_de_inicio(tarefas):
    t = tarefas.copy()
    t["inicio_registrado"] = t["linha"] != 3
    j = construir_jornada(t).set_index("linha")
    assert pd.isna(j.loc[3, "duracao_min"])
    assert j.loc[5, "duracao_min"] == 30
