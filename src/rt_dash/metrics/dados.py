"""Dados das planilhas do Aria em forma de tabela, para as telas "Dados" (rota /telas/).

Duas tabelas, uma por relatório do Aria (os anos 2025 e 2026 já unidos no ETL):
- `tabela_tarefas`: "Tarefas concluídas e data de vencimento", uma linha por tarefa;
- `tabela_sessoes`: "Tempo de aguardo de RT com duração tratamento", uma linha por agendamento no acelerador.

As colunas levam os nomes das planilhas, mais algumas derivadas pelo ETL (etapa, tipo de fluxo, sítio, turno...).
Nome do paciente e do oncologista **não** existem aqui: o ETL nunca lê essas colunas.

A grade mostra uma página por vez (modelo "infinite" do AG Grid): `pagina` aplica filtros e ordenação do pedido
da grade e devolve só as linhas da página, para a tela não transferir dezenas de milhares de linhas.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from rt_dash.data import Dataset


@dataclass(frozen=True)
class Coluna:
    campo: str  # nome da coluna no DataFrame da tabela
    titulo: str  # cabeçalho mostrado (nome da planilha do Aria quando existe)
    tipo: str  # texto | numero | data
    largura: int = 120
    derivada: bool = False  # calculada pelo ETL (não está na planilha)


COLUNAS_TAREFAS: tuple[Coluna, ...] = (
    Coluna("paciente_id", "ID do paciente", "texto", 110),
    Coluna("atividade", "Nome da Atividade", "texto", 250),
    Coluna("usuario", "Concluído por", "texto", 115),
    Coluna("vencimento", "Data de validade", "data", 140),
    Coluna("termino", "Data de conclusão", "data", 140),
    Coluna("atraso_dias", "Atraso (dias)", "numero", 105, True),
    Coluna("no_prazo", "No prazo", "texto", 90, True),
    Coluna("etapa", "Etapa", "texto", 125, True),
    Coluna("tipo_fluxo", "Tipo de fluxo", "texto", 115, True),
    Coluna("status", "Status", "texto", 105, True),
    Coluna("inicio", "Hora de início", "data", 140, True),
)

COLUNAS_SESSOES: tuple[Coluna, ...] = (
    Coluna("paciente_id", "ID do paciente", "texto", 110),
    Coluna("atividade", "Atividade", "texto", 220),
    Coluna("agendado", "Horário do agendamento (SC)", "data", 150),
    Coluna("checkin", "Horário do check in (CK)", "data", 150),
    Coluna("inicio", "Hora de início (ST)", "data", 150),
    Coluna("termino", "Hora de término (ET)", "data", 150),
    Coluna("duracao_min", "Duração (AD), min", "numero", 110),
    Coluna("espera_min", "Aguardo após check in (min)", "numero", 125, True),
    Coluna("tipo", "Tipo", "texto", 110, True),
    Coluna("sitio", "Sítio", "texto", 160, True),
    Coluna("turno", "Turno", "texto", 80, True),
    Coluna("internado", "Internado", "texto", 90, True),
)


def tabela_tarefas(ds: Dataset) -> pd.DataFrame:
    """Uma linha por tarefa, mais recente primeiro, com atraso em dias (conclusão − validade)."""
    t = ds.tarefas
    atraso = (t["termino"] - t["vencimento"]).dt.total_seconds() / 86400
    out = pd.DataFrame(
        {
            "paciente_id": t["paciente_id"].astype(str),
            "atividade": t["atividade"],
            "usuario": t["usuario"],
            "vencimento": t["vencimento"],
            "termino": t["termino"],
            "atraso_dias": atraso.round(1),
            "no_prazo": pd.Series(pd.NA, index=t.index, dtype="string")
            .mask(atraso <= 0, "Sim")
            .mask(atraso > 0, "Não"),
            "etapa": t["etapa"],
            "tipo_fluxo": t["tipo_fluxo_atividade"],
            "status": t["status"],
            # Sem hora de início registrada o ETL copia o término; aqui fica em branco para não enganar.
            "inicio": t["inicio"].where(t["inicio_registrado"]) if "inicio_registrado" in t else t["inicio"],
        }
    )
    return out.sort_values("termino", ascending=False, na_position="last").reset_index(drop=True)


def tabela_sessoes(ds: Dataset) -> pd.DataFrame:
    """Uma linha por agendamento no acelerador, mais recente primeiro."""
    s = ds.sessoes
    out = pd.DataFrame(
        {
            "paciente_id": s["paciente_id"].astype(str),
            "atividade": s["atividade"],
            "agendado": s["agendado"],
            "checkin": s["checkin"],
            "inicio": s["inicio"],
            "termino": s["termino"],
            "duracao_min": pd.to_numeric(s["duracao_min"], errors="coerce"),
            "espera_min": pd.to_numeric(s["espera_checkin_min"], errors="coerce").round(0),
            "tipo": s["tipo_agendamento"],
            "sitio": s["sitio"],
            "turno": s["turno"],
            "internado": s["internado"].map({True: "Sim", False: "Não"}),
        }
    )
    return out.sort_values("agendado", ascending=False, na_position="last").reset_index(drop=True)


@dataclass(frozen=True)
class Resumo:
    linhas: int
    pacientes: int
    inicio: pd.Timestamp | None
    fim: pd.Timestamp | None


def resumo(df: pd.DataFrame, coluna_data: str) -> Resumo:
    datas = df[coluna_data].dropna()
    return Resumo(
        len(df),
        int(df["paciente_id"].nunique()),
        datas.min() if not datas.empty else None,
        datas.max() if not datas.empty else None,
    )


# ---------------------------------------------------------------- página da grade (filtro + ordenação)
def _condicao(serie: pd.Series, f: dict, tipo: str) -> pd.Series:
    """Uma condição do filtro do AG Grid (agTextColumnFilter, agNumberColumnFilter, agDateColumnFilter)."""
    op = f.get("type", "contains")
    if op == "blank":
        return serie.isna() | (serie.astype("string").str.strip() == "")
    if op == "notBlank":
        return serie.notna() & (serie.astype("string").str.strip() != "")
    if tipo == "texto":
        alvo = str(f.get("filter") or "").lower()
        s = serie.astype("string").str.lower().fillna("")
        mapa = {
            "contains": lambda: s.str.contains(alvo, regex=False),
            "notContains": lambda: ~s.str.contains(alvo, regex=False),
            "equals": lambda: s == alvo,
            "notEqual": lambda: s != alvo,
            "startsWith": lambda: s.str.startswith(alvo),
            "endsWith": lambda: s.str.endswith(alvo),
        }
        return mapa.get(op, mapa["contains"])()
    if tipo == "numero":
        a, b = f.get("filter"), f.get("filterTo")
    else:
        a = pd.to_datetime(f.get("dateFrom"), errors="coerce")
        b = pd.to_datetime(f.get("dateTo"), errors="coerce")
        # O filtro de data compara dias: "igual a 05/11" vale para o dia inteiro.
        serie = serie.dt.normalize()
    if a is None or (not isinstance(a, (int, float)) and pd.isna(a)):
        return pd.Series(True, index=serie.index)
    mapa = {
        "equals": lambda: serie == a,
        "notEqual": lambda: serie != a,
        "lessThan": lambda: serie < a,
        "lessThanOrEqual": lambda: serie <= a,
        "greaterThan": lambda: serie > a,
        "greaterThanOrEqual": lambda: serie >= a,
        "inRange": lambda: (serie >= a) & (serie <= (b if b is not None else a)),
    }
    return mapa.get(op, mapa["equals"])().fillna(False).astype(bool)


def filtrar(df: pd.DataFrame, modelo: dict | None, colunas: tuple[Coluna, ...]) -> pd.DataFrame:
    tipos = {c.campo: c.tipo for c in colunas}
    mascara = pd.Series(True, index=df.index)
    for campo, f in (modelo or {}).items():
        if campo not in tipos:
            continue
        if "conditions" in f:  # duas condições ligadas por E/OU
            partes = [_condicao(df[campo], c, tipos[campo]) for c in f["conditions"]]
            m = partes[0]
            for p in partes[1:]:
                m = (m | p) if f.get("operator") == "OR" else (m & p)
        else:
            m = _condicao(df[campo], f, tipos[campo])
        mascara &= m
    return df[mascara]


def ordenar(df: pd.DataFrame, modelo: list[dict] | None) -> pd.DataFrame:
    modelo = [m for m in (modelo or []) if m.get("colId") in df.columns]
    if not modelo:
        return df
    return df.sort_values(
        [m["colId"] for m in modelo],
        ascending=[m.get("sort") != "desc" for m in modelo],
        na_position="last",
        kind="stable",
    )


def para_linhas(df: pd.DataFrame, colunas: tuple[Coluna, ...]) -> list[dict]:
    """Linhas prontas para a grade: datas como texto dd/mm/aaaa hh:mm, vazios como None."""
    out = {}
    for c in colunas:
        s = df[c.campo]
        if c.tipo == "data":
            out[c.campo] = s.dt.strftime("%d/%m/%Y %H:%M").astype(object).where(s.notna(), None)
        elif c.tipo == "numero":
            out[c.campo] = s.astype(float).astype(object).where(s.notna(), None)
        else:
            out[c.campo] = s.astype(object).where(s.notna(), None)
    return pd.DataFrame(out, index=df.index).to_dict("records")


def pagina(df: pd.DataFrame, pedido: dict | None, colunas: tuple[Coluna, ...]) -> dict:
    """Responde a um pedido do AG Grid (startRow, endRow, filterModel, sortModel) com as linhas e o total."""
    pedido = pedido or {}
    sel = ordenar(filtrar(df, pedido.get("filterModel"), colunas), pedido.get("sortModel"))
    ini = int(pedido.get("startRow") or 0)
    fim = int(pedido.get("endRow") or ini + 100)
    return {"rowData": para_linhas(sel.iloc[ini:fim], colunas), "rowCount": len(sel)}
