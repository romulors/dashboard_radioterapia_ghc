/* Dicas dos botões dos gráficos (ⓘ, alternar, expandir) com um único elemento flutuante para a página toda.

   Antes cada gráfico tinha três dbc.Tooltip (171 na página), montados pelo React mesmo nas abas ocultas. Aqui o
   conteúdo vem do próprio botão: `data-dica` (pares [rótulo, texto], JSON) ou `data-dica-tipo` (textos fixos).
   Acessibilidade (WCAG 1.4.13): abre ao passar o mouse e ao focar pelo teclado, continua aberta com o mouse em cima
   dela, fecha com Esc, ao sair do botão ou ao rolar; o botão aponta para a dica com aria-describedby. */
(function () {
  "use strict";
  var FIXAS = {
    alternar: { classe: "", lado: "centro", partes: [["Alternar visualização: ", "mostra os mesmos dados em outro tipo de gráfico."]] },
    expandir: { classe: "tooltip-expandir", lado: "fim", expandir: true },
  };
  var dica = null, interno = null, alvo = null, fechar = null;

  function criar() {
    dica = document.createElement("div");
    dica.id = "rt-dica";
    dica.setAttribute("role", "tooltip");
    dica.className = "rt-dica ajuda-tooltip";
    dica.hidden = true;
    interno = document.createElement("div");
    interno.className = "tooltip-inner";
    dica.appendChild(interno);
    dica.addEventListener("mouseenter", function () { window.clearTimeout(fechar); });
    dica.addEventListener("mouseleave", esconderDepois);
    document.body.appendChild(dica);
  }

  function paragrafo(par, tag) {
    var p = document.createElement(tag || "p");
    if (par[0]) {
      var forte = document.createElement("strong");
      forte.textContent = par[0];
      p.appendChild(forte);
    }
    p.appendChild(document.createTextNode(par[1] || ""));
    return p;
  }

  function conteudo(botao) {
    var tipo = botao.getAttribute("data-dica-tipo");
    if (tipo && FIXAS[tipo]) return FIXAS[tipo];
    var partes = [];
    try { partes = JSON.parse(botao.getAttribute("data-dica") || "[]"); } catch (e) { partes = []; }
    return { classe: botao.getAttribute("data-dica-classe") || "", lado: botao.getAttribute("data-dica-lado") || "centro", partes: partes };
  }

  function posicionar(botao, lado) {
    var r = botao.getBoundingClientRect();
    var largura = dica.offsetWidth, altura = dica.offsetHeight;
    var x = lado === "inicio" ? r.left : lado === "fim" ? r.right - largura : r.left + r.width / 2 - largura / 2;
    x = Math.max(8, Math.min(x, window.innerWidth - largura - 8));
    var y = r.bottom + 6;
    if (y + altura > window.innerHeight - 8) y = Math.max(8, r.top - altura - 6);
    dica.style.left = x + window.scrollX + "px";
    dica.style.top = y + window.scrollY + "px";
  }

  function mostrar(botao) {
    if (!dica) criar();
    window.clearTimeout(fechar);
    var c = conteudo(botao);
    interno.textContent = "";
    if (c.expandir) {
      var a = paragrafo(["Expandir: ", "mostra só este gráfico, na largura total da tela."], "span");
      a.className = "dica-expandir";
      var b = paragrafo(["Recolher: ", "volta ao painel (ou tecle Esc)."], "span");
      b.className = "dica-recolher";
      interno.appendChild(a);
      interno.appendChild(b);
    } else {
      (c.partes || []).forEach(function (par) { interno.appendChild(paragrafo(par)); });
    }
    dica.className = "rt-dica ajuda-tooltip " + (c.classe || "");
    dica.hidden = false;
    posicionar(botao, c.lado);
    if (alvo && alvo !== botao) alvo.removeAttribute("aria-describedby");
    alvo = botao;
    botao.setAttribute("aria-describedby", "rt-dica");
  }

  function esconder() {
    window.clearTimeout(fechar);
    if (dica) dica.hidden = true;
    if (alvo) alvo.removeAttribute("aria-describedby");
    alvo = null;
  }

  function esconderDepois() {
    window.clearTimeout(fechar);
    fechar = window.setTimeout(esconder, 120);
  }

  function botaoDe(ev) {
    var el = ev.target;
    return el && el.closest ? el.closest("[data-dica], [data-dica-tipo]") : null;
  }

  document.addEventListener("mouseover", function (ev) { var b = botaoDe(ev); if (b) mostrar(b); });
  document.addEventListener("mouseout", function (ev) {
    var b = botaoDe(ev);
    if (b && !(ev.relatedTarget && b.contains(ev.relatedTarget))) esconderDepois();
  });
  document.addEventListener("focusin", function (ev) { var b = botaoDe(ev); if (b) mostrar(b); else if (alvo) esconder(); });
  document.addEventListener("focusout", function (ev) { if (botaoDe(ev)) esconderDepois(); });
  document.addEventListener("keydown", function (ev) { if (ev.key === "Escape" && alvo) esconder(); });
  document.addEventListener("click", function (ev) { if (botaoDe(ev)) esconder(); });
  window.addEventListener("scroll", function () { if (alvo) esconder(); }, true);
})();
