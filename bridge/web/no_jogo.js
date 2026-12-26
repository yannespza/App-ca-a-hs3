// Mochila por cima do jogo (26/12, bridge/mochila_jogo.py): esta mesma página aberta em /?mochila=1, só com as partes da
// Mochila. NO_JOGO é decidido no index.html, antes de tudo. Aqui: tamanho das letras, fechar e pausar escondida.
if (NO_JOGO) (() => {
  document.title = "Mochila no jogo";
  // desenhada para ~1300 px de largura; em tela maior (4K) cresce junto
  const escala = () => document.documentElement.style.setProperty("--nj-z", Math.min(3, Math.max(1, innerWidth / 1300, 1)).toFixed(3));
  escala();
  addEventListener("resize", escala);

  // escondida = página parada: nenhum pedido ao app de segundo em segundo
  let parada = false, voltouEm = Date.now();
  Object.defineProperty(document, "hidden", { configurable: true, get: () => parada });
  addEventListener("blur", () => { parada = true; });
  addEventListener("focus", () => {
    if (!parada) return;
    parada = false; voltouEm = Date.now();
    atualizar();
    if (!document.querySelector(".mo-modal")) irPara("armario");
  });
  irPara("armario");
  let faixa = "";                        // créditos e tecla chegam depois da página
  setInterval(() => { if (!parada && njFaixa() !== faixa) { faixa = njFaixa(); desenharPartes(); } }, 1000);

  window.njFechar = () => { parada = true; post("/api/mochila_jogo", { acao: "fechar" }); };
  const nomeTecla = (c) => /^Key[A-Z]$|^Digit\d$/.test(c) ? c.slice(-1) : /^Numpad\d$/.test(c) ? "Num" + c.slice(-1) : c;
  const aTecla = () => ((ultimoEstado || {}).config || {}).mochila_teclas?.tecla || "";
  const vale = () => Date.now() - voltouEm > 300;                 // a tecla que abriu não fecha em seguida
  addEventListener("keydown", (e) => {
    if (e.repeat || !vale()) return;
    const ocupada = document.querySelector(".mo-modal, .pergunta-fundo");
    if (e.key === "Escape") { if (!ocupada) { e.preventDefault(); njFechar(); } return; }     // com janela aberta, Esc fecha só ela
    if (/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || "")) return;      // escrevendo o nome do setup
    if (!e.ctrlKey && !e.altKey && !e.metaKey && nomeTecla(e.code) === aTecla()) { e.preventDefault(); njFechar(); }
  }, true);
  addEventListener("mousedown", (e) => {
    if (vale() && { 1: "Mouse3", 3: "Mouse4", 4: "Mouse5" }[e.button] === aTecla()) { e.preventDefault(); njFechar(); }
  }, true);
  addEventListener("mouseup", (e) => { if (e.button > 2) e.preventDefault(); }, true);        // voltar/avançar do navegador

  // o app fechou sem avisar (caiu): a janela escondida se fecha sozinha
  let falhas = 0;
  setInterval(async () => {
    try { await fetch("/manifest.webmanifest", { cache: "no-store" }); falhas = 0; } catch { if (++falhas >= 3) window.close(); }
  }, 60000);
})();
// o fim da faixa de partes: créditos e o botão de voltar (desenharPartes em app.js)
function njFaixa() {
  const d = ultimoEstado || {}, v = (d.config || {}).mochila_teclas, rot = v && (v.teclas.find(k => k.k === v.tecla) || {}).rotulo;
  const cr = $("p-saldo").textContent;
  return `<span class="nj-fim">${cr && cr !== "–" ? `<b>${esc(cr)}</b>` : ""}<button onclick="njFechar()">Voltar ao jogo${rot && rot.length < 4 ? ` <kbd>${esc(rot)}</kbd>` : ""}</button></span>`;
}
