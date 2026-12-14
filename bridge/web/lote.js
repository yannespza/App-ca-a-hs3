// Lote de 02/12: avisos falados (54), temporada do Earl (57) e preço pelo censo (99), troféu para compartilhar (58),
// estande (59, saiu 03/12), gráfico da população (62), comparar armas (66), coleção (72), lucro (73), licença na ficha (86),
// zonas do animal no mapa (92), tocaia (93-95), dossiê (96) e calendário de maturação (97).

// ---------------------------------------------------------------- 54: avisos falados
// O app do PC diz se os avisos falados estão ligados; cada aparelho escolhe se fala (padrão: o celular fala, o PC não).
const FALAR_CHAVE = "hs3_falar_aqui";
function falarAqui() {
  const v = localStorage.getItem(FALAR_CHAVE);
  if (v !== null) return v === "1";
  if (window.HS3 && window.HS3.falar) return true;      // app do celular: fala por padrão
  return window.matchMedia("(max-width: 820px)").matches;
}
function falarAquiTrocar(sim) { localStorage.setItem(FALAR_CHAVE, sim ? "1" : "0"); if (sim) falar("Avisos falados ligados neste aparelho."); }
function falar(texto) {
  if (!texto) return;
  if (!falarAqui()) return;     // 03/12: um interruptor só, o de cada aparelho (Ajustes › Falar neste aparelho)
  // app do celular (02/12): o WebView do Android não tem speechSynthesis; fala pela voz do Android
  try { if (window.HS3 && HS3.falar) { HS3.falar(String(texto).replace(/\$/g, " ").replace(/\s+/g, " ")); return; } } catch (e) {}
  if (!("speechSynthesis" in window)) return;
  try {
    const u = new SpeechSynthesisUtterance(String(texto).replace(/\$/g, " ").replace(/\s+/g, " "));
    u.lang = "pt-BR";
    const voz = speechSynthesis.getVoices().find(v => /pt[-_]BR/i.test(v.lang));
    if (voz) u.voice = voz;
    u.rate = 1.05;
    speechSynthesis.cancel();
    speechSynthesis.speak(u);
  } catch (e) {}
}
let loteVisto = { tecla: undefined, lic: undefined, sair: null };
function loteAvisos(d) {
  const at = d.aviso_tecla;
  if (loteVisto.tecla !== undefined && at && at.ts !== loteVisto.tecla && at.falar) falar(at.texto);
  loteVisto.tecla = at ? at.ts : null;
  // licença que acabou e hora de sair para a tocaia: o app do PC manda como texto (aviso_tecla); 03/12 sem voz
  const e = d.emboscada;
  if (e || !emboscadaPrevia) desenharEmboscada(e);   // a prévia do plano (janela aberta) fica até usar ou fechar
  espreitaFaixa(e);
}
// 06/12 23h33 (usuário: "o aviso sugeriu ir pra outra zona, mas não apareceu botão"): a sugestão de outro bando fica
// numa faixa na tela principal, com o botão, até você usar, fechar ou a espreita acabar
let espreitaFaixaFechada = "";
function espreitaFaixa(e) {
  const g = e && e.espreita && e.sugestao;
  const chave = g ? `${e.criada}:${g.zx}:${g.zy}` : "";
  let el = $("esp-faixa");
  if (!g || chave === espreitaFaixaFechada) { if (el) el.remove(); return; }
  if (el && el.dataset.chave === chave) return;
  if (!el) { el = document.createElement("div"); el.id = "esp-faixa"; el.className = "esp-faixa"; document.body.appendChild(el); }
  el.dataset.chave = chave;
  el.innerHTML = `<div><b>O bando saiu da zona da espreita.</b><small>Bando ${g.n} · ${esc(g.zona || "")} · ${esc(g.quando || "")} · ${g.local === "estrutura" ? "em estrutura de caça" : "no chão"}</small></div>
    <button class="btn-papel verde" onclick="espreitaFaixaFechada='${chave}'; espreitaFaixa(null); usarEspreitaZona('${esc(g.especie)}', ${g.zx}, ${g.zy}, 'teleporte', ${g.dist_chegada_zona || 300})">Ir para o bando ${g.n}</button>
    <button class="mo-x" title="Fechar" onclick="espreitaFaixaFechada='${chave}'; espreitaFaixa(null)">✕</button>`;
}

// ---------------------------------------------------------------- 86: comprar licença pela ficha
async function comprarLicencaFicha(tag, preco) {
  if (!await perguntar(`Comprar a licença de ${nomeEspecieTag(tag)} por $${fmt(preco)}?`, "Comprar")) return;
  let r;
  try { r = await post("/api/licenca", { tag }); } catch { return moAviso("O app não respondeu.", "erro"); }
  if (!r.ok) return moAviso(r.erro || "Não deu certo.", "erro");
  moAviso("Comprando a licença no jogo…");
  for (let i = 0; i < 12; i++) {
    await new Promise(ok => setTimeout(ok, 1000));
    let s;
    try { s = await (await fetch("/api/compra?ref=" + r.ref)).json(); } catch { continue; }
    if (!s.pronto) continue;
    return moAviso(s.ok ? `Licença comprada. Saldo agora $${fmt(s.saldo)}.` : "O jogo não aceitou a compra da licença.", s.ok ? "ok" : "erro");
  }
  moAviso("O jogo não confirmou a compra. Confira as licenças no jogo.", "erro");
}
function nomeEspecieTag(tag) {
  const a = (window._rastreados || []).find(x => x.especie === tag);
  return a ? (a.especie_nome || a.grupo_nome) : "esta espécie";
}

// ---------------------------------------------------------------- 57 e 99: temporada do Earl e preço pelo censo
function temporadaHtml(t) {
  if (!t) return "";
  return `<div class="earl-temporada"><div class="et-selo">TEMPORADA</div>
    <div><b>${esc(t.nome)}</b><small>+${Math.round(t.bonus * 100)}% nos contratos desta espécie · ${t.dias_restantes === 1 ? "último dia" : `faltam ${t.dias_restantes} dias do jogo`} (até o dia ${t.fim})${t.motivo ? ` · o censo diz: ${esc(t.motivo)}` : ""}</small></div></div>`;
}
// 03/12 (limpeza): o que muda o valor do contrato vem numa linha clara, em vez de um selo com dica escondida
function seloContrato(m) {
  const s = [];
  if (m.temporada) s.push(`temporada da espécie +${Math.round((m.temporada_bonus || 0.3) * 100)}%`);
  if (m.fator_censo) {
    const p = Math.round((m.fator_censo.fator - 1) * 100);
    s.push(`censo ${p > 0 ? "+" : ""}${p}%${m.fator_censo.motivo ? ` (${m.fator_censo.motivo})` : ""}`);
  }
  return s.length ? `<div class="of-meta of-ajuste">💲 Valor ajustado: ${esc(s.join(" · "))}</div>` : "";
}

// ---------------------------------------------------------------- 58: troféu para compartilhar
// Compartilhar uma imagem (02/12): no app do celular pela lista do Android (e fica na Galeria, Imagens/HS3);
// no navegador que sabe compartilhar, pelo dele; no PC, baixa o arquivo.
function blobParaBase64(blob) {
  return new Promise((ok, erro) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = erro; r.readAsDataURL(blob); });
}
async function compartilharImagem(blob, nome, titulo) {
  if (window.HS3 && HS3.compartilharImagem) {
    HS3.compartilharImagem(await blobParaBase64(blob), nome, titulo || "");
    return;
  }
  const arq = new File([blob], nome, { type: blob.type || "image/jpeg" });
  try {
    if (navigator.canShare && navigator.canShare({ files: [arq] })) { await navigator.share({ files: [arq], title: titulo }); return; }
  } catch (e) { if (e && e.name === "AbortError") return; }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob); a.download = nome; document.body.appendChild(a); a.click(); a.remove();
  moAviso("Imagem salva nos Downloads.", "ok");
}
async function compartilharTrofeu(arquivo) {
  const url = "/api/trofeu_card/" + encodeURIComponent(arquivo);
  try {
    const blob = await (await fetch(url)).blob();
    await compartilharImagem(blob, arquivo.replace(".jpg", "_card.jpg"), "Meu troféu no Hunting Simulator 3");
  } catch (e) { window.open(url, "_blank"); }
}
// bloco "Compartilhar" no topo de Caçadas: tudo que vira imagem para mandar num lugar só
async function compartilharUltimoTrofeu() {
  let l = [];
  try { l = await (await fetch("/api/trofeus")).json(); } catch (e) {}
  const t = (l || []).filter(x => x.arquivo).sort((a, b) => (b.ts || 0) - (a.ts || 0))[0];
  if (!t) return moAviso("Ainda não há foto de troféu. Aperte F9 no jogo com o animal abatido ou no estande.", "erro");
  compartilharTrofeu(t.arquivo);
}

