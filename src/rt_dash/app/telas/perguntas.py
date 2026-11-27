"""Tela "Perguntas de negócio" (Visão geral): as perguntas norteadoras sobre o caminho do paciente.

O caminho é dividido em etapas (colunas de mesma largura). Cada pergunta fica na etapa onde acontece e mostra,
ao ser escolhida, a resposta do mês, o gráfico que a responde e o link para a tela com o detalhe.

O gráfico é a mesma `Peca` da tela de destino (fábrica `viz/graficos.py`), então nada é desenhado duas vezes.
A troca de pergunta acontece no navegador (`assets/telas_perguntas.js`), sem ida ao servidor.
Qual pergunta aparece é decidido só no navegador (o servidor manda `data-padrao`): se o servidor marcasse a
escolhida (hidden/classes), o React reaproveitaria esses nós ao redesenhar a tela (mês, filtro de fluxo) e a marca
do servidor se misturaria com a do navegador, mostrando duas perguntas ao mesmo tempo.

Para acrescentar uma pergunta: crie uma `Pergunta` em `PERGUNTAS` com o próximo número, a etapa, a tela e o
índice do gráfico que responde (0 = principal, 1–3 = menores) e uma função `responder(e) -> Resposta`.
Para acrescentar uma etapa: um item em `ETAPAS` (o fluxo divide a largura igualmente entre as etapas).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import pandas as pd
from dash import dcc, html

from rt_dash.app.telas import estrutura as es
from rt_dash.metrics import telas as mt
from rt_dash.viz.graficos import br

PREFIXO = "/telas/"
GRAFICO_CFG = {"displayModeBar": False, "responsive": True}
SITUACAO = {
    "ok": ("✓", "na meta"),
    "atencao": ("!", "na tolerância"),
    "fora": ("✕", "fora da meta"),
    "sem_meta": ("–", "sem meta"),
}
FLUXOS_PRINCIPAIS = ("Eletivo", "Prioridade", "Urgência")
MESES = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")


@dataclass(frozen=True)
class Resposta:
    numero: str
    unidade: str = ""
    frase: str = ""
    codigo: str = "sem_meta"  # ok | atencao | fora | sem_meta


@dataclass(frozen=True)
class Etapa:
    id: str
    nome: str
    descricao: str


@dataclass(frozen=True)
class Pergunta:
    n: int
    rotulo: str  # curto, cabe no botão da etapa
    texto: str  # a pergunta completa
    etapa: str
    tela: str  # id em estrutura.TELAS
    peca: int  # 0 = gráfico principal da tela; 1–3 = gráficos menores
    responder: Callable[[es.Estado], Resposta]


ETAPAS: tuple[Etapa, ...] = (
    Etapa("entrada", "Entrada e TC", "Quantos chegam ao planejamento e com que urgência."),
    Etapa("planejamento", "Planejamento", "Da TC ao plano aprovado: tempo, variação e prazo."),
    Etapa("sessao", "Sessão no acelerador", "Espera e duração do atendimento."),
    Etapa("resultado", "Pacientes tratados", "Quantos tratamos e com quantas frações."),
)


# ---------------------------------------------------------------- respostas
def _indicador(chave: str, unidade: str = "", frase: Callable[[es.Estado], str] | None = None):
    """Resposta a partir de um indicador-chave: o mesmo número, meta e situação das outras telas."""

    def responder(e: es.Estado) -> Resposta:
        lt = es.leitura_indicador(e, chave, "", unidade)
        texto = frase(e) if frase else ""
        meta = "" if lt.meta == "Sem meta definida" else lt.meta + "."
        return Resposta(lt.numero, lt.unidade, " ".join(x for x in (texto, meta) if x), lt.codigo)

    return responder


def _mes_anterior(e: es.Estado) -> pd.Timestamp | None:
    i = e.meses.index(e.mes) if e.mes in e.meses else -1
    return e.meses[i - 1] if i > 0 else None


def _p1_frase(e: es.Estado) -> str:
    atual, ant = es.valor_mes(e, "planejamentos"), _mes_anterior(e)
    if atual is None or ant is None:
        return ""
    s = e.serie("planejamentos").groupby("mes")["valor"].sum()
    if ant not in s.index:
        return ""
    dif = atual - float(s[ant])
    return f"{'+' if dif >= 0 else '−'}{br(abs(dif))} em relação ao mês anterior."


def _p2(e: es.Estado) -> Resposta:
    s = mt.ciclos_por_fluxo(e.ds, e.mes).reindex(FLUXOS_PRINCIPAIS).fillna(0)
    total = s.sum()
    if not total:
        return Resposta("–", "", "Sem ciclos com TC no mês.")
    p = s / total * 100
    return Resposta(
        br(p["Eletivo"]), "% Eletivo", f"Prioridade {br(p['Prioridade'])}% · Urgência {br(p['Urgência'])}%."
    )


def _p3(e: es.Estado) -> Resposta:
    d = mt.espera_execucao_por_etapa(e.ds, e.mes)
    if d.empty:
        return Resposta("–", "", "Sem ciclos no mês.")
    d = d.assign(total=d["espera_h"].fillna(0) + d["execucao_h"].fillna(0)).sort_values("total", ascending=False)
    r = d.iloc[0]
    return Resposta(
        br(r["total"], 1),
        "h",
        f"{r['etapa']} é a etapa mais longa: {br(r['espera_h'], 1)} h de espera e "
        f"{br(r['execucao_h'], 1)} h de execução por ciclo.",
    )


def _duracoes(e: es.Estado) -> pd.DataFrame:
    return mt.duracao_por_fluxo(e.ds, e.mes).dropna(subset=["valor"])


def _p4(e: es.Estado) -> Resposta:
    med = _duracoes(e).groupby("grupo")["valor"].median()
    if med.empty:
        return Resposta("–", "", "Sem ciclos concluídos no mês.")
    outros = " · ".join(f"{f} {br(med[f], 1)} d" for f in FLUXOS_PRINCIPAIS[1:] if f in med.index)
    if "Eletivo" in med.index:
        return Resposta(br(med["Eletivo"], 1), "dias", f"Mediana do Eletivo. {outros}.".replace(". .", "."))
    return Resposta("–", "", outros + ".")


def _p5(e: es.Estado) -> Resposta:
    v = _duracoes(e)["valor"]
    if len(v) < 4:
        return Resposta("–", "", "Poucos ciclos no mês para medir a variação.")
    q1, q3 = v.quantile(0.25), v.quantile(0.75)
    return Resposta(
        br(q3 - q1, 1),
        "dias",
        f"Metade dos ciclos durou entre {br(q1, 1)} e {br(q3, 1)} dias; o mais longo, {br(v.max(), 1)} dias.",
    )


def _p8(e: es.Estado) -> Resposta:
    s = mt.atrasos_por_atividade(e.ds, e.mes)
    if s.empty:
        return Resposta("0", "atrasos", "Nenhuma tarefa concluída depois do vencimento.")
    return Resposta(br(s.sum()), "atrasos", f"Mais atrasos em “{s.index[0]}” ({br(s.iloc[0])}).")


def _p9_frase(e: es.Estado) -> str:
    s = mt.espera_por_hora(e.ds, e.mes).dropna()
    return f"Mediana; maior espera às {s.idxmax()} h ({br(s.max())} min)." if not s.empty else "Mediana."


def _p10_frase(e: es.Estado) -> str:
    s = mt.duracao_por_sitio(e.ds, e.mes)
    return f"Sítio mais longo: {s.index[0]} ({br(s.iloc[0], 1)} min)." if not s.empty else ""


def _registro(chave: str, unidade: str, casas: int, frase: str) -> Callable[[es.Estado], Resposta]:
    def responder(e: es.Estado) -> Resposta:
        v = es.valor_mes(e, chave)
        if v is not None:
            return Resposta(br(v, casas), unidade, frase)
        s = e.serie(chave).dropna(subset=["valor"])
        s = s[s["mes"] < e.mes].sort_values("mes")
        if s.empty:
            return Resposta("–", "", "Sem dado neste mês. " + frase)
        ult = s.iloc[-1]
        quando = f"{MESES[ult['mes'].month - 1]}/{ult['mes']:%y}"
        return Resposta(
            "–", "", f"Sem dado em {e.nome_mes}; último valor: {br(ult['valor'], casas)} {unidade} em {quando}. {frase}"
        )

    return responder


PERGUNTAS: tuple[Pergunta, ...] = (
    Pergunta(
        1,
        "Planejamentos por mês",
        "Como evoluiu a quantidade de planejamentos radioterápicos concluídos?",
        "entrada",
        "demanda",
        0,
        _indicador("planejamentos", "ciclos", _p1_frase),
    ),
    Pergunta(
        2,
        "Urgência, Prioridade, Eletivo",
        "Qual é a distribuição dos planejamentos entre Urgência, Prioridade e Eletivo?",
        "entrada",
        "demanda",
        1,
        _p2,
    ),
    Pergunta(
        3,
        "Etapas mais longas",
        "Quais atividades do fluxo de planejamento apresentam maior tempo de execução?",
        "planejamento",
        "gargalo",
        0,
        _p3,
    ),
    Pergunta(
        4,
        "Duração por fluxo",
        "Como varia a duração do planejamento entre os fluxos de Urgência, Prioridade e Eletivo?",
        "planejamento",
        "ciclo",
        1,
        _p4,
    ),
    Pergunta(
        5,
        "Maior variabilidade",
        "Quais atividades e ciclos apresentam maior variabilidade no tempo de execução?",
        "planejamento",
        "ciclo",
        0,
        _p5,
    ),
    Pergunta(
        6,
        "Tempo ao longo dos meses",
        "Como evoluiu o tempo de planejamento entre os meses?",
        "planejamento",
        "gargalo",
        3,
        _indicador("lead_time", "dias", lambda e: "Mediana da duração do ciclo."),
    ),
    Pergunta(
        7,
        "Tarefas no prazo",
        "Qual percentual das tarefas de planejamento é concluído dentro do prazo previsto?",
        "planejamento",
        "prazo",
        0,
        _indicador("no_prazo"),
    ),
    Pergunta(
        8,
        "Maiores atrasos",
        "Quais atividades apresentam os maiores atrasos em relação ao vencimento?",
        "planejamento",
        "prazo",
        3,
        _p8,
    ),
    Pergunta(
        9,
        "Espera do check-in",
        "Quanto tempo os pacientes aguardam entre o check-in e o início do atendimento?",
        "sessao",
        "sessao",
        3,
        _indicador("espera_checkin", "min", _p9_frase),
    ),
    Pergunta(
        10,
        "Duração da sessão",
        "Qual é a duração média dos atendimentos segundo o tipo de tratamento?",
        "sessao",
        "sessao",
        2,
        _indicador("duracao_sessao", "min", _p10_frase),
    ),
    Pergunta(
        11,
        "Pacientes tratados",
        "Quantos pacientes foram tratados no acelerador linear no mês?",
        "resultado",
        "turno",
        2,
        _registro("pacientes_atendidos", "pacientes", 0, "Pacientes distintos com sessão de tratamento no mês."),
    ),
    Pergunta(
        12,
        "Frações por tratamento",
        "Qual é o número médio de frações (sessões) por tratamento no acelerador linear?",
        "resultado",
        "turno",
        3,
        _registro(
            "sessoes_por_tratamento",
            "frações",
            1,
            "Média por curso iniciado no mês e com alta registrada; meses recentes ainda têm cursos em andamento.",
        ),
    ),
)


# ---------------------------------------------------------------- tela
def _resposta(e: es.Estado, p: Pergunta) -> Resposta:
    try:
        return p.responder(e)
    except Exception:  # uma pergunta sem dado não derruba a tela
        return Resposta("–", "", "Não foi possível calcular neste mês.")


def respostas(e: es.Estado) -> dict[int, Resposta]:
    k = "perguntas:respostas"
    if k not in e.cache:
        e.cache[k] = {p.n: _resposta(e, p) for p in PERGUNTAS}
    return e.cache[k]


def escolhida_padrao(resp: dict[int, Resposta]) -> int:
    """Primeiro abre o que pede atenção: fora da meta, depois na tolerância; senão a pergunta 1."""
    for codigo in ("fora", "atencao"):
        for n, r in resp.items():
            if r.codigo == codigo:
                return n
    return PERGUNTAS[0].n


def _figura(e: es.Estado, p: Pergunta):
    tela = es.TELAS[p.tela]
    peca = (tela.principal, *tela.menores)[p.peca]
    try:
        return peca.rotulo(e), peca.gerar(e)[0].figura
    except Exception:
        return peca.titulo if isinstance(peca.titulo, str) else "", es.gr.vazio("Sem dados no mês")


def _pino(codigo: str) -> html.Span:
    icone, texto = SITUACAO.get(codigo, SITUACAO["sem_meta"])
    return html.Span(f"{icone} {texto}", className=f"tp-pino {codigo}")


def conteudo(e: es.Estado) -> list:
    resp = respostas(e)
    sel = escolhida_padrao(resp)
    etapas_nome = {et.id: et.nome for et in ETAPAS}

    colunas = []
    for et in ETAPAS:
        botoes = [
            html.Button(
                [html.Span(str(p.n), className=f"tp-num {resp[p.n].codigo}"), html.Span(p.rotulo)],
                className="tp-botao",
                type="button",
                title=p.texto,
                **{"data-pergunta": str(p.n)},
            )
            for p in PERGUNTAS
            if p.etapa == et.id
        ]
        colunas.append(
            html.Div(
                className=f"tp-etapa tp-{et.id}",
                children=[
                    html.Div(et.nome, className="tp-seta"),
                    html.P(et.descricao, className="tp-desc"),
                    html.Div(botoes, className="tp-botoes"),
                ],
            )
        )

    detalhes, destinos = [], []
    for p in PERGUNTAS:
        r, tela = resp[p.n], es.TELAS[p.tela]
        titulo, fig = _figura(e, p)
        detalhes.append(
            html.Div(
                className="tp-detalhe",
                **{"data-detalhe": str(p.n)},
                children=[
                    html.Div(
                        className="tp-dcab",
                        children=[
                            html.Div(
                                [
                                    html.Span(f"Pergunta {p.n} · {etapas_nome[p.etapa]}", className="tp-rot"),
                                    html.H3(p.texto),
                                ]
                            ),
                            _pino(r.codigo),
                        ],
                    ),
                    html.P(
                        [html.B(r.numero, className="tp-valor"), html.Span(r.unidade, className="tp-un"), r.frase],
                        className="tp-resp",
                    ),
                    html.Div(titulo, className="tp-gtit"),
                    dcc.Graph(
                        figure=fig,
                        config=GRAFICO_CFG,
                        responsive=True,
                        className="tp-grafico",
                        style={"height": "100%", "width": "100%"},
                    ),
                ],
            )
        )
        destinos.append(
            html.Div(
                className="tp-destino",
                **{"data-detalhe": str(p.n)},
                children=[
                    html.Span(f"{es.topico_da_tela(p.tela).nome} → {tela.nome}", className="tp-caminho"),
                    html.Span(tela.pergunta, className="tp-tpergunta"),
                    dcc.Link("Abrir a tela →", href=PREFIXO + p.tela, className="tp-ir"),
                ],
            )
        )

    placar = [
        html.Button(
            str(p.n),
            className=f"tp-casa {resp[p.n].codigo}",
            type="button",
            title=f"{p.n}. {p.rotulo}: {resp[p.n].numero} {resp[p.n].unidade}".strip(),
            **{"data-pergunta": str(p.n), "aria-label": f"Pergunta {p.n}: {p.rotulo}"},
        )
        for p in PERGUNTAS
    ]
    n_meta = sum(r.codigo in ("ok", "atencao") for r in resp.values())
    n_com_meta = sum(r.codigo != "sem_meta" for r in resp.values())

    return [
        html.Div(
            className="tp",
            **{"data-padrao": str(sel)},
            children=[
                html.Section(
                    className="t-cartao tp-fluxo",
                    children=[
                        html.Div(
                            [
                                html.B("Caminho do paciente"),
                                html.Span(f"{len(PERGUNTAS)} perguntas · clique numa para ver a resposta do mês"),
                            ],
                            className="tp-ftit",
                        ),
                        html.Div(colunas, className="tp-etapas", style={"--tp-n": str(len(ETAPAS))}),
                    ],
                ),
                html.Div(
                    className="tp-baixo",
                    children=[
                        html.Section(detalhes, className="t-cartao tp-detalhes"),
                        html.Div(
                            className="tp-lado",
                            children=[
                                html.Section(
                                    className="t-cartao tp-placar",
                                    children=[
                                        html.H4(f"As {len(PERGUNTAS)} perguntas em {e.nome_mes}"),
                                        html.Div(placar, className="tp-casas"),
                                        html.P(
                                            f"{n_meta} de {n_com_meta} com meta estão no alvo ou na tolerância.",
                                            className="tp-legenda",
                                        ),
                                    ],
                                ),
                                html.Section(
                                    [html.H4("Onde ver o detalhe"), *destinos], className="t-cartao tp-destinos"
                                ),
                            ],
                        ),
                    ],
                ),
            ],
        )
    ]
