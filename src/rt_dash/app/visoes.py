"""As três visões do painel (escolhidas no menu lateral) e as abas de cada uma.

Cada aba é uma lista ordenada de blocos (gráficos, tabelas, cartões, textos) com a largura de cada um, numa grade de
12 colunas. Todos os blocos existem uma única vez na página (`app/blocos.py`); trocar de aba ou de visão só mostra,
esconde e reordena os blocos (`assets/visoes.js`). Assim um mesmo gráfico pode aparecer em várias abas e visões sem
duplicar ids nem callbacks.

- **Fluxo de valor** (gestão por processos, BPM/Lean): as abas seguem o caminho do paciente, uma por macroprocesso.
- **Por atores** (pirâmide de indicadores e Balanced Scorecard): uma aba por nível de decisão e público.
- **Gestão mensal** (rotina PDCA): as abas seguem as perguntas da reunião de resultados, com plano de ação.
"""

from __future__ import annotations

from dataclasses import dataclass

from rt_dash.app.components import FILTROS
from rt_dash.metrics import REGISTRO
from rt_dash.metrics.gestao import SCORECARD

TODOS = FILTROS
PROCESSO = ("periodo", "fluxo", "destaque")
JORNADA = ("periodo", "fluxo")
NENHUM: tuple[str, ...] = ()


@dataclass(frozen=True)
class Aba:
    id: str
    rotulo: str
    icone: str
    pergunta: str
    publico: str
    itens: tuple


@dataclass(frozen=True)
class Visao:
    id: str
    nome: str
    descricao: str
    abas: tuple[Aba, ...]


def h(titulo: str, nota: str = "") -> tuple:
    """Título de seção dentro da aba."""
    return ("h", titulo, nota)


ONDE = ("kpi", "onde")  # blocos que dependem do indicador em análise (Gestão mensal)
PORQUE = ("kpi", "porque")

RESUMO = (("g-vg-res-novos", 6), ("g-vg-res-fluxo", 6), ("g-vg-res-turno", 6), ("g-vg-res-sitio", 6))
ATIVIDADES = (
    ("kpis-at", 12),
    ("g-at-barras", 6),
    ("g-at-box", 6),
    ("g-at-tendencia", 6),
    ("g-at-heatmap", 6),
    ("grid-at", 12),
)

