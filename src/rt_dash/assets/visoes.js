/* Visões e abas: todos os blocos (gráficos, tabelas, cartões) existem uma única vez dentro de #grade-blocos.
   Ao trocar de aba ou de visão, o servidor manda a lista de blocos da tela ({b: nome, s: largura em colunas}) e aqui
   eles são mostrados na ordem pedida (a ordem do DOM acompanha a da tela, para leitores de tela e teclado); os
   demais ficam ocultos. Os gráficos não são redesenhados: só mudam de lugar. */
(function () {
  "use strict";
  var ultimaTela = "";

  // Redesenha só os gráficos visíveis. Um "resize" na janela fazia o Plotly reajustar todos os gráficos da página,
  // inclusive os das abas ocultas.
  function redesenharVisiveis() {
    if (!window.Plotly) return;
    document.querySelectorAll(".js-plotly-plot").forEach(function (gd) {
      if (gd.offsetParent !== null) window.Plotly.Plots.resize(gd);
    });
  }

  function redesenhar() {
    window.setTimeout(redesenharVisiveis, 60);
  }

  function organizar(plano, rolar) {
    var grade = document.getElementById("grade-blocos");
    if (!grade || !plano) return window.dash_clientside.no_update;
    var chave = JSON.stringify(plano);
    if (chave !== ultimaTela) {
      ultimaTela = chave;
      var visiveis = {};
      plano.forEach(function (item) {
        var el = document.getElementById("bl-" + item.b);
        if (!el) return;
        visiveis[item.b] = true;
        el.hidden = false;
        el.setAttribute("data-span", String(item.s || 12));
        grade.appendChild(el); // move para o fim: no final, a ordem do DOM é a da lista
      });
      Array.prototype.forEach.call(grade.children, function (el) {
        if (!visiveis[el.id.slice(3)]) el.hidden = true;
      });
      redesenhar();
      if (!rolar) window.scrollTo({ top: 0 });
    }
    if (rolar && rolar.bloco) {
      window.setTimeout(function () {
        var alvo = document.getElementById("bl-" + rolar.bloco);
        if (!alvo || alvo.hidden) return;
        alvo.scrollIntoView({ behavior: "smooth", block: "start" });
        alvo.classList.add("bloco-destacado");
        window.setTimeout(function () { alvo.classList.remove("bloco-destacado"); }, 1800);
      }, 180);
    }
    return Date.now();
  }

  window.dash_clientside = window.dash_clientside || {};
  window.dash_clientside.rtVisoes = { organizar: organizar };
})();