// ---------------------------------------------------------------- Caçadas: Coleção (Troféus) e Lucro (Dinheiro)
function colecaoHtml(d) {
  const MED = { bronze: "🥉", prata: "🥈", ouro: "🥇", platina: "🏅", diamante: "🏅" };   // 09/12: "diamante" = nome antigo da platina
  const estado = { abatida: "Abatida", vista: "Vista, falta abater", falta: "Ainda não vista" };
  return `<p class="item-sub">${d.abatidas} de ${d.total} espécies abatidas · ${d.vistas} já vistas · ${d.medalhas} medalhas diferentes.</p>
    <div class="col-grade">${d.especies.map(e => `<div class="col-i ${e.estado}">
      <div class="col-foto">${e.imagem ? `<img src="/api/img/${esc(e.imagem)}?p=1" alt="" loading="lazy" onerror="this.remove()">` : ""}</div>
      <div class="col-txt"><b>${esc(e.nome)}</b><small>${esc(e.reservas.join(", "))}</small>
        <span class="col-estado">${estado[e.estado]}</span>
        ${e.abates ? `<small>${e.abates} abate${e.abates === 1 ? "" : "s"}${e.melhor_pts != null ? ` · melhor ${num1(e.melhor_pts)} pts` : ""}</small>` : ""}
        ${e.medalhas.length ? `<span class="col-med">${e.medalhas.map(m => `<span title="${m}">${imgMedalha(m, MED[m] || m)}</span>`).join("")}</span>` : ""}</div></div>`).join("")}</div>`;
}
function lucroHtml(d) {
  const din = v => (v < 0 ? "−$" : "$") + fmt(Math.abs(Math.round(v || 0)));
  if (!d.especies || !d.especies.length) return `<p class="vazio">Faça abates para ver quanto cada espécie rende.</p>`;
  const max = Math.max(1, ...d.especies.map(e => Math.abs(e.lucro)));
  return `<p class="item-sub">Saldo de todas as espécies: <b class="${d.total >= 0 ? "sobe" : "desce"}">${din(d.total)}</b>. ${esc(d.nota)}</p>
    <div class="tabela-rola"><table class="tabela lucro"><thead><tr><th>Espécie</th><th class="nr">Abates</th><th class="nr">Jogo</th><th class="nr">Contratos</th><th class="nr">Licenças</th><th class="nr">Multas</th><th>Lucro</th><th class="nr">Por abate</th></tr></thead>
    <tbody>${d.especies.map(e => `<tr><td><div class="esp">${silCel(e.tag, null)}<b>${esc(e.nome)}</b></div></td><td class="nr">${e.abates}</td><td class="nr">${din(e.jogo)}</td><td class="nr">${din(e.contratos)}</td>
      <td class="nr">${e.licencas ? "−" + din(e.licencas) : e.ilimitada ? "ilimitada" : "–"}</td><td class="nr">${e.multas ? "−" + din(e.multas) : "–"}</td>
      <td><span class="lt-lucro ${e.lucro >= 0 ? "sobe" : "desce"}"><i style="width:${Math.round(100 * Math.abs(e.lucro) / max)}%"></i>${din(e.lucro)}</span></td>
      <td class="nr">${e.por_abate != null ? din(e.por_abate) : "–"}</td></tr>`).join("")}</tbody></table></div>`;
}

// ---------------------------------------------------------------- 62: gráfico da população (Manejo)
let popGraf = null, popEsp = "";
async function carregarPopGrafico() {
  const el = $("mj-pop");
  if (!el) return;
  try { popGraf = await (await fetch("/api/pop_grafico")).json(); } catch { return; }
  desenharPopGrafico();
}
function desenharPopGrafico() {
  const el = $("mj-pop");
  if (!el || !popGraf) return;
  const l = popGraf.especies || [];
  if (!l.length) { el.innerHTML = `<p class="vazio">O gráfico aparece depois de dois saves lidos do censo.</p>`; return; }
  if (!l.some(e => e.especie === popEsp)) popEsp = l[0].especie;
  const e = l.find(x => x.especie === popEsp);
  const p = e.pontos, W = 640, H = 220, M = { l: 40, r: 12, t: 12, b: 26 };
  const max = Math.max(1, ...p.map(x => x.total)), n = p.length;
  const X = i => M.l + (n === 1 ? 0.5 : i / (n - 1)) * (W - M.l - M.r), Y = v => H - M.b - v / max * (H - M.t - M.b);
  const linha = (k, cls) => `<polyline class="${cls}" points="${p.map((x, i) => `${X(i).toFixed(1)},${Y(x[k]).toFixed(1)}`).join(" ")}"/>`;
  const marcas = [0, Math.round(max / 2), max].map(v => `<line class="pg-grade" x1="${M.l}" x2="${W - M.r}" y1="${Y(v)}" y2="${Y(v)}"/><text class="pg-eixo" x="${M.l - 6}" y="${Y(v) + 4}" text-anchor="end">${v}</text>`).join("");
  const dias = p.map((x, i) => `<text class="pg-eixo" x="${X(i)}" y="${H - 8}" text-anchor="middle">dia ${x.dia}</text>`).join("");
  el.innerHTML = `<div class="pg-topo"><select onchange="popEsp=this.value;desenharPopGrafico()">${l.map(x => `<option value="${esc(x.especie)}" ${x.especie === popEsp ? "selected" : ""}>${esc(x.nome)}${x.alertas.length ? " ⚠" : ""}</option>`).join("")}</select>
      <span class="pg-leg"><i class="t"></i>total <i class="m"></i>machos <i class="f"></i>fêmeas</span></div>
    <svg class="pg" viewBox="0 0 ${W} ${H}" role="img" aria-label="População de ${esc(e.nome)} por dia">${marcas}${linha("total", "pg-t")}${linha("machos", "pg-m")}${linha("femeas", "pg-f")}${dias}</svg>
    ${e.alertas.length ? `<div class="mj-alerta-censo"><b>Alertas</b><ul>${e.alertas.map(a => `<li>${esc(a)}</li>`).join("")}</ul></div>` : `<p class="item-sub">Sem alertas para esta espécie.</p>`}`;
}

