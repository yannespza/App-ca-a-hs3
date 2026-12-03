// Lote de 02/12: avisos falados (54), temporada do Earl (57) e preço pelo censo (99), troféu para compartilhar (58),
// estande (59), gráfico da população (62), comparar armas (66), coleção (72), lucro (73), licença na ficha (86),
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
  if ((ultimoEstado || {}).config?.avisos_falados === false || !falarAqui()) return;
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
  // licença que acabou e hora de sair para a tocaia: 02/12 o app do PC avisa (aviso_tecla, acima) para o celular
  // avisar também em segundo plano; a página não fala de novo
  const e = d.emboscada;
  if (e || !emboscadaPrevia) desenharEmboscada(e);   // a prévia do plano (janela aberta) fica até usar ou fechar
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
function seloContrato(m) {
  const s = [];
  if (m.temporada) s.push(`<span class="of-temporada">temporada</span>`);
  if (m.fator_censo) {
    const p = Math.round((m.fator_censo.fator - 1) * 100);
    s.push(`<span class="of-censo ${p > 0 ? "sobe" : "desce"}" title="${esc(m.fator_censo.motivo || "")}">${p > 0 ? "+" : ""}${p}% censo</span>`);
  }
  return s.join(" ");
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

// ---------------------------------------------------------------- Caçadas: Estande · Coleção · Lucro · Dossiês · Maturação
const ABAS_LOTE = ["estande", "colecao", "lucro", "dossies", "maturacao"];
async function carregarLote(aba) {
  const el = $("cac-extra");
  if (!el) return;
  if (!el.dataset.aba || el.dataset.aba !== aba) el.innerHTML = `<p class="item-sub">Carregando…</p>`;
  el.dataset.aba = aba;
  const rota = { estande: "/api/estande", colecao: "/api/colecao", lucro: "/api/lucro", dossies: "/api/dossies", maturacao: "/api/calendario" }[aba];
  let d;
  try { d = await (await fetch(rota)).json(); } catch { el.innerHTML = `<p class="vazio">O app não respondeu.</p>`; return; }
  if (cacAbaAtual !== aba) return;
  el.innerHTML = ({ estande: estandeHtml, colecao: colecaoHtml, lucro: lucroHtml, dossies: dossiesHtml, maturacao: maturacaoHtml }[aba])(d);
}
const pctv = v => v == null ? "–" : v + "%";
function barraPct(v) { return `<span class="lt-barra"><i style="width:${Math.max(0, Math.min(100, v || 0))}%"></i></span>`; }

function estandeHtml(d) {
  if (d.vazio) return `<p class="vazio">Faça alguns abates para o estande mostrar como você atira.</p>`;
  const tab = (cab, linhas) => `<div class="tabela-rola"><table class="tabela"><thead><tr>${cab.map(c => `<th>${c}</th>`).join("")}</tr></thead><tbody>${linhas.join("")}</tbody></table></div>`;
  const t = d.tendencia || {};
  return `<div class="cac-grade">
    <section class="cac-bloco"><h3>Seu estande</h3><div class="tele-linhas">${[
      ["Abates contados", fmt(d.abates)], ["Tiros", fmt(d.tiros)], ["Um tiro só", pctv(d.um_tiro)], ["Órgão vital", pctv(d.vitais)],
      ["Abate limpo (1 tiro no vital)", pctv(d.limpos)], ["Distância média", metros(d.dist_media)], ["Tiro mais longo", metros(d.dist_max)],
      ["Tempo até cair (mediana)", d.tempo_mediano != null ? num1(d.tempo_mediano) + " s" : "–"],
      ["Feridos que fugiram agora", fmt(d.feridos_vivos)],
    ].map(([k, v]) => `<span>${k}</span><b>${v}</b>`).join("")}</div>
    ${t.ultimos != null ? `<p class="item-sub">Últimos 10 abates: ${pctv(t.ultimos)} limpos${t.antes != null ? `, contra ${pctv(t.antes)} nos 10 anteriores ${t.ultimos >= t.antes ? "(melhorou)" : "(piorou)"}` : ""}.</p>` : ""}</section>
    <section class="cac-bloco largo"><h3>Por distância</h3>${tab(["Faixa", "Abates", "Limpos", "Tiros por abate"],
      d.faixas.map(f => `<tr><td>${f.faixa}</td><td>${f.abates}</td><td>${f.abates ? barraPct(f.limpos) + " " + pctv(f.limpos) : "–"}</td><td>${f.tiros_por_abate ?? "–"}</td></tr>`))}</section>
    <section class="cac-bloco largo"><h3>Por arma</h3>${tab(["Arma", "Abates", "Limpos", "Distância média", "Mais longe"],
      d.armas.map(a => `<tr><td><b>${esc(a.arma)}</b></td><td>${a.abates}</td><td>${barraPct(a.limpos)} ${pctv(a.limpos)}</td><td>${metros(a.dist_media)}</td><td>${metros(a.dist_max)}</td></tr>`))}</section>
    <section class="cac-bloco"><h3>Como você estava</h3>${tab(["Posição", "Abates", "Limpos", "Distância média"],
      d.posturas.map(p => `<tr><td>${p.postura}</td><td>${p.abates}</td><td>${pctv(p.limpos)}</td><td>${metros(p.dist_media)}</td></tr>`)
        .concat([`<tr><td>Em torre ou esconderijo</td><td>${d.estrutura.abates}</td><td>${pctv(d.estrutura.limpos)}</td><td></td></tr>`,
                 `<tr><td>No chão</td><td>${d.chao.abates}</td><td>${pctv(d.chao.limpos)}</td><td></td></tr>`,
                 `<tr><td>Animal correndo</td><td>${d.movendo.abates}</td><td>${pctv(d.movendo.limpos)}</td><td></td></tr>`]))}</section>
    <section class="cac-bloco"><h3>Onde a bala pegou</h3><div class="barras">${(() => {
      const max = Math.max(1, ...d.orgaos.map(o => o[1]));
      return d.orgaos.map(([n, v]) => `<div class="barra-lin"><span>${esc(n)}</span><i style="--p:${100 * v / max}%"></i><b>${v}</b></div>`).join(""); })()}</div></section>
  </div><p class="item-sub">Abate limpo = um tiro só e acerto em órgão vital (coração, pulmão, cérebro…). Só contam os abates em que o jogo informou os órgãos.</p>`;
}

function colecaoHtml(d) {
  const MED = { bronze: "🥉", prata: "🥈", ouro: "🥇", diamante: "💎" };
  const estado = { abatida: "Abatida", vista: "Vista, falta abater", falta: "Ainda não vista" };
  return `<p class="item-sub">${d.abatidas} de ${d.total} espécies abatidas · ${d.vistas} já vistas · ${d.medalhas} medalhas diferentes.</p>
    <div class="col-grade">${d.especies.map(e => `<div class="col-i ${e.estado}">
      <div class="col-foto">${e.imagem ? `<img src="/api/img/${esc(e.imagem)}?p=1" alt="" loading="lazy" onerror="this.remove()">` : ""}</div>
      <div class="col-txt"><b>${esc(e.nome)}</b><small>${esc(e.reservas.join(", "))}</small>
        <span class="col-estado">${estado[e.estado]}</span>
        ${e.abates ? `<small>${e.abates} abate${e.abates === 1 ? "" : "s"}${e.melhor_pts != null ? ` · melhor ${num1(e.melhor_pts)} pts` : ""}</small>` : ""}
        ${e.medalhas.length ? `<span class="col-med">${e.medalhas.map(m => `<span title="${m}">${MED[m] || m}</span>`).join("")}</span>` : ""}</div></div>`).join("")}</div>`;
}

function lucroHtml(d) {
  const din = v => (v < 0 ? "−$" : "$") + fmt(Math.abs(Math.round(v || 0)));
  if (!d.especies || !d.especies.length) return `<p class="vazio">Faça abates para ver quanto cada espécie rende.</p>`;
  const max = Math.max(1, ...d.especies.map(e => Math.abs(e.lucro)));
  return `<p class="item-sub">Saldo de todas as espécies: <b class="${d.total >= 0 ? "sobe" : "desce"}">${din(d.total)}</b>. ${esc(d.nota)}</p>
    <div class="tabela-rola"><table class="tabela lucro"><thead><tr><th>Espécie</th><th>Abates</th><th>Jogo</th><th>Contratos</th><th>Licenças</th><th>Multas</th><th>Lucro</th><th>Por abate</th></tr></thead>
    <tbody>${d.especies.map(e => `<tr><td><b>${esc(e.nome)}</b></td><td>${e.abates}</td><td>${din(e.jogo)}</td><td>${din(e.contratos)}</td>
      <td>${e.licencas ? "−" + din(e.licencas) : e.ilimitada ? "ilimitada" : "–"}</td><td>${e.multas ? "−" + din(e.multas) : "–"}</td>
      <td><span class="lt-lucro ${e.lucro >= 0 ? "sobe" : "desce"}"><i style="width:${Math.round(100 * Math.abs(e.lucro) / max)}%"></i>${din(e.lucro)}</span></td>
      <td>${e.por_abate != null ? din(e.por_abate) : "–"}</td></tr>`).join("")}</tbody></table></div>`;
}

let dossieFiltro = "";
function dossiesHtml(l) {
  if (!Array.isArray(l) || !l.length) return `<p class="vazio">Marque animais no binóculo: cada um que você vê ganha um dossiê aqui.</p>`;
  window._dossies = l;
  return `<div class="ds-busca"><input id="ds-filtro" placeholder="Filtrar por espécie ou número" value="${esc(dossieFiltro)}" oninput="dossieFiltro=this.value;filtrarDossies()"></div>
    <div id="ds-lista" class="ds-lista">${dossiesLinhas(l)}</div>
    <p class="item-sub">Só os animais que você já marcou no binóculo. Toque num para abrir o dossiê.</p>`;
}
function dossiesLinhas(l) {
  const f = dossieFiltro.trim().toLowerCase();
  return l.filter(a => !f || (a.especie_nome || "").toLowerCase().includes(f) || String(a.id).includes(f)).slice(0, 150).map(a =>
    `<button class="ds-i ${a.abatido ? "morto" : ""}" onclick="abrirDossie('${esc(a.id)}')"><b>${esc(a.especie_nome || "?")}</b>
      <span>${a.sexo === 0 ? "♂" : a.sexo === 1 ? "♀" : ""} nº ${esc(a.id)} · ${esc(a.reserva_nome || "")}</span>
      <small>${a.vezes}× · último dia ${a.ultimo_dia ?? "–"}${a.potencial != null ? ` · potencial ${pct(a.potencial)}` : ""}${a.abatido ? " · abatido" : ""}</small></button>`).join("");
}
function filtrarDossies() { const el = $("ds-lista"); if (el) el.innerHTML = dossiesLinhas(window._dossies || []); }
async function abrirDossie(id) {
  let d;
  try { d = await (await fetch("/api/dossie?id=" + encodeURIComponent(id))).json(); } catch { return moAviso("O app não respondeu.", "erro"); }
  if (!d.ok) return moAviso(d.erro || "Sem dossiê.", "erro");
  const N = { Eating: "comer", Drinking: "beber", Sleeping: "dormir", Roaming: "circular" };
  const ult = d.vistos[d.vistos.length - 1];
  moModal(`<header class="mo-jan-topo"><div><h3>Dossiê · ${esc(d.especie_nome)}${d.lendario ? " 👑" : ""}</h3>
      <small>${d.sexo === 0 ? "Macho" : d.sexo === 1 ? "Fêmea" : ""} nº ${esc(d.id)} · ${esc(d.reserva)} · ${d.abatido ? "abatido" : d.vivo === false ? "não está mais no censo" : "vivo"}</small></div>
      <button class="mo-x" onclick="moFecharModal()">✕</button></header>
    <div class="mo-jan-corpo ds-corpo"><div class="tele-linhas">${[
      ["Classe de idade", esc(d.classe || "–")], ["Genética", pct(d.genetica)], ["Potencial", pct(d.potencial)],
      ["Visto", `${d.vezes}× desde o dia ${d.primeiro_dia ?? "–"}`], ["Horários em que aparece", esc((d.horarios || []).join(", ") || "–")],
      d.bando ? ["Bando", `${d.bando.n} animais · ${d.bando.machos}♂ ${d.bando.femeas}♀${d.bando.melhor_macho != null ? ` · melhor ♂ ${pct(d.bando.melhor_macho)}` : ""}`] : null,
      d.maturacao ? ["Maturação", d.maturacao.maduro ? "já é adulto maduro" : `adulto maduro no dia ${d.maturacao.dia} (≈${d.maturacao.anos} ano${d.maturacao.anos === 1 ? "" : "s"} do jogo)`] : null,
      d.abate ? ["Abate", `dia ${d.abate.dia_jogo ?? "–"} · ${metros(d.abate.distancia_m)}${d.abate.pontos_trofeu ? ` · ${num1(d.abate.pontos_trofeu)} pts` : ""}`] : null,
    ].filter(Boolean).map(([k, v]) => `<span>${k}</span><b>${v}</b>`).join("")}</div>
    ${d.zonas && d.zonas.length ? `<h4>Zonas do bando</h4><ul class="ds-zonas">${d.zonas.map(z => `<li>${N[z.tipo] || z.tipo} · ${metros(z.dist)} da última vez que foi visto${z.horas && z.horas.length ? ` · ${esc(z.horas.join(", "))}` : ""}${z.descoberta ? "" : " · zona ainda não descoberta"}</li>`).join("")}</ul>` : ""}
    <h4>Genética a cada vez que foi visto</h4><div class="ds-gen">${d.vistos.map(v => `<span title="dia ${v.dia}, ${v.hora != null ? horaTexto(v.hora) : ""}"><i style="height:${Math.round((v.genetica || 0) * 100)}%"></i></span>`).join("")}</div>
    ${ult && ult.x != null ? `<div style="text-align:right;margin-top:10px"><button class="btn-papel" onclick='moFecharModal();verNoMapa(${JSON.stringify({ x: ult.x, y: ult.y, txt: "Último lugar onde foi visto" })})'>Ver no mapa</button></div>` : ""}
    </div>`);
}

function maturacaoHtml(d) {
  if (!d.ok) return `<p class="vazio">${esc(d.erro || "Sem censo.")}</p>`;
  if (!d.dias.length) return `<p class="vazio">Nenhum macho bom (potencial 55%+) fica maduro nos próximos 40 dias do jogo.</p><p class="item-sub">${esc(d.nota)}</p>`;
  return `<p class="item-sub">Hoje é o dia ${d.dia} do jogo. ${esc(d.nota)}</p><div class="mt-lista">${d.dias.map(x => `<section class="mt-dia">
      <header><b>Dia ${x.dia}</b><small>${x.faltam === 1 ? "amanhã" : `em ${x.faltam} dias`}</small></header>
      ${x.especies.map(e => `<div class="mt-esp"><b>${esc(e.nome)}</b><span>${e.n} macho${e.n === 1 ? "" : "s"} · melhor ${pct(e.melhor)}</span>
        <small>${e.animais.map(a => `nº ${a.id} ${pct(a.pot)}${a.lendario ? " 👑" : ""}${a.visto ? " · já visto" : ""}`).join(" · ")}</small></div>`).join("")}</section>`).join("")}</div>`;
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
  try { zs = await (await fetch("/api/zonas")).json(); } catch { return moAviso("O app não respondeu.", "erro"); }
  const esp = {};
  zs.forEach(z => { if (z.especie && !/Bird|Rabbit|Hare/.test(z.especie)) esp[z.especie] = z.especie_nome || z.especie; });
  const lista = Object.entries(esp).sort((a, b) => a[1].localeCompare(b[1]));
  if (!lista.length) return moAviso("Entre numa reserva para planejar a tocaia.", "erro");
  moModal(`<header class="mo-jan-topo"><div><h3>Tocaia</h3><small>O app usa as zonas do jogo (até as que você não descobriu), o vento e a hora para achar onde esperar</small></div>
      <button class="mo-x" onclick="moFecharModal()">✕</button></header>
    <div class="mo-jan-corpo">${missoesTocaiaHtml()}<div id="toc-opcoes"><p class="item-sub">Vendo o que dá para fazer agora…</p></div>
      <details class="emb-det"><summary>Todas as espécies</summary><div class="emb-esp">${lista.map(([t, n]) => `<button class="btn-papel" onclick="embMissaoPrevia = null; planejarEmboscada('${esc(t)}')">${esc(n)}</button>`).join("")}</div></details>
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
  moAviso("Missão de tocaia recusada.", "ok");
  if ($("toc-opcoes")) abrirEmboscada();
}
// 02/12: missões de tocaia do Earl dentro da janela da Tocaia (aceitar e ver o plano sem ir aos contratos)
function missoesTocaiaHtml() {
  const d = ultimoEstado || {};
  const l = [...(d.ativas || []), ...(d.ofertas || [])].filter(m => m.tocaia_earl || m.campanha_earl);
  const cf = d.confianca_earl;
  const conf = cf ? `<p class="item-sub toc-conf">Confiança do Earl: <b>${esc(cf.nome)}</b> (${cf.pontos} ${cf.pontos === 1 ? "ponto" : "pontos"})${cf.proximo ? ` · faltam ${cf.falta} para ${esc(cf.proximo)}` : ""}${cf.mult > 1 ? ` · paga +${Math.round((cf.mult - 1) * 100)}%` : ""}${cf.campanha ? "" : " · campanhas liberam com 3 pontos"}</p>` : "";
  if (!l.length) return conf ? `<h4 class="toc-tit">Missões do Earl</h4>${conf}` : "";
  return `<h4 class="toc-tit">Missões do Earl</h4>${conf}<div class="toc-missoes">${l.map(m => {
    const t = m.tocaia;
    const ver = t ? `<button class="btn-papel" onclick="embMissaoPrevia = ${m.status === "oferta" ? `'${esc(m.id)}'` : "null"}; planejarEmboscada('${esc(t.especie)}', ${t.zona.x}, ${t.zona.y}, ${m.status === "ativa"})">Ver tocaia</button>` : "";
    const ac = m.status === "oferta" ? `<button class="btn-papel verde" onclick="aceitarMissaoTocaia('${esc(m.id)}')">Aceitar</button>` : `<span class="emb-selo uso">Ativa</span>`;
    const sz = m.sugestao_zona;
    const mudar = sz && m.status === "ativa" ? `<div class="of-meta toc-cruza">⚠ O alvo está indo para a zona de ${esc(sz.tipo_nome)}${sz.dist != null ? `, a ${sz.dist} m dela` : ""}. Esta tocaia não deve dar certo.
      <button class="btn-papel verde" onclick="mudarTocaia('${esc(m.id)}')">Mudar a tocaia para onde ele vai</button></div>` : "";
    const indo = (mudar || "") + (m.indo ? `<div class="of-meta toc-indo">🐾 a ${m.indo.dist} m da zona de ${esc(m.indo.zona)} e indo para ela (quando a missão saiu)</div>` : "");
    return `<div class="toc-missao${m.urgente ? " urgente" : ""}"><b>${esc(m.titulo)}</b> <small>$${fmt(m.creditos)}</small>
      ${indo}${typeof alvoTocaia === "function" ? alvoTocaia(m) : ""}<div class="toc-missao-acoes">${ver}${ac}</div></div>`;
  }).join("")}</div>`;
}
async function mudarTocaia(id) {
  let r;
  try { r = await post("/api/tocaia_mudar", { missao: id }); } catch { r = { ok: false, erro: "Sem resposta do app." }; }
  moAviso(r.ok ? "Tocaia mudada para a zona para onde ele vai." : (r.erro || "Não deu para mudar."), r.ok ? "ok" : "erro");
  if (r.ok) setTimeout(() => { if ($("toc-opcoes")) abrirEmboscada(); }, 800);
}
async function aceitarMissaoTocaia(id) {
  await acao("aceitar", id);
  if (embMissaoPrevia === id) embMissaoPrevia = null;
  setTimeout(() => { if ($("toc-opcoes")) abrirEmboscada(); }, 1200);
}
// 02/12: o que dá para fazer agora (sair já e esperar até ~10 min) e o que só mais tarde
async function carregarOpcoesTocaia() {
  const el = $("toc-opcoes");
  let r;
  try { r = await (await fetch("/api/tocaia_opcoes")).json(); } catch { el.innerHTML = ""; return; }
  const l = (r && r.lista) || [];
  if (!el) return;
  if (!l.length) { el.innerHTML = `<p class="item-sub">Nenhuma zona a menos de ~18 min a pé. Escolha em "Todas as espécies".</p>`; return; }
  // 02/12 (regra do usuário): "agora" e "mais tarde" só com o jogo mostrando o bicho na zona ou indo para ela;
  // o que vem só do horário fica separado, sem prometer espera curta
  const agora = l.filter(o => o.agora), depois = l.filter(o => !o.agora && !o.so_horario).slice(0, 8),
    horario = l.filter(o => o.so_horario).slice(0, 8);
  const legenda = o => o.agora ? `${esc(o.fonte)} · bicho em ~${o.min_ate_bando} min`
    : o.so_horario ? `${o.sair === "agora" ? "zona no horário" : `horário às ${esc(o.sair)}`} · nenhum bicho à vista indo para lá`
    : `sair às ${esc(o.sair)} · ${esc(o.fonte)}`;
  const chip = o => `<div class="toc-item"><button class="toc-chip${o.agora ? " agora" : ""}" onclick="embMissaoPrevia = null; planejarEmboscada('${esc(o.especie)}', ${o.zx}, ${o.zy})"><b>${esc(o.nome)}</b>
    <small>${legenda(o)}</small>
    ${o.viagem ? `<small class="toc-vr-linha">contando a viagem rápida até ${esc(o.viagem.nome)}</small>` : ""}</button>
    ${o.viagem ? `<button class="toc-ir" title="Viagem rápida" onclick="viajarTocaia(${o.viagem.x}, ${o.viagem.y}, ${o.viagem.z || 0}, '${esc(o.viagem.nome)}')">Viajar<small>+${o.viagem.min_reais} min a pé</small></button>` : ""}</div>`;
  el.innerHTML = (agora.length ? `<h4 class="toc-tit">Dá para fazer agora</h4><div class="toc-lista">${agora.map(chip).join("")}</div>`
    : `<p class="item-sub">Agora o jogo não mostra nenhum bicho perto na zona ou indo para ela.</p>`)
    + (depois.length ? `<h4 class="toc-tit">Mais tarde</h4><div class="toc-lista">${depois.map(chip).join("")}</div>` : "")
    + (horario.length ? `<h4 class="toc-tit">Só pelo horário (sem confirmação do jogo)</h4><div class="toc-lista">${horario.map(chip).join("")}</div>` : "");
}
// 02/12 (pedido do usuário): viagem rápida até o ponto de viagem mais perto da tocaia (agente, acampamento, torre
// ou barraca do app). Depois de chegar, refaz a lista e o plano aberto a partir de lá.
let embUltimo = null;
let embMedirTimer = null, embMedirN = 0, embMedirChave = "";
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
function cartaoEmboscada(p, tag) {
  const NIV = { boa: "boa", fraca: "fraca", ineficaz: "não mata" };
  const aberta = p.zona_aberta == null ? "" : p.zona_aberta >= 0.65 ? "campo aberto" : p.zona_aberta >= 0.4 ? "meio fechada" : "dentro da mata";
  const sub = [`zona de ${esc(p.zona.tipo_nome)}`, aberta, p.viagem_rapida ? `viagem rápida + ${p.viagem_rapida.metros} m a pé`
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
    ...(p.zona.historico ? [["Suas tocaias aqui", `${p.zona.historico.veio} de ${p.zona.historico.total} com o bando`]] : [])].map(([a, b]) => `<span>${a}</span><b>${b}</b>`).join("");
  return `<div class="emb-cartao${p.em_uso ? " em-uso" : ""}">
    <div class="emb-topo">${selo}${p.em_uso ? `<button class="btn-papel" onclick="pararEmboscada(); moFecharModal()">Tirar tocaia</button>` : ""}</div>
    <h4 class="emb-nome">${esc(p.especie_nome)}</h4><p class="emb-sub">${sub}</p>
    ${p.indo ? `<p class="toc-indo">🐾 ${esc(p.indo.texto)}</p>` : ""}
    ${p.cruza ? `<p class="toc-cruza">⚠ A rota passa a ${p.cruza_caminho_m} m do caminho de um bicho até a zona: pode espantar.</p>` : ""}
    ${p.medindo ? `<p class="toc-medindo">Medindo no jogo o relevo e a visão do ponto… o plano se ajusta sozinho em alguns segundos.</p>` : ""}
    <div class="emb-quadros">
      ${vr ? quadro("Sair", vr.ja ? "agora" : esc(vr.sair), `com viagem rápida · a pé: ${p.ja ? "agora" : esc(p.sair)}`)
           : quadro("Sair", p.ja ? "agora" : esc(p.sair))}
      ${quadro("Espera no ponto", esc(espera), esc(esperaSub))}
      ${quadro("Visão do ponto", `<span class="${vcl}">${esc((p.espera.visao || {}).texto || "–")}</span>`, p.espera.estrutura ? esc(p.espera.estrutura) : "")}
      ${quadro("Arma", armaTxt, naMao ? `na mão: ${esc(naMao.nome)}${naMao.nivel !== "boa" ? ` (<span class="en-${naMao.nivel}">${{ fraca: "fraca", ineficaz: "não mata" }[naMao.nivel]}</span>)` : ""}` : "")}
    </div>
    ${vr ? `<div class="toc-vr"><div><b>Viagem rápida: ${esc(vr.nome)}</b><small>de lá, ~${vr.min_reais} min a pé até o ponto${vr.poupa_min ? ` · poupa ~${vr.poupa_min} min` : ""}</small></div>
      <button class="btn-papel verde" onclick="viajarTocaia(${vr.x}, ${vr.y}, ${vr.z || 0}, '${esc(vr.nome)}')">Viajar</button></div>` : ""}
    ${!sairJa && sairH != null ? `<div class="toc-dica">O bando só vem mais tarde: saia às <b>${esc(sairTx)}</b>${vr ? " (depois da viagem rápida)" : ""}. Se já estiver perto, dá para <button class="btn-papel" onclick="passarAteSair(${sairH})">passar o tempo até ${esc(sairTx)}</button></div>` : ""}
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
  return `<ul class="emb-equip">${linhas.join("") || "<li>A mochila já está pronta para esta tocaia.</li>"}</ul>
    ${montar ? `<button class="btn-papel" onclick="montarEmboscada('${esc(tag)}')">Arrumar a mochila para esta espécie</button>` : ""}`;
}
async function montarEmboscada(tag) {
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
  moAviso("Tocaia no mapa. Boa caçada!", "ok");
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
    L.circleMarker(toLL(e.zona), { radius: 14, color: "#7fb24a", weight: 3, fillOpacity: 0.25 }).bindTooltip(`Zona de ${esc(e.zona.tipo_nome || "")}`).addTo(grupoEmboscada);
    // (02/12: a trajetória do bando não aparece no mapa: o caçador não vê; o app só usa para planejar a rota)
    emboscadaAlvo = L.marker(toLL(e.espera), { icon: L.divIcon({ className: "mov", html: `<div class="emb-mk">🎯</div>`, iconSize: [26, 26], iconAnchor: [13, 13] }) })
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
