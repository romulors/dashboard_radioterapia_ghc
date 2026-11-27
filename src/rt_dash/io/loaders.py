"""Leitura dos relatórios do Aria exportados em Excel.

Os relatórios têm um bloco de título antes do cabeçalho e linhas de totais no fim
(Máx, Média, DEV STD). O cabeçalho é a linha cuja célula vale "#".

Formatos aceitos:
- Tarefas, relatório detalhado ("Tarefas RT Anonimizado - 2026"): uma linha por tarefa, com categoria,
  status, início e término.
- Tarefas, relatório padrão ("Tarefas concluídas e data de vencimento - 2025/2026"): agrupado por
  atividade (linha "Nome da atividade : X" antes de cada grupo, com o cabeçalho repetido), só tarefas
  concluídas, sem início, categoria e status. A categoria vem de `config/categorias_atividades.csv`.
- Consultas no acelerador ("Consultas AL Anonimizado" e "Tempo de aguardo de RT com duração tratamento"):
  mesmas colunas, em posições diferentes.

Várias planilhas da mesma fonte (por exemplo 2025 e 2026) são lidas e unidas sem duplicar linhas. Uma
planilha antiga mais detalhada pode servir de complemento (ver `combinar_tarefas` e `combinar_consultas`).
Nomes de pacientes e médicos nunca são lidos para o DataFrame.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path

import pandas as pd

from rt_dash.io.schemas import (
    CONSULTAS_COLUNAS,
    CONSULTAS_DATAS,
    TAREFAS_COLUNAS,
    TAREFAS_CONCLUIDAS_COLUNAS,
    TAREFAS_CONCLUIDAS_DATAS,
    TAREFAS_DATAS,
    SchemaError,
    normalizar,
)

_GRUPO_ATIVIDADE = re.compile(r"^\s*Nome da atividade\s*:\s*(.+?)\s*$", re.IGNORECASE)
COLUNA_GRUPO = "Nome da Atividade"
# Colunas das tarefas depois da carga, em qualquer formato.
COLUNAS_TAREFAS = (
    "linha",
    "paciente_id",
    "atividade",
    "categoria",
    "status",
    "usuario",
    "vencimento",
    "inicio",
    "termino",
    "inicio_registrado",
)


def ler_relatorio_aria(caminho: Path | str, aba: int | str = 1) -> pd.DataFrame:
    """Lê a aba de dados de um relatório do Aria, com o cabeçalho real e colunas sem espaços.

    Em relatórios agrupados por atividade, acrescenta a coluna "Nome da Atividade" com o título do grupo.
    """
    bruto = pd.read_excel(caminho, sheet_name=aba, header=None)
    eh_cabecalho = bruto.apply(lambda r: r.astype(str).str.strip().eq("#").any(), axis=1)
    linhas_cabecalho = bruto.index[eh_cabecalho]
    if len(linhas_cabecalho) == 0:
        raise SchemaError(f"{caminho}: cabeçalho com a coluna '#' não encontrado")
    i = linhas_cabecalho[0]
    cabecalho = bruto.iloc[i].map(lambda v: str(v).strip() if pd.notna(v) else None)
    grupo = bruto.iloc[:, 0].map(
        lambda v: m.group(1) if isinstance(v, str) and (m := _GRUPO_ATIVIDADE.match(v)) else None
    )
    dados = bruto.copy()
    dados.columns = cabecalho
    dados = dados.loc[:, [c is not None for c in dados.columns]]
    if grupo.notna().any() and COLUNA_GRUPO not in dados.columns:
        dados[COLUNA_GRUPO] = grupo.ffill()
    return dados.iloc[i + 1 :].reset_index(drop=True)


def carregar_categorias(caminho: Path | str | None) -> dict[str, str]:
    """Catálogo atividade -> categoria do Aria (linhas iniciadas por # são comentários)."""
    if caminho is None or not Path(caminho).exists():
        return {}
    cat = pd.read_csv(caminho, comment="#", dtype=str, encoding="utf-8")
    return dict(zip(cat["atividade"].str.strip(), cat["categoria"].str.strip(), strict=False))


def carregar_tarefas(caminho: Path | str, categorias: dict[str, str] | None = None) -> pd.DataFrame:
    """Lê uma planilha de tarefas em qualquer dos dois formatos e devolve as colunas de COLUNAS_TAREFAS."""
    bruto = ler_relatorio_aria(caminho)
    if "Hora de Inicio" in bruto.columns:
        df = normalizar(bruto, TAREFAS_COLUNAS, TAREFAS_DATAS, "Tarefas RT")
        df["inicio_registrado"] = df["inicio"].notna()
    elif "Data de conclusão" in bruto.columns:
        df = normalizar(bruto, TAREFAS_CONCLUIDAS_COLUNAS, TAREFAS_CONCLUIDAS_DATAS, "Tarefas concluídas")
        df["status"] = pd.Series("Concluído", index=df.index, dtype="string")
        # Sem hora de início: a tarefa é tratada como instantânea no término (duração desconhecida).
        df["inicio"] = df["termino"]
        df["inicio_registrado"] = False
        df["categoria"] = pd.Series(pd.NA, index=df.index, dtype="string")
    else:
        # Mensagem de erro do formato detalhado (o mais completo).
        normalizar(bruto, TAREFAS_COLUNAS, TAREFAS_DATAS, "Tarefas RT")
        raise SchemaError(f"{caminho}: formato de tarefas não reconhecido")
    df = _completar_categorias(df, categorias or {})
    return df[list(COLUNAS_TAREFAS)]


def _completar_categorias(df: pd.DataFrame, categorias: dict[str, str]) -> pd.DataFrame:
    if not categorias:
        return df
    faltando = df["categoria"].isna()
    df.loc[faltando, "categoria"] = df.loc[faltando, "atividade"].map(categorias)
    df["categoria"] = df["categoria"].astype("string")
    return df


def carregar_consultas(caminho: Path | str) -> pd.DataFrame:
    df = normalizar(ler_relatorio_aria(caminho), CONSULTAS_COLUNAS, CONSULTAS_DATAS, "Consultas AL")
    df["duracao_min"] = pd.to_numeric(df["duracao_min"], errors="coerce")
    return df


def _lista(caminhos: Path | str | Iterable[Path | str] | None) -> list[Path]:
    if caminhos is None:
        return []
    if isinstance(caminhos, (str, Path)):
        return [Path(caminhos)]
    return [Path(c) for c in caminhos]


_CHAVE_TAREFA = ["paciente_id", "atividade", "termino"]


def combinar_tarefas(
    arquivos: Path | str | Iterable[Path | str],
    complemento: Path | str | Iterable[Path | str] | None = None,
    categorias: dict[str, str] | None = None,
) -> pd.DataFrame:
    """Une as planilhas de tarefas (ex.: 2025 + 2026) e, se houver, completa com a exportação detalhada.

    O complemento (formato detalhado) traz início, categoria e status das tarefas que ele cobre; casa com as
    planilhas principais por paciente + atividade + término (o mesmo registro do Aria). As tarefas que só
    existem no complemento (canceladas, abertas, em andamento) são acrescentadas.
    """
    partes = [carregar_tarefas(p, categorias) for p in _lista(arquivos)]
    if not partes:
        raise SchemaError("Nenhuma planilha de tarefas configurada")
    base = pd.concat(partes, ignore_index=True)
    base = base.drop_duplicates(_CHAVE_TAREFA, keep="last")

    extras = [carregar_tarefas(p, categorias) for p in _lista(complemento) if p.exists()]
    if extras:
        detalhe = pd.concat(extras, ignore_index=True).drop_duplicates(
            ["paciente_id", "atividade", "status", "termino", "vencimento"]
        )
        concluidas = detalhe[detalhe["status"].eq("Concluído") & detalhe["termino"].notna()]
        concluidas = concluidas.drop_duplicates(_CHAVE_TAREFA)
        info = concluidas.set_index(_CHAVE_TAREFA)[["inicio", "categoria", "inicio_registrado"]]
        chave = pd.MultiIndex.from_frame(base[_CHAVE_TAREFA])
        casou = chave.isin(info.index)
        achados = info.reindex(chave[casou])
        base.loc[casou, "inicio"] = achados["inicio"].to_numpy()
        base.loc[casou, "inicio_registrado"] = achados["inicio_registrado"].to_numpy()
        base.loc[casou, "categoria"] = base.loc[casou, "categoria"].fillna(
            pd.Series(achados["categoria"].to_numpy(), index=base.index[casou])
        )
        so_no_complemento = ~pd.MultiIndex.from_frame(concluidas[_CHAVE_TAREFA]).isin(chave)
        base = pd.concat([base, concluidas[so_no_complemento], detalhe[~detalhe["status"].eq("Concluído")]])

    base["inicio_registrado"] = base["inicio_registrado"].astype(bool)
    base = base.sort_values(["paciente_id", "termino", "vencimento"], kind="stable", na_position="last")
    base["linha"] = range(1, len(base) + 1)
    return base[list(COLUNAS_TAREFAS)].reset_index(drop=True)


_CHAVE_CONSULTA = ["paciente_id", "agendado", "atividade_base"]


def combinar_consultas(
    arquivos: Path | str | Iterable[Path | str],
    complemento: Path | str | Iterable[Path | str] | None = None,
) -> pd.DataFrame:
    """Une as planilhas do acelerador e, se houver, acrescenta os agendamentos que só o complemento tem.

    O relatório "Tempo de aguardo de RT com duração tratamento" traz só as sessões por sítio; a exportação
    "Todas Atividades no AL" também tem Início/Alta do Tratamento, internados e CQ. Um mesmo agendamento
    (paciente + horário + atividade sem o prefixo "Internado - ") fica uma vez só, preferindo o complemento,
    que mantém o prefixo de internado.
    """
    partes = [carregar_consultas(p) for p in _lista(arquivos)]
    if not partes:
        raise SchemaError("Nenhuma planilha de consultas configurada")
    extras = [carregar_consultas(p) for p in _lista(complemento) if p.exists()]
    todas = pd.concat([*extras, *partes], ignore_index=True)
    todas["atividade_base"] = todas["atividade"].str.removeprefix("Internado - ")
    todas = todas.drop_duplicates(_CHAVE_CONSULTA, keep="first").drop(columns="atividade_base")
    todas = todas.sort_values(["paciente_id", "agendado"], kind="stable", na_position="last")
    todas["linha"] = range(1, len(todas) + 1)
    return todas.reset_index(drop=True)