VISOES: dict[str, Visao] = {
    v.id: v
    for v in [
        Visao(
            "valor",
            "Fluxo de valor",
            "O painel segue o caminho do paciente: Entrada → Planejamento → Tratamento, cada etapa com seu dono.",
            (
                Aba(
                    "v-painel",
                    "Painel do serviço",
                    "nav_rapida",
                    "Como está cada etapa do caminho do paciente neste mês?",
                    "Direção e coordenadores",
                    (
                        h(
                            "A cadeia do serviço no mês",
                            "Situação das metas de cada macroprocesso no mês de referência (menu, em Filtros). "
                            "Clique numa etapa para abrir a aba dela.",
                        ),
                        ("cadeia", 7),
                        ("desvios", 5),
                        h("Resumo do período filtrado"),
                        *RESUMO,
                    ),
                ),
                Aba(
                    "v-entrada",
                    "Entrada",
                    "nav_tendencia",
                    "Quantos pacientes entram, de que tipo, e a fila de planejamento está crescendo?",
                    "Recepção e tomografia",
                    (
                        ("cartoes-entrada", 12),
                        h("Demanda", "Ciclos de planejamento que começam e o tipo de fluxo de cada um."),
                        ("serie-planejamentos", 6),
                        ("g-prod-fluxo", 6),
                        ("g-nv-waffle", 6),
                        ("serie-planejamentos_fluxo_pct", 6),
                        h("Fila e capacidade da tomografia", "Se entra mais do que sai, o prazo vai estourar."),
                        ("serie-ocupacao_tomografo", 6),
                        ("serie-tomografias", 6),
                        ("g-nv-entradas", 6),
                        ("g-nv-wip", 6),
                        ("serie-pacientes_planejamento", 6),
                        ("g-am-funnel", 6),
                    ),
                ),
                Aba(
                    "v-planejamento",
                    "Planejamento",
                    "nav_processos",
                    "O planejamento cumpre o prazo, e onde o tempo se acumula?",
                    "Física médica, dosimetria e controle de qualidade",
                    (
                        ("cartoes-planejamento", 12),
                        h("Tempo e prazo", "Duração do ciclo (importação da TC até a última atividade) e prazo."),
                        ("serie-lead_time", 6),
                        ("serie-no_prazo", 6),
                        ("g-nv-controle", 6),
                        ("g-nv-ridgeline", 6),
                        h("Onde o tempo se acumula", "Espera e execução por etapa e por atividade."),
                        ("g-nv-fluxo-valor", 6),
                        ("g-nv-pareto", 6),
                        ("g-nv-dotstrip", 6),
                        ("g-nv-idade", 6),
                        h("Atividades", "Tempos por atividade (perguntas 3 a 8); etapa, medida e unidade no menu."),
                        *ATIVIDADES,
                        h("Atrasos"),
                        ("g-nv-lollipop", 6),
                        ("g-am-scatter-facetas", 6),
                    ),
                ),
                Aba(
                    "v-tratamento",
                    "Tratamento",
                    "nav_eficacia",
                    "O acelerador está bem ocupado e o paciente é atendido no horário?",
                    "Coordenação do acelerador, enfermagem e técnicos",
                    (
                        ("cartoes-tratamento", 12),
                        h("Capacidade do acelerador", "60 vagas por dia; meta de ocupação de 80% a 85%."),
                        ("g-al-ocupacao", 6),
                        ("g-nv-calendario", 6),
                        ("g-prod-turno", 6),
                        ("g-nv-indice", 6),
                        h("Pacientes que iniciam", "Resultado final do caminho: o início do tratamento."),
                        ("g-prod-inicios", 6),
                        ("g-prod-sitio", 6),
                        ("serie-ate_tratamento", 6),
                        ("g-al-sessoes-trat", 6),
                        h("Tempo do paciente na sessão", "Espera do check-in e duração (perguntas 9 e 10)."),
                        ("g-al-espera", 6),
                        ("g-al-espera-hora", 6),
                        ("g-nv-barbell", 6),
                        ("g-al-duracao-sitio", 6),
                        ("g-al-duracao", 6),
                        ("serie-pacientes_atendidos", 6),
                    ),
                ),
                Aba(
                    "v-jornada",
                    "Jornada do Paciente",
                    "nav_jornada",
                    "O que aconteceu com este paciente, passo a passo, em todas as etapas?",
                    "Equipe assistencial",
                    (("jornada", 12),),
                ),
                Aba(
                    "v-guia",
                    "Guia e Sobre",
                    "nav_geral",
                    "Onde encontro cada resposta nesta visão, e como o painel foi feito?",
                    "Todos",
                    (("roteiro-valor", 12), ("sobre", 12)),
                ),
            ),
        ),
        Visao(
            "atores",
            "Por atores",
            "Uma aba por nível de decisão: estratégico (direção), tático (coordenação) e operacional (equipes).",
            (
                Aba(
                    "a-estrategico",
                    "Estratégico · Direção",
                    "nav_kpis",
                    "O serviço está cumprindo a sua missão para o paciente do SUS?",
                    "Direção, trimestral",
                    (
                        ("cartoes-paciente", 12),
                        ("cartoes-processos", 12),
                        ("cartoes-recursos", 12),
                        ("cartoes-dados", 12),
                    ),
                ),
                Aba(
                    "a-tatico",
                    "Tático · Coordenação",
                    "nav_tendencia",
                    "Quais metas saíram do lugar neste mês, e desde quando?",
                    "Coordenação, mensal",
                    (
                        ("scorecard", 7),
                        ("desvios", 5),
                        ("g-sc-winloss", 12),
                        ("g-sc-ocupacao", 6),
                        ("g-sc-prazo", 6),
                        ("kpis-producao", 12),
                        h("Paciente e sociedade", "Histórico mensal dos indicadores desta perspectiva."),
                        ("serie-pacientes_iniciaram", 4),
                        ("serie-ate_tratamento", 4),
                        ("serie-espera_checkin", 4),
                        h("Processos internos"),
                        ("serie-no_prazo", 4),
                        ("serie-lead_time", 4),
                        ("serie-planejamentos_fluxo", 4),
                        h("Capacidade e recursos"),
                        ("serie-ocupacao_acelerador", 4),
                        ("serie-ocupacao_tomografo", 4),
                        ("serie-sessoes_turno", 4),
                        ("serie-duracao_sessao", 4),
                        ("serie-sessoes_noite", 4),
                        ("serie-pacientes_atendidos", 4),
                        h("Outras séries mensais", "Clique num mês (ou escolha em “Mês em destaque”) para filtrar."),
                        ("serie-inicios", 4),
                        ("serie-planejamentos", 4),
                        ("serie-planejamentos_fluxo_pct", 4),
                        ("serie-pacientes_planejamento", 4),
                        ("serie-tomografias", 4),
                        ("serie-sessoes_por_tratamento", 4),
                    ),
                ),
                Aba(
                    "a-fila",
                    "Operacional · Fila",
                    "nav_processos",
                    "Quantos ciclos estão abertos, há quanto tempo, e onde param?",
                    "Recepção, física médica e dosimetria, semanal",
                    (
                        ("kpis-planej", 12),
                        ("g-nv-wip", 6),
                        ("g-nv-entradas", 6),
                        ("g-nv-idade", 6),
                        ("g-am-funnel", 6),
                        ("g-nv-fluxo-valor", 6),
                        ("g-nv-pareto", 6),
                        ("g-nv-controle", 6),
                        ("g-nv-dotstrip", 6),
                    ),
                ),
                Aba(
                    "a-atividades",
                    "Operacional · Atividades",
                    "nav_processos",
                    "Quais atividades demoram, variam ou atrasam mais?",
                    "Equipe técnica, diário",
                    (*ATIVIDADES, ("g-nv-lollipop", 6), ("g-am-scatter-facetas", 6)),
                ),
                Aba(
                    "a-acelerador",
                    "Operacional · Acelerador",
                    "nav_eficacia",
                    "Como está a agenda do acelerador hoje e nesta semana?",
                    "Enfermagem e técnicos do acelerador, diário",
                    (
                        ("kpis-al", 12),
                        ("g-al-ocupacao", 6),
                        ("g-nv-calendario", 6),
                        ("g-prod-turno", 6),
                        ("g-nv-indice", 6),
                        ("g-al-espera", 6),
                        ("g-al-espera-hora", 6),
                        ("g-nv-barbell", 6),
                        ("g-al-duracao-sitio", 6),
                        ("g-al-duracao", 6),
                        ("g-al-sessoes-trat", 6),
                        ("g-prod-inicios", 6),
                        ("g-prod-sitio", 6),
                    ),
                ),
                Aba(
                    "a-paciente",
                    "Paciente · Assistência",
                    "nav_jornada",
                    "O que aconteceu com este paciente, passo a passo?",
                    "Equipe assistencial",
                    (("jornada", 12),),
                ),
                Aba(
                    "a-referencia",
                    "Referência",
                    "nav_sobre",
                    "Como cada indicador é calculado, quem responde por ele e onde encontro cada resposta?",
                    "Todos",
                    (("fichas", 12), ("roteiro-atores", 12), ("sobre", 12)),
                ),
            ),
        ),
        Visao(
            "mensal",
            "Gestão mensal (PDCA)",
            "As abas seguem a reunião de resultados: como estamos, onde está o problema, por quê e o que fazer.",
            (
                Aba(
                    "m-como",
                    "1. Como estamos?",
                    "nav_kpis",
                    "Estamos dentro da meta neste mês? (Verificar)",
                    "Reunião mensal de resultados",
                    (
                        ("scorecard", 7),
                        ("desvios", 5),
                        ("g-sc-winloss", 12),
                        ("g-sc-ocupacao", 6),
                        ("g-sc-prazo", 6),
                        h("Resumo do período filtrado"),
                        *RESUMO,
                    ),
                ),
                Aba(
                    "m-onde",
                    "2. Onde está o problema?",
                    "nav_tendencia",
                    "Em que mês, tipo de fluxo, sítio, turno ou etapa o desvio aparece? (análise do fenômeno)",
                    "Reunião mensal de resultados",
                    (("investigacao-onde", 12), ONDE),
                ),
                Aba(
                    "m-porque",
                    "3. Por quê?",
                    "nav_processos",
                    "Quais causas explicam o desvio? (análise do processo)",
                    "Reunião mensal e equipe da etapa",
                    (("investigacao-porque", 12), ("espinha", 12), PORQUE, h("Casos individuais"), ("jornada", 12)),
                ),
                Aba(
                    "m-acao",
                    "4. O que fazer?",
                    "nav_eficacia",
                    "Quais ações vamos tomar, quem responde e até quando? (Planejar e executar)",
                    "Reunião mensal e responsáveis pelas ações",
                    (("plano-resumo", 12), ("plano-form", 5), ("plano-grid", 7)),
                ),
                Aba(
                    "m-guia",
                    "Guia e Sobre",
                    "nav_geral",
                    "Como conduzir a reunião com o painel, e como o painel foi feito?",
                    "Todos",
                    (("roteiro-mensal", 12), ("sobre", 12)),
                ),
            ),
        ),
    ]
}
VISAO_INICIAL = "valor"

