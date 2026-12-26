// Duas janelas do app por cima do jogo (26/12, bridge/mochila_jogo.py), esta mesma página com outro endereço:
// /?mochila=1 é o painel (as 5 abas do app e os Ajustes) e /?mini=1 é o mini-mapa do canto. MINI e NO_JOGO são
// decididos no index.html, antes de tudo (NO_JOGO vale nas duas: sem sons, falas nem avisos de versão).

// ---- mini-mapa: só o mapa, com você sempre no meio. A janela não recebe mouse nem teclado
if (MINI) (() => {
  const ZOOM = 0.5;                       // ~3 m por ponto: uns 600 m de lado a lado
  marcarSeguindo(false);                  // quem segue é o laço daqui, 5 vezes por segundo e sem animação
  mapa.dragging.disable(); mapa.scrollWheelZoom.disable(); mapa.doubleClickZoom.disable(); mapa.keyboard.disable();
  addEventListener("resize", () => mapa.invalidateSize({ animate: false }));
  setInterval(() => {
    const eu = !document.hidden && marcJogador && marcJogador.getLatLng();
    if (eu) mapa.setView(eu, ZOOM, { animate: false });
  }, 200);
  njVigia();
})();

// ---- painel: tamanho das letras, a faixa das abas, as duas teclas (painel e mapa), fechar e pausar escondida
else if (NO_JOGO) (() => {
  // desenhada para ~1300 px de largura; em tela maior (4K) cresce junto (o mapa em si não: #mapa em tema.css)
  // a janela do mapa (96% da tela) é maior que a do painel (70%): a letra fica do mesmo tamanho nas duas
  const escala = () => document.documentElement.style.setProperty("--nj-z", Math.min(3, Math.max(1, innerWidth / (innerWidth > screen.width * 0.85 ? 1780 : 1300))).toFixed(3));
  escala();
  addEventListener("resize", escala);

  // 26/12 (usuário: "use telas que temos com as abas"): em cima de tudo, as 5 abas do app e os Ajustes (njGrupos);
  // as partes de cada aba (Mochila | Loja…) continuam onde o app as põe
  const barra = document.createElement("nav");
  barra.className = "partes nj-barra";
  barra.setAttribute("role", "tablist");
  document.querySelector(".app").prepend(barra);

  // a aba do painel (Mochila, Contratos, Diário…) em que você parou; o mapa tem a tecla dele
  let doPainel = "armario";
  try { const u = localStorage.getItem("hs3_nj_painel"); if (u !== "mapa" && grupoDe(u)) doPainel = u; } catch {}
  const irOriginal = irPara;
  irPara = (aba) => {
    irOriginal(aba);
    if (abaAtual !== aba) return;
    if (aba !== "mapa") { doPainel = aba; try { localStorage.setItem("hs3_nj_painel", aba); } catch {} }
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
  window.njEnquadrar = () => { enquadrar(); setTimeout(enquadrar, 420); };       // a aba Mapa, clicada na faixa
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
  // o app pode mandar o painel aberto mostrar uma aba (POST /api/mochila_jogo { acao: "ir", qual }): "manejo",
  // "cacadas/recordes", "ajustes", "viagem"… O pedido que já estava lá quando a página abriu não conta
  let irVisto, irPronto = false;
  setInterval(() => {
    if (!ultimoEstado || parada) return;
    const ir = ultimoEstado.config?.painel_ir, n = ir ? ir.n : null;
    if (!irPronto) { irPronto = true; irVisto = n; return; }
    if (n === irVisto) return;
    irVisto = n;
    if (!ir) return;
    const [aba, parte] = String(ir.aba).split("/");
    if (document.querySelector(".mo-modal")) moFecharModal();
    if (aba === "ajustes") return abrirInstalacao();
    if (aba === "viagem") { irPara("mapa"); njEnquadrar(); return abrirViagem(); }
    if (!grupoDe(aba)) return;
    irPara(aba);
    if (aba === "mapa") njEnquadrar();
    if (parte && aba === "cacadas") cacAba(parte);
  }, 500);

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
    if (document.querySelector(".aj-detectando")) return;          // escolhendo uma tecla nos Ajustes: ela não fecha o painel
    const q = qualTecla(nomeTecla(e.code));
    if (q) { e.preventDefault(); toque(q); }
  }, true);
  addEventListener("mousedown", (e) => {
    const q = vale() && qualTecla({ 1: "Mouse3", 3: "Mouse4", 4: "Mouse5" }[e.button]);
    if (q) { e.preventDefault(); toque(q); }
  }, true);
  addEventListener("mouseup", (e) => { if (e.button > 2) e.preventDefault(); }, true);        // voltar/avançar do navegador
  // o que abriria outra janela do navegador por cima do jogo (álbum, links) fica para o app
  const soNoApp = () => moAviso("Isso abre no app, fora do jogo.", "erro");
  addEventListener("click", (e) => { if (e.target.closest?.("a[target=_blank]")) { e.preventDefault(); e.stopPropagation(); soNoApp(); } }, true);
  window.open = () => { soNoApp(); return null; };

  njVigia();
})();
// o app fechou sem avisar (caiu): a janela escondida se fecha sozinha
function njVigia() {
  let falhas = 0;
  setInterval(async () => {
    try { await fetch("/manifest.webmanifest", { cache: "no-store" }); falhas = 0; } catch { if (++falhas >= 3) window.close(); }
  }, 60000);
}
// a faixa de cima do painel: as 5 abas do app, os Ajustes e o fim (desenharPartes em app.js chama a cada troca)
let njGruposHtml = "";
function njGrupos(g) {
  const barra = document.querySelector(".nj-barra");
  if (!barra) return;
  const nome = (k) => (document.querySelector(`#abas button[data-grupo="${k}"] span`) || {}).textContent || k;
  const eng = (document.querySelector(".trilho-config svg") || {}).outerHTML || "";
  const html = Object.keys(GRUPOS).map(k => `<button role="tab" aria-selected="${k === g}" class="${k === g ? "ativo" : ""}" data-grupo="${k}" onclick="abrirGrupo('${k}')${k === "mapa" ? ";njEnquadrar()" : ""}">${abaIcone(GRUPO_ICONE[k])}<span>${esc(nome(k))}</span></button>`).join("")
    + `<button class="nj-aj" data-grupo="ajustes" onclick="abrirInstalacao()" title="Cards, mini-mapa, teclas, voz e visual, sem sair do jogo">${eng}<span>Ajustes</span></button>` + njFaixa();
  if (html !== njGruposHtml) barra.innerHTML = njGruposHtml = html;
}
// o fim da faixa: créditos, o mapa do jogo e o botão de voltar
function njFaixa() {
  const mapaAberto = document.body.dataset.aba === "mapa", c = (ultimoEstado || {}).config || {}, v = mapaAberto ? c.mapa_teclas : c.mochila_teclas;
  const rot = v && (v.teclas.find(k => k.k === v.tecla) || {}).rotulo, cr = $("p-saldo").textContent;
  return `<span class="nj-fim">${cr && cr !== "–" ? `<b>${esc(cr)}</b>` : ""}${mapaAberto ? `<button class="nj-mj" onclick="njMapaJogo()" title="Fecha este e abre o mapa original do jogo">Mapa do jogo</button>` : ""}<button class="nj-volta" onclick="njFechar()">Voltar ao jogo${rot && rot.length < 4 ? ` <kbd>${esc(rot)}</kbd>` : ""}</button></span>`;
}
