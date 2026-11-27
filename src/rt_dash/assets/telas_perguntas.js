/* Tela "Perguntas de negócio": troca a pergunta escolhida no navegador, sem ida ao servidor.
   O servidor manda as respostas e os gráficos de todas as perguntas; aqui só mostramos a escolhida.
   A escolha fica guardada na sessão do navegador e volta quando a tela é redesenhada (troca de mês, filtro). */
(function () {
  var CHAVE = "rt-pergunta";

  function lembrar(n) {
    try { sessionStorage.setItem(CHAVE, n); } catch (e) { /* sem armazenamento: segue sem lembrar */ }
  }
  function lembrada() {
    try { return sessionStorage.getItem(CHAVE); } catch (e) { return null; }
  }

  function escolher(raiz, n) {
    if (!raiz.querySelector('[data-detalhe="' + n + '"]')) return;
    raiz.querySelectorAll("[data-detalhe]").forEach(function (el) {
      el.hidden = el.getAttribute("data-detalhe") !== n;
    });
    raiz.querySelectorAll("[data-pergunta]").forEach(function (el) {
      var sel = el.getAttribute("data-pergunta") === n;
      el.classList.toggle("sel", sel);
      if (el.classList.contains("tp-botao")) el.setAttribute("aria-pressed", sel ? "true" : "false");
    });
    // O gráfico estava oculto (sem tamanho): redimensiona agora que aparece.
    var g = raiz.querySelector('.tp-detalhe[data-detalhe="' + n + '"] .js-plotly-plot');
    if (g && window.Plotly) window.requestAnimationFrame(function () { window.Plotly.Plots.resize(g); });
  }

  document.addEventListener("click", function (ev) {
    var b = ev.target.closest && ev.target.closest(".tp [data-pergunta]");
    if (!b) return;
    var n = b.getAttribute("data-pergunta");
    lembrar(n);
    escolher(b.closest(".tp"), n);
  });

  // Tela redesenhada: reaplica a pergunta lembrada (se existir nesta tela).
  var ultima = null;
  new MutationObserver(function () {
    var raiz = document.querySelector(".tp");
    if (!raiz || raiz === ultima) return;
    ultima = raiz;
    var n = lembrada();
    if (n) escolher(raiz, n);
  }).observe(document.documentElement, { childList: true, subtree: true });
})();