# Gestão mensal: os gráficos de cada indicador em análise. "onde" estratifica o fenômeno; "porque" desce ao processo.
INVESTIGACAO: dict[str, dict[str, tuple]] = {
    "ocupacao_al": {
        "onde": (
            ("g-al-ocupacao", 12),
            ("g-nv-calendario", 6),
            ("g-prod-turno", 6),
            ("g-al-espera-hora", 6),
            ("g-nv-indice", 6),
        ),
        "porque": (
            ("kpis-al", 12),
            ("g-al-sessoes-trat", 6),
            ("g-prod-sitio", 6),
            ("g-al-duracao-sitio", 6),
            ("g-prod-inicios", 6),
        ),
    },
    "ocupacao_tc": {
        "onde": (
            ("serie-ocupacao_tomografo", 12),
            ("serie-tomografias", 6),
            ("g-nv-entradas", 6),
            ("g-prod-fluxo", 6),
            ("g-nv-waffle", 6),
        ),
        "porque": (
            ("kpis-planej", 12),
            ("g-am-funnel", 6),
            ("g-nv-wip", 6),
            ("g-nv-idade", 6),
            ("serie-planejamentos", 6),
        ),
    },
    "no_prazo": {
        "onde": (
            ("serie-no_prazo", 12),
            ("g-nv-lollipop", 6),
            ("g-nv-pareto", 6),
            ("g-nv-dotstrip", 6),
            ("g-at-heatmap", 6),
        ),
        "porque": (
            ("kpis-at", 12),
            ("g-at-barras", 6),
            ("g-at-box", 6),
            ("grid-at", 12),
            ("g-am-scatter-facetas", 6),
            ("g-at-tendencia", 6),
        ),
    },
    "lead_time": {
        "onde": (
            ("g-nv-controle", 12),
            ("g-nv-ridgeline", 6),
            ("g-nv-dotstrip", 6),
            ("g-nv-fluxo-valor", 6),
            ("g-nv-pareto", 6),
        ),
        "porque": (
            ("kpis-at", 12),
            ("g-at-barras", 6),
            ("g-at-box", 6),
            ("g-at-tendencia", 6),
            ("g-nv-idade", 6),
            ("grid-at", 12),
        ),
    },
    "pacientes_novos": {
        "onde": (
            ("g-prod-inicios", 12),
            ("g-prod-sitio", 6),
            ("g-prod-fluxo", 6),
            ("g-nv-waffle", 6),
            ("g-am-funnel", 6),
        ),
        "porque": (
            ("kpis-planej", 12),
            ("g-nv-entradas", 6),
            ("g-nv-wip", 6),
            ("serie-ate_tratamento", 6),
            ("g-nv-idade", 6),
        ),
    },
    "sessoes": {
        "onde": (
            ("g-prod-turno", 12),
            ("g-nv-indice", 6),
            ("g-nv-calendario", 6),
            ("g-al-sessoes-trat", 6),
            ("serie-sessoes_noite", 6),
        ),
        "porque": (
            ("kpis-al", 12),
            ("g-prod-sitio", 6),
            ("g-al-ocupacao", 6),
            ("g-prod-inicios", 6),
            ("serie-pacientes_atendidos", 6),
        ),
    },
    "duracao_sessao": {
        "onde": (
            ("g-al-duracao", 12),
            ("g-al-duracao-sitio", 6),
            ("g-nv-barbell", 6),
            ("g-al-espera-hora", 6),
            ("g-al-espera", 6),
        ),
        "porque": (
            ("kpis-al", 12),
            ("g-nv-calendario", 6),
            ("g-prod-turno", 6),
            ("serie-espera_checkin", 6),
            ("g-al-sessoes-trat", 6),
        ),
    },
}
KPI_INICIAL = "lead_time"
assert set(INVESTIGACAO) == set(SCORECARD)

