"""Carga sob demanda: primeiro a tela aberta, depois (em segundo plano) as outras.

Antes, o painel clássico calculava e desenhava os gráficos de todas as abas na abertura e a cada filtro, mesmo os
ocultos (85 gráficos). Aqui ficam as três peças que mudam isso:

- `CacheSaidas`: guarda o resultado de cada callback pela combinação de entradas (filtros, seleção, opções). Voltar a
  uma tela já vista, ou desfazer um filtro, não recalcula nada.
- `PreCarga`: depois que a tela aberta termina, calcula em segundo plano as outras telas com os mesmos filtros e
  guarda no cache. Ela cede a vez sempre que um callback da tela aberta está rodando.
- `CargaSobDemanda.callback`: substitui `@app.callback` nos callbacks pesados do painel clássico. Cada um ganha um
  "porteiro" (um dcc.Store) que o navegador só muda quando algum bloco do callback está na tela aberta
  (`plano-tela`); as entradas originais viram State. Assim, abas ocultas não geram pedidos ao servidor, e o callback
  só redesenha se as entradas mudaram desde o último desenho naquele navegador (`carga-feito`).

As telas de indicadores (/telas/) usam `CacheSaidas` e `PreCarga` diretamente (ver `app/telas/app.py`).
"""

from __future__ import annotations

import hashlib
import json
import logging
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Iterable
from typing import Any

from dash import Dash, Input, Output, Patch, State, dcc, no_update
from dash.exceptions import PreventUpdate

LOG = logging.getLogger(__name__)


def chave_de(nome: str, valores: Iterable[Any]) -> str:
    texto = json.dumps([nome, *valores], default=str, sort_keys=True, ensure_ascii=False)
    return hashlib.blake2b(texto.encode(), digest_size=12).hexdigest()


class CacheSaidas:
    """LRU simples e seguro entre threads para resultados de callbacks."""

    def __init__(self, maximo: int = 512) -> None:
        self.maximo, self._itens, self._trava = maximo, OrderedDict(), threading.Lock()

    def __contains__(self, chave: str) -> bool:
        with self._trava:
            return chave in self._itens

    def obter(self, chave: str) -> Any:
        with self._trava:
            if chave not in self._itens:
                return None
            self._itens.move_to_end(chave)
            return self._itens[chave]

    def guardar(self, chave: str, valor: Any) -> None:
        with self._trava:
            self._itens[chave] = valor
            self._itens.move_to_end(chave)
            while len(self._itens) > self.maximo:
                self._itens.popitem(last=False)

    def limpar(self) -> None:
        with self._trava:
            self._itens.clear()


class PreCarga:
    """Fila de cálculos em segundo plano que só avança quando a tela aberta está quieta.

    `agendar` troca a fila inteira: uma pré-carga antiga (de filtros que já mudaram) é abandonada."""

    def __init__(self, espera_inicial: float = 0.4, quieto: float = 0.25) -> None:
        self.espera_inicial, self.quieto = espera_inicial, quieto
        self._geracao, self._ativos, self._ultimo_fim = 0, 0, 0.0
        self._trava = threading.Lock()

    # ---- marcação da tela aberta
    def inicio_visivel(self) -> None:
        with self._trava:
            self._ativos += 1

    def fim_visivel(self) -> None:
        with self._trava:
            self._ativos -= 1
            self._ultimo_fim = time.monotonic()

    def _ocupado(self) -> bool:
        with self._trava:
            return self._ativos > 0 or time.monotonic() - self._ultimo_fim < self.quieto

    # ---- fila
    def agendar(self, tarefas: list[Callable[[], None]]) -> None:
        with self._trava:
            self._geracao += 1
            geracao = self._geracao
        if tarefas:
            threading.Thread(target=self._rodar, args=(geracao, tarefas), daemon=True, name="rt-precarga").start()

    def _rodar(self, geracao: int, tarefas: list[Callable[[], None]]) -> None:
        time.sleep(self.espera_inicial)
        for tarefa in tarefas:
            while self._ocupado():
                if geracao != self._geracao:
                    return
                time.sleep(0.05)
            if geracao != self._geracao:
                return
            try:
                tarefa()
            except Exception:  # pré-carga é oportunista: se falhar, a tela calcula quando for aberta
                LOG.debug("pré-carga falhou", exc_info=True)

    def calcular_visivel(self, funcao: Callable[[], Any]) -> Any:
        """Roda um cálculo da tela aberta marcando-o, para a pré-carga esperar."""
        self.inicio_visivel()
        try:
            return funcao()
        finally:
            self.fim_visivel()


