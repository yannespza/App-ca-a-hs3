// 08/12 (pedido do usuário): card comemorativo do troféu, a partir de uma foto da Sala de troféus.
// 1) qual animal está na foto (o app sugere o abate de logo antes da foto); 2) recorte do troféu com o estande
// (automático, corrigido com pinceladas "manter"/"tirar", ou contornado à mão); 3) um dos três modelos, escolhido a cada card.
// O recorte e a imagem final são feitos no PC (card_trofeu.py). Carregado depois do lote.js (usa compartilharImagem).
const CARD_LARG = 1920;                       // largura da foto de trabalho do recorte (card_trofeu.LARGURA_TRABALHO)
let cardSt = null;

function cardDataCurta(ts) {
  if (!ts) return "";
  const d = new Date(ts * 1000);
  return `${String(d.getDate()).padStart(2, "0")}/${String(d.getMonth() + 1).padStart(2, "0")}`;
}

async function abrirCard(arquivo) {
  let est;
  try { est = await (await fetch("/api/card/estado?arquivo=" + encodeURIComponent(arquivo))).json(); } catch { return moAviso("Sem resposta do app do PC.", "erro"); }
  cardSt = { arquivo, est, abate: est.sugerido || null, layout: est.layout || "classico", pinc: [], contorno: [],
    ferramenta: est.deps.pronto ? "tirar" : "contorno", raio: 24, previa: est.previa || null, ocupado: false, img: null, traco: null };
  moModal(`<header class="mo-jan-topo"><div><h3>Card do troféu</h3><small>Recorte o troféu, escolha o modelo e compartilhe</small></div>
      <button class="mo-x" onclick="moFecharModal()">✕</button></header>
    <div class="mo-jan-corpo card-jan" id="card-jan"></div>`);
  cardDesenhar();
  if (est.deps.pronto && !est.previa) cardRecortar();
  if (est.deps.fase === "baixando") cardVigiarDownload();
}

function cardOpcoesAbate() {
  const l = cardSt.est.lista || [];
  const op = c => `<option value="${c.id}" ${c.id === cardSt.abate ? "selected" : ""}>${esc(c.especie)}${c.sexo ? " " + esc(c.sexo.toLowerCase()) : ""}`
    + `${c.pontos != null ? ` · ${num1(c.pontos)} pts` : ""}${c.medalha ? " · " + c.medalha : ""}${c.pelagem ? " · " + esc(c.pelagem.toLowerCase()) : ""}`
    + ` · ${cardDataCurta(c.ts)}${c.reserva ? " · " + esc(c.reserva) : ""}</option>`;
  return `<option value="">Escolha o animal…</option>` + l.map(op).join("");
}

function cardBaixarHtml() {
  const d = cardSt.est.deps;
  if (d.pronto) return "";
  if (d.fase === "baixando") {
    const p = d.total ? Math.round(100 * d.feito / d.total) : 0;
    return `<div class="card-baixa"><b>Baixando o recorte automático… ${p}%</b><div class="card-barra"><i style="width:${p}%"></i></div>
      <small>${Math.round(d.feito / 1e6)} de ${d.mb_total} MB. Pode continuar usando o app; o contorno à mão funciona enquanto isso.</small></div>`;
  }
  return `<div class="card-baixa"><b>Recorte automático (opcional)</b>
    <small>Acha o animal e o estande sozinho. Baixa uma vez só ${d.mb_total} MB para a pasta do programa; as atualizações do app não baixam de novo.
    Sem ele, contorne o troféu na foto com cliques (ou o dedo).${d.fase === "erro" ? `<br><span class="erro">O download falhou: ${esc(d.erro || "")}</span>` : ""}</small>
    <button class="btn-papel verde" onclick="cardBaixar()">⬇ Baixar (${d.mb_total} MB)</button></div>`;
}