# Filtros que valem em cada bloco (conforme `Filtros.aplicar`, data.py). Bloco não listado: todos os filtros.
FILTROS_BLOCO: dict[str, tuple[str, ...]] = {
    "jornada": JORNADA,
    **{b: PROCESSO for b in ("kpis-at", "g-at-barras", "g-at-box", "g-at-tendencia", "g-at-heatmap", "grid-at")},
    **{
        b: PROCESSO
        for b in (
            "g-nv-fluxo-valor",
            "g-nv-controle",
            "g-nv-pareto",
            "g-nv-dotstrip",
            "g-nv-lollipop",
            "g-am-scatter-facetas",
        )
    },
    **{
        b: NENHUM
        for b in (
            "sobre",
            "fichas",
            "roteiro-valor",
            "roteiro-atores",
            "roteiro-mensal",
            "espinha",
            "plano-resumo",
            "plano-form",
            "plano-grid",
            "investigacao-onde",
            "investigacao-porque",
            "cartoes-dados",
        )
    },
}

# Opções do menu (abaixo dos filtros) que valem para cada bloco.
OPCOES_BLOCO: dict[str, tuple[str, ...]] = {
    **{
        b: ("mes",)
        for b in (
            "scorecard",
            "g-sc-ocupacao",
            "g-sc-prazo",
            "g-sc-winloss",
            "cadeia",
            "desvios",
            "kpis-producao",
            "g-prod-inicios",
            "g-prod-turno",
            "g-prod-fluxo",
            "g-prod-sitio",
        )
    },
    **{
        f"cartoes-{g}": ("mes",) for g in ("entrada", "planejamento", "tratamento", "paciente", "processos", "recursos")
    },
    **{b: ("atividades",) for b in ("kpis-at", "g-at-barras", "g-at-box", "g-at-tendencia", "g-at-heatmap", "grid-at")},
    "jornada": ("jornada",),
    "investigacao-onde": ("pdca", "mes"),
    "investigacao-porque": ("pdca", "mes"),
    "espinha": ("pdca",),
    "plano-form": ("pdca",),
}
GRUPOS_OPCOES = ("mes", "atividades", "jornada", "pdca")
# Botão "Modo apresentação" no topo: nas abas com o scorecard ou a cadeia.
BLOCOS_APRESENTACAO = {"scorecard", "cadeia"}

