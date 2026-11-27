"""Mede o tempo de carregamento do dashboard num navegador de verdade (Chromium via Playwright).

Uso (com o dashboard já rodando em outro terminal, `python -m rt_dash.app`):

    pip install playwright && python -m playwright install chromium   # uma vez
    python tests/perf/medir_carga.py                  # painel clássico (/) e telas (/telas/)
    python tests/perf/medir_carga.py --cpu-lento 4    # simula um computador 4x mais lento
    python tests/perf/medir_carga.py --json saida.json

O que mede:
- carga: da navegação até a primeira tela ficar pronta (sem pedidos ao servidor e sem tarefas longas no navegador);
- outras abas (painel clássico): até o navegador terminar de desenhar, em segundo plano, as abas ocultas;
- troca de aba/tela: do clique até a tela ficar pronta de novo;
- filtro: tempo para o painel clássico se atualizar depois de mudar o filtro "Atendimento".

Metas (orçamento) em ORCAMENTO_MS; a saída marca ✓/✕ para cada medida. Não roda no pytest: depende do servidor e de um
navegador instalado.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time

from playwright.sync_api import Page, sync_playwright

ORCAMENTO_MS = {"carga": 2500, "troca": 800, "filtro": 1500}

OBSERVADOR = """
window.__rtLongas = []; window.__rtFimLonga = 0;
new PerformanceObserver(function (l) {
  l.getEntries().forEach(function (e) { window.__rtLongas.push(e.duration); window.__rtFimLonga = performance.now(); });
}).observe({ type: "longtask", buffered: true });
"""


class Monitor:
    """Acompanha os pedidos de callback do Dash e as tarefas longas do navegador."""

    def __init__(self, page: Page) -> None:
        self.page, self.pendentes, self.ultimo, self.pedidos = page, 0, time.monotonic(), 0
        page.on("request", self._inicio)
        page.on("requestfinished", self._fim)
        page.on("requestfailed", self._fim)

    def _e_callback(self, req) -> bool:
        return "_dash-update-component" in req.url

    def _inicio(self, req) -> None:
        if self._e_callback(req):
            self.pendentes += 1
            self.pedidos += 1
            self.ultimo = time.monotonic()

    def _fim(self, req) -> None:
        if self._e_callback(req):
            self.pendentes -= 1
            self.ultimo = time.monotonic()

    def esperar_ocioso(self, inicio: float, quieto: float = 0.6, limite: float = 180) -> float:
        """Espera o painel ficar quieto; devolve, em ms, o tempo de `inicio` até a última atividade."""
        ocupado = time.monotonic()
        while time.monotonic() - inicio < limite:
            desde_longa = self.page.evaluate("performance.now() - window.__rtFimLonga")
            agora = time.monotonic()
            if self.pendentes > 0 or desde_longa < 300:
                ocupado = agora
            if self.pendentes == 0 and agora - self.ultimo >= quieto and agora - ocupado >= quieto:
                return (max(ocupado, self.ultimo) - inicio) * 1000
            self.page.wait_for_timeout(100)
        return limite * 1000


def _pagina(navegador, cpu_lento: float) -> tuple[Page, Monitor]:
    page = navegador.new_page(viewport={"width": 1366, "height": 768})
    if cpu_lento > 1:
        cdp = page.context.new_cdp_session(page)
        cdp.send("Emulation.setCPUThrottlingRate", {"rate": cpu_lento})
    page.add_init_script(OBSERVADOR)
    return page, Monitor(page)


def _graficos_visiveis(page: Page) -> int:
    return page.evaluate(
        "[...document.querySelectorAll('.js-plotly-plot')].filter(g => g.offsetParent !== null).length"
    )


def medir_classico(navegador, base: str, cpu_lento: float) -> dict:
    page, mon = _pagina(navegador, cpu_lento)
    t0 = time.monotonic()
    page.goto(base + "/")
    page.wait_for_selector("#grade-blocos .bloco:not([hidden]) .js-plotly-plot", timeout=180_000)
    # Primeira tela: o desenho das abas ocultas (assets/carga.js) só começa após 1,2 s de calma, então uma janela de
    # 0,6 s sem atividade marca o fim da primeira tela. Depois, espera o segundo plano terminar (3 s de calma).
    carga = mon.esperar_ocioso(t0, quieto=0.6)
    tudo = mon.esperar_ocioso(t0, quieto=3.0, limite=600)
    res = {
        "carga_ms": round(carga),
        "segundo_plano_ms": round(tudo),
        "graficos_na_pagina": page.evaluate("document.querySelectorAll('.js-plotly-plot').length"),
        "graficos_visiveis": _graficos_visiveis(page),
        "callbacks_na_carga": mon.pedidos,
        "abas": [],
    }
    ids = page.eval_on_selector_all('[id*="nav-aba"]', "els => els.map(e => e.id)")
    for i in ids:
        mon.pedidos = 0
        t = time.monotonic()
        page.evaluate("i => document.getElementById(i).click()", i)
        page.wait_for_timeout(150)
        ms = mon.esperar_ocioso(t)
        res["abas"].append(
            {
                "aba": json.loads(i)["aba"],
                "ms": round(ms),
                "callbacks": mon.pedidos,
                "graficos": _graficos_visiveis(page),
            }
        )
    filtros = []
    for valor in ("internado", ""):
        mon.pedidos = 0
        t = time.monotonic()
        page.evaluate("v => window.dash_clientside.set_props('f-internado', {value: v})", valor)
        page.wait_for_timeout(150)
        filtros.append(
            {"valor": valor or "todos", "ms": round(mon.esperar_ocioso(t, quieto=0.8)), "callbacks": mon.pedidos}
        )
    res["filtro"] = filtros
    page.close()
    return res


def medir_telas(navegador, base: str, cpu_lento: float) -> dict:
    page, mon = _pagina(navegador, cpu_lento)
    t0 = time.monotonic()
    page.goto(base + "/telas/")
    page.wait_for_selector(".js-plotly-plot", timeout=180_000)
    res = {"carga_ms": round(mon.esperar_ocioso(t0, quieto=1.5)), "telas": []}
    hrefs = page.eval_on_selector_all(
        "a.t-topico", "els => els.map(e => e.getAttribute('href')).filter(h => h.startsWith('/telas/'))"
    )
    for h in hrefs:
        t = time.monotonic()
        page.click(f'a.t-topico[href="{h}"]')
        page.wait_for_timeout(150)
        res["telas"].append({"tela": h, "ms": round(mon.esperar_ocioso(t))})
    page.close()
    return res


def _marca(ms: float, chave: str) -> str:
    return "✓" if ms <= ORCAMENTO_MS[chave] else "✕"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--url", default="http://127.0.0.1:8050")
    ap.add_argument("--cpu-lento", type=float, default=1, help="fator de lentidão da CPU do navegador (ex.: 4)")
    ap.add_argument("--so", choices=["classico", "telas"], help="mede só uma das rotas")
    ap.add_argument("--chromium", help="caminho de um Chromium já instalado (opcional)")
    ap.add_argument("--json", help="grava o resultado completo neste arquivo")
    a = ap.parse_args()
    with sync_playwright() as p:
        nav = p.chromium.launch(executable_path=a.chromium) if a.chromium else p.chromium.launch()
        saida = {"cpu_lento": a.cpu_lento}
        if a.so in (None, "classico"):
            c = saida["classico"] = medir_classico(nav, a.url, a.cpu_lento)
            trocas = [x["ms"] for x in c["abas"]]
            print(f"Painel clássico (CPU {a.cpu_lento:g}x)")
            print(
                f"  carga          {c['carga_ms']:>6} ms {_marca(c['carga_ms'], 'carga')}  "
                f"({c['graficos_visiveis']} gráficos visíveis, {c['graficos_na_pagina']} na página, "
                f"{c['callbacks_na_carga']} callbacks)"
            )
            print(f"  outras abas    {c['segundo_plano_ms']:>6} ms    (desenhadas em segundo plano depois da primeira)")
            print(
                f"  troca de aba   {statistics.median(trocas):>6.0f} ms {_marca(statistics.median(trocas), 'troca')}"
                f"  (mediana; máx. {max(trocas)} ms)"
            )
            for f in c["filtro"]:
                marca = _marca(f["ms"], "filtro")
                print(f"  filtro={f['valor']:<9} {f['ms']:>6} ms {marca}  ({f['callbacks']} callbacks)")
        if a.so in (None, "telas"):
            t = saida["telas"] = medir_telas(nav, a.url, a.cpu_lento)
            trocas = [x["ms"] for x in t["telas"]]
            print(f"Painel de indicadores (CPU {a.cpu_lento:g}x)")
            print(f"  carga          {t['carga_ms']:>6} ms {_marca(t['carga_ms'], 'carga')}")
            print(
                f"  troca de tela  {statistics.median(trocas):>6.0f} ms {_marca(statistics.median(trocas), 'troca')}"
                f"  (mediana; máx. {max(trocas)} ms)"
            )
        nav.close()
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(saida, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
