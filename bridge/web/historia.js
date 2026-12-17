// 17/12 (usuário: modo história "A Linhagem"): aba História. Dados: GET /api/historia; ações: POST /api/historia.
// Painéis: Missão, Capítulos, Caderno, Agentes, Tabelas e Medalhas. Antes de iniciar: a capa com o botão INICIAR.
// O que ainda não aconteceu na história não vem do app (capítulo fechado, página que falta): aqui só se desenha.
let hiAba = "missao", hiDados = null, hiAssin = "", hiConfirma = false, hiMsg = "", hiEspaco = false, hiMapa = null, hiCirculoMapa = null;

const hiAg = (k, nome, icone) => (k === "earl" ? `<img class="hi-earl" src="/img/npc_earl.png" alt="">` : imgTag(icone)) + ` ${esc(nome)}`;
const hiMed = (cor, texto = true) => `<span class="hi-med">${imgMedalha(cor, "", "Hunt")}${texto ? " " + cor.charAt(0).toUpperCase() + cor.slice(1) : ""}</span>`;
const hiEsp = (tag, grupo, nome, sub) => `<span class="esp">${silCel(tag, grupo)}<span><b>${esc(nome || "")}</b>${sub ? `<small>${esc(sub)}</small>` : ""}</span></span>`;
const hiM = v => v == null || v === "" ? "–" : `${Math.round(v)} m`;
const hiKg = v => !v ? "–" : `${Number(v).toFixed(1).replace(".", ",")} kg`;
const hiHora = h => typeof h !== "number" ? "" : `${Math.floor(h)}h${String(Math.floor((h % 1) * 60)).padStart(2, "0")}`;
const hiFalta = f => f == null ? "" : f === 0 ? "na hora certa" : `falta ${Math.floor(f)}h${String(Math.round((f % 1) * 60) % 60).padStart(2, "0")}`;

async function renderHistoria(forcar) {
  const el = $("painel-historia");
  if (!el) return;
  let t = "";
  try { t = await (await fetch("/api/historia")).text(); } catch { return; }
  let novo;
  try { novo = JSON.parse(t); } catch { return; }
  // a hora do jogo anda o tempo todo: fica fora da comparação e é trocada no lugar (redesenhar tudo refaz o mini-mapa)
  const agora = novo.missao ? { hora: novo.missao.hora, falta_h: novo.missao.falta_h } : null;
  const assin = JSON.stringify(novo, (k, v) => k === "hora" || k === "falta_h" ? undefined : v) + "|" + hiAba + hiConfirma + hiMsg + hiEspaco;
  hiDados = novo;
  if (!forcar && assin === hiAssin && el.innerHTML) {
    const h = $("hi-agora");
    if (h && agora && typeof agora.hora === "number") h.textContent = hiHora(agora.hora) + (agora.falta_h != null ? " · " + hiFalta(agora.falta_h) : "");
    return;
  }
  hiAssin = assin;
  const d = hiDados, rolagem = el.scrollTop;
  hiMapa = null;
  if (!d.iniciada) { el.innerHTML = hiCapa(d); return; }
  const abas = [["missao", "Missão"], ["capitulos", "Capítulos"], ["caderno", "Caderno"], ["agentes", "Agentes"], ["tabelas", "Tabelas"], ["medalhas", "Medalhas"]];
  el.innerHTML = `<header class="pag-topo hi-top"><div><h2>${esc(d.titulo)}</h2><p>Capítulo ${d.capitulo} de ${d.capitulos_total} · ${d.feitas} de ${d.total} missões${d.pausada ? " · <b>pausada</b>" : ""}</p></div>
      <div class="hi-prog" title="${d.feitas} de ${d.total} missões"><i style="width:${Math.round(d.feitas / d.total * 100)}%"></i></div></header>
    <div class="cac-abas" role="tablist">${abas.map(([k, n]) => `<button class="${hiAba === k ? "ativo" : ""}" onclick="hiTrocar('${k}')">${n}</button>`).join("")}</div>
    ${({ missao: hiMissao, capitulos: hiCapitulos, caderno: hiCaderno, agentes: hiAgentes, tabelas: hiTabelas, medalhas: hiMedalhas })[hiAba](d)}`;
  el.scrollTop = rolagem;
  if (hiAba === "missao") hiDesenharMapa(d.missao);
}
function hiTrocar(a) { hiAba = a; hiMsg = ""; hiEspaco = false; renderHistoria(true); }

