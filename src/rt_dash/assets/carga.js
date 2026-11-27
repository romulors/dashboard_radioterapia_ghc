/* Desenho em segundo plano das abas ocultas do painel clássico (ver app/carga.py).

   A aba aberta é desenhada primeiro. Quando a página fica quieta, este script libera, um de cada vez, os callbacks
   das outras abas (muda o "porteiro" de cada um com {fundo: true}); o servidor já os tem no cache da pré-carga, e o
   navegador desenha os gráficos enquanto você lê a primeira tela. Ao trocar de aba depois, os gráficos já estão
   prontos. Qualquer clique, tecla ou mudança de aba/filtro adia o próximo passo. */
(function () {
  "use strict";
  var QUIETO_MS = 1200; // tempo sem atividade antes de cada passo
  var fila = [], timer = null, ultimaAtividade = Date.now(), ocupado = 0;
  var enviados = {}; // porteiro → assinatura das entradas já enviadas ao servidor (o navegador já tem esse desenho)

  function agora() { return Date.now(); }

  // pedidos do Dash em andamento (fetch para _dash-update-component)
  if (window.fetch) {
    var original = window.fetch;
    window.fetch = function (url) {
      var dash = typeof url === "string" && url.indexOf("_dash-update-component") >= 0;
      if (dash) ocupado++;
      var p = original.apply(this, arguments);
      if (dash) {
        p.then(fim, fim);
      }
      return p;
      function fim() { ocupado--; ultimaAtividade = agora(); }
    };
  }
  ["pointerdown", "keydown", "wheel"].forEach(function (ev) {
    document.addEventListener(ev, function () { ultimaAtividade = agora(); }, { passive: true, capture: true });
  });
  if (window.PerformanceObserver) {
    try {
      new PerformanceObserver(function (l) { if (l.getEntries().length) ultimaAtividade = agora(); })
        .observe({ type: "longtask", buffered: false });
    } catch (e) { /* navegador sem longtask */ }
  }

  function passo() {
    timer = null;
    if (!fila.length) return;
    if (ocupado > 0 || agora() - ultimaAtividade < QUIETO_MS || document.hidden) return agendar(400);
    var item = fila.shift();
    if (enviados[item.id] === item.sig) return agendar(0); // já desenhado com estas entradas
    if (window.dash_clientside && window.dash_clientside.set_props) {
      enviados[item.id] = item.sig;
      window.dash_clientside.set_props(item.id, { data: { t: agora(), fundo: true } });
    }
    ultimaAtividade = agora();
    agendar(QUIETO_MS);
  }

  function agendar(ms) {
    if (timer) window.clearTimeout(timer);
    timer = window.setTimeout(function () {
      if (window.requestIdleCallback) window.requestIdleCallback(passo, { timeout: 2000 });
      else passo();
    }, ms);
  }

  window.rtCarga = {
    /* Chamado pelo callback "porteiro" (app/carga.py) a cada mudança de aba ou de entradas.
       config: [{id, blocos, deps}] — deps são posições em `valores`. Devolve um valor por porteiro: {t} libera o
       callback (aba aberta e entradas novas); no_update o mantém parado. Os ocultos com entradas novas vão para a
       fila do segundo plano. */
    porteiro: function (config, plano, valores) {
      var nada = window.dash_clientside.no_update;
      if (!plano) return config.map(function () { return nada; });
      var vis = {}, t = agora(), ocultos = [];
      plano.forEach(function (i) { vis[i.b] = true; });
      var saida = config.map(function (c) {
        var sig = JSON.stringify(c.deps.map(function (i) { return valores[i] === undefined ? null : valores[i]; }));
        if (c.blocos.some(function (b) { return vis[b]; })) {
          if (enviados[c.id] === sig) return nada;
          enviados[c.id] = sig;
          return { t: t };
        }
        if (enviados[c.id] !== sig) ocultos.push({ id: c.id, sig: sig });
        return nada;
      });
      fila = ocultos;
      ultimaAtividade = agora();
      agendar(QUIETO_MS);
      return saida;
    },
  };
})();