function cardDesenhar() {
  const el = $("card-jan");
  if (!el || !cardSt) return;
  const rolagem = el.scrollTop;
  const s = cardSt, auto = s.est.deps.pronto;
  const ferr = (id, txt, tit) => `<button class="${s.ferramenta === id ? "ativo" : ""}" title="${tit}" onclick="cardFerramenta('${id}')">${txt}</button>`;
  const fotoUrl = s.previa || "/api/trofeu/" + encodeURIComponent(s.arquivo);
  const lay = (s.est.layouts || []).map(l => `<button class="card-lay ${s.layout === l.id ? "ativo" : ""}" onclick="cardSt.layout='${l.id}';cardDesenhar()">
      <b>${esc(l.nome)}</b><small>${esc(l.desc)}</small></button>`).join("");
  el.innerHTML = `
    <section class="card-passo"><h4>1 · Qual animal está na foto?</h4>
      <select id="card-abate" onchange="cardSt.abate=+this.value||null">${cardOpcoesAbate()}</select>
      ${s.est.sugerido ? "" : `<small class="item-sub">Não achei abate logo antes desta foto: escolha na lista (o mais novo primeiro).</small>`}</section>
    <section class="card-passo"><h4>2 · Recorte o troféu com o estande</h4>
      ${cardBaixarHtml()}
      <div class="card-ferr segmentos">
        ${auto ? ferr("tirar", "✂ Tirar", "Pinte o que deve sair (chão, parede, quadro…)") + ferr("manter", "✋ Manter", "Pinte o que deve ficar (parte do estande que sumiu)") : ""}
        ${ferr("contorno", "✏ Contornar", "Clique em volta do troféu, ponto a ponto")}
      </div>
      <div class="card-ferr2">
        ${s.ferramenta === "contorno" ? `<button class="btn-papel verde" id="card-fechar" onclick="cardFecharContorno()" ${s.contorno.length < 3 ? "disabled" : ""}>Fechar contorno (${s.contorno.length} pontos)</button>`
          : `<label>Pincel <input type="range" min="6" max="90" value="${s.raio}" oninput="cardSt.raio=+this.value"></label>`}
        <button class="btn-papel" onclick="cardDesfazer()">↶ Desfazer</button>
        <button class="btn-papel cinza" onclick="cardRecomecar()">Recomeçar</button>
        <span class="card-status" id="card-status">${s.ocupado ? "Recortando…" : ""}</span>
      </div>
      <div class="card-foto" id="card-foto"><img id="card-img" src="${fotoUrl}" alt="" onload="cardAjustarTela()"><canvas id="card-tela"></canvas></div>
      <small class="item-sub">${auto ? "O que ficou escuro sai do card. Pinte por cima para corrigir: ✂ tira, ✋ devolve. Cada pincelada refaz o recorte."
        : "Clique em volta do troféu (animal e estande), ponto a ponto, e aperte Fechar contorno."}</small></section>
    <section class="card-passo"><h4>3 · Modelo do card</h4><div class="card-lays">${lay}</div>
      <div class="card-acoes"><button class="btn-papel verde" onclick="cardGerar()" ${s.ocupado ? "disabled" : ""}>🏆 Gerar card</button></div>
      <div id="card-saida">${s.img ? cardSaidaHtml() : ""}</div></section>`;
  el.scrollTop = rolagem;
  cardLigarTela();
}

function cardSaidaHtml() {
  return `<img class="card-final" src="${cardSt.img.url}" alt="Card do troféu">
    <div class="card-acoes"><button class="btn-papel verde" onclick="cardCompartilhar()">Compartilhar</button>
      <a class="btn-papel" href="${cardSt.img.url}" target="_blank">Abrir em tamanho cheio</a></div>`;
}

function cardBotaoContorno() {
  const b = $("card-fechar");
  if (b) { b.disabled = cardSt.contorno.length < 3; b.textContent = `Fechar contorno (${cardSt.contorno.length} pontos)`; }
}
function cardFerramenta(f) { cardSt.ferramenta = f; cardDesenhar(); }