# Blocos que são séries mensais do registro: serie-<id> → gráfico g-vg-<id>.
SERIES = [f"serie-{i}" for i in REGISTRO]


# ------------------------------------------------------------------ consultas sobre a especificação
def todas_as_abas() -> list[Aba]:
    return [a for v in VISOES.values() for a in v.abas]


ABA_POR_ID: dict[str, Aba] = {a.id: a for a in todas_as_abas()}
VISAO_DA_ABA: dict[str, str] = {a.id: v.id for v in VISOES.values() for a in v.abas}


def nome_cabecalho(aba: str, n: int) -> str:
    return f"h-{aba}-{n}"


def cabecalhos() -> dict[str, tuple[str, str]]:
    """Títulos de seção de todas as abas: nome do bloco → (título, nota)."""
    saida = {}
    for aba in todas_as_abas():
        for n, item in enumerate(aba.itens):
            if item[0] == "h":
                saida[nome_cabecalho(aba.id, n)] = (item[1], item[2])
    return saida


def blocos_da_aba(aba_id: str, kpi: str | None = None) -> list[tuple[str, int]]:
    """Blocos da aba, em ordem, com a largura (1 a 12 colunas). Os títulos de seção ocupam a linha toda."""
    aba = ABA_POR_ID.get(aba_id)
    if aba is None:
        return []
    kpi = kpi if kpi in INVESTIGACAO else KPI_INICIAL
    saida: list[tuple[str, int]] = []
    for n, item in enumerate(aba.itens):
        if item[0] == "h":
            saida.append((nome_cabecalho(aba.id, n), 12))
        elif item[0] == "kpi":
            saida.extend(INVESTIGACAO[kpi][item[1]])
        else:
            saida.append((item[0], item[1]))
    # um bloco só pode aparecer uma vez por tela: fica a primeira ocorrência
    vistos: set[str] = set()
    return [(b, s) for b, s in saida if not (b in vistos or vistos.add(b))]


