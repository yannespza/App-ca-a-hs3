// Card do troféu: diminui a letra do que não coube na largura (nome de espécie comprido, arma comprida...).
(function () {
  function caber() {
    document.querySelectorAll("[data-caber]").forEach(function (el) {
      var min = parseFloat(el.getAttribute("data-caber")) || 20;
      var s = parseFloat(getComputedStyle(el).fontSize);
      while (el.scrollWidth > el.clientWidth + 1 && s > min) { s -= 2; el.style.fontSize = s + "px"; }
    });
    document.body.setAttribute("data-pronto", "1");
  }
  (document.fonts && document.fonts.ready ? document.fonts.ready : Promise.resolve()).then(caber);
})();