// ---- tela de pintura por cima da foto (coordenadas da foto de trabalho, CARD_LARG de largura)
function cardAjustarTela() {
  const img = $("card-img"), tela = $("card-tela");
  if (!img || !tela) return;
  tela.width = img.clientWidth; tela.height = img.clientHeight;
  cardRedesenharTracos();
}
function cardEscala() { const img = $("card-img"); return img && img.clientWidth ? CARD_LARG / img.clientWidth : 1; }
function cardRedesenharTracos() {
  const tela = $("card-tela");
  if (!tela) return;
  const c = tela.getContext("2d"), k = 1 / cardEscala();
  c.clearRect(0, 0, tela.width, tela.height);
  c.lineCap = "round"; c.lineJoin = "round";
  const tracos = cardSt.pinc.concat(cardSt.traco ? [cardSt.traco] : []);
  for (const t of tracos) {
    c.strokeStyle = c.fillStyle = t.t === "manter" ? "rgba(90,200,90,.45)" : "rgba(230,70,50,.45)";
    c.lineWidth = 2 * t.r * k;
    c.beginPath();
    t.p.forEach(([x, y], i) => i ? c.lineTo(x * k, y * k) : c.moveTo(x * k, y * k));
    if (t.p.length === 1) { c.arc(t.p[0][0] * k, t.p[0][1] * k, t.r * k, 0, 7); c.fill(); } else c.stroke();
  }
  if (cardSt.contorno.length) {
    c.strokeStyle = "#ffd54a"; c.fillStyle = "#ffd54a"; c.lineWidth = 2;
    c.beginPath();
    cardSt.contorno.forEach(([x, y], i) => i ? c.lineTo(x * k, y * k) : c.moveTo(x * k, y * k));
    c.stroke();
    for (const [x, y] of cardSt.contorno) { c.beginPath(); c.arc(x * k, y * k, 4, 0, 7); c.fill(); }
  }
}
function cardLigarTela() {
  const tela = $("card-tela");
  if (!tela) return;
  const ponto = (e) => { const r = tela.getBoundingClientRect(), k = CARD_LARG / r.width; return [Math.round((e.clientX - r.left) * k), Math.round((e.clientY - r.top) * k)]; };
  tela.onpointerdown = (e) => {
    if (cardSt.ocupado) return;
    e.preventDefault();
    if (cardSt.ferramenta === "contorno") { cardSt.contorno.push(ponto(e)); cardRedesenharTracos(); cardBotaoContorno(); return; }
    tela.setPointerCapture(e.pointerId);
    cardSt.traco = { t: cardSt.ferramenta, r: cardSt.raio, p: [ponto(e)] };
    cardRedesenharTracos();
  };
  tela.onpointermove = (e) => {
    if (!cardSt.traco) return;
    const p = ponto(e), u = cardSt.traco.p[cardSt.traco.p.length - 1];
    if (Math.hypot(p[0] - u[0], p[1] - u[1]) >= 6) { cardSt.traco.p.push(p); cardRedesenharTracos(); }
  };
  tela.onpointerup = tela.onpointercancel = () => {
    if (!cardSt.traco) return;
    cardSt.pinc.push(cardSt.traco); cardSt.traco = null;
    cardRecortar();
  };
}
function cardDesfazer() {
  if (cardSt.ferramenta === "contorno" && cardSt.contorno.length && !cardSt.contornoFechado) { cardSt.contorno.pop(); cardRedesenharTracos(); cardBotaoContorno(); return; }
  if (cardSt.pinc.length) { cardSt.pinc.pop(); cardRecortar(); return; }
  if (cardSt.contorno.length) { cardSt.contorno = []; cardSt.contornoFechado = false; cardRecortar(); }
}
function cardRecomecar() {
  cardSt.pinc = []; cardSt.contorno = []; cardSt.contornoFechado = false;
  if (cardSt.est.deps.pronto) cardRecortar();
  else { cardSt.previa = null; cardDesenhar(); }
}
function cardFecharContorno() {
  if (cardSt.contorno.length < 3) return;
  cardSt.contornoFechado = true;
  cardRecortar();
}

