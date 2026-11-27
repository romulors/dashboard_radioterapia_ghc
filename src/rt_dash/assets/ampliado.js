/* Modo ampliado (baixa visão) — carregado pelos dois apps: painel clássico (/) e telas de indicadores (/telas/).
 *
 * 1. Botão de acessibilidade (.rt-amp-botao, na linha da marca) abre um painel com "Texto e gráficos maiores",
 *    "Alto contraste" (só no painel clássico, espelha o interruptor ◐) e "Menos movimento". Atalho: Alt+Shift+A.
 *    A escolha fica no navegador (localStorage) e vale nas duas rotas; ?ampliado=1 na URL liga o modo.
 * 2. Gráficos: com o modo ligado, cada gráfico Plotly é redesenhado com fontes maiores, linhas e marcadores mais
 *    grossos e rótulos diretos (nome + último valor no fim de cada linha, no lugar da legenda; valor na ponta das
 *    barras). A figura original fica guardada e volta ao desligar. Vale para todo gráfico, das duas rotas, sem
 *    mudar a fábrica viz/graficos.py: a figura só ganha a opção "rt_rotulo_direto": false em layout.meta quando
 *    não deve receber rótulos diretos.
 * 3. Telas de indicadores: um gráfico por vez (abas Indicador / gráficos menores, setas ← →) e lista "Tela" no
 *    cabeçalho no lugar do submenu, para continuar sem rolagem em 1366 × 768.
 */
