"""Leitura e gravação do plano de ação (visão Gestão mensal) num CSV local, fora das planilhas do Aria."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from rt_dash.metrics.gestao import COLUNAS_PLANO, normalizar_plano, plano_vazio


def ler_plano(caminho: Path) -> pd.DataFrame:
    """Plano de ação salvo; vazio se o arquivo ainda não existe ou não pode ser lido."""
    if not caminho.exists():
        return plano_vazio()
    try:
        return normalizar_plano(pd.read_csv(caminho, dtype=str, keep_default_na=False, encoding="utf-8-sig"))
    except (OSError, ValueError, pd.errors.ParserError):
        return plano_vazio()


def salvar_plano(plano: pd.DataFrame, caminho: Path) -> None:
    """Grava o plano (UTF-8 com BOM, abre direto no Excel); grava num temporário e troca, para não corromper."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_suffix(".tmp")
    normalizar_plano(plano)[COLUNAS_PLANO].to_csv(temporario, index=False, encoding="utf-8-sig")
    temporario.replace(caminho)