// ------------------------------------------------------------ capa (antes de iniciar)
function hiCapa(d) {
  return `<section class="cac-bloco hi-capa"><div class="hi-capa-t">${esc(d.titulo)}</div><p>${esc(d.capa)}</p>
      <p class="hi-nota">${d.capitulos_total} capítulos · ${d.total} missões · Colorado e Texas</p>
      ${hiConfirma ? "" : `<button class="btn-papel verde hi-ini" onclick="hiConfirma=true;hiMsg='';renderHistoria(true)">Iniciar história</button>`}</section>
    ${hiConfirma ? `<section class="cac-bloco hi-aviso"><h3>Antes de começar</h3>
      <p>Vou guardar uma <b>cópia de segurança</b> do seu save de hoje, com todos os animais. A história continua no seu save de sempre, com tudo o que você já tem.</p>
      <p class="hi-nota">Por enquanto está pronto o capítulo 1. Os outros chegam nas próximas versões e continuam de onde você parou.</p>
      ${hiMsg ? `<p class="hi-erro">${esc(hiMsg)}</p>` : ""}
      <div class="hi-bot"><button class="btn-papel verde" id="hi-comecar" onclick="hiIniciar()">Guardar cópia e começar</button><button class="btn-papel" onclick="hiConfirma=false;hiMsg='';renderHistoria(true)">Agora não</button></div></section>` : ""}`;
}
async function hiIniciar() {
  const b = $("hi-comecar");
  if (b) { b.disabled = true; b.textContent = "Guardando a cópia…"; }
  let r;
  try { r = await post("/api/historia", { acao: "iniciar" }); } catch { r = { ok: false, erro: "Sem resposta do app." }; }
  if (r.ok) { hiConfirma = false; hiMsg = ""; hiAba = "missao"; if (typeof moAviso === "function") moAviso("Cópia de segurança guardada. A história começou.", "ok"); }
  else hiMsg = r.erro || "Não deu para começar agora.";
  renderHistoria(true);
}
async function hiAcao(corpo) {
  let r;
  try { r = await post("/api/historia", corpo); } catch { r = { ok: false, erro: "Sem resposta do app." }; }
  hiMsg = r.ok ? "" : (r.erro || "Não deu certo.");
  renderHistoria(true);
  return r;
}