(function () {
  "use strict";
  var CHAVE = "rt-ampliado", CHAVE_MOV = "rt-menos-movimento";
  var AMPLIADO = { fonte: 18, minFonte: 15, titulo: 22, dica: 18, linha: 4, marcador: 10, fatorLinha: 1.6,
    fatorMarcador: 1.5, maxRotulos: 5, maxBarrasRotulo: 15, ticks: 6 };
  var ligado = false;

  function ler(chave) { try { return localStorage.getItem(chave) === "1"; } catch (e) { return false; } }
  function gravar(chave, v) { try { localStorage.setItem(chave, v ? "1" : "0"); } catch (e) { /* sem armazenamento */ } }

  // ------------------------------------------------------------------ estado e anúncio
  function anunciar(txt) {
    var vivo = document.getElementById("rt-amp-aviso");
    if (!vivo) {
      vivo = document.createElement("div");
      vivo.id = "rt-amp-aviso";
      vivo.className = "rt-amp-sr";
      vivo.setAttribute("aria-live", "polite");
      document.body.appendChild(vivo);
    }
    vivo.textContent = "";
    window.setTimeout(function () { vivo.textContent = txt; }, 30);
  }

  function aplicarModo(v, falar) {
    ligado = !!v;
    document.body.classList.toggle("modo-ampliado", ligado);
    gravar(CHAVE, ligado);
    document.querySelectorAll(".rt-amp-botao").forEach(function (b) { b.classList.toggle("ativo", ligado); });
    var cx = document.getElementById("rt-amp-op-ampliado");
    if (cx) cx.checked = ligado;
    if (falar) anunciar(ligado ? "Modo ampliado ligado" : "Modo ampliado desligado");
    if (!ligado) document.body.removeAttribute("data-amp-peca");
    telas.atualizar(true);
    graficos.todos();
  }

  function aplicarMovimento(v) {
    document.body.classList.toggle("rt-menos-movimento", !!v);
    gravar(CHAVE_MOV, !!v);
    var cx = document.getElementById("rt-amp-op-movimento");
    if (cx) cx.checked = !!v;
  }

  // ------------------------------------------------------------------ painel de acessibilidade
  function opcao(id, rotulo, ajuda, marcado) {
    return '<label class="rt-amp-op" for="' + id + '"><input type="checkbox" id="' + id + '"' + (marcado ? " checked" : "") +
      '><span><b>' + rotulo + "</b><small>" + ajuda + "</small></span></label>";
  }

  function painel() {
    var p = document.getElementById("rt-amp-painel");
    if (p) return p;
    var contraste = document.getElementById("a11y-contraste");
    p = document.createElement("div");
    p.id = "rt-amp-painel";
    p.className = "rt-amp-painel";
    p.setAttribute("role", "dialog");
    p.setAttribute("aria-label", "Acessibilidade");
    p.hidden = true;
    p.innerHTML = '<div class="rt-amp-tit">Acessibilidade</div>' +
      opcao("rt-amp-op-ampliado", "Texto e gráficos maiores", "Alt+Shift+A liga e desliga", ligado) +
      (contraste ? opcao("rt-amp-op-contraste", "Alto contraste", "Cores escuras com traço e símbolo por série",
        contraste.checked) : "") +
      opcao("rt-amp-op-movimento", "Menos movimento", "Sem animações", document.body.classList.contains("rt-menos-movimento")) +
      '<button type="button" class="rt-amp-fechar">Fechar</button>';
    document.body.appendChild(p);
    p.addEventListener("change", function (ev) {
      var id = ev.target.id;
      if (id === "rt-amp-op-ampliado") aplicarModo(ev.target.checked, true);
      else if (id === "rt-amp-op-movimento") aplicarMovimento(ev.target.checked);
      else if (id === "rt-amp-op-contraste") {
        var sw = document.getElementById("a11y-contraste");
        if (sw && sw.checked !== ev.target.checked) sw.click();
      }
    });
    p.addEventListener("click", function (ev) { if (ev.target.closest(".rt-amp-fechar")) fecharPainel(true); });
    p.addEventListener("keydown", function (ev) { if (ev.key === "Escape") { ev.stopPropagation(); fecharPainel(true); } });
    return p;
  }

  var origem = null;
  function abrirPainel(botao) {
    var p = painel(), r = botao.getBoundingClientRect();
    var cx = document.getElementById("rt-amp-op-contraste"), sw = document.getElementById("a11y-contraste");
    if (cx && sw) cx.checked = sw.checked;
    p.hidden = false;
    var w = p.offsetWidth, h = p.offsetHeight;
    p.style.left = Math.max(8, Math.min(r.left, window.innerWidth - w - 8)) + "px";
    p.style.top = Math.max(8, Math.min(r.bottom + 6, window.innerHeight - h - 8)) + "px";
    origem = botao;
    botao.setAttribute("aria-expanded", "true");
    document.getElementById("rt-amp-op-ampliado").focus();
  }
  function fecharPainel(devolverFoco) {
    var p = document.getElementById("rt-amp-painel");
    if (!p || p.hidden) return;
    p.hidden = true;
    if (origem) {
      origem.setAttribute("aria-expanded", "false");
      if (devolverFoco) origem.focus();
    }
  }

  document.addEventListener("click", function (ev) {
    var b = ev.target.closest(".rt-amp-botao");
    if (b) {
      var p = document.getElementById("rt-amp-painel");
      if (p && !p.hidden) fecharPainel(false); else abrirPainel(b);
      return;
    }
    var p2 = document.getElementById("rt-amp-painel");
    if (p2 && !p2.hidden && !ev.target.closest("#rt-amp-painel")) fecharPainel(false);
  });
  document.addEventListener("keydown", function (ev) {
    if (ev.altKey && ev.shiftKey && !ev.ctrlKey && (ev.code === "KeyA" || ev.key === "A" || ev.key === "a")) {
      ev.preventDefault();
      aplicarModo(!ligado, true);
    }
  });

  // ------------------------------------------------------------------ gráficos
  var graficos = (function () {
    var nossos = new WeakSet();   // layouts produzidos aqui (figura já ampliada)
    var originais = new WeakMap(); // gd -> {data, layout} da figura do servidor
    var ligados = new WeakSet();

    function maior(v, fator, minimo) { return Math.max((+v || minimo / fator) * fator, minimo); }
    function comFonte(obj, tam) {
      var o = Object.assign({}, obj || {});
      o.font = Object.assign({}, o.font || {}, { size: tam });
      return o;
    }
    function tituloComFonte(t, tam) {
      if (t == null) return t;
      return comFonte(typeof t === "string" ? { text: t } : t, tam);
    }
    function nomeEixo(ref, letra) { return letra + "axis" + (ref && ref.length > 1 ? ref.slice(1) : ""); }
    function formatar(v) {
      return typeof v === "number" ? v.toLocaleString("pt-BR", { maximumFractionDigits: 1 }) : String(v);
    }
    function eLinha(t) {
      return (t.type === "scatter" || t.type === "scattergl") && String(t.mode || "").indexOf("lines") >= 0;
    }

    function ampliar(gd) {
      var fl = gd._fullLayout, fd = gd._fullData;
      if (!fl || !fd) return;
      var orig = { data: gd.data, layout: gd.layout };
      var L = Object.assign({}, gd.layout), A = AMPLIADO;
      var base = Math.max(Math.round(((fl.font && fl.font.size) || 13) * 1.4), A.fonte);
      L.font = Object.assign({}, L.font || {}, { size: base });
      if (L.title) L.title = tituloComFonte(L.title, A.titulo);
      L.hoverlabel = comFonte(L.hoverlabel, A.dica);
      L.legend = comFonte(L.legend, base);
      Object.keys(fl).forEach(function (k) {
        if (!/^[xy]axis\d*$/.test(k)) return;
        var ax = Object.assign({}, L[k] || {});
        ax.tickfont = Object.assign({}, ax.tickfont || {}, { size: base });
        if (ax.title) ax.title = tituloComFonte(ax.title, base);
        ax.automargin = true;
        if (fl[k].type === "linear" && !ax.tickvals && !(ax.nticks && ax.nticks <= A.ticks)) ax.nticks = A.ticks;
        L[k] = ax;
      });
      if (Array.isArray(L.annotations)) {
        L.annotations = L.annotations.map(function (a) {
          var tam = (a.font && a.font.size) || 13;
          return comFonte(a, Math.max(Math.round(tam * 1.35), A.minFonte));
        });
      }

      var meta = (fl.meta && typeof fl.meta === "object") ? fl.meta : {};
      var linhas = [];
      var D = gd.data.map(function (t, i) {
        var f = fd[i] || {}, n = Object.assign({}, t);
        if (f.visible === false) return n;
        if (f.type === "scatter" || f.type === "scattergl") {
          if (eLinha(f)) {
            n.line = Object.assign({}, t.line || {}, { width: maior(f.line && f.line.width, A.fatorLinha, A.linha) });
            if (f.visible !== "legendonly" && f.showlegend !== false) linhas.push(i);
          }
          if (String(f.mode || "").indexOf("markers") >= 0 && f.marker) {
            var s = t.marker && t.marker.size;
            var ms = Array.isArray(s) ? s.map(function (x) { return maior(x, A.fatorMarcador, A.marcador); })
              : maior(f.marker.size, A.fatorMarcador, A.marcador);
            n.marker = Object.assign({}, t.marker || {}, { size: ms });
          }
          if (f.textfont) n.textfont = comFonte({ font: t.textfont }, base).font;
        } else if (f.type === "heatmap") {
          // Células pequenas: o número cresce pouco para não vazar da célula.
          n.textfont = Object.assign({}, t.textfont || {}, { size: Math.max(A.minFonte, (t.textfont && t.textfont.size) || 0) });
        } else if (f.type === "pie" || f.type === "bar" || f.type === "funnel") {
          n.textfont = Object.assign({}, t.textfont || {}, { size: base });
          if (f.type === "pie") n.insidetextfont = Object.assign({}, t.insidetextfont || {}, { size: base });
        }
        return n;
      });

      // Rótulos diretos: nome + último valor no fim de cada linha (até 5 linhas), sem legenda.
      if (meta.rt_rotulo_direto !== false && linhas.length && linhas.length <= A.maxRotulos) {
        var anot = (L.annotations || []).slice(), maisLongo = 0;
        linhas.forEach(function (i) {
          var f = fd[i], xs = f.x || [], ys = f.y || [], j = Math.min(xs.length, ys.length) - 1;
          while (j >= 0 && (ys[j] == null || (typeof ys[j] === "number" && isNaN(ys[j])))) j--;
          if (j < 0) return;
          var eixoY = fl[nomeEixo(f.yaxis, "y")] || {};
          var txt = (linhas.length > 1 && f.name ? f.name + " " : "") + formatar(ys[j]) + (eixoY.ticksuffix || "");
          maisLongo = Math.max(maisLongo, txt.length);
          anot.push({ x: xs[j], y: ys[j], xref: f.xaxis || "x", yref: f.yaxis || "y", text: "<b>" + txt + "</b>",
            showarrow: false, xanchor: "left", xshift: 10, font: { size: base, color: (f.line && f.line.color) || "#2B2B2B" },
            rtAmp: true });
        });
        if (maisLongo) {
          L.annotations = anot;
          if (linhas.length > 1) L.showlegend = false;
          var m = Object.assign({}, L.margin || {});
          m.r = Math.max((fl.margin && fl.margin.r) || 0, Math.min(260, Math.round(maisLongo * base * 0.6) + 20));
          L.margin = m;
        }
      }
      // Barras: valor escrito na ponta de cada barra (uma série, até 15 barras, sem texto próprio).
      var barras = fd.filter(function (f) { return f.type === "bar" && f.visible === true; });
      if (barras.length === 1 && meta.rt_rotulo_direto !== false) {
        var i = fd.indexOf(barras[0]), f = barras[0], t = gd.data[i];
        var npts = (f.orientation === "h" ? f.x : f.y || []).length;
        if (npts <= A.maxBarrasRotulo && !t.text && !t.texttemplate) {
          D[i] = Object.assign({}, D[i], { texttemplate: f.orientation === "h" ? "%{x:,.4~f}" : "%{y:,.4~f}",
            textposition: "outside", cliponaxis: false, textfont: { size: base } });
        }
      }
      nossos.add(L);
      originais.set(gd, orig);
      window.Plotly.react(gd, D, L, gd._context);
    }

    function restaurar(gd) {
      var o = originais.get(gd);
      originais.delete(gd);
      if (o) window.Plotly.react(gd, o.data, o.layout, gd._context);
    }

    function tratar(gd) {
      if (!window.Plotly || !gd.layout || !gd._fullLayout) return;
      var ampliado = nossos.has(gd.layout);
      try {
        if (ligado && !ampliado) ampliar(gd);
        else if (!ligado && ampliado) restaurar(gd);
      } catch (e) { /* um gráfico que não se amplia continua como veio do servidor */ }
    }

    function ligar(gd) {
      if (ligados.has(gd) || typeof gd.on !== "function") return;
      ligados.add(gd);
      gd.on("plotly_afterplot", function () {
        // Figura nova do servidor (layout que não é nosso) com o modo ligado: amplia de novo.
        if (ligado !== nossos.has(gd.layout)) window.setTimeout(function () { tratar(gd); }, 0);
      });
      tratar(gd);
    }

    var pendente = false;
    function todos() {
      if (pendente) return;
      pendente = true;
      window.requestAnimationFrame(function () {
        pendente = false;
        document.querySelectorAll(".js-plotly-plot").forEach(function (gd) {
          if (ligados.has(gd)) tratar(gd); else ligar(gd);
        });
      });
    }
    return { todos: todos };
  })();

  // ------------------------------------------------------------------ telas de indicadores: um gráfico por vez
  var telas = (function () {
    var PECAS = ["p", "m0", "m1", "m2"], peca = 0, ultimoTitulo = null;

    function redimensionar() {
      window.setTimeout(function () {
        if (!window.Plotly) return;
        document.querySelectorAll(".t-tela .js-plotly-plot").forEach(function (g) {
          // Gráfico desenhado escondido fica com o tamanho padrão (450 px): autosize refaz pelo cartão.
          if (g.offsetParent !== null && g._fullLayout) window.Plotly.relayout(g, { autosize: true });
        });
      }, 40);
    }

    function mostrar(i, foco) {
      peca = i;
      document.body.setAttribute("data-amp-peca", String(i));
      document.querySelectorAll("#t-amp-abas .rt-amp-aba").forEach(function (b, k) {
        b.setAttribute("aria-selected", k === i ? "true" : "false");
        b.tabIndex = k === i ? 0 : -1;
        if (k === i && foco) b.focus();
      });
      redimensionar();
    }

    function abas() {
      var caixa = document.getElementById("t-amp-abas");
      if (!caixa) return;
      var principal = document.getElementById("t-principal");
      var especial = !principal || principal.style.display === "none";
      if (!ligado || especial) { caixa.innerHTML = ""; caixa.hidden = true; return; }
      caixa.hidden = false;
      var nomes = PECAS.map(function (k, i) {
        var h = document.getElementById("t-tit-" + k), t = h ? h.textContent.trim() : "";
        return i === 0 ? "Indicador" : (t || "Gráfico " + (i + 1));
      });
      var atuais = Array.prototype.map.call(caixa.children, function (b) { return b.textContent; });
      if (atuais.join("|") !== nomes.join("|")) {
        caixa.innerHTML = "";
        nomes.forEach(function (nome, i) {
          var b = document.createElement("button");
          b.type = "button";
          b.className = "rt-amp-aba";
          b.setAttribute("role", "tab");
          b.setAttribute("aria-controls", i === 0 ? "t-principal" : "t-card-" + PECAS[i]);
          b.textContent = nome;
          b.addEventListener("click", function () { mostrar(i, false); });
          caixa.appendChild(b);
        });
      }
      mostrar(Math.min(peca, nomes.length - 1), false);
    }

    function nav() {
      var caixa = document.getElementById("t-amp-nav");
      if (!caixa) return;
      if (!ligado) { caixa.innerHTML = ""; return; }
      var itens = document.querySelectorAll("#t-sub .t-item");
      var sel = caixa.querySelector("select");
      if (!sel) {
        caixa.innerHTML = '<label for="rt-amp-tela">Tela</label><select id="rt-amp-tela"></select>';
        sel = caixa.querySelector("select");
        sel.addEventListener("change", function () {
          var alvo = document.querySelector('#t-sub .t-item[href="' + sel.value + '"]');
          if (alvo) alvo.click();
        });
      }
      var html = "";
      itens.forEach(function (a) {
        var nome = (a.querySelector(".t-nome") || a).textContent.trim();
        var val = a.querySelector(".t-val");
        var extra = val && val.textContent.trim() ? " · " + val.textContent.replace(/^[✓!✕–]\s*/, "").trim() : "";
        html += '<option value="' + a.getAttribute("href") + '"' + (a.classList.contains("ativo") ? " selected" : "") +
          ">" + nome + extra + "</option>";
      });
      if (sel.innerHTML !== html) sel.innerHTML = html;
    }

    function atualizar(reiniciar) {
      if (!document.getElementById("t-app")) return;
      var tit = document.getElementById("t-titulo");
      var agora = tit ? tit.textContent : "";
      if (reiniciar || agora !== ultimoTitulo) { peca = 0; ultimoTitulo = agora; }
      nav();
      abas();
    }

    document.addEventListener("keydown", function (ev) {
      var aba = ev.target.closest && ev.target.closest(".rt-amp-aba");
      if (!aba || (ev.key !== "ArrowRight" && ev.key !== "ArrowLeft" && ev.key !== "Home" && ev.key !== "End")) return;
      ev.preventDefault();
      var n = document.querySelectorAll("#t-amp-abas .rt-amp-aba").length;
      var i = ev.key === "Home" ? 0 : ev.key === "End" ? n - 1 : (peca + (ev.key === "ArrowRight" ? 1 : n - 1)) % n;
      mostrar(i, true);
    });
    return { atualizar: atualizar };
  })();

  // ------------------------------------------------------------------ início
  var agendado = false;
  function aoMudar() {
    if (agendado) return;
    agendado = true;
    window.setTimeout(function () {
      agendado = false;
      graficos.todos();
      if (ligado) telas.atualizar(false);
    }, 50);
  }

  function iniciar() {
    var url = /[?&]ampliado=(1|0)\b/.exec(location.search);
    if (url) gravar(CHAVE, url[1] === "1");
    aplicarMovimento(ler(CHAVE_MOV));
    aplicarModo(ler(CHAVE), false);
    new MutationObserver(aoMudar).observe(document.body, { childList: true, subtree: true, characterData: true,
      attributes: true, attributeFilter: ["style"] });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", iniciar);
  else iniciar();

  window.rtAmpliado = { ligar: function (v) { aplicarModo(v, true); }, ligado: function () { return ligado; } };
})();
