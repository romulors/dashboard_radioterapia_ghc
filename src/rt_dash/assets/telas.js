// Telas de indicadores (rota /telas/): recolher o menu e ampliar o gráfico principal.
// Carregado só pelo app das telas (assets_ignore). Redimensiona apenas os gráficos visíveis, sem "resize" global.
(function () {
  function redimensionar() {
    if (!window.Plotly) return;
    document.querySelectorAll(".t-tela .js-plotly-plot").forEach(function (g) {
      if (g.offsetParent !== null) window.Plotly.Plots.resize(g);
    });
  }
  function depois() { window.setTimeout(redimensionar, 60); }

  try {
    if (localStorage.getItem("t-recolhido") === "1") {
      document.addEventListener("DOMContentLoaded", function () {
        var app = document.getElementById("t-app");
        if (app) app.classList.add("recolhido");
      });
    }
  } catch (e) { /* armazenamento indisponível */ }

  document.addEventListener("click", function (ev) {
    var rec = ev.target.closest("#t-recolher");
    if (rec) {
      var app = document.getElementById("t-app");
      var on = app.classList.toggle("recolhido");
      try { localStorage.setItem("t-recolhido", on ? "1" : "0"); } catch (e) { /* ok */ }
      rec.setAttribute("aria-label", on ? "Expandir menu" : "Recolher menu");
      depois();
      return;
    }
    var exp = ev.target.closest("#t-exp");
    if (exp) {
      var tela = document.getElementById("t-tela");
      var ampliada = tela.classList.toggle("expandida");
      exp.setAttribute("aria-label", ampliada ? "Reduzir" : "Ampliar");
      var ic = exp.querySelector(".t-icone");
      if (ic) ic.className = "t-icone " + (ampliada ? "icone-close_fullscreen" : "icone-open_in_full");
      depois();
    }
  });
  document.addEventListener("keydown", function (ev) {
    var tela = document.getElementById("t-tela");
    if (ev.key === "Escape" && tela && tela.classList.contains("expandida")) {
      document.getElementById("t-exp").click();
    }
  });
  // Ao trocar de tela pelos links, a tela ampliada volta ao normal.
  window.addEventListener("popstate", function () {
    var tela = document.getElementById("t-tela");
    if (tela && tela.classList.contains("expandida")) document.getElementById("t-exp").click();
    carregando(null);
  });

  /* Resposta imediata ao escolher uma página: o item clicado fica marcado na hora e a tela mantém o mesmo
     desenho, com um indicador de carregamento no lugar de cada gráfico, até o servidor entregar a tela nova
     (window.rtTelas.pronto, chamado por um callback do app). */
  var MINIMO_MS = 180, LIMITE_MS = 10000, inicio = 0, limite = null;

  function carregando(link) {
    var app = document.getElementById("t-app");
    if (!app) return;
    if (link) {
      var classe = link.classList.contains("t-item") ? "t-item" : link.classList.contains("t-topico") ? "t-topico" : null;
      if (classe) {
        document.querySelectorAll("." + classe + ".ativo").forEach(function (e) { e.classList.remove("ativo"); });
        link.classList.add("ativo");
      }
    }
    if (link) mostrarTitulos(link.pathname.replace(/\/$/, "").split("/").pop());
    inicio = Date.now();
    app.classList.add("t-carregando");
    var tela = document.getElementById("t-tela");
    if (tela) tela.setAttribute("aria-busy", "true");
    window.clearTimeout(limite);
    limite = window.setTimeout(fim, LIMITE_MS); // se a resposta não vier, não deixa a tela presa
  }

  // Títulos da tela nova na hora do clique (mapa que o servidor manda junto com o submenu).
  var PECAS = ["p", "m0", "m1", "m2"];
  function mostrarTitulos(tela) {
    var mapa = {};
    try { mapa = JSON.parse(document.querySelector(".t-titulos").dataset.mapa); } catch (e) { return; }
    var t = mapa[tela] || mapa.metas;
    if (!t) return;
    [["t-migalha", t[0]], ["t-titulo", t[1]], ["t-pergunta", t[2]]].forEach(function (par) {
      trocarTexto(document.getElementById(par[0]), par[1]);
    });
    PECAS.forEach(function (k, i) {
      var h = document.getElementById("t-tit-" + k);
      if (!h) return;
      var novo = t[3][i];
      if (typeof novo === "string" && trocarTexto(h, novo)) h.classList.remove("t-pendente");
      else h.classList.add("t-pendente");
    });
  }

  // Troca o texto mexendo no próprio nó de texto do React (não em textContent): assim a próxima atualização vinda
  // do servidor continua chegando à tela.
  function trocarTexto(el, texto) {
    var no = el && el.childNodes.length === 1 ? el.firstChild : null;
    if (!no || no.nodeType !== 3) return false;
    no.nodeValue = texto;
    return true;
  }

  function fim() {
    window.clearTimeout(limite);
    document.querySelectorAll(".t-pendente").forEach(function (h) { h.classList.remove("t-pendente"); });
    var app = document.getElementById("t-app");
    if (app) app.classList.remove("t-carregando");
    var tela = document.getElementById("t-tela");
    if (tela) tela.removeAttribute("aria-busy");
  }

  document.addEventListener("click", function (ev) {
    if (ev.defaultPrevented || ev.button !== 0 || ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey) return;
    var link = ev.target.closest("a[href^='/telas/']");
    if (!link || link.target === "_blank") return;
    if (link.pathname.replace(/\/$/, "") === location.pathname.replace(/\/$/, "")) return; // já está nesta página
    carregando(link);
  }, true);

  window.rtTelas = {
    pronto: function () {
      if (!document.getElementById("t-app") || !document.querySelector(".t-carregando")) return;
      window.setTimeout(fim, Math.max(0, MINIMO_MS - (Date.now() - inicio)));
    },
  };

  /* Menu ⚙: desligar ou reiniciar o servidor (rotas de app/servidor.py). Desligar pede um segundo clique. */
  var confirmarAte = 0;
  function menuServidor(abrir) {
    var menu = document.getElementById("t-config-menu"), bt = document.getElementById("t-config");
    if (!menu || !bt) return;
    menu.hidden = !abrir;
    bt.setAttribute("aria-expanded", abrir ? "true" : "false");
    var des = document.getElementById("t-desligar");
    if (des) { des.classList.remove("confirmar"); des.textContent = "Desligar servidor"; }
    confirmarAte = 0;
    if (abrir) {
      var primeiro = menu.querySelector("button");
      if (primeiro) primeiro.focus();
      var info = document.getElementById("t-config-info");
      fetch("/_servidor/status", { cache: "no-store" }).then(function (r) { return r.json(); }).then(function (s) {
        if (info) info.textContent = "PID " + s.pid + " · rodando desde " + s.inicio;
      }, function () { if (info) info.textContent = "sem resposta do servidor"; });
    }
  }
  function aviso(texto) {
    var el = document.getElementById("t-aviso-servidor");
    if (!el) return;
    el.textContent = texto;
    el.hidden = false;
  }
  function comando(acao) {
    return fetch("/_servidor/" + acao, { method: "POST", headers: { "X-RT-Comando": "1" } }).then(function (r) {
      if (!r.ok) throw new Error(r.status);
    });
  }
  function esperarVolta() {
    var inicio = Date.now(), caiu = false;
    (function tentar() {
      fetch("/_servidor/status", { cache: "no-store" }).then(function (r) {
        if (r.ok && caiu) { location.reload(); return; }
        window.setTimeout(tentar, 700);
      }, function () {
        caiu = true;
        if (Date.now() - inicio > 90000) { aviso("O servidor não voltou. Abra o dashboard de novo pelo atalho."); return; }
        window.setTimeout(tentar, 700);
      });
    })();
  }
  document.addEventListener("click", function (ev) {
    var t = ev.target;
    if (t.closest("#t-config")) { menuServidor(document.getElementById("t-config-menu").hidden); return; }
    if (t.closest("#t-reiniciar")) {
      menuServidor(false);
      aviso("Reiniciando o servidor… a página volta sozinha em alguns segundos.");
      comando("reiniciar").then(esperarVolta, function () {
        aviso("Não foi possível reiniciar (só funciona no próprio computador).");
        window.setTimeout(function () { document.getElementById("t-aviso-servidor").hidden = true; }, 4000);
      });
      return;
    }
    var des = t.closest("#t-desligar");
    if (des) {
      if (Date.now() > confirmarAte) {
        confirmarAte = Date.now() + 4000;
        des.classList.add("confirmar");
        des.textContent = "Clique de novo para desligar";
        return;
      }
      menuServidor(false);
      comando("desligar").then(function () {
        aviso("Servidor desligado. Pode fechar esta aba; para voltar, abra o dashboard pelo atalho.");
      }, function () { aviso("Não foi possível desligar (só funciona no próprio computador)."); });
      return;
    }
    var menu = document.getElementById("t-config-menu");
    if (menu && !menu.hidden && !t.closest("#t-config-menu")) menuServidor(false);
  });
  document.addEventListener("keydown", function (ev) {
    var menu = document.getElementById("t-config-menu");
    if (ev.key === "Escape" && menu && !menu.hidden) {
      menuServidor(false);
      document.getElementById("t-config").focus();
    }
  });
})();