// ------------------------------------------------------------ missão
function hiMissao(d) {
  const m = d.missao;
  if (!m) {
    return `<section class="cac-bloco hi-capa"><div class="hi-capa-t">Capítulo ${d.capitulo} completo</div>
      <p>A página deste capítulo está no Caderno. O próximo capítulo chega numa próxima versão do app e continua daqui, com tudo o que você fez.</p>
      <div class="hi-bot hi-centro"><button class="btn-papel verde" onclick="hiTrocar('caderno')">Abrir o caderno</button><button class="btn-papel" onclick="hiTrocar('tabelas')">Ver as tabelas</button></div></section>`;
  }
  const k = m.kit, tem = v => v ? "Sim" : "Não";
  const kit = !k ? "" : `<table class="tabela hi-kit"><thead><tr><th>Kit da missão</th><th></th><th class="nr">Você tem</th></tr></thead><tbody>
      ${k.pronto ? `<tr><td>Arma</td><td><b>${esc(k.arma.nome)}</b>${k.arma.tem ? (k.arma.slot ? `<small class="hi-sub">na mochila, espaço ${k.arma.slot}</small>` : "") : `<small class="hi-sub">na loja por $${k.arma.preco || 0}</small>`}</td><td class="nr">${tem(k.arma.tem)}</td></tr>
        <tr><td>Munição</td><td><b>${esc(k.municao.nome)}</b></td><td class="nr">${tem(k.municao.tem)}</td></tr>`
      : `<tr><td>Arma</td><td><b>${esc(k.arma_txt || "")}</b><small class="hi-sub">abra o jogo para o app ler as suas armas</small></td><td class="nr">–</td></tr>`}
      <tr><td>Roupa</td><td>Livre nesta missão</td><td class="nr">–</td></tr></tbody></table>`;
  const espacos = hiEspaco && k && k.pronto ? `<div class="hi-espacos"><b>Em qual espaço da mochila?</b> ${(k.espacos || []).map(e => `<button class="btn-papel" onclick="hiMochila(${e.n})">Espaço ${e.n}${e.nome ? ` <small>(hoje: ${esc(e.nome)})</small>` : ""}</button>`).join(" ")}
      <button class="btn-papel cinza" onclick="hiEspaco=false;renderHistoria(true)">Cancelar</button>
      <p class="hi-nota">Só esse espaço muda. ${k.arma.tem ? "" : `A arma é comprada na loja do jogo ($${k.arma.preco || 0}). `}O resto da mochila fica como está.</p></div>` : "";
  const estado = d.pausada ? `<span class="hi-etq">Pausada</span>` : `<span class="hi-etq v">Em andamento</span>`;
  return `<div class="hi-missao">
    <section class="cac-bloco hi-m1">
      <div class="hi-mtopo"><span class="hi-etq">Capítulo ${m.cap} · missão ${m.n} de ${m.de}</span>${estado}</div>
      <h3 class="hi-mt">${esc(m.titulo)}</h3>
      ${m.abertura ? `<p class="hi-abre">${esc(m.abertura)}</p>` : ""}
      <p class="hi-quem">${hiAg(m.agente, m.agente_nome, m.agente_icone)}</p>
      <p class="hi-fala">“${esc(m.fala)}”</p>
      <div class="hi-alvo">${hiEsp(m.especie, m.grupo, m.especie_nome, m.motivo)}</div>
      <ul class="hi-obj">${m.objetivos.map(o => `<li class="${o.ok ? "ok" : ""}">${esc(o.txt)}${o.prog ? ` <b class="hi-pg">${o.prog}</b>` : ""}</li>`).join("")}</ul>
      ${m.recomecos ? `<p class="hi-nota">A contagem recomeçou ${m.recomecos} vez${m.recomecos === 1 ? "" : "es"}: nesta missão é para observar, sem atirar nessa espécie.</p>` : ""}
      ${kit}${espacos}
      <div class="hi-extra"><b>Extras</b>${m.extras.map(e => `<span>${esc(e.txt)}</span>`).join("")}<span class="hi-regra">${hiMed("prata", false)} um deles &nbsp; ${hiMed("ouro", false)} os dois</span></div>
      ${hiMsg ? `<p class="hi-erro">${esc(hiMsg)}</p>` : ""}
      <div class="hi-bot"><button class="btn-papel verde" onclick="hiOuvir()">Ouvir</button>
        ${k ? `<button class="btn-papel" ${k.pronto ? "" : "disabled"} onclick="hiEspaco=true;hiMsg='';renderHistoria(true)">${imgMapa("DA_LoadoutBench_MapIconData")} Mochila da missão</button>` : ""}
        <button class="btn-papel" onclick="hiVerNoMapa()">${imgMapa("DA_QuickWaypoint_MapIconData")} Ver no mapa</button>
        <button class="btn-papel cinza" onclick="hiAcao({acao:'${d.pausada ? "retomar" : "pausar"}'})">${d.pausada ? "Retomar história" : "Pausar história"}</button></div>
    </section>
    <section class="cac-bloco hi-m2"><h3>Onde e quando</h3>
      ${m.mapa ? `<div class="hi-mapa" id="hi-mapa"></div>` : `<p class="hi-nota hi-semmapa">O mapa de ${esc(m.reserva)} aparece aqui depois que você entrar nessa reserva com o app aberto.</p>`}
      <div class="tele-linhas"><span>Reserva</span><b>${esc(m.reserva)}${m.aqui ? "" : d.jogo.em_reserva ? "<small>você está em outra reserva</small>" : ""}</b>
        <span>Perto de</span><b>${esc(m.lugar)}</b><span>Círculo</span><b>só uma dica</b>
        ${m.janela ? `<span>Melhor hora</span><b>${esc(m.janela)}</b>` : ""}
        ${m.aqui && typeof m.hora === "number" ? `<span>Agora no jogo</span><b id="hi-agora">${hiHora(m.hora)}${m.falta_h != null ? " · " + hiFalta(m.falta_h) : ""}</b>` : ""}</div>
      <p class="hi-nota">O círculo mostra onde essa espécie costuma andar. O abate vale em qualquer lugar do mapa.</p>
      <p class="hi-nota">${d.pausada ? "História pausada: os filtros do mapa estão de volta." : m.ajuda ? "Ajuda ligada: os filtros do mapa estão de volta. Esta missão vai até a medalha de prata."
        : "Filtros do mapa desligados: animais, bandos, manejo e Espreita."}${m.ajuda_usada && !m.ajuda ? " A ajuda já foi usada nesta missão (máximo: prata)." : ""}
        ${d.pausada ? "" : `<button class="btn-papel" onclick="hiAcao({acao:'ajuda',ligar:${!m.ajuda}})">${m.ajuda ? "Desligar ajuda" : "Ligar ajuda (máximo: prata)"}</button>`}</p></section>
    <section class="cac-bloco largo hi-livre"><b>Caça livre.</b> Você pode abater outras espécies durante a missão. Elas contam no seu histórico e em “Pelo caminho”. A missão só termina com o objetivo cumprido.</section>
  </div>`;
}
function hiDesenharMapa(m) {
  const el = $("hi-mapa");
  if (!el || !m || typeof L === "undefined") return;
  const T = 1024, mundo = m.mundo || 1224000, ll = p => [-(p.y / mundo + 0.5) * T, (p.x / mundo + 0.5) * T];
  hiMapa = L.map(el, { crs: L.CRS.Simple, minZoom: -1, maxZoom: 3, zoomControl: false, attributionControl: false, zoomSnap: 0.25 });
  L.imageOverlay(`/api/mapa.jpg?nivel=${encodeURIComponent(m.nivel)}&lado=2048`, [[-T, 0], [0, T]]).addTo(hiMapa);
  const c = m.circulo, r = c.raio_m * 100 / mundo * T, centro = ll(c);
  L.circle(centro, { radius: r, color: "#b3541e", weight: 3, fillColor: "#e0a030", fillOpacity: 0.22, dashArray: "8 6", interactive: false }).addTo(hiMapa);
  hiMapa.fitBounds([[centro[0] - r * 2.6, centro[1] - r * 2.6], [centro[0] + r * 2.6, centro[1] + r * 2.6]]);
}
function hiVerNoMapa() {
  const m = hiDados && hiDados.missao;
  if (!m) return;
  if (nivelAtual !== m.nivel) { hiMsg = `Esta missão é em ${m.reserva}. O mapa do app mostra a reserva onde você está no jogo.`; renderHistoria(true); return; }
  const b = document.querySelector('#abas button[data-aba="mapa"]');
  if (b) b.click();
  setTimeout(() => {
    try {
      if (hiCirculoMapa) mapa.removeLayer(hiCirculoMapa);
      hiCirculoMapa = L.circle(toLL(m.circulo), { radius: m.circulo.raio_m * 100 / MUNDO * S, color: "#b3541e", weight: 3, fillColor: "#e0a030", fillOpacity: 0.18, dashArray: "8 6", interactive: false }).addTo(mapa);
      mapa.fitBounds(hiCirculoMapa.getBounds().pad(0.6));
    } catch (e) { /* mapa ainda não montado */ }
  }, 120);
}
// narração: voz do aparelho (o botão é um pedido direto, então fala mesmo com os avisos falados desligados)
function hiDizer(texto) {
  const t = String(texto || "").replace(/\s+/g, " ");
  try { if (window.HS3 && HS3.falar) { HS3.falar(t); return; } } catch (e) { /* segue para a voz do navegador */ }
  if (!("speechSynthesis" in window)) { hiMsg = "Este aparelho não tem voz para ler em voz alta."; renderHistoria(true); return; }
  try {
    const u = new SpeechSynthesisUtterance(t);
    u.lang = "pt-BR";
    const voz = speechSynthesis.getVoices().find(v => /pt[-_]BR/i.test(v.lang));
    if (voz) u.voice = voz;
    u.rate = 0.98;
    speechSynthesis.cancel();
    speechSynthesis.speak(u);
  } catch (e) { /* sem voz */ }
}
function hiOuvir() {
  const m = hiDados && hiDados.missao;
  if (m) hiDizer(`${m.abertura ? m.abertura + " " : ""}${m.agente_nome} diz: ${m.fala} ${m.motivo}`);
}
function hiOuvirPagina(n) {
  const p = hiDados && hiDados.caderno.paginas.find(x => x.n === n);
  if (p && p.tem) hiDizer(p.texto.join(" "));
}
async function hiMochila(n) {
  hiEspaco = false;
  const r = await hiAcao({ acao: "mochila", espaco: n });
  if (r.ok && typeof moAviso === "function") moAviso("Arma e munição da missão a caminho da mochila.", "ok");
}

