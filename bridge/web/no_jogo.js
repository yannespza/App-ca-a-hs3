// O painel do app dentro do jogo (26/12): esta mesma página com outro endereço, /?mochila=1. TELA e NO_JOGO são decididos
// no index.html, antes de tudo (NO_JOGO: sem sons, falas nem avisos de versão).
// 27/12 (usuário): no jogo ficam só a Mochila e as Missões. Mapa, Animais, Caçadas e Ajustes são só do app.
// Com &tela=1 (TELA) a página é montada por um navegador sem janela e o mod mostra as fotos dela no jogo, como os cards
// (bridge/tela_jogo.py): quem acorda, faz dormir e repassa mouse e teclas é o app. Sem &tela=1 ela é a janela do
// Edge por cima do jogo (bridge/mochila_jogo.py), que continua valendo enquanto o jogo não for reaberto com o mod novo.

// ---- tamanho das letras, a faixa das abas, a tecla do painel, fechar e pausar escondida
if (NO_JOGO) (() => {
  // desenhada para ~1300 px de largura; em tela maior (4K) cresce junto
  // dentro do jogo (TELA) a página tem o tamanho da foto que vai para o jogo
  const escala = () => document.documentElement.style.setProperty("--nj-z", Math.min(3, Math.max(TELA ? 0.5 : 1, innerWidth / 1300)).toFixed(3));
  escala();
  addEventListener("resize", escala);

  // o que não tem aba aqui não abre (botões como "Ver no mapa" avisam que é no app)
  const soNoApp = () => moAviso("Isso fica no app, fora do jogo.", "erro");
  for (const g of Object.keys(GRUPOS)) if (g !== "mochila" && g !== "missoes") delete GRUPOS[g];

  // em cima de tudo, as abas (njGrupos); as partes de cada uma (Mochila | Loja…) continuam onde o app as põe
  const barra = document.createElement("nav");
  barra.className = "partes nj-barra";
  barra.setAttribute("role", "tablist");
  document.querySelector(".app").prepend(barra);

  // a aba (Mochila, Contratos, História…) em que você parou
  let doPainel = "armario";
  try { const u = localStorage.getItem("hs3_nj_painel"); if (grupoDe(u)) doPainel = u; } catch {}
  let njAcordou = false;                 // dentro do jogo: o app já mandou abrir o painel alguma vez
  const irOriginal = irPara;
  irPara = (aba) => {
    if (!grupoDe(aba)) return soNoApp();
    irOriginal(aba);
    doPainel = aba;
    try { localStorage.setItem("hs3_nj_painel", aba); } catch {}
    // o nome da aba só vai depois de o painel ter sido aberto uma vez: a aba em que a página nasce não é escolha de ninguém
    // e apagaria a que o app guardou (26/12, no jogo: depois de atualizar, o painel abria na Mochila)
    if (!TELA || njAcordou) post("/api/mochila_jogo", { acao: "aba", nome: aba }).catch(() => {});
  };
  // ao abrir, os dados da aba são pedidos de novo; com uma janela da página aberta (comprar, escolher), ela fica
  const mostrar = () => {
    if (document.querySelector(".mo-modal")) return;
    irPara(doPainel);
    if (abaAtual === "armario") renderArmario(true);
  };

  // escondida = página parada: nenhum pedido ao app de segundo em segundo
  let parada = TELA, voltouEm = Date.now(), fechouEm = 0;
  Object.defineProperty(document, "hidden", { configurable: true, get: () => parada });
  const acordar = () => {
    if (!parada || Date.now() - fechouEm < 400) return;
    parada = false; voltouEm = Date.now();
    atualizar();
    mostrar();
  };
  if (TELA) {
    // dentro do jogo quem acorda e faz dormir é o app (tela_jogo.py), na hora em que mostra e esconde o painel
    setTimeout(() => irPara(doPainel));
    // guardada: a aba em que você parou, que o app guarda (este navegador é visitante e esquece tudo ao fechar)
    window.njAcordar = (guardada = "") => {
      if (!njAcordou && grupoDe(guardada)) doPainel = guardada;
      njAcordou = true;
      parada = false; voltouEm = Date.now(); atualizar(); mostrar();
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
    irPara(doPainel);
  }
  let faixa = "";                        // créditos e tecla chegam depois da página
  setInterval(() => { if (!parada && njFaixa() !== faixa) { faixa = njFaixa(); desenharPartes(); } }, 1000);
  const parar = () => { hiCalar(); parada = true; fechouEm = Date.now(); };
  window.njFechar = () => { parar(); post("/api/mochila_jogo", { acao: "fechar" }); };
  const nomeTecla = (c) => /^Key[A-Z]$|^Digit\d$/.test(c) ? c.slice(-1) : /^Numpad\d$/.test(c) ? "Num" + c.slice(-1) : c;
  const daTecla = (t) => !!t && t === ((ultimoEstado || {}).config || {}).mochila_teclas?.tecla;
  const vale = () => Date.now() - voltouEm > 300;                 // a tecla que abriu não fecha em seguida
  // a mesma tecla fecha. Quem decide é o app, que também está vendo o teclado
  const toque = async () => {
    let r;
    try { r = await post("/api/mochila_jogo", { acao: "tecla" }); } catch { r = {}; }
    if (r.fechou) parar(); else if (!r.ok) njFechar();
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
    if (TELA) return;                                          // dentro do jogo a tecla do painel é do app
    if (daTecla(nomeTecla(e.code))) { e.preventDefault(); toque(); }
  }, true);
  addEventListener("mousedown", (e) => {
    if (vale() && daTecla({ 1: "Mouse3", 3: "Mouse4", 4: "Mouse5" }[e.button])) { e.preventDefault(); toque(); }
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
  addEventListener("click", (e) => { if (e.target.closest?.("a[target=_blank]")) { e.preventDefault(); e.stopPropagation(); soNoApp(); } }, true);
  window.open = () => { soNoApp(); return null; };

  // o app fechou sem avisar (caiu): a janela escondida se fecha sozinha
  let falhas = 0;
  setInterval(async () => {
    try { await fetch("/manifest.webmanifest", { cache: "no-store" }); falhas = 0; } catch { if (++falhas >= 3) window.close(); }
  }, 60000);
})();
// a faixa de cima do painel: as abas e o fim (desenharPartes em app.js chama a cada troca)
let njGruposHtml = "";
function njGrupos(g) {
  const barra = document.querySelector(".nj-barra");
  if (!barra) return;
  const nome = (k) => (document.querySelector(`#abas button[data-grupo="${k}"] span`) || {}).textContent || k;
  const html = Object.keys(GRUPOS).map(k => `<button role="tab" aria-selected="${k === g}" class="${k === g ? "ativo" : ""}" data-grupo="${k}" onclick="abrirGrupo('${k}')">${abaIcone(GRUPO_ICONE[k])}<span>${esc(nome(k))}</span></button>`).join("") + njFaixa();
  if (html !== njGruposHtml) barra.innerHTML = njGruposHtml = html;
}
// o fim da faixa: créditos e o botão de voltar
function njFaixa() {
  const v = ((ultimoEstado || {}).config || {}).mochila_teclas;
  const rot = v && (v.teclas.find(k => k.k === v.tecla) || {}).rotulo, cr = $("p-saldo").textContent;
  return `<span class="nj-fim">${cr && cr !== "–" ? `<b>${esc(cr)}</b>` : ""}<button class="nj-volta" onclick="njFechar()">Voltar ao jogo${rot && rot.length < 4 ? ` <kbd>${esc(rot)}</kbd>` : ""}</button></span>`;
}