// ---------------------------------------------------------------- 66: comparar armas (com energia em joules)
let armasCmp = null, cmpSel = [null, null];
async function abrirComparar() {
  try { armasCmp = await (await fetch("/api/armas_comparar")).json(); } catch { return moAviso("O app não respondeu.", "erro"); }
  if (!armasCmp.armas || !armasCmp.armas.length) return moAviso("Leia os dados do jogo no Diário primeiro.", "erro");
  const suas = armasCmp.armas.filter(a => a.tem);
  cmpSel = [(suas[0] || armasCmp.armas[0]).id + "|0", (suas[1] || armasCmp.armas[1] || armasCmp.armas[0]).id + "|0"];
  moModal(`<header class="mo-jan-topo"><div><h3>Comparar armas</h3><small>Energia da bala (joules) pela distância: quanto maior, mais forte</small></div>
      <button class="mo-x" onclick="moFecharModal()">✕</button></header><div class="mo-jan-corpo" id="cmp-corpo"></div>`);
  desenharComparar();
}
function cmpOpcoes(sel) {
  return armasCmp.armas.map(a => a.municoes.map((m, i) => `<option value="${esc(a.id)}|${i}" ${sel === a.id + "|" + i ? "selected" : ""}>${a.tem ? "★ " : ""}${esc(a.nome)} · ${esc(m.nome)}</option>`).join("")).join("");
}
function cmpPegar(v) {
  const [id, i] = v.split("|"), a = armasCmp.armas.find(x => x.id === id);
  return a ? { arma: a, mun: a.municoes[+i] || a.municoes[0] } : null;
}
function desenharComparar() {
  const el = $("cmp-corpo");
  if (!el) return;
  const A = cmpPegar(cmpSel[0]), B = cmpPegar(cmpSel[1]);
  const dists = A.mun.curva.map(c => c[0]);
  const max = Math.max(...A.mun.curva.map(c => c[1]), ...B.mun.curva.map(c => c[1]), 1);
  const W = 620, H = 230, M = { l: 52, r: 14, t: 12, b: 28 };
  const X = d => M.l + d / dists[dists.length - 1] * (W - M.l - M.r), Y = v => H - M.b - v / max * (H - M.t - M.b);
  const pl = (c, cls) => `<polyline class="${cls}" points="${c.map(([d, v]) => `${X(d).toFixed(1)},${Y(v).toFixed(1)}`).join(" ")}"/>`;
  const lim = armasCmp.limites.bala;
  const faixas = [["grande", "animal grande"], ["medio", "animal médio"]].map(([k, n]) => lim[k][0] <= max
    ? `<line class="cmp-lim" x1="${M.l}" x2="${W - M.r}" y1="${Y(lim[k][0])}" y2="${Y(lim[k][0])}"/><text class="pg-eixo" x="${W - M.r}" y="${Y(lim[k][0]) - 4}" text-anchor="end">bom para ${n}</text>` : "").join("");
  const eixoY = [0, Math.round(max / 2), Math.round(max)].map(v => `<text class="pg-eixo" x="${M.l - 6}" y="${Y(v) + 4}" text-anchor="end">${fmt(v)}</text>`).join("");
  const eixoX = dists.map(d => `<text class="pg-eixo" x="${X(d)}" y="${H - 8}" text-anchor="middle">${d} m</text>`).join("");
  const a200 = A.mun.curva.find(c => c[0] === 200)[1], b200 = B.mun.curva.find(c => c[0] === 200)[1];
  const forte = a200 === b200 ? null : a200 > b200 ? A : B, dif = Math.abs(a200 - b200);
  const chumbo = A.mun.tipo === "chumbo" || B.mun.tipo === "chumbo", flecha = A.mun.tipo === "flecha" || B.mun.tipo === "flecha";
  el.innerHTML = `<div class="cmp-sel"><label class="cmp-a">A <select onchange="cmpSel[0]=this.value;desenharComparar()">${cmpOpcoes(cmpSel[0])}</select></label>
      <label class="cmp-b">B <select onchange="cmpSel[1]=this.value;desenharComparar()">${cmpOpcoes(cmpSel[1])}</select></label></div>
    <svg class="pg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Energia das duas armas pela distância">${faixas}${eixoY}${eixoX}${pl(A.mun.curva, "cmp-la")}${pl(B.mun.curva, "cmp-lb")}</svg>
    <div class="tabela-rola"><table class="tabela"><thead><tr><th></th>${dists.map(d => `<th>${d} m</th>`).join("")}</tr></thead><tbody>
      <tr><td><b class="cmp-a">A</b> ${esc(A.arma.nome)}</td>${A.mun.curva.map(c => `<td>${fmt(c[1])} J</td>`).join("")}</tr>
      <tr><td><b class="cmp-b">B</b> ${esc(B.arma.nome)}</td>${B.mun.curva.map(c => `<td>${fmt(c[1])} J</td>`).join("")}</tr></tbody></table></div>
    <p class="cmp-veredito">${forte ? `<b>${esc(forte.arma.nome)} (${esc(forte.mun.nome)})</b> é a mais forte: ${fmt(dif)} J a mais a 200 m.` : "As duas têm a mesma força a 200 m."}</p>
    <p class="item-sub">${chumbo ? "Cartucho de chumbo vale pelo alcance (bom até 30–35 m), não pela energia total. " : ""}${flecha ? "Flecha e virote têm pouca energia, mas cortam: o app usa limites próprios para eles no card. " : ""}${esc(armasCmp.nota)} ★ = sua.</p>`;
}

// ---------------------------------------------------------------- 92: zonas do animal no mapa
const grupoZonasAnimal = L.layerGroup().addTo(mapa);
let zonasAnimalTimer = null;
function mostrarZonasAnimal(id) {
  grupoZonasAnimal.clearLayers();
  clearTimeout(zonasAnimalTimer);
  if ((ultimoEstado || {}).config?.zonas_por_animal === false) return;
  const a = rastreadoPorId(id);
  if (!a || !a.pos || !(a.zonas_bando || []).length) return;
  const COR = { Eating: "#7fb24a", Drinking: "#3f8fd0", Sleeping: "#a77bd6", Roaming: "#d8a23a" };
  const N = { Eating: "comer", Drinking: "beber", Sleeping: "dormir", Roaming: "circular" };
  for (const z of a.zonas_bando) {
    L.polyline([toLL(a.pos), toLL(z)], { color: COR[z.tipo] || "#ccc", weight: 2, dashArray: "4 6", opacity: 0.9, interactive: false }).addTo(grupoZonasAnimal);
    L.circleMarker(toLL(z), { radius: 9, color: COR[z.tipo] || "#ccc", weight: 3, fillOpacity: z.descoberta ? 0.45 : 0.12 })
      .bindTooltip(`${N[z.tipo] || z.tipo} · ${metros(z.dist)}${z.horas && z.horas.length ? "<br>" + esc(z.horas.join(", ")) : ""}${z.descoberta ? "" : "<br><small>zona ainda não descoberta</small>"}`, { direction: "top" })
      .addTo(grupoZonasAnimal);
  }
  zonasAnimalTimer = setTimeout(() => grupoZonasAnimal.clearLayers(), 45000);
}