// ------------------------------------------------------------ capítulos
function hiCapitulos(d) {
  return `<div class="hi-caps">${d.capitulos.map(c => {
    if (!c.aberto) return `<div class="hi-cap fechado"><span class="hi-cn">${c.n}</span><div><b>Capítulo fechado</b><small>${c.tamanho} missões</small></div></div>`;
    const meds = ["ouro", "prata", "bronze"].filter(k => c.medalhas[k]).map(k => hiMed(k, false) + c.medalhas[k]).join(" ");
    return `<div class="hi-cap ${c.completo ? "feito" : "atual"}"><span class="hi-cn">${c.n}</span><div><b>${esc(c.nome)}</b><small>${esc(c.reserva)} · ${c.completo ? "concluído" : "em andamento"}</small>
      <div class="hi-barra"><i style="width:${Math.round(c.feitas / c.tamanho * 100)}%"></i></div></div><div class="hi-cd"><strong>${c.feitas}/${c.tamanho}</strong><span>${meds}</span></div></div>`;
  }).join("")}</div>
  <p class="hi-nota">O nome de um capítulo só aparece quando ele abre. Uma missão nova só abre ao terminar a anterior.</p>`;
}

// ------------------------------------------------------------ caderno
let hiPagina = 0;
function hiCaderno(d) {
  const c = d.caderno, achadas = c.paginas.filter(p => p.tem);
  const atual = achadas.find(p => p.n === hiPagina) || achadas[achadas.length - 1];
  return `<div class="cac-grade"><section class="cac-bloco hi-cad"><h3>Páginas achadas</h3>
      <div class="hi-pags">${c.paginas.map(p => p.tem ? `<button class="hi-pag" onclick="hiPagina=${p.n};renderHistoria(true)">${p.n}</button>` : `<div class="hi-pag falta">${p.n}</div>`).join("")}</div>
      <p class="hi-nota">${c.achadas} de ${c.paginas.length}. Uma página ao fim de cada capítulo.</p></section>
    ${atual ? `<section class="cac-bloco hi-folha"><span class="hi-fn">${esc(atual.titulo)}</span>${atual.texto.map(t => `<p>${esc(t)}</p>`).join("")}
      <button class="btn-papel" onclick="hiOuvirPagina(${atual.n})">Ouvir</button></section>`
    : `<section class="cac-bloco"><h3>O caderno</h3><p class="vazio">Nenhuma página ainda. A primeira aparece ao terminar o capítulo 1.</p></section>`}
    <section class="cac-bloco"><h3>Suas escolhas</h3>${c.escolhas.length ? c.escolhas.map(e => `<p><b>${esc(e.titulo || "")}</b> <small class="item-sub">dia ${e.dia}</small></p>`).join("") : `<p class="vazio">Nenhuma ainda.</p>`}
      <p class="hi-nota">Cada escolha feita fica registrada aqui, com o dia do jogo. O app avisa que ela muda a história, mas não diz como.</p></section></div>
    ${atual && atual.fecho ? `<section class="cac-bloco hi-livre hi-fecho">${esc(atual.fecho)}</section>` : ""}`;
}

