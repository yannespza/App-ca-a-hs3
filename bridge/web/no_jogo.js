// Painel por cima do jogo (26/12, bridge/mochila_jogo.py): esta mesma página aberta em /?mochila=1, com o Mapa, as partes
// da Mochila, os contratos do Earl e a História (GRUPOS em app.js). NO_JOGO é decidido no index.html, antes de tudo.
// Aqui: tamanho das letras, a barra das abas, as duas teclas (painel e mapa), fechar e pausar escondida.
if (NO_JOGO) (() => {
  document.title = "Painel no jogo";
  // desenhada para ~1300 px de largura; em tela maior (4K) cresce junto (o mapa em si não: #mapa em tema.css)
  // a janela do mapa (96% da tela) é maior que a do painel (70%): a letra fica do mesmo tamanho nas duas
  const escala = () => document.documentElement.style.setProperty("--nj-z", Math.min(3, Math.max(1, innerWidth / (innerWidth > screen.width * 0.85 ? 1780 : 1300))).toFixed(3));
  escala();
  addEventListener("resize", escala);

  // uma barra só, em cima de tudo: serve para qualquer aba
  const barra = document.querySelector(".mapa-papel > .partes");
  document.querySelector(".lado > .partes").remove();
  barra.classList.add("nj-barra");
  document.querySelector(".app").prepend(barra);

  // a aba do painel (Mochila, Contratos, História…) em que você parou; o mapa tem a tecla dele
  let doPainel = "armario";
  try { const u = localStorage.getItem("hs3_nj_painel"); if (u !== "mapa" && GRUPOS.jogo.includes(u)) doPainel = u; } catch {}
  const irOriginal = irPara;
  irPara = (aba) => {
    irOriginal(aba);
    if (abaAtual !== aba) return;
    if (aba !== "mapa" && NJ_ABAS.includes(aba)) { doPainel = aba; try { localStorage.setItem("hs3_nj_painel", aba); } catch {} }
    if (aba === "mapa") for (const ms of [0, 120, 400]) setTimeout(() => mapa.invalidateSize(), ms);
    post("/api/mochila_jogo", { acao: "aba", qual: aba === "mapa" ? "mapa" : "painel" }).catch(() => {});
  };
  // o mapa abre com você à vista e a tela toda ocupada, mesmo perto da borda da reserva
  const enquadrar = () => {
    const eu = ultimoEstado?.estado?.pos;
    marcarSeguindo(false);
    if (eu) mapa.setView(toLL(eu), Math.max(mapa.getZoom(), -1, mapa.getBoundsZoom(limites, true)), { animate: false });
    mapa.panInsideBounds(limites, { animate: false });
  };
  const irQual = (qual) => {
    if (document.querySelector(".mo-modal") && (qual === "mapa") === (abaAtual === "mapa")) return;
    if (qual === "mapa") { irPara("mapa"); enquadrar(); setTimeout(enquadrar, 420); }
    else { irPara(abaAtual === "mapa" ? doPainel : abaAtual); if (abaAtual === "armario") renderArmario(true); }
  };
  const pedida = async () => { try { return (await post("/api/mochila_jogo", {})).aba || "painel"; } catch { return "painel"; } };

  // escondida = página parada: nenhum pedido ao app de segundo em segundo
  let parada = false, voltouEm = Date.now(), fechouEm = 0;
  Object.defineProperty(document, "hidden", { configurable: true, get: () => parada });
  addEventListener("blur", () => { parada = true; });
  const acordar = () => {
    if (!parada || Date.now() - fechouEm < 400) return;
    parada = false; voltouEm = Date.now();
    atualizar();
    pedida().then(irQual);
  };
  // 26/12 (no jogo): o Edge nem sempre avisa "focus" ao mostrar a janela de novo, e ela ficava com os dados de antes.
  // Qualquer sinal de vida acorda; o mouse é posto no meio dela ao abrir, então sempre chega um
  for (const ev of ["focus", "pointermove", "pointerdown", "keydown", "resize"]) addEventListener(ev, acordar, true);
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") acordar(); else parada = true; });
  setInterval(() => { if (parada && document.hasFocus()) acordar(); }, 300);
  pedida().then(q => {
    if (q !== "mapa") return irPara(doPainel);
    irQual(q);
    // a primeira vez: a posição e a imagem do mapa ainda estão chegando
    let n = 0;
    const t = setInterval(() => { if (++n > 20 || abaAtual !== "mapa") return clearInterval(t); if (camadaImagem && ultimoEstado?.estado?.pos) { clearInterval(t); setTimeout(enquadrar, 200); } }, 250);
  });
  let faixa = "";                        // créditos e tecla chegam depois da página
  setInterval(() => { if (!parada && njFaixa() !== faixa) { faixa = njFaixa(); desenharPartes(); } }, 1000);

  const parar = () => { hiCalar(); parada = true; fechouEm = Date.now(); };
  window.njFechar = () => { parar(); post("/api/mochila_jogo", { acao: "fechar" }); };
  window.njMapaJogo = () => { parar(); post("/api/mochila_jogo", { acao: "mapa_jogo" }); };
  const nomeTecla = (c) => /^Key[A-Z]$|^Digit\d$/.test(c) ? c.slice(-1) : /^Numpad\d$/.test(c) ? "Num" + c.slice(-1) : c;
  const qualTecla = (t) => { const c = (ultimoEstado || {}).config || {}; return !t ? null : t === c.mapa_teclas?.tecla ? "mapa" : t === c.mochila_teclas?.tecla ? "painel" : null; };
  const vale = () => Date.now() - voltouEm > 300;                 // a tecla que abriu não fecha em seguida
  // a mesma tecla fecha; a outra troca de aba. Quem decide é o app, que também está vendo o teclado
  const toque = async (qual) => {
    let r;
    try { r = await post("/api/mochila_jogo", { acao: "tecla", qual }); } catch { r = {}; }
    if (r.fechou) parar(); else if (r.aba) irQual(r.aba); else njFechar();
  };
  // enquanto você escreve, a tecla é só uma letra também para o app
  const escreve = (el) => /^(INPUT|TEXTAREA)$/.test(el?.tagName || "") && !/^(checkbox|radio|range|button)$/.test(el.type);
  addEventListener("focusin", (e) => { if (escreve(e.target)) post("/api/mochila_jogo", { acao: "escrevendo" }); });
  addEventListener("focusout", (e) => { if (escreve(e.target)) post("/api/mochila_jogo", { acao: "parou" }); });
  addEventListener("keydown", (e) => {
    if (e.repeat || !vale()) return;
    const ocupada = document.querySelector(".mo-modal, .pergunta-fundo");
    if (e.key === "Escape") { if (!ocupada) { e.preventDefault(); njFechar(); } return; }     // com janela aberta, Esc fecha só ela
    if (escreve(document.activeElement) || e.ctrlKey || e.altKey || e.metaKey) return;
    const q = qualTecla(nomeTecla(e.code));
    if (q) { e.preventDefault(); toque(q); }
  }, true);
  addEventListener("mousedown", (e) => {
    const q = vale() && qualTecla({ 1: "Mouse3", 3: "Mouse4", 4: "Mouse5" }[e.button]);
    if (q) { e.preventDefault(); toque(q); }
  }, true);
  addEventListener("mouseup", (e) => { if (e.button > 2) e.preventDefault(); }, true);        // voltar/avançar do navegador

  // o app fechou sem avisar (caiu): a janela escondida se fecha sozinha
  let falhas = 0;
  setInterval(async () => {
    try { await fetch("/manifest.webmanifest", { cache: "no-store" }); falhas = 0; } catch { if (++falhas >= 3) window.close(); }
  }, 60000);
})();
// o fim da faixa de partes: créditos, o mapa do jogo e o botão de voltar (desenharPartes em app.js)
function njFaixa() {
  const mapaAberto = document.body.dataset.aba === "mapa", c = (ultimoEstado || {}).config || {}, v = mapaAberto ? c.mapa_teclas : c.mochila_teclas;
  const rot = v && (v.teclas.find(k => k.k === v.tecla) || {}).rotulo, cr = $("p-saldo").textContent;
  return `<span class="nj-fim">${cr && cr !== "–" ? `<b>${esc(cr)}</b>` : ""}${mapaAberto ? `<button class="nj-mj" onclick="njMapaJogo()" title="Fecha este e abre o mapa original do jogo">Mapa do jogo</button>` : ""}<button class="nj-volta" onclick="njFechar()">Voltar ao jogo${rot && rot.length < 4 ? ` <kbd>${esc(rot)}</kbd>` : ""}</button></span>`;
}