def _ids_por_bloco(grade) -> dict[str, set[str]]:
    """id de componente → nomes dos blocos (`bl-<nome>`) que o contêm. Ids de padrão (dicionários) entram pela chave
    "type", para que uma saída com ALL seja ligada a todos os blocos onde aquele tipo aparece."""
    mapa: dict[str, set[str]] = {}

    def andar(no, bloco: str) -> None:
        if isinstance(no, (list, tuple)):
            for x in no:
                andar(x, bloco)
            return
        if not hasattr(no, "to_plotly_json"):
            return
        cid = getattr(no, "id", None)
        if isinstance(cid, dict) and "type" in cid:
            cid = f"type:{cid['type']}"
        if isinstance(cid, str):
            mapa.setdefault(cid, set()).add(bloco)
        andar(getattr(no, "children", None), bloco)

    for filho in grade.children:
        andar(filho, filho.id[3:])
    return mapa


class CargaSobDemanda:
    """Registro dos callbacks pesados do painel clássico (ver o docstring do módulo)."""

    def __init__(self, app: Dash, grade, plano_id: str = "plano-tela", feito_id: str = "carga-feito") -> None:
        self.app, self.plano_id, self.feito_id = app, plano_id, feito_id
        self.bloco_de = _ids_por_bloco(grade)
        self.cache = CacheSaidas()
        self.precarga = PreCarga()
        self._registros: list[dict] = []

    # ------------------------------------------------------------------ decorador
    def callback(self, *dependencias, blocos: Iterable[str] | None = None, precarregar: bool = True):
        estrutura = [d for d in dependencias if isinstance(d, (Output, list))]
        entradas = [d for d in dependencias if isinstance(d, Input)]
        estados = [d for d in dependencias if isinstance(d, State)]
        saidas = [o for d in estrutura for o in (d if isinstance(d, list) else [d])]
        if blocos is None:
            blocos = set()
            for o in saidas:
                cid = o.component_id
                cid = f"type:{cid.get('type')}" if isinstance(cid, dict) else cid
                blocos |= self.bloco_de.get(cid, set())
        blocos = set(blocos)
        n_saidas = len(saidas)

        def achatar(resultado) -> list:
            if len(estrutura) == 1:
                return list(resultado) if isinstance(estrutura[0], list) else [resultado]
            if len(resultado) == n_saidas:
                return list(resultado)  # já veio achatado (o Dash aceita as duas formas)
            planos = []
            for item, valor in zip(estrutura, resultado, strict=True):
                planos.extend(valor if isinstance(item, list) else [valor])
            return planos

        def decorar(funcao: Callable):
            nome = f"{funcao.__module__}.{funcao.__qualname__}"

            def calcular(valores: list) -> list:
                chave = chave_de(nome, valores)
                guardado = self.cache.obter(chave)
                if guardado is None:
                    guardado = achatar(funcao(*valores))
                    self.cache.guardar(chave, guardado)
                return guardado

            self._registros.append(
                {
                    "nome": nome,
                    "deps": entradas + estados,
                    "blocos": blocos,
                    "calcular": calcular,
                    "precarregar": precarregar,
                }
            )

            # Com blocos, o callback é disparado pelo "porteiro" (um store por callback, que o navegador só muda
            # quando um bloco dele está na tela aberta). As entradas originais viram State: mudar um filtro com a aba
            # oculta não gera pedido nenhum ao servidor.
            porteiro = f"carga-vez-{len(self._registros) - 1}" if blocos else None

            def envoltorio(*args):
                valores, plano, feito = list(args[1:-2]) if porteiro else list(args[:-2]), args[-2], args[-1] or {}
                fundo = porteiro and isinstance(args[0], dict) and args[0].get("fundo")
                if blocos and not fundo and (plano is None or not blocos & {item["b"] for item in plano}):
                    raise PreventUpdate  # nenhum bloco deste callback está na tela aberta
                marca = chave_de(nome, valores)
                if feito.get(nome) == marca:
                    raise PreventUpdate  # já desenhado neste navegador com estas entradas
                resultado = self.precarga.calcular_visivel(lambda: calcular(valores))
                p = Patch()
                p[nome] = marca
                return [*resultado, p]

            if porteiro:
                gatilhos = [Input(porteiro, "data"), *[State(d.component_id, d.component_property) for d in entradas]]
                self._registros[-1]["porteiro"] = porteiro
            else:
                gatilhos = list(entradas)
            self.app.callback(
                *saidas,
                Output(self.feito_id, "data", allow_duplicate=True),
                *gatilhos,
                *estados,
                State(self.plano_id, "data"),
                State(self.feito_id, "data"),
                prevent_initial_call=True if porteiro else "initial_duplicate",
            )(envoltorio)
            return funcao

        return decorar

    # ------------------------------------------------------------------ pré-carga
    @staticmethod
    def _uniao(listas: Iterable[list]) -> list:
        vistos, deps = set(), []
        for lista in listas:
            for d in lista:
                if (d.component_id, d.component_property) not in vistos:
                    vistos.add((d.component_id, d.component_property))
                    deps.append(d)
        return deps

    def finalizar(self, layout, saida_id: str = "carga-precarga") -> None:
        """Depois de registrar todos os callbacks: cria os porteiros e o callback de pré-carga."""
        com_porteiro = [r for r in self._registros if r.get("porteiro")]
        layout.children = [*layout.children, *[dcc.Store(id=r["porteiro"]) for r in com_porteiro]]
        if com_porteiro:
            deps = self._uniao(r["deps"] for r in com_porteiro)
            pos = {(d.component_id, d.component_property): i for i, d in enumerate(deps)}
            config = json.dumps(
                [
                    {
                        "id": r["porteiro"],
                        "blocos": sorted(r["blocos"]),
                        "deps": [pos[(d.component_id, d.component_property)] for d in r["deps"]],
                    }
                    for r in com_porteiro
                ],
                ensure_ascii=False,
            )
            # A lógica fica em assets/carga.js: libera os callbacks da aba aberta cujas entradas mudaram e põe os das
            # abas ocultas na fila do desenho em segundo plano.
            self.app.clientside_callback(
                f"""function (plano) {{
                    var valores = Array.prototype.slice.call(arguments, 1);
                    return window.rtCarga.porteiro({config}, plano, valores);
                }}""",
                [Output(r["porteiro"], "data") for r in com_porteiro],
                Input(self.plano_id, "data"),
                *[Input(d.component_id, d.component_property) for d in deps],
            )
        self._registrar_precarga(saida_id)

    def _registrar_precarga(self, saida_id: str) -> None:
        """Um callback que, a cada mudança de tela ou de entradas, agenda o cálculo das telas ocultas."""
        candidatos = [r for r in self._registros if r["precarregar"]]
        deps = self._uniao(r["deps"] for r in candidatos)
        indice = {(d.component_id, d.component_property): i for i, d in enumerate(deps)}

        @self.app.callback(
            Output(saida_id, "data"),
            Input(self.plano_id, "data"),
            *[Input(d.component_id, d.component_property) for d in deps],
        )
        def precarregar(plano, *valores):
            if plano is None:
                raise PreventUpdate
            visiveis = {item["b"] for item in plano}
            tarefas = []
            for r in candidatos:
                if r["blocos"] and r["blocos"] & visiveis:
                    continue  # a tela aberta já calcula este
                args = [valores[indice[(d.component_id, d.component_property)]] for d in r["deps"]]
                tarefas.append(lambda r=r, args=args: r["calcular"](args))
            self.precarga.agendar(tarefas)
            return no_update
