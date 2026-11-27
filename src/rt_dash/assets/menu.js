/* Menu lateral: recolher/expandir (guardado no navegador), gaveta em telas estreitas e redesenho dos gráficos
   quando a largura útil muda. Delegação de eventos: funciona mesmo quando o Dash redesenha os elementos. */
(function () {
  "use strict";
  var CHAVE = "rt-menu-recolhido";
  var estreita = window.matchMedia("(max-width: 991.98px)");

  function ler() { try { return window.localStorage.getItem(CHAVE) === "1"; } catch (e) { return false; } }
  function gravar(v) { try { window.localStorage.setItem(CHAVE, v ? "1" : "0"); } catch (e) { /* sem armazenamento */ } }

  // Redesenha só os gráficos visíveis. Um "resize" na janela fazia o Plotly reajustar todos os gráficos da página,
  // inclusive os das abas ocultas.
  function redesenharVisiveis() {
    if (!window.Plotly) return;
    document.querySelectorAll(".js-plotly-plot").forEach(function (gd) {
      if (gd.offsetParent !== null) window.Plotly.Plots.resize(gd);
    });
  }

  function redesenhar(atraso) {
    window.setTimeout(redesenharVisiveis, atraso || 220);
  }

  function aplicar(recolhido) {
    document.body.classList.toggle("menu-recolhido", recolhido && !estreita.matches);
    var botao = document.getElementById("menu-recolher");
    if (botao) {
      var texto = recolhido ? "Expandir menu" : "Recolher menu";
      botao.setAttribute("aria-expanded", recolhido ? "false" : "true");
      botao.setAttribute("aria-label", texto);
      botao.title = texto;
    }
  }

  function gaveta(aberta) {
    document.body.classList.toggle("menu-aberto", aberta);
    var abrir = document.getElementById("menu-abrir");
    if (abrir) abrir.setAttribute("aria-expanded", aberta ? "true" : "false");
    if (aberta) {
      var primeiro = document.querySelector("#menu-lateral .nav-item.ativo, #menu-lateral .nav-item");
      if (primeiro) primeiro.focus();
    }
  }

  document.addEventListener("click", function (ev) {
    var alvo = ev.target;
    if (!(alvo instanceof Element)) return;
    if (alvo.closest("#menu-recolher")) {
      var novo = !document.body.classList.contains("menu-recolhido");
      gravar(novo); aplicar(novo); redesenhar(260);
      return;
    }
    if (alvo.closest("#menu-abrir")) { gaveta(true); return; }
    if (alvo.closest("#menu-fundo")) { gaveta(false); return; }
    // Menu recolhido: tocar em "Filtros" ou "Opções" abre o menu para mostrar os controles.
    if (document.body.classList.contains("menu-recolhido") && alvo.closest("#menu-lateral .menu-titulo")) {
      gravar(false); aplicar(false); redesenhar(260);
      return;
    }
    if (alvo.closest("#menu-lateral .nav-item") || alvo.closest("[id*='ir-aba']")) {
      if (estreita.matches) gaveta(false);
      var conteudo = document.getElementById("conteudo");
      if (conteudo) window.scrollTo({ top: 0 });
      redesenhar(120);
    }
  });

  document.addEventListener("keydown", function (ev) {
    if (ev.key === "Escape" && document.body.classList.contains("menu-aberto")) {
      gaveta(false);
      var abrir = document.getElementById("menu-abrir");
      if (abrir) abrir.focus();
    }
  });

  estreita.addEventListener("change", function () { gaveta(false); aplicar(ler()); redesenhar(); });

  // O Dash monta o layout depois do carregamento: aplica o estado salvo assim que o menu existir.
  function iniciar() {
    if (document.getElementById("menu-recolher")) { aplicar(ler()); return; }
    window.setTimeout(iniciar, 100);
  }
  iniciar();
})();