def filtros_da_aba(aba_id: str, kpi: str | None = None) -> set[str]:
    validos: set[str] = set()
    for bloco, _ in blocos_da_aba(aba_id, kpi):
        if not bloco.startswith("h-"):
            validos |= set(FILTROS_BLOCO.get(bloco, TODOS))
    return validos


def opcoes_da_aba(aba_id: str, kpi: str | None = None) -> set[str]:
    opcoes = {o for bloco, _ in blocos_da_aba(aba_id, kpi) for o in OPCOES_BLOCO.get(bloco, ())}
    # Um só seletor de unidade por tela, para o menu caber sem rolagem: o das atividades vale também para a leitura.
    if "atividades" in opcoes:
        opcoes.discard("jornada")
    return opcoes


def aba_inicial(visao: str) -> str:
    return VISOES.get(visao, VISOES[VISAO_INICIAL]).abas[0].id


def _fixos(aba_id: str) -> set[str]:
    """Blocos da aba que não dependem do indicador em análise."""
    aba = ABA_POR_ID[aba_id]
    return {item[0] for item in aba.itens if item[0] not in ("h", "kpi")}


def localizar(
    visao: str, bloco: str, atual: str | None = None, kpi: str | None = None
) -> tuple[str | None, str | None]:
    """Aba da visão onde o bloco aparece e, se for preciso trocar, o indicador em análise que o mostra.

    Ordem: a aba atual (se já mostra o bloco), a primeira aba que o tem fixo, a que o mostra com o indicador atual e,
    por fim, a primeira combinação aba × indicador que o mostra. `bloco` também pode ser o id de uma aba."""
    v = VISOES.get(visao)
    if v is None:
        return None, None
    ids = [a.id for a in v.abas]
    if bloco in ids:
        return bloco, None
    if atual in ids and bloco in dict(blocos_da_aba(atual, kpi)):
        return atual, None
    for aba in ids:
        if bloco in _fixos(aba):
            return aba, None
    if kpi in INVESTIGACAO:
        for aba in ids:
            if bloco in dict(blocos_da_aba(aba, kpi)):
                return aba, None
    for k in INVESTIGACAO:
        for aba in ids:
            if bloco in dict(blocos_da_aba(aba, k)):
                return aba, k
    return None, None