// ------------------------------------------------------------ agentes
function hiAgentes(d) {
  return `<div class="hi-ags">${d.agentes.map(a => `<section class="cac-bloco hi-ag"><h3>${hiAg(a.k, a.nome, a.icone)}</h3>
      <p class="hi-fala">${esc(a.frase || "")}</p>
      <div class="rep-ag"><div class="c"><span>Confiança</span><em>${a.confianca} de 100</em></div><div class="b"><i style="width:${a.confianca}%"></i></div></div>
      <div class="tele-linhas"><span>Missões feitas</span><b>${a.feitas}</b><span>Melhor medalha</span><b>${a.medalha ? hiMed(a.medalha) : "–"}</b></div></section>`).join("")}</div>`;
}

// ------------------------------------------------------------ tabelas
function hiTabelas(d) {
  const t = d.tabelas, vazio = (n, txt) => `<tr><td colspan="${n}" class="vazio">${txt}</td></tr>`;
  const livro = t.livro.map(l => `<tr><td class="pos">${l.id}</td><td><b>${esc(l.titulo)}</b><small class="hi-sub">${hiAg(l.agente, l.agente_nome, l.agente_icone)}</small></td>
      <td>${hiEsp(l.especie, l.grupo, l.especie_nome, l.detalhe)}</td><td>${esc(l.arma || "–")}</td><td class="nr">${hiM(l.distancia_m)}</td><td class="nr">${l.tiros || "–"}</td>
      <td>${hiMed(l.medalha)}${l.ajuda ? `<small class="hi-sub">com ajuda</small>` : ""}</td><td class="nr">${l.dia ?? "–"}</td></tr>`).join("");
  const esps = t.especies.map(e => `<tr><td>${hiEsp(e.especie, e.grupo, e.nome)}</td><td class="nr">${e.missoes}</td><td class="nr">${e.abates || "–"}</td><td class="nr">${e.abates ? hiM(e.longe) : "–"}</td>
      <td class="nr">${hiKg(e.pesado)}</td><td>${e.medalha ? hiMed(e.medalha) : "–"}</td></tr>`).join("");
  const armas = t.arsenal.map(a => `<tr><td><b>${esc(a.arma)}</b></td><td class="nr">${a.missoes}</td><td class="nr">${a.abates}</td><td class="nr">${hiM(a.longe)}</td><td class="nr">${a.acerto == null ? "–" : a.acerto + "%"}</td></tr>`).join("");
  const quase = t.quase.map(q => `<tr><td>${hiEsp(q.especie, null, q.nome, "missão " + q.missao)}</td><td>${esc(q.faltou)}</td></tr>`).join("");
  const cam = t.caminho.map(c => `<tr><td>${hiEsp(c.especie, null, c.nome, "durante " + c.missao)}</td><td class="nr">${hiM(c.distancia_m)}</td><td class="nr">${c.dia_jogo != null ? "Dia " + c.dia_jogo : "–"}</td></tr>`).join("");
  return `<div class="cac-grade"><section class="cac-bloco largo"><h3>Livro de missões</h3><div class="tabela-rola"><table class="relatorio"><thead><tr><th>Nº</th><th>Missão</th><th>Animal</th><th>Arma</th><th class="nr">Distância</th><th class="nr">Tiros</th><th>Medalha</th><th class="nr">Dia</th></tr></thead>
      <tbody>${livro || vazio(8, "Nenhuma missão cumprida ainda.")}</tbody></table></div></section>
    <section class="cac-bloco largo"><h3>Espécies da história <small class="item-sub">· ${t.especies.length} de ${t.especies_total}</small></h3><div class="tabela-rola"><table class="tabela"><thead><tr><th>Espécie</th><th class="nr">Missões</th><th class="nr">Abates</th><th class="nr">Mais longe</th><th class="nr">Mais pesado</th><th>Melhor medalha</th></tr></thead>
      <tbody>${esps || vazio(6, "As espécies aparecem aqui conforme as missões são cumpridas.")}</tbody></table></div></section></div>
  <div class="hi-tres"><section class="cac-bloco"><h3>Arsenal da história</h3><div class="tabela-rola"><table class="tabela"><thead><tr><th>Arma</th><th class="nr">Missões</th><th class="nr">Abates</th><th class="nr">Mais longe</th><th class="nr">Acerto</th></tr></thead><tbody>${armas || vazio(5, "Nenhuma arma usada ainda.")}</tbody></table></div></section>
    <section class="cac-bloco"><h3>Quase valeu</h3><table class="tabela"><thead><tr><th>Animal</th><th>O que faltou</th></tr></thead><tbody>${quase || vazio(2, "Nada aqui. Abate da espécie certa que não cumpre o pedido aparece nesta lista.")}</tbody></table></section>
    <section class="cac-bloco"><h3>Pelo caminho</h3><table class="tabela"><thead><tr><th>Animal</th><th class="nr">Distância</th><th class="nr">Quando</th></tr></thead><tbody>${cam || vazio(3, "Outras espécies abatidas durante uma missão aparecem aqui.")}</tbody></table></section></div>`;
}