// ---------------------------------------------------------------- 93-95: tocaia
const grupoEmboscada = L.layerGroup().addTo(mapa);
let emboscadaAssin = "", emboscadaPrevia = false;
async function abrirEmboscada() {
  let zs = [];
  const zc = typeof zonasDoApp === "function" ? await zonasDoApp() : null;
  if (!zc) return moAviso("O app não respondeu.", "erro");
  zs = zc.lista;
  const esp = {};
  zs.forEach(z => { if (z.especie && !/Bird|Rabbit|Hare/.test(z.especie)) esp[z.especie] = z.especie_nome || z.especie; });
  const lista = Object.entries(esp).sort((a, b) => a[1].localeCompare(b[1]));
  if (!lista.length) return moAviso("Entre numa reserva para planejar a espreita.", "erro");
  moModal(`<header class="mo-jan-topo"><div><h3>Espreita</h3><small>Só as espécies das suas missões ativas, com o bicho já na zona (aves e coelhos pelo horário). O teleporte leva você ao ponto de viagem mais perto da zona (acampamento, torre, agente ou barraca); de lá, vá a pé e agachado até o ponto de espera marcado no mapa. O app avisa se o vento leva o seu cheiro para a zona.</small></div>
      <button class="mo-x" onclick="moFecharModal()">✕</button></header>
    <div class="mo-jan-corpo"><div id="toc-missoes-box">${missoesTocaiaHtml()}</div><div id="toc-opcoes"><p class="item-sub">Procurando bichos nas zonas…</p></div>
      <details class="emb-det"><summary>Plano livre (qualquer espécie)</summary><div class="emb-esp">${lista.map(([t, n]) => `<button class="btn-papel" onclick="embMissaoPrevia = null; planejarEmboscada('${esc(t)}')">${esc(n)}</button>`).join("")}</div></details>
      <div id="emb-plano"></div></div>`);
  carregarOpcoesTocaia();
  // 02/12: aberta pelo "Ver tocaia" de uma missão: mostra o plano dela (prévia, antes de aceitar)
  if (embAbrirCom) { const q = embAbrirCom; embAbrirCom = null; planejarEmboscada(q.tag, q.x, q.y, false); return; }
  // com uma tocaia em uso, a janela já abre nela (02/12: não ficava claro qual era a da vez)
  const ativa = (ultimoEstado || {}).emboscada;
  if (ativa && ativa.especie) planejarEmboscada(ativa.especie, null, null, true);
}
let embAbrirCom = null, embMissaoPrevia = null;
function verTocaiaMissao(tag, x, y, id) { embAbrirCom = { tag, x, y }; embMissaoPrevia = id || null; abrirEmboscada(); }
// 02/12 (usuário: "o ver tocaia traça a rota mas não tem como tirar"): tira a prévia do mapa (volta a tocaia em uso,
// se houver) e, se a prévia veio de uma oferta do Earl, dá para recusar a missão ali mesmo
function tirarPrevia() {
  emboscadaPrevia = false;
  emboscadaAssin = "";
  grupoEmboscada.clearLayers();
  emboscadaLinha = null; emboscadaAlvo = null;
  desenharEmboscada((ultimoEstado || {}).emboscada);
  const el = $("emb-plano");
  if (el) { el.innerHTML = ""; el.dataset.html = ""; }
}
async function recusarTocaia(id) {
  await acao("recusar", id);
  embMissaoPrevia = null;
  tirarPrevia();
  moAviso("Missão de espreita recusada.", "ok");
  if ($("toc-opcoes")) abrirEmboscada();
}
// 02/12: missões de tocaia do Earl dentro da janela da Tocaia (aceitar e ver o plano sem ir aos contratos)
function missoesTocaiaHtml() {
  const d = ultimoEstado || {};
  const l = [...(d.ativas || []), ...(d.ofertas || [])].filter(m => m.tocaia_earl);
  if (!l.length) return "";
  return `<h4 class="toc-tit">Missões do Earl</h4><div class="toc-missoes">${l.map(m => {
    const t = m.tocaia;
    const ver = t ? `<button class="btn-papel" onclick="embMissaoPrevia = ${m.status === "oferta" ? `'${esc(m.id)}'` : "null"}; planejarEmboscada('${esc(t.especie)}', ${t.zona.x}, ${t.zona.y}, ${m.status === "ativa"})">Ver espreita</button>` : "";
    const ac = m.status === "oferta" ? `<button class="btn-papel verde" onclick="aceitarMissaoTocaia('${esc(m.id)}')">Aceitar</button>`
      : `<span class="emb-selo uso">Ativa</span>${t ? ` <button class="btn-papel verde" onclick="teleporteTocaia('${esc(m.id)}')">Teleportar</button>` : ""}`;
    const sz = m.sugestao_zona;
    const mudar = sz && m.status === "ativa" ? `<div class="of-meta toc-cruza">⚠ O alvo saiu daqui: está ${sz.vivo ? "andando fora das zonas" : "na zona de " + esc(sz.tipo_nome)}${sz.dist != null ? `, a ${sz.dist} m desta espreita` : ""}${sz.lado ? `, para o ${esc(sz.lado)}` : ""}.
      <button class="btn-papel verde" onclick="mudarTocaia('${esc(m.id)}')">Mudar a espreita para onde ele está</button></div>` : "";
    const indo = (mudar || "") + (typeof indoTocaia === "function" ? indoTocaia(m) : "");
    return `<div class="toc-missao${m.urgente ? " urgente" : ""}"><b>${esc(m.titulo)}</b> <small>$${fmt(m.creditos)}</small>
      ${indo}${typeof alvoTocaia === "function" ? alvoTocaia(m) : ""}${m.status === "oferta" && typeof licencaTocaia === "function" ? licencaTocaia(m) : ""}<div class="toc-missao-acoes">${ver}${ac}</div></div>`;
  }).join("")}</div>`;
}
async function mudarTocaia(id) {
  let r;
  try { r = await post("/api/tocaia_mudar", { missao: id }); } catch { r = { ok: false, erro: "Sem resposta do app." }; }
  moAviso(r.ok ? "Espreita mudada para a zona para onde ele vai." : (r.erro || "Não deu para mudar."), r.ok ? "ok" : "erro");
  if (r.ok) setTimeout(() => { if ($("toc-opcoes")) abrirEmboscada(); }, 800);
}
async function aceitarMissaoTocaia(id) {
  const r = await acao("aceitar", id);
  if (embMissaoPrevia === id) embMissaoPrevia = null;
  if (r && r.tocaia) return;               // 06/12: a janela "Tocaia aceita" (teleporte e mochila) fica aberta
  setTimeout(() => { if ($("toc-opcoes")) abrirEmboscada(); }, 1200);
}
// 03/12 (usuário: "precisa atualizar o tempo que o animal vai chegar pra eu saber se quando eu for aceitar, ainda
// vale a pena"): com a janela da Tocaia aberta, as missões do Earl e o "Dá para fazer agora" se atualizam a cada 15 s
// (o app confere o bicho a cada 15 s; oferta que deixou de valer some da lista)
setInterval(() => {
  const box = $("toc-missoes-box");
  if (!box || !$("toc-opcoes")) return;
  const html = missoesTocaiaHtml();
  if (html !== box.innerHTML) box.innerHTML = html;
  carregarOpcoesTocaia(true);
}, 15000);
// 06/12 (usuário): Espreita no lugar das ofertas de tocaia. Por espécie das missões ativas, até 5 bandos: caça
// grande com o bicho já na zona de comer/beber; aves e coelhos pelo horário. (07/12 22h15: o teleporte é um salto só ao ponto de viagem mais perto da zona; de lá, a pé.) Depois
// avançar agachado até a estrutura de caça (primeiro) ou o ponto de tiro. Teleporte direto ou viagem rápida.
let espreitaLista = [];
// 06/12 22h43: o bando da espreita em uso saiu da zona: o app (por voz) sugere outro bando
function espreitaSugestaoHtml() {
  const e = (ultimoEstado || {}).emboscada || {};
  const g = e.espreita && e.sugestao;
  if (!g) return "";
  return `<div class="toc-missao urgente"><b>O bando saiu da zona da espreita</b>
    <div class="of-meta">Bando ${g.n} · ${esc(g.zona || "")} · ${esc(g.quando || "")} · ${g.local === "estrutura" ? "em estrutura de caça" : "no chão"}</div>
    <div class="toc-missao-acoes"><button class="btn-papel verde" onclick="usarEspreitaZona('${esc(g.especie)}', ${g.zx}, ${g.zy}, 'teleporte', ${g.dist_chegada_zona || 300})">Ir para o bando ${g.n}</button></div></div>`;
}
async function carregarOpcoesTocaia(silencioso) {
  const el = $("toc-opcoes");
  let r;
  try { r = await (await fetch("/api/espreita_opcoes")).json(); } catch { if (el && !silencioso) el.innerHTML = ""; return; }
  if (!el) return;
  const sug = espreitaSugestaoHtml();
  if (!r || !r.ok) { el.innerHTML = sug + `<p class="item-sub">${esc((r && r.erro) || "Não deu para ver as espreitas agora.")}</p>`; return; }
  const l = r.lista || [], gerais = r.gerais || [];
  // 07/12 22h28 (usuário): duas listas, ANIMAIS DAS MISSÕES e ANIMAIS GERAIS (3 zonas com mais bichos de cada espécie)
  espreitaLista = l.concat(gerais);
  const semBicho = ((r.sem_bicho || []).length ? `<p class="item-sub">Sem bicho na zona agora: ${r.sem_bicho.map(esc).join(", ")}. A lista se atualiza a cada 15 s.</p>` : "")
    + ((r.nao_servem || []).length ? `<p class="item-sub">Sem zona com um bicho que sirva para a missão agora: ${r.nao_servem.map(esc).join(", ")} (há bichos na zona, mas nenhum com o sexo, a idade ou o animal que a missão pede).</p>` : "")
    + ((r.sem_leitura || []).length ? `<p class="item-sub">Sem espreita para ${r.sem_leitura.map(esc).join(", ")}: o jogo só cria esses bichos perto de você, então o app não vê se estão na zona.</p>` : "");

  const bando = (o, b, i) => {
    const local = b.estrutura ? `🏗 Em estrutura de caça` : `No chão`;
    const fim = b.estrutura ? `até a estrutura` : `até o ponto de tiro`;
    // 07/12 22h15 (usuário): o teleporte vai para o ponto de viagem rápida oficial mais perto da zona
    const vg = b.viagem;
    const ida = vg ? `o teleporte deixa você em <b>${esc(vg.nome)}</b>, a ${vg.metros} m da zona (~${vg.min_reais} min a pé)${vg.cheiro ? ` · <span class="neg">dali o vento leva o seu cheiro até a zona: dê a volta</span>` : ""}`
      : `<span class="neg">nenhum ponto de viagem rápida descoberto perto: monte uma barraca ou vá a pé</span>`;
    const hist = b.hist && b.hist.conferidas ? `<div class="of-meta">Suas espreitas aqui: ${b.hist.com_bicho} de ${b.hist.conferidas} com o bicho na chegada</div>` : "";
    const meta = b.final ? `<span class="esp-local${b.estrutura ? " est" : ""}">${local}</span> · ponto de espera a ${b.dist_final_zona} m da zona · ${ida}; de lá vá agachado ${fim}`
      : `${ida}; de lá vá agachado até a zona`;
    // 07/12 22h55: quem está na zona, pelo censo do save (sexo e classe de idade)
    const qm = (b.quem || []);
    const cont = {};
    // 08/12: ★ na frente de quem serve para a missão (sexo, idade e, se a missão pede, peso que a espécie alcança)
    qm.forEach(q => { const k = q.sexo == null && !q.classe ? "sem dados do censo" : `${q.serve ? "★ " : ""}${q.sexo === 0 ? "macho" : q.sexo === 1 ? "fêmea" : "?"}${q.classe ? " " + q.classe.toLowerCase() : ""}${q.peso_kg ? " " + Math.round(q.peso_kg) + " kg" : ""}`; cont[k] = (cont[k] || 0) + 1; });
    const quem = qm.length ? `<div class="of-meta">Na zona: ${Object.entries(cont).map(([k, n]) => `${n} ${esc(k)}`).join(" · ")}</div>` : "";
    return `<div class="esp-bando${b.exato ? " esp-exato-bando" : ""}"><div><b>Bando ${b.n}</b> · zona de ${esc(b.zona || "")} · <span class="esp-quando">${esc(b.quando)}</span> <small>· a ${fmtDist(b.dist)} de você</small></div>
      ${quem}<div class="of-meta">${meta}</div>${hist}
      <div class="toc-missao-acoes"><button class="btn-papel" onclick="verEspreita(${i}, ${o._i})">Ver</button>
        ${vg ? `<button class="btn-papel verde" onclick="usarEspreita(${i}, ${o._i}, 'teleporte')">Teleportar</button>` : ""}</div></div>`;
  };
  const cartao = (o, k) => {
    o._i = k;
    if (o.geral) return `<div class="toc-missao"><b>${esc(o.nome)}</b> <small>as ${o.bandos.length > 1 ? o.bandos.length + " zonas" : "zona"} com mais bichos agora</small>
      ${o.bandos.map((b, i) => bando(o, b, i)).join("")}</div>`;
    const ms = (o.missoes || []).map(m => `${esc(m.titulo)}${m.de ? ` <small>(${esc(m.de)})</small>` : ""}`).join(" · ");
    const lic = o.licenca && typeof licencaTocaia === "function" ? licencaTocaia({ licenca: Object.assign({ tag: o.especie }, o.licenca), alvo: { especie_nome: o.nome } }) : "";
    const exato = o.exato ? `<div class="of-meta esp-exato">★ = quantos bichos da zona servem para a missão (sexo e idade pelo censo do save); a lista vem das zonas com mais deles.${o.peso_info ? ` <small>${esc(o.peso_info)}</small>` : o.exato_peso ? " <small>O peso o save não guarda: confira no binóculo.</small>" : ""}${o.virada_info ? `<br><small>⏳ ${esc(o.virada_info)}</small>` : ""}</div>` : "";
    return `<div class="toc-missao"><b>${esc(o.nome)}</b> <small>bicho na zona agora</small>
      <button class="btn-papel esp-mochila" onclick="montarMochilaMissao('${esc(o.especie)}', '${esc(o.nome).replace(/'/g, "")}', null)">🎒 Montar mochila</button>
      <div class="of-meta">${ms}</div>${lic}${exato}${o.poucos ? `<div class="of-meta">Só ${o.bandos.length} bando${o.bandos.length > 1 ? "s" : ""} com bicho agora.</div>` : ""}
      ${o.bandos.map((b, i) => bando(o, b, i)).join("")}</div>`;
  };
  const secMis = `<h4 class="esp-secao">Espreitas · animais das missões</h4>`
    + (r.sem_missao ? `<p class="item-sub">Nenhuma missão ativa (Earl ou contrato do jogo) pede uma espécie desta reserva.</p>`
      : l.length ? l.map((o, k) => cartao(o, k)).join("") : `<p class="item-sub">Nenhum bicho das missões numa zona agora.</p>`) + semBicho;
  const secGer = `<h4 class="esp-secao">Espreitas · animais gerais</h4>`
    + (gerais.length ? gerais.map((o, k) => cartao(o, l.length + k)).join("") : `<p class="item-sub">Nenhum outro bicho numa zona agora.</p>`);
  el.innerHTML = sug + secMis + secGer;
}
function horaTxt(h) { const hh = Math.floor(h) % 24, mm = Math.round((h - Math.floor(h)) * 60) % 60; return `${hh}h${String(mm).padStart(2, "0")}`; }
function fmtDist(m) { return m >= 1000 ? `${(m / 1000).toFixed(1).replace(".", ",")} km` : `${m} m`; }
function verEspreita(i, k) {
  const o = espreitaLista[k], b = o && o.bandos[i];
  if (!b) return;
  grupoEmboscada.clearLayers();
  emboscadaPrevia = true; emboscadaAssin = "";
  const ll = p => toLL(p);
  L.circleMarker(ll({ x: b.zx, y: b.zy }), { radius: 10, color: "#e0a030", weight: 3, fill: false }).bindTooltip(`${o.nome}: zona`).addTo(grupoEmboscada);
  const ida = b.viagem || b.chegada;      // 07/12 22h15: o teleporte vai para o ponto de viagem rápida oficial
  if (ida) L.circleMarker(ll(ida), { radius: 7, color: "#4fa3ff", weight: 3, fillOpacity: .8 }).bindTooltip(b.viagem ? `Teleporte: ${b.viagem.nome}` : "Chegada a pé").addTo(grupoEmboscada);
  const fim = b.final || { x: b.zx, y: b.zy };
  if (b.final) L.circleMarker(ll(b.final), { radius: 7, color: "#5bd16b", weight: 3, fillOpacity: .8 }).bindTooltip(b.estrutura ? b.estrutura.nome : "Ponto da espreita (no chão)").addTo(grupoEmboscada);
  if (ida) L.polyline([ll(ida), ll(fim)], { color: "#5bd16b", dashArray: "6 6", weight: 3 }).addTo(grupoEmboscada);
  try { mapa.fitBounds(L.latLngBounds([ll(ida || fim), ll(fim), ll({ x: b.zx, y: b.zy })]).pad(0.6)); } catch { }
}
function usarEspreita(i, k, como) {
  const o = espreitaLista[k], b = o && o.bandos[i];
  if (!b) return;
  usarEspreitaZona(o.especie, b.zx, b.zy, como, b.dist_chegada_zona, b.viagem);
}
async function usarEspreitaZona(especie, zx, zy, como, distCh, viagem) {
  let r;
  try { r = await post("/api/espreita_usar", { especie, zx, zy, teleportar: como === "teleporte" }); }
  catch { r = { ok: false, erro: "Sem resposta do app." }; }
  if (!r.ok) return moAviso(r.erro || "Não deu para usar esta espreita.", "erro");
  emboscadaPrevia = false; emboscadaAssin = "";
  if (como === "viagem" && viagem) return viajarTocaia(viagem.x, viagem.y, viagem.z || 0, viagem.nome);
  const tp = (r.plano || {}).teleporte;
  if (tp && !tp.ok) return moAviso(tp.erro || "Não deu para teleportar.", "erro");
  // 07/12 22h15: um salto para o ponto de viagem rápida oficial mais perto da zona
  moAviso((viagem ? `Teleportando para ${viagem.nome}, a ${viagem.metros} m da zona.` : "Teleportando para o ponto de viagem rápida mais perto da zona.")
    + " De lá, vá agachado até o ponto de espera marcado no mapa. Ao chegar, o app diz se você está contra ou a favor do vento.", "ok");
  if (typeof marcarSeguindo === "function") marcarSeguindo(true);
  setTimeout(() => { if ($("emb-plano")) planejarEmboscada(especie, null, null, true, true); }, 1500);
}
// 06/12 22h43: no plano em uso da espreita: em estrutura ou no chão, quanto avançar e o outro bando sugerido
function espreitaPlanoHtml(x) {
  if (!x) return "";
  const local = x.estrutura ? `🏗 Em estrutura de caça (${esc(x.estrutura.nome || "")})` : "No chão";
  const g = x.sugestao;
  return `<p class="of-meta"><span class="esp-local${x.estrutura ? " est" : ""}">${local}</span>${x.avancar_m ? ` · da chegada${x.dist_chegada_zona ? ` (${x.dist_chegada_zona} m da zona)` : ""}, avance ${x.avancar_m} m agachado` : ""}</p>`
    + (g ? `<p class="toc-cruza">O bando saiu da zona. <button class="btn-papel verde" onclick="usarEspreitaZona('${esc(g.especie)}', ${g.zx}, ${g.zy}, 'teleporte', ${g.dist_chegada_zona || 300})">Ir para o bando ${g.n}</button></p>` : "");
}
// 02/12 (pedido do usuário): viagem rápida até o ponto de viagem mais perto da tocaia (agente, acampamento, torre
// ou barraca do app). Depois de chegar, refaz a lista e o plano aberto a partir de lá.
let embUltimo = null;
let embMedirTimer = null, embMedirN = 0, embMedirChave = "";
// 06/12 20h37: teleporte direto ao ponto da tocaia em uso (com ou sem missão)
async function teleporteTocaiaPlano(missao) {
  let r;
  try { r = await post("/api/tocaia_teleporte", { missao, tocaia_em_uso: true }); } catch { r = { ok: false, erro: "Sem resposta do app." }; }
  if (!r.ok) return moAviso(r.erro || "Não deu para teleportar.", "erro");
  // 07/12: destino sem altura conhecida (chegada da espreita no meio do mato): o app vai em etapas
  const etapas = r.etapas ? " Vai em etapas: leva alguns segundos." : "";
  moAviso((r.virou ? "Teleportando: o vento virou, você chega do outro lado da zona, com o vento a favor."
    : r.espreita ? "Teleportando para o ponto de viagem mais perto da zona. De lá, vá a pé e agachado até o ponto de espera marcado no mapa." : "Teleportando para o ponto da espreita…") + etapas, "ok");
  if (typeof marcarSeguindo === "function") marcarSeguindo(true);
}
async function viajarTocaia(x, y, z, nome) {
  let r;
  try { r = await post("/api/ir", { x, y, z }); } catch { r = { ok: false, erro: "Sem resposta do app." }; }
  if (!r.ok) return moAviso(r.erro || "Não deu para viajar.", "erro");
  moAviso(`Viajando até ${nome}…`, "ok");
  if (typeof marcarSeguindo === "function") marcarSeguindo(true);
  setTimeout(() => {
    if (!$("toc-opcoes")) return;                 // janela fechada
    carregarOpcoesTocaia();
    if (embUltimo) planejarEmboscada(embUltimo.tag, embUltimo.zx, embUltimo.zy, embUltimo.ativa, true);
  }, 9000);
}
async function passarAteSair(h) {
  const r = await post("/api/tempo", { ate: h });
  moAviso(r.ok ? `Passando ${r.horas} h no jogo…` : (r.erro || "Não deu certo."), r.ok ? "ok" : "erro");
}
let embZona = null;
async function planejarEmboscada(tag, zx, zy, ativa, silencioso) {
  const el = $("emb-plano");
  if (!el) return;
  // 02/12 (usuário: "a tela da tocaia fica piscando"): replanejar sozinho (medida do jogo chegando) não apaga o
  // cartão com "Calculando…"; só troca o que mudou e mantém abertos os detalhes que você abriu
  if (!silencioso) { el.innerHTML = `<p class="item-sub">Calculando…</p>`; el.dataset.html = ""; }
  embZona = zx != null ? { x: zx, y: zy } : null;
  let p;
  const url = "/api/emboscada?especie=" + encodeURIComponent(tag) + (embZona ? `&zx=${zx}&zy=${zy}` : "") + (ativa ? "&ativa=1" : "");
  try { p = await (await fetch(url)).json(); } catch { if (!silencioso) el.innerHTML = `<p class="vazio">O app não respondeu.</p>`; return; }
  if (!p.ok) { if (!silencioso) { el.innerHTML = `<p class="vazio">${esc(p.erro)}</p>`; el.dataset.html = ""; } return; }
  embUltimo = { tag, zx: p.zona.x, zy: p.zona.y, ativa: !!p.em_uso };
  // 02/12: o mod está medindo o relevo e a visão no jogo: refaz o plano quando a medida chegar (até 4 vezes)
  clearTimeout(embMedirTimer);
  const chaveMed = `${tag}|${zx}|${zy}|${ativa ? 1 : 0}`;
  embMedirN = embMedirChave === chaveMed ? embMedirN + 1 : 0;
  embMedirChave = chaveMed;
  if (p.medindo && embMedirN < 4) embMedirTimer = setTimeout(() => { if ($("emb-plano")) planejarEmboscada(tag, zx, zy, ativa, true); }, 7000);
  if (!p.em_uso) desenharEmboscada(Object.assign({ previa: true }, p));
  const html = cartaoEmboscada(p, tag);
  if (html === el.dataset.html) return;                     // nada mudou: não redesenha
  const abertos = [...el.querySelectorAll("details")].map(d => d.open);
  el.innerHTML = html;
  el.dataset.html = html;
  if (silencioso) el.querySelectorAll("details").forEach((d, i) => { if (abertos[i]) d.open = true; });
}
// 02/12 (opção A escolhida pelo usuário): cartão de missão. Selo "Em uso"/"Prévia", os quatro números que importam,
// três passos e o resto recolhido.
// 06/12 (usuário: "trace o plano com tempo exato de chegada minha e do bando"): as duas chegadas lado a lado
function horariosTocaiaHtml(h, esp) {
  if (!h || !h.voce) return "";
  const v = h.voce, b = h.bando;
  // 07/12: na espreita o bando já está na zona: só a sua chegada (sem "o bando chega antes de você")
  if (esp) return `<div class="toc-horarios"><p>🧍 <b>Você</b> chega ao ponto às <b>${esc(v.hora)}</b> (${v.min_reais < 1 ? "agora" : `em ${v.min_reais} min reais`}, ${esc(v.via)})</p>
    <p>🦌 <b>Bando</b> já está na zona: vá agora.</p></div>`;
  const min = m => m < 1 ? "agora" : `em ${m} min reais`;
  const folga = h.folga_min == null ? "" : h.folga_min >= 3 ? `<b class="toc-folga">você chega ${h.folga_min} min antes do bando</b>`
    : h.folga_min >= 0 ? `<b class="toc-folga justa">chegada justa: ${h.folga_min} min antes do bando</b>`
    : `<b class="toc-folga ruim">o bando chega ${-h.folga_min} min antes de você</b>`;
  return `<div class="toc-horarios">
    <p>🧍 <b>Você</b> chega ao ponto às <b>${esc(v.hora)}</b> (${min(v.min_reais)}, ${esc(v.via)})</p>
    <p>🦌 <b>Bando</b> ${b ? `chega à zona às <b>${esc(b.hora)}</b> (${min(b.min_reais)}): ${esc(b.texto)}` : "sem leitura do bando agora (nem à vista nem na simulação do jogo)"}</p>
    ${folga ? `<p>${folga}</p>` : ""}</div>`;
}

