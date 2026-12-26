// Painel por cima do jogo (26/12, bridge/mochila_jogo.py): esta mesma página aberta em /?mochila=1, só com as partes da
// Mochila, os contratos do Earl e a História (GRUPOS em app.js). NO_JOGO é decidido no index.html, antes de tudo. Aqui: tamanho das letras, fechar e pausar escondida.
if (NO_JOGO) (() => {
  document.title = "Painel no jogo";
  // desenhada para ~1300 px de largura; em tela maior (4K) cresce junto
  const escala = () => document.documentElement.style.setProperty("--nj-z", Math.min(3, Math.max(1, innerWidth / 1300, 1)).toFixed(3));
  escala();
  addEventListener("resize", escala);

  // escondida = página parada: nenhum pedido ao app de segundo em segundo
  let parada = false, voltouEm = Date.now(), fechouEm = 0;
  Object.defineProperty(document, "hidden", { configurable: true, get: () => parada });
  addEventListener("blur", () => { parada = true; });
  const acordar = () => {
    if (!parada || Date.now() - fechouEm < 400) return;
    parada = false; voltouEm = Date.now();
    atualizar();
    if (document.querySelector(".mo-modal")) return;
    irPara(abaAtual);                    // volta na aba em que você parou, com os dados de agora
    if (abaAtual === "armario") renderArmario(true);
  };
  // 26/12 (no jogo): o Edge nem sempre avisa "focus" ao mostrar a janela de novo, e ela ficava com os dados de antes.
  // Qualquer sinal de vida acorda; o mouse é posto no meio dela ao abrir, então sempre chega um
  for (const ev of ["focus", "pointermove", "pointerdown", "keydown", "resize"]) addEventListener(ev, acordar, true);
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") acordar(); else parada = true; });
  setInterval(() => { if (parada && document.hasFocus()) acordar(); }, 300);
  let ultima = null;
  try { ultima = localStorage.getItem("hs3_parte_jogo"); } catch {}
  irPara(grupoDe(ultima) ? ultima : "armario");
  let faixa = "";                        // créditos e tecla chegam depois da página
  setInterval(() => { if (!parada && njFaixa() !== faixa) { faixa = njFaixa(); desenharPartes(); } }, 1000);

  window.njFechar = () => { hiCalar(); parada = true; fechouEm = Date.now(); post("/api/mochila_jogo", { acao: "fechar" }); };
  const nomeTecla = (c) => /^Key[A-Z]$|^Digit\d$/.test(c) ? c.slice(-1) : /^Numpad\d$/.test(c) ? "Num" + c.slice(-1) : c;
  const aTecla = () => ((ultimoEstado || {}).config || {}).mochila_teclas?.tecla || "";
  const vale = () => Date.now() - voltouEm > 300;                 // a tecla que abriu não fecha em seguida
  addEventListener("keydown", (e) => {
    if (e.repeat || !vale()) return;
    const ocupada = document.querySelector(".mo-modal, .pergunta-fundo");
    if (e.key === "Escape") { if (!ocupada) { e.preventDefault(); njFechar(); } return; }     // com janela aberta, Esc fecha só ela
    if (escreve(document.activeElement)) return;      // escrevendo o nome do setup
    if (!e.ctrlKey && !e.altKey && !e.metaKey && nomeTecla(e.code) === aTecla()) { e.preventDefault(); njFechar(); }
  }, true);
  // enquanto você escreve, a tecla é só uma letra também para o app
  const escreve = (el) => /^(INPUT|TEXTAREA|SELECT)$/.test(el?.tagName || "");
  addEventListener("focusin", (e) => { if (escreve(e.target)) post("/api/mochila_jogo", { acao: "escrevendo" }); });
  addEventListener("focusout", (e) => { if (escreve(e.target)) post("/api/mochila_jogo", { acao: "parou" }); });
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