async function cardRecortar() {
  const s = cardSt;
  if (!s) return;
  if (!s.est.deps.pronto && !(s.contornoFechado && s.contorno.length >= 3)) { cardDesenhar(); return; }
  s.ocupado = true;
  const st = $("card-status"); if (st) st.textContent = "Recortando…";
  let r;
  try {
    r = await post("/api/card/recortar", { arquivo: s.arquivo, pinceladas: s.pinc, contorno: s.contornoFechado ? s.contorno : null });
  } catch { r = { ok: false, erro: "Sem resposta do app do PC." }; }
  s.ocupado = false;
  if (cardSt !== s) return;
  if (!r.ok) { moAviso(r.erro || "Não deu para recortar.", "erro"); cardDesenhar(); return; }
  s.previa = r.previa;
  if (s.ferramenta === "contorno" && s.contornoFechado && s.est.deps.pronto) s.ferramenta = "tirar";
  cardDesenhar();
}

async function cardBaixar() {
  const r = await post("/api/card/baixar");
  if (r.deps) cardSt.est.deps = r.deps;
  cardDesenhar();
  cardVigiarDownload();
}
async function cardVigiarDownload() {
  while (cardSt && $("card-jan")) {
    await new Promise(ok => setTimeout(ok, 1500));
    let e;
    try { e = await (await fetch("/api/card/estado")).json(); } catch { continue; }
    if (!cardSt) return;
    const antes = cardSt.est.deps.fase;
    cardSt.est.deps = e.deps;
    if (e.deps.fase !== "baixando") {
      cardDesenhar();
      if (e.deps.pronto && antes === "baixando") { moAviso("Recorte automático pronto.", "ok"); cardSt.ferramenta = "tirar"; if (!cardSt.contornoFechado) cardRecortar(); }
      return;
    }
    const b = document.querySelector(".card-baixa");
    if (b) b.outerHTML = cardBaixarHtml();
  }
}

async function cardGerar() {
  const s = cardSt;
  if (!s.abate) return moAviso("Escolha qual animal está na foto (passo 1).", "erro");
  if (!s.previa) return moAviso(s.est.deps.pronto ? "Espere o recorte terminar." : "Contorne o troféu na foto (passo 2).", "erro");
  if (!s.est.navegador) moAviso("Não achei o Edge neste PC: o card pode não sair.", "erro");
  s.ocupado = true; cardDesenhar();
  const saida = $("card-saida"); if (saida) saida.innerHTML = `<p class="item-sub">Montando o card…</p>`;
  let r;
  try { r = await post("/api/card/gerar", { arquivo: s.arquivo, abate: s.abate, layout: s.layout }); } catch { r = { ok: false, erro: "Sem resposta do app do PC." }; }
  s.ocupado = false;
  if (cardSt !== s) return;
  if (!r.ok) { cardDesenhar(); return moAviso(r.erro || "Não deu para montar o card.", "erro"); }
  s.img = { url: r.img, nome: r.nome };
  cardDesenhar();
  const f = document.querySelector(".card-final"); if (f) f.scrollIntoView({ behavior: "smooth", block: "start" });
}
async function cardCompartilhar() {
  const i = cardSt && cardSt.img;
  if (!i) return;
  try {
    const blob = await (await fetch(i.url)).blob();
    await compartilharImagem(blob, i.nome, "Meu troféu no Hunting Simulator 3");
  } catch { window.open(i.url, "_blank"); }
}
window.addEventListener("resize", () => { if ($("card-tela")) cardAjustarTela(); });