function cartaoEmboscada(p, tag) {
  const NIV = { boa: "boa", fraca: "fraca", ineficaz: "não mata" };
  const aberta = p.zona_aberta == null ? "" : p.zona_aberta >= 0.65 ? "campo aberto" : p.zona_aberta >= 0.4 ? "meio fechada" : "dentro da mata";
  const sub = [p.zona.vivo ? "onde o bando está agora (fora das zonas)" : `zona de ${esc(p.zona.tipo_nome)}`, aberta, p.viagem_rapida ? `viagem rápida + ${p.viagem_rapida.metros} m a pé`
      : `${p.metros >= 1000 ? (p.metros / 1000).toFixed(1).replace(".", ",") + " km" : p.metros + " m"} a pé`,
    p.zona.descoberta ? "" : "ainda não descoberta"].filter(Boolean).join(" · ");
  const desde = p.criada ? new Date(p.criada * 1000).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" }) : "";
  const selo = p.em_uso ? `<span class="emb-selo uso">Em uso${desde ? " · desde " + desde : ""}</span>`
    : `<span class="emb-selo previa">Prévia: ainda não está em uso</span>`;
  const prev = String(p.previsao || "–"), k = prev.indexOf(" (");
  const espera = k > 0 ? prev.slice(0, k) : prev, esperaSub = k > 0 ? prev.slice(k + 2).replace(/\)$/, "") : "";
  const vn = (p.espera.visao || {}).nota, vcl = vn == null ? "" : vn >= 0.6 ? "en-boa" : vn >= 0.4 ? "en-fraca" : "en-ineficaz";
  const q = p.equipamento || {}, arma = q.troca || q.na_mochila;
  const naMao = (q.armas || []).find(a => a.na_mao);
  const armaTxt = q.comprar_armas ? `<span class="en-ineficaz">nenhuma serve</span>`
    : arma ? `<span class="en-${arma.nivel}">${esc(arma.municao)} · ${NIV[arma.nivel]}</span>${q.troca ? `<small>troque para ${esc(q.troca.nome)}</small>` : ""}` : "–";
  const vr = p.viagem_rapida;
  const sairJa = vr ? vr.ja : p.ja, sairH = vr ? vr.sair_h : p.sair_h, sairTx = vr ? vr.sair : p.sair;
  const quadro = (rot, val, sub2) => `<div class="emb-q"><span>${rot}</span><b>${val}</b>${sub2 ? `<small>${sub2}</small>` : ""}</div>`;
  const alts = (p.alternativas || []).map(a => `<button class="btn-papel" onclick="embMissaoPrevia = null; planejarEmboscada('${esc(tag)}', ${a.x}, ${a.y})">${esc(a.tipo_nome)} · ${esc(a.aberta)} · ${metros(a.dist)}${a.faixas && a.faixas.length ? ` · ${esc(a.faixas[0])}` : ""}</button>`).join("");
  const det = [["Chegar até", p.chegada], ["Esperar a", `${p.espera.dist_zona} m da zona${p.espera.estrutura ? " · " + esc(p.espera.estrutura) : ""}`],
    ["Vento", `soprando para o ${esc(p.vento_rumo)}`], ["Caminhada", `${fmt(p.metros)} m · ~${p.viagem_min_reais} min reais (correndo e agachado nos últimos 200 m)${p.trilha_m ? ` · ${fmt(p.trilha_m)} m por trilha` : ""}`],
    ["Horários do bando", esc((p.zona.faixas || []).join(", ") || "–") + (p.zona.horas_fonte ? ` <small>(${esc(p.zona.horas_fonte)})</small>` : "")],
    ...(p.zona.historico ? [["Suas espreitas aqui", `${p.zona.historico.veio} de ${p.zona.historico.total} com o bando`]] : [])].map(([a, b]) => `<span>${a}</span><b>${b}</b>`).join("");
  return `<div class="emb-cartao${p.em_uso ? " em-uso" : ""}">
    <div class="emb-topo">${selo}${p.em_uso ? `<button class="btn-papel" onclick="pararEmboscada(); moFecharModal()">${p.espreita ? "Tirar espreita" : "Tirar espreita"}</button>` : ""}</div>
    <h4 class="emb-nome">${esc(p.especie_nome)}</h4><p class="emb-sub">${sub}</p>${espreitaPlanoHtml(p.espreita)}
    ${p.indo ? `<p class="toc-indo">${imgTag("Animals.Clues.Type.Footprints", "🐾")} ${esc(p.indo.texto)}</p>` : ""}
    ${horariosTocaiaHtml(p.horarios, p.espreita)}
    ${p.cruza ? `<p class="toc-cruza">⚠ A rota passa a ${p.cruza_caminho_m} m do caminho do bando até a zona: pode espantar.</p>` : ""}
    ${p.medindo ? `<p class="toc-medindo">Medindo no jogo o relevo e a visão do ponto… o plano se ajusta sozinho em alguns segundos.</p>` : ""}
    <div class="emb-quadros">
      ${p.espreita ? quadro("Sair", "agora", "o bando já está na zona")
           : vr ? quadro("Sair", vr.ja ? "agora" : esc(vr.sair), `com viagem rápida · a pé: ${p.ja ? "agora" : esc(p.sair)}`)
           : quadro("Sair", p.ja ? "agora" : esc(p.sair))}
      ${quadro("Espera no ponto", esc(espera), esc(esperaSub))}
      ${quadro("Visão do ponto", `<span class="${vcl}">${esc((p.espera.visao || {}).texto || "–")}</span>`, p.espera.estrutura ? esc(p.espera.estrutura) : "")}
      ${quadro("Arma", armaTxt, naMao ? `na mão: ${esc(naMao.nome)}${naMao.nivel !== "boa" ? ` (<span class="en-${naMao.nivel}">${{ fraca: "fraca", ineficaz: "não mata" }[naMao.nivel]}</span>)` : ""}` : "")}
    </div>
    ${p.em_uso ? `<div class="toc-vr"><div>${p.espreita ? `<b>Teleportar para o ponto de viagem rápida mais perto da zona</b><small>agente, acampamento, torre ou barraca; de lá, vá agachado até ${p.espreita.estrutura ? "a estrutura" : "o ponto de espera"} marcado no mapa</small>`
      : `<b>Teleportar para o ponto da espreita</b><small>chega ${p.espera.dist_zona ? "10 m atrás do ponto de espera" : "no ponto"}, do lado em que o vento não leva o seu cheiro (nunca na água)</small>`}</div>
      <button class="btn-papel verde" onclick="teleporteTocaiaPlano('${esc(p.missao || "")}')">Teleportar</button></div>` : ""}
    ${vr ? `<div class="toc-vr"><div><b>Viagem rápida até ${esc(vr.nome)}</b><small>NÃO é o ponto: de lá, ~${vr.min_reais} min a pé até o ponto${vr.poupa_min ? ` · poupa ~${vr.poupa_min} min` : ""}</small></div>
      <button class="btn-papel" onclick="viajarTocaia(${vr.x}, ${vr.y}, ${vr.z || 0}, '${esc(vr.nome)}')">Viagem rápida</button></div>` : ""}
    ${!p.espreita && !sairJa && sairH != null ? `<div class="toc-dica">O bando só vem mais tarde: saia às <b>${esc(sairTx)}</b>${vr ? " (depois da viagem rápida)" : ""}. Se já estiver perto, dá para <button class="btn-papel" onclick="passarAteSair(${sairH})">passar o tempo até ${esc(sairTx)}</button></div>` : ""}
    <ol class="emb-passos">${(p.passos || []).map(t => `<li>${esc(t)}</li>`).join("")}</ol>
    <details class="emb-det"><summary>Equipamento e mochila</summary>${equipEmboscadaHtml(p.equipamento, tag)}</details>
    ${alts ? `<details class="emb-det"><summary>Outras zonas (${p.alternativas.length})</summary><div class="emb-alt">${alts}</div></details>` : ""}
    ${(p.avisos || []).length ? `<details class="emb-det"${p.em_uso ? "" : " open"}><summary>Avisos (${p.avisos.length})</summary><ul class="emb-equip">${p.avisos.map(a => `<li>${esc(a)}</li>`).join("")}</ul></details>` : ""}
    <details class="emb-det"><summary>Mais detalhes</summary><div class="tele-linhas">${det}</div></details>
    ${p.em_uso ? "" : `<div class="emb-acao"><button class="btn-papel cinza" onclick="tirarPrevia()">Tirar do mapa</button>
      ${embMissaoPrevia ? `<button class="btn-papel cinza" onclick="recusarTocaia('${esc(embMissaoPrevia)}')">Recusar missão</button>` : ""}
      <button class="btn-papel verde" onclick="${embMissaoPrevia ? `aceitarMissaoTocaia('${esc(embMissaoPrevia)}')` : `usarEmboscada('${esc(tag)}')`}">${embMissaoPrevia ? "Aceitar missão" : "Usar este plano"}</button></div>`}
  </div>`;
}
// armas, munição, chamadores e licença para a tocaia
function equipEmboscadaHtml(q, tag) {
  if (!q) return "";
  const NIV = { boa: "boa", fraca: "fraca", ineficaz: "não mata" };
  const linhas = [];
  if (q.comprar_armas) linhas.push(`<li class="en-ineficaz">Nenhuma arma sua serve para esta espécie. Veja no Diário › espécie quais servem e quanto custam.</li>`);
  else if (q.troca) linhas.push(`<li><b>Troque para ${esc(q.troca.nome)}</b> com ${esc(q.troca.municao)}: ${esc(q.troca.texto)} a ${q.dist_tiro} m (<span class="en-${q.troca.nivel}">${NIV[q.troca.nivel]}</span>)${q.na_mochila ? `. A da mochila (${esc(q.na_mochila.nome)}) fica <span class="en-${q.na_mochila.nivel}">${NIV[q.na_mochila.nivel]}</span>` : ". Nenhuma arma da mochila serve"}.${q.troca.municao_montada ? "" : " Monte essa munição na arma."}</li>`);
  else if (q.na_mochila) linhas.push(`<li>Arma da mochila: <b>${esc(q.na_mochila.nome)}</b> com ${esc(q.na_mochila.municao)}: ${esc(q.na_mochila.texto)} a ${q.dist_tiro} m (<span class="en-${q.na_mochila.nivel}">${NIV[q.na_mochila.nivel]}</span>).${q.na_mochila.municao_montada ? "" : " Monte essa munição na arma."}</li>`);
  if (q.mochila_nao_serve && q.mochila_nao_serve.length) linhas.push(`<li>Não serve para esta espécie: ${q.mochila_nao_serve.map(esc).join(", ")}.</li>`);
  const fora = (q.atrair || []).filter(o => !o.na_mochila), dentro = (q.atrair || []).filter(o => o.na_mochila);
  if (dentro.length) linhas.push(`<li>Na mochila para atrair: ${dentro.map(o => esc(o.nome)).join(", ")}.</li>`);
  if (fora.length) linhas.push(`<li>Leve também (você tem): ${fora.map(o => `${esc(o.nome)} <small>(${o.papel})</small>`).join(", ")}.</li>`);
  const l = q.licenca;
  if (l && l.falta) linhas.push(`<li class="en-ineficaz">Sem licença para esta espécie${l.preco ? ` ($${fmt(l.preco)})` : ""}.${l.comprar_aqui ? ` <button class="btn-papel verde" onclick="comprarLicencaFicha('${esc(tag)}', ${l.preco || 0})">Comprar</button>` : ""}</li>`);
  else if (l && l.restam === 1) linhas.push(`<li class="en-fraca">Última vaga da licença desta espécie.</li>`);
  const montar = q.troca || fora.length;
  return `<ul class="emb-equip">${linhas.join("") || "<li>A mochila já está pronta para esta espreita.</li>"}</ul>
    ${montar ? `<button class="btn-papel" onclick="montarEmboscada('${esc(tag)}')">Arrumar a mochila para esta espécie</button>` : ""}`;
}
async function montarEmboscada(tag) {
  return abrirSugestoes([{ tag }], null);       // 07/12: Mochila automática com sugestões para confirmar
}
async function montarEmboscadaAntigo(tag) {
  let r;
  try { r = await post("/api/mochila", { acao: "kit_previa", tag }); } catch { return moAviso("O app não respondeu.", "erro"); }
  if (!r.ok) return moAviso(r.erro || "Não deu certo.", "erro");
  if (!r.resumo.length) return moAviso("A mochila já está pronta para esta espécie.", "ok");
  const txt = r.resumo.map(x => `${x.onde}: ${x.sai ? x.sai + " → " : ""}${x.entra}`).join("\n");
  if (!await perguntar(`Arrumar a mochila no jogo?\n\n${txt}`, "Arrumar")) return;
  let e;
  try { e = await post("/api/mochila", { acao: "kit", tag, escolha: r.escolha }); } catch { return moAviso("O app não respondeu.", "erro"); }
  if (!e.ok) return moAviso(e.erro || "Não deu certo.", "erro");
  moAviso(e.nada ? "Nada para mudar: já está assim no jogo." : `Enviando ${e.trocas || 1} troca(s) para o jogo…`, "ok");
  setTimeout(() => planejarEmboscada(tag), ((e.segundos || 3) + 2) * 1000);
}
async function usarEmboscada(tag) {
  const r = await post("/api/emboscada_usar", { especie: tag, zona: embZona });
  if (!r.ok) return moAviso(r.erro || "Não deu certo.", "erro");
  moFecharModal();
  moAviso("Espreita no mapa. Boa caçada!", "ok");
}
async function pararEmboscada() { await post("/api/emboscada_usar", { parar: true }); grupoEmboscada.clearLayers(); emboscadaAssin = ""; }
function desenharEmboscada(e) {
  emboscadaPrevia = !!(e && e.previa);
  const btn = $("btn-emb-parar");
  if (btn) btn.style.display = e && !e.previa ? "" : "none";
  if (!e || !e.rota) { if (emboscadaAssin) { grupoEmboscada.clearLayers(); emboscadaAssin = ""; } emboscadaLinha = null; return; }
  // o que ficou para trás some: a linha começa em você, no ponto da rota mais perto de onde está (02/12)
  const eu = e.previa ? null : ((ultimoEstado || {}).estado || {}).pos;
  const rota = eu ? rotaDaqui(e.rota, eu) : e.rota;
  const assin = JSON.stringify([e.espera, e.zona && e.zona.x, e.previa, e.vem_de && e.vem_de.x]);
  if (assin !== emboscadaAssin) {
    emboscadaAssin = assin;
    grupoEmboscada.clearLayers();
    emboscadaLinha = L.polyline(rota.map(toLL), { color: "#e0b440", weight: 4, dashArray: "8 8", opacity: 0.95, interactive: false }).addTo(grupoEmboscada);
    L.circleMarker(toLL(e.zona), { radius: 14, color: "#7fb24a", weight: 3, fillOpacity: 0.25 }).bindTooltip(e.zona.vivo ? "Onde o bando está agora (o círculo segue ele)" : `Zona de ${esc(e.zona.tipo_nome || "")}`).addTo(grupoEmboscada);
    // (02/12: a trajetória do bando não aparece no mapa: o caçador não vê; o app só usa para planejar a rota)
    emboscadaAlvo = L.marker(toLL(e.espera), { icon: L.divIcon({ className: "mov", html: `<div class="emb-mk">${imgMapa("DA_ArcheryRange_MapIconData", "🎯", "img-jogo mk-img")}</div>`, iconSize: [26, 26], iconAnchor: [13, 13] }) })
      .bindTooltip("").addTo(grupoEmboscada);
    if (e.previa) mapa.fitBounds(L.latLngBounds(e.rota.map(toLL).concat([toLL(e.zona)])).pad(0.3));
  } else if (emboscadaLinha) {
    emboscadaLinha.setLatLngs(rota.map(toLL));
  }
  if (emboscadaAlvo) {
    const falta = rota.reduce((s, p, i) => i ? s + distancia(rota[i - 1], p) : 0, 0);
    emboscadaAlvo.setTooltipContent(`Esperar aqui${e.sair ? ` · sair ${e.sair === "agora" ? "agora" : "às " + e.sair}` : ""}${eu ? ` · faltam ${metros(falta)}` : ""}`);
  }
}
let emboscadaLinha = null, emboscadaAlvo = null;
// a rota a partir de onde você está: projeta sua posição no trecho mais perto e descarta o que vem antes
function rotaDaqui(rota, eu) {
  if (!rota || rota.length < 2) return rota || [];
  let melhor = { d: Infinity, i: 0, p: rota[0] };
  for (let i = 0; i < rota.length - 1; i++) {
    const a = rota[i], b = rota[i + 1], dx = b.x - a.x, dy = b.y - a.y, l2 = dx * dx + dy * dy || 1;
    const t = Math.max(0, Math.min(1, ((eu.x - a.x) * dx + (eu.y - a.y) * dy) / l2));
    const p = { x: a.x + t * dx, y: a.y + t * dy }, d = Math.hypot(eu.x - p.x, eu.y - p.y);
    if (d < melhor.d) melhor = { d, i, p };
  }
  return [{ x: eu.x, y: eu.y }, melhor.p].concat(rota.slice(melhor.i + 1));
}
