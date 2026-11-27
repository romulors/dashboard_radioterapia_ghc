/* Tela "Perguntas de negócio": escolhe no navegador qual pergunta aparece, sem ida ao servidor.
   O servidor manda as respostas e os gráficos de todas as perguntas e a sugerida em data-padrao; a visível é
   marcada aqui em data-ver (raiz .tp) e aria-pressed (botões), atributos que o React não controla. Por isso um
   redesenho da tela (troca de mês ou de filtro) não mistura a escolha do servidor com a do navegador.
   A escolha fica guardada na sessão do navegador e volta quando a tela é redesenhada. */
(function () {
  var CHAVE = "rt-pergunta";

  function lembrar(n) {
    try { sessionStorage.setItem(CHAVE, n); } catch (e) { /* sem armazenamento: segue sem lembrar */ }
  }
  function lembrada() {
    try { return sessionStorage.getItem(CHAVE); } catch (e) { return null; }
  }

  function aplicar(raiz, n) {
    if (!raiz.querySelector('.tp-detalhe[data-detalhe="' + n + '"]')) n = raiz.getAttribute("data-padrao");
    var mudou = raiz.getAttribute("data-ver") !== n;
    if (mudou) raiz.setAttribute("data-ver", n);
    raiz.querySelectorAll("[data-pergunta]").forEach(function (el) {
      var v = el.getAttribute("data-pergunta") === n ? "true" : "false";
      if (el.getAttribute("aria-pressed") !== v) el.setAttribute("aria-pressed", v);
    });
    if (!mudou) return;
    // O gráfico estava oculto (sem tamanho): redimensiona agora que aparece.
    var g = raiz.querySelector('.tp-detalhe[data-detalhe="' + n + '"] .js-plotly-plot');
    if (g && window.Plotly) window.requestAnimationFrame(function () { window.Plotly.Plots.resize(g); });
  }

  document.addEventListener("click", function (ev) {
    var b = ev.target.closest && ev.target.closest(".tp [data-pergunta]");
    if (!b) return;
    var n = b.getAttribute("data-pergunta");
    lembrar(n);
    aplicar(b.closest(".tp"), n);
  });

  // Tela (re)desenhada pelo Dash: reaplica a pergunta lembrada, ou a sugerida pelo servidor.
  var agendado = false;
  new MutationObserver(function () {
    if (agendado) return;
    agendado = true;
    window.requestAnimationFrame(function () {
      agendado = false;
      var raiz = document.querySelector(".tp");
      if (raiz) aplicar(raiz, lembrada() || raiz.getAttribute("data-padrao"));
    });
  }).observe(document.documentElement, { childList: true, subtree: true });
})();