// ------------------------------------------------------------ medalhas
function hiMedalhas(d) {
  const m = d.medalhas, q = n => Array.from({ length: n });
  return `<div class="cac-grade"><section class="cac-bloco largo hi-placar"><div>${hiMed("ouro", false)}<b>${m.contagem.ouro}</b><small>ouro</small></div><div>${hiMed("prata", false)}<b>${m.contagem.prata}</b><small>prata</small></div>
      <div>${hiMed("bronze", false)}<b>${m.contagem.bronze}</b><small>bronze</small></div><div><b>${d.feitas}/${d.total}</b><small>missões</small></div></section>
    <section class="cac-bloco largo"><h3>Troféus de capítulo <small class="item-sub">· ${m.trofeus.filter(t => t.tem).length} de ${m.trofeus.length}</small></h3>
      <div class="hi-tro">${m.trofeus.map(t => `<div class="hi-t ${t.tem ? "tem" : ""}">${t.tem ? hiMed("platina", false) : "<span>?</span>"}<b>${t.tem ? esc(t.nome) : "?"}</b><small>Capítulo ${t.n}</small></div>`).join("")}</div></section>
    <section class="cac-bloco"><h3>Finais vistos</h3><div class="hi-tro q">${q(m.finais).map(() => `<div class="hi-t"><span>?</span><b>Final</b></div>`).join("")}</div></section>
    <section class="cac-bloco hi-esp2"><h3>Especiais <small class="item-sub">· ${m.especiais_feitos} de ${m.especiais}</small></h3><div class="hi-tro s">${q(m.especiais).map(() => `<div class="hi-t"><span>?</span><b>Secreto</b></div>`).join("")}</div></section></div>`;
}

// a aba se atualiza sozinha enquanto está aberta (progresso da missão, hora do jogo)
setInterval(() => { if (!document.hidden && typeof abaAtual !== "undefined" && abaAtual === "historia" && !hiEspaco) renderHistoria(false); }, 5000);
