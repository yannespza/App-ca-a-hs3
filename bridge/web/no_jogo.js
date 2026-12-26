// O app dentro do jogo (26/12), esta mesma página com outro endereço: /?mochila=1 é o painel (as 5 abas do app e os
// Ajustes) e /?mini=1 é o mini-mapa. MINI, TELA e NO_JOGO são decididos no index.html, antes de tudo (NO_JOGO vale nas
// duas: sem sons, falas nem avisos de versão).
// Com &tela=1 (TELA) a página é montada por um navegador sem janela e o mod mostra as fotos dela no jogo, como os cards
// (bridge/tela_jogo.py): quem acorda, faz dormir e repassa mouse e teclas é o app. Sem &tela=1 ela é a janela do
// Edge por cima do jogo (bridge/mochila_jogo.py), que continua valendo enquanto o jogo não for reaberto com o mod novo.

// ---- mini-mapa: só o mapa, com você sempre no meio. A janela não recebe mouse nem teclado
if (MINI) (() => {
  const ZOOM = 0.5;                       // ~3 m por ponto: uns 600 m de lado a lado
  marcarSeguindo(false);                  // quem segue é o laço daqui, 5 vezes por segundo e sem animação
  mapa.dragging.disable(); mapa.scrollWheelZoom.disable(); mapa.doubleClickZoom.disable(); mapa.keyboard.disable();
  // dentro do jogo a página tem o tamanho da foto (475 px num jogo em 4K): o desenho cresce na mesma proporção
  const zoom = () => {
    const z = Math.max(1, innerWidth / 317), m = $("mapa");
    m.style.zoom = z.toFixed(3); m.style.width = (innerWidth / z).toFixed(1) + "px"; m.style.height = (innerHeight / z).toFixed(1) + "px";
    mapa.invalidateSize({ animate: false });
  };
  addEventListener("resize", zoom);
  zoom();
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
  // dentro do jogo (TELA) a página tem o tamanho da foto que vai para o jogo, e o app diz se é o mapa (njAcordar)
  let telaBase = 1300;
  const escala = () => document.documentElement.style.setProperty("--nj-z", Math.min(3, Math.max(TELA ? 0.5 : 1, innerWidth / (TELA ? telaBase : innerWidth > screen.width * 0.85 ? 1780 : 1300))).toFixed(3));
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
  let njAcordou = false;                 // dentro do jogo: o app já mandou abrir o painel alguma vez
  const irOriginal = irPara;
  irPara = (aba) => {
    irOriginal(aba);
    if (abaAtual !== aba) return;
    if (aba !== "mapa") { doPainel = aba; try { localStorage.setItem("hs3_nj_painel", aba); } catch {} }
    if (aba === "mapa") for (const ms of [0, 120, 400]) setTimeout(() => mapa.invalidateSize(), ms);
    // o nome da aba só vai depois de o painel ter sido aberto uma vez: a aba em que a página nasce não é escolha de ninguém
    // e apagaria a que o app guardou (26/12, no jogo: depois de atualizar, o painel abria na Mochila)
    post("/api/mochila_jogo", { acao: "aba", qual: aba === "mapa" ? "mapa" : "painel", nome: !TELA || njAcordou ? aba : undefined }).catch(() => {});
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
  let parada = TELA, voltouEm = Date.now(), fechouEm = 0;
  Object.defineProperty(document, "hidden", { configurable: true, get: () => parada });
  const acordar = () => {
    if (!parada || Date.now() - fechouEm < 400) return;
    parada = false; voltouEm = Date.now();
    atualizar();
    pedida().then(irQual);
  };
  if (TELA) {
    // dentro do jogo quem acorda e faz dormir é o app (tela_jogo.py), na hora em que mostra e esconde o painel
    setTimeout(() => irPara(doPainel));
    // guardada: a aba em que você parou, que o app guarda (este navegador é visitante e esquece tudo ao fechar)
    window.njAcordar = (qual, trocar = true, guardada = "") => {
      const primeira = !njAcordou;
      njAcordou = true;
      if (primeira && guardada && guardada !== "mapa" && grupoDe(guardada)) { doPainel = guardada; if (abaAtual !== "mapa") irPara(guardada); }
      telaBase = qual === "mapa" ? 1780 : 1300; escala();
      if (abaAtual === "mapa") for (const ms of [0, 150]) setTimeout(() => mapa.invalidateSize(), ms);
      if (!trocar) return;
      parada = false; voltouEm = Date.now(); atualizar(); irQual(qual === "mapa" ? "mapa" : "painel");
    };
    // o visual é o do app do PC (o navegador sem janela tem a memória dele, separada)
    setInterval(() => {
      const c = (ultimoEstado || {}).config || {}, v = c.visual_pc;
      if (v && v !== visualAtual()) aplicarVisual(v, true);
      if (visualAtual() === "rancho" && typeof c.noite_pc === "boolean" && document.body.classList.contains("noite") !== c.noite_pc) alternarNoite(c.noite_pc);
    }, 2000);
    window.njDormir = () => { hiCalar(); parada = true; document.querySelector(".nj-lista")?.remove(); };
  } else {
    addEventListener("blur", () => { parada = true; });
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
  }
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
    if (document.querySelector(".aj-detectando") || TELA) return;  // escolhendo uma tecla nos Ajustes, ela não fecha o painel; dentro do jogo as teclas do painel são do app
    const q = qualTecla(nomeTecla(e.code));
    if (q) { e.preventDefault(); toque(q); }
  }, true);
  addEventListener("mousedown", (e) => {
    const q = vale() && qualTecla({ 1: "Mouse3", 3: "Mouse4", 4: "Mouse5" }[e.button]);
    if (q) { e.preventDefault(); toque(q); }
  }, true);
  addEventListener("mouseup", (e) => { if (e.button > 2) e.preventDefault(); }, true);        // voltar/avançar do navegador
  // sem janela, a lista de um <select> não aparece na foto da página: no lugar dela, uma lista desenhada aqui
  if (TELA) addEventListener("mousedown", (e) => {
    const s = e.target.closest?.("select");
    if (!s || s.disabled || e.button) return;
    e.preventDefault();
    document.querySelector(".nj-lista")?.remove();
    // a página inteira tem zoom (--nj-z): as medidas vêm em pontos da tela e a posição da lista é dada em pontos da
    // página, z vezes menores (26/12, no jogo: sem a conta a lista nascia fora da tela)
    const z = parseFloat(getComputedStyle(document.documentElement).zoom) || 1;
    const r = s.getBoundingClientRect(), cx = document.createElement("div"), embaixo = innerHeight - r.bottom, cima = r.top;
    const px = (v) => Math.round(v / z) + "px";
    cx.className = "nj-lista";
    cx.style.cssText = `left:${px(r.left)};min-width:${px(r.width)};` + (embaixo >= 220 || embaixo >= cima
      ? `top:${px(r.bottom)};max-height:${px(embaixo - 10)}` : `bottom:${px(innerHeight - r.top)};max-height:${px(cima - 10)}`);
    cx.innerHTML = [...s.options].map((o, i) => `<button type="button" class="${i === s.selectedIndex ? "ativo" : ""}" data-i="${i}" ${o.disabled ? "disabled" : ""}>${esc(o.textContent)}</button>`).join("");
    const fora = (ev) => { if (!cx.contains(ev.target)) { cx.remove(); removeEventListener("mousedown", fora, true); } };
    cx.onclick = (ev) => {
      const b = ev.target.closest("button");
      if (!b) return;
      cx.remove(); removeEventListener("mousedown", fora, true);
      if (s.selectedIndex === +b.dataset.i) return;
      s.selectedIndex = +b.dataset.i;
      s.dispatchEvent(new Event("input", { bubbles: true })); s.dispatchEvent(new Event("change", { bubbles: true }));
    };
    document.body.append(cx);
    cx.querySelector(".ativo")?.scrollIntoView({ block: "nearest" });
    setTimeout(() => addEventListener("mousedown", fora, true));
  }, true);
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
