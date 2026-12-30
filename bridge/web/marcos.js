// 16/12 (lista de ideias de 16/12, itens 1, 3 e 4): Jornal da reserva, Coleção da caça grande e Linha do tempo.
// Dados de /api/jornal, /api/colecao e /api/linha_tempo (bridge/marcos.py). Tudo só leitura, nada vai para o jogo.

const mcNum = (v, casas = 1) => v == null ? "–" : String(Math.round(v * 10 ** casas) / 10 ** casas).replace(".", ",");
const mcData = ts => ts ? new Date(ts * 1000).toLocaleDateString("pt-BR") : "";

// ---------------------------------------------------------------- 1. Jornal da reserva
let jornalDados = null, jornalSel = 0;
async function renderJornalAba() {
  const el = $("cac-jornal");
  if (!el) return;
  el.innerHTML = `<p class="item-sub">Carregando…</p>`;
  try { jornalDados = await (await fetch("/api/jornal")).json(); } catch { jornalDados = null; }
  if (!jornalDados || !jornalDados.edicoes) { el.innerHTML = `<p class="vazio">O app não respondeu.</p>`; return; }
  jornalSel = 0;
  desenharJornal();
}
function jornalAbrir(i) { jornalSel = i; desenharJornal(); const a = document.querySelector(".jornal"); if (a && window.innerWidth < 800) a.scrollIntoView({ behavior: "smooth" }); }
function desenharJornal() {
  const el = $("cac-jornal"), d = jornalDados;
  if (!el || !d) return;
  const ed = d.edicoes;
  if (!ed.length) {
    el.innerHTML = `<section class="cac-bloco largo"><h3>Jornal da reserva</h3><p class="vazio">Cada dia do jogo em que você caça (ou em que a reserva muda: animais que chegam, veteranos que morrem de velho) vira uma edição aqui.</p></section>`;
    return;
  }
  const e = ed[Math.min(jornalSel, ed.length - 1)];
  const lista = ed.map((x, i) => `<button class="jn-item ${i === jornalSel ? "ativo" : ""}" onclick="jornalAbrir(${i})">
      <span class="jn-item-topo"><b>Dia ${diaR(x.dia, x.reserva)}</b> · ${esc(x.reserva_nome)}${x.ts ? ` · ${mcData(x.ts)}` : ""}</span><span class="jn-item-tit">${esc(x.manchete)}</span></button>`).join("");
  const foto = e.foto ? `<div class="jn-foto">${silCel(e.foto.tag, e.foto.grupo, "jn-sil")}</div>` : "";
  const secoes = e.secoes.map(s => `<section class="jn-secao"><h4>${esc(s.titulo)}</h4><ul>${s.itens.map(t => `<li>${esc(t)}</li>`).join("")}</ul>
      ${s.rodape ? `<p class="jn-rodape">${esc(s.rodape)}</p>` : ""}</section>`).join("");
  el.innerHTML = `<section class="cac-bloco largo jn-bloco">
      <div class="jn-grade">
        <nav class="jn-lista" aria-label="Edições">${lista}<p class="item-sub">${d.total} edições${d.total > ed.length ? ` (as ${ed.length} mais novas)` : ""}.</p></nav>
        <article class="jornal">
          <header class="jn-cab"><div class="jn-nome">Gazeta do ${esc(e.reserva_nome)}</div>
            <div class="jn-linha"><span>Edição nº ${e.numero}</span><span>Dia ${diaR(e.dia, e.reserva)} do jogo</span><span>${e.ts ? mcData(e.ts) : ""}</span></div></header>
          <div class="jn-topo">${foto}<div><h2 class="jn-manchete">${esc(e.manchete)}</h2>${e.sub ? `<p class="jn-sub">${esc(e.sub)}</p>` : ""}</div></div>
          <div class="jn-colunas">${secoes}</div>
          <p class="jn-pe">Montado pelo Painel do Caçador com os seus abates, o censo do save e o boletim da manhã.</p>
        </article>
      </div></section>`;
}

// ---------------------------------------------------------------- 3. Coleção da caça grande (Troféus › Coleção)
let colecaoDados = null, colecaoRes = "";
const COL_MED = ["bronze", "prata", "ouro", "platina"];
const COL_ABR = { bronze: "Br", prata: "Pr", ouro: "Ou", platina: "Pl" };
const colPonto = cor => `<i class="col-ponto m-${cor}"></i>`;              // sem o ícone do jogo: bolinha na cor da medalha
function colecaoFiltro(r) { colecaoRes = r; const el = $("cac-colecao"); if (el && colecaoDados) el.innerHTML = colecaoHtml(colecaoDados); }
function colecaoHtml(d) {
  colecaoDados = d;
  if (!d || !d.especies) return `<p class="vazio">O app não respondeu.</p>`;
  if (!d.especies.length) return `<p class="vazio">A coleção aparece depois que o app ler os dados do jogo (abra o jogo uma vez com o app aberto).</p>`;
  const reservas = [...new Set(d.especies.flatMap(e => e.reservas))].sort();
  const lst = d.especies.filter(e => !colecaoRes || e.reservas.includes(colecaoRes));
  const feitas = lst.reduce((s, e) => s + e.feitas, 0), total = lst.reduce((s, e) => s + e.total, 0);
  const celula = (e, sx, n) => {
    const k = `${sx}${n}`;
    if (!(k in e.celulas)) return `<td class="col-na" title="O jogo não dá esta medalha">–</td>`;
    const v = e.celulas[k], cor = COL_MED[n - 1];
    if (!v) return `<td class="col-falta" title="Falta: ${sx ? "fêmea" : "macho"} ${cor}"><i class="col-vazio"></i></td>`;
    const quando = v.antes_do_app ? "antes do app" : v.ts ? mcData(v.ts) : "";
    return `<td class="col-feita" title="${sx ? "Fêmea" : "Macho"} ${cor}${v.pts != null ? ` · ${mcNum(v.pts)} pts` : ""}${quando ? ` · ${quando}` : ""}">${imgMedalha(cor, colPonto(cor))}</td>`;
  };
  const cartao = e => {
    const pel = Object.values(e.pelagens);
    const pct = e.total ? Math.round(100 * e.feitas / e.total) : 0;
    return `<div class="col-card ${e.feitas === e.total && e.total ? "completa" : e.feitas ? "" : "zerada"}">
      <div class="col-cab">${silCel(e.tag, e.grupo)}<div class="col-nome"><b>${esc(e.nome)}</b><small>${esc(e.reservas.join(", "))}${e.predador ? " · predador" : ""}${e.abates ? ` · ${e.abates} abate${e.abates === 1 ? "" : "s"}` : ""}</small></div>
        <span class="col-conta"><strong>${e.feitas}</strong>/${e.total}</span></div>
      <div class="col-barra"><i style="width:${pct}%"></i></div>
      <table class="col-tab"><thead><tr><th></th>${COL_MED.map(m => `<th title="${m}"><span class="col-abr m-${m}">${COL_ABR[m]}</span></th>`).join("")}</tr></thead>
        <tbody><tr><th title="Macho">♂</th>${[1, 2, 3, 4].map(n => celula(e, 0, n)).join("")}</tr>
        <tr><th title="Fêmea">♀</th>${[1, 2, 3, 4].map(n => celula(e, 1, n)).join("")}</tr></tbody></table>
      ${pel.length ? `<div class="col-pel">${pel.map(p => `<span class="${p.feita ? "feita" : ""}" title="${p.feita ? "Já tem" + (p.ts ? " · " + mcData(p.ts) : "") : "Falta"}">${p.feita ? "✓ " : ""}${esc(p.nome)}</span>`).join("")}</div>` : ""}
    </div>`;
  };
  return `<p class="item-sub">Cada espécie de caça grande e predador das suas reservas: macho e fêmea em cada medalha do jogo, mais as pelagens raras que o jogo tem para ela.
      Conta os abates de antes do app (do save). A caça pequena tem o próprio álbum em Animais › Caça pequena.</p>
    ${seletorReserva(reservas, colecaoRes, "colecaoFiltro")}
    <div class="col-resumo"><span><strong>${feitas}</strong> de ${total}</span><span>faltam <strong>${total - feitas}</strong></span>
      <span><strong>${lst.filter(e => e.total && e.feitas === e.total).length}</strong> espécies completas</span>
      <span><strong>${lst.reduce((s, e) => s + Object.entries(e.celulas).filter(([k, v]) => k.endsWith("4") && v).length, 0)}</strong> platinas</span></div>
    <p class="col-legenda"><b>Legenda:</b> ${COL_MED.map(m => `<span class="col-leg-i">${imgMedalha(m, "")}<span class="col-abr m-${m}">${COL_ABR[m]}</span> ${m}</span>`).join(" ")}
      <span class="col-leg-i">♂ macho · ♀ fêmea</span> <span class="col-leg-i"><i class="col-vazio"></i> falta</span> <span class="col-leg-i">– o jogo não dá essa medalha</span></p>
    <div class="col-cards">${lst.map(cartao).join("")}</div>`;
}

// ---------------------------------------------------------------- 4. Linha do tempo da carreira
let linhaDados = null, linhaFiltro = "", linhaNovos = false;
const LINHA_TIPOS = {
  especie: ["Espécies"], medalha: ["Medalhas"], platina: ["Medalhas"], pelagem: ["Pelagens raras"],
  recorde: ["Recordes"], conta: ["Marcas"], inicio: ["Marcas"], reserva: ["Marcas"], antes: ["Marcas"],
  cao: ["Cães"], contrato: ["Contratos e missões"], urgente: ["Contratos e missões"], etica: ["Ética"],
  patente: ["Patente"],
};
// 16/12 (usuário): sempre os ícones oficiais do jogo (medalha, silhueta, foto do cão, ícones do mapa e dos agentes)
const LINHA_IC_MAPA = { antes: "DA_HuntHistory_MapIconData", conta: "DA_HuntHistory_MapIconData", inicio: "DA_Lodge_MapIconData",
  reserva: "DA_TravelPoint_MapIconData" };
function linhaIcone(m) {
  if (m.cao_img) return `<img class="lt-cao" src="/api/img/${esc(m.cao_img)}?p=1" alt="" onerror="this.remove()">`;   // o cão inteiro, recortado
  if ((m.tipo === "medalha" || m.tipo === "platina") && m.medalha) return imgMedalha(m.medalha, "");
  if (m.tag) return silCel(m.tag, m.grupo);                     // abate: a silhueta da espécie (do jogo)
  if (m.agente) return imgTag(m.agente, "");
  if (m.tipo === "urgente") return imgTag("Contract.Reward.TaxidermyDiscount", "");
  if (m.tipo === "etica") return imgMedalha("ouro", "", "Hunt");
  if (m.tipo === "patente") return imgTag("Currency.Experience", "");
  return LINHA_IC_MAPA[m.tipo] ? imgMapa(LINHA_IC_MAPA[m.tipo], "") : "";
}
async function renderLinhaAba() {
  const el = $("cac-linha");
  if (!el) return;
  el.innerHTML = `<p class="item-sub">Carregando…</p>`;
  try { linhaDados = await (await fetch("/api/linha_tempo")).json(); } catch { linhaDados = null; }
  desenharLinha();
}
function linhaFiltrar(f) { linhaFiltro = f; desenharLinha(); }
function linhaInverter() { linhaNovos = !linhaNovos; desenharLinha(); }
function desenharLinha() {
  const el = $("cac-linha"), d = linhaDados;
  if (!el) return;
  if (!d || !d.marcos) { el.innerHTML = `<p class="vazio">O app não respondeu.</p>`; return; }
  const grupos = [...new Set(d.marcos.map(m => (LINHA_TIPOS[m.tipo] || ["Outros"])[0]))];
  let lst = d.marcos.filter(m => !linhaFiltro || (LINHA_TIPOS[m.tipo] || ["Outros"])[0] === linhaFiltro);
  if (linhaNovos) lst = lst.slice().reverse();
  let dataAnt = null;
  const itens = lst.map(m => {
    const dia = m.ts ? mcData(m.ts) : "Começo da carreira";
    const cab = dia !== dataAnt ? `<li class="lt-data">${esc(dia)}</li>` : "";
    dataAnt = dia;
    const ic = linhaIcone(m);
    const hora = m.ts ? new Date(m.ts * 1000).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" }) : "";
    return `${cab}<li class="lt-marco lt-${esc(m.tipo)}"><span class="lt-ic">${ic}</span><div><b>${esc(m.titulo)}</b>${hora ? ` <small>${hora}</small>` : ""}
      ${m.texto ? `<p>${esc(m.texto)}</p>` : ""}</div></li>`;
  }).join("");
  el.innerHTML = `<section class="cac-bloco largo"><h3>Linha do tempo da carreira <small class="item-sub lt-total">${d.abates} abates no total</small></h3>
      <div class="lt-filtros"><div class="segmentos">${["", ...grupos].map(g => `<button class="${g === linhaFiltro ? "ativo" : ""}" onclick="linhaFiltrar('${esc(g)}')">${g ? esc(g) : "Tudo"}</button>`).join("")}</div>
        <button class="btn-papel" onclick="linhaInverter()">${linhaNovos ? "Do começo" : "Mais novos primeiro"}</button></div>
      ${lst.length ? `<ol class="linha-tempo">${itens}</ol>` : `<p class="vazio">Nada aqui ainda.</p>`}
      <p class="item-sub">Os abates de antes do app vêm do save, que não guarda a data: ficam juntos no começo. A patente nova passa a ser anotada a partir desta versão.</p></section>`;
}

// ---------------------------------------------------------------- lista das 13h, item 1: família (ficha do abate)
// A mãe vem do save (conferida). O "pai" do save é o líder do bando quando o bicho nasceu: o app só mostra quando
// é um macho adulto do bando (macho dominante); quando o líder era fêmea, não há pai gravado e não aparece nada.
async function famAbrir(reserva, id) {
  const el = document.getElementById("fam-" + id);
  if (!el) return;
  el.innerHTML = `<p class="item-sub">Carregando…</p>`;
  let f;
  try { f = await (await fetch(`/api/familia?reserva=${encodeURIComponent(reserva)}&id=${encodeURIComponent(id)}`)).json(); } catch { f = null; }
  if (!f || f.vazio) { el.innerHTML = `<p class="item-sub">O save não tem a família deste animal (abatido antes de o app ler o censo, ou caça pequena).</p>`; return; }
  const nomes = ["Mãe", "Avó", "Bisavó"];
  const lin = f.linha_mae.map((p, i) => `<li><span>${nomes[i]}</span><b>${esc(famTexto(p, "f"))}</b></li>`);
  if (f.pai) lin.push(`<li><span>Pai</span><b>${esc(famTexto(f.pai, "m"))}</b></li>`);
  for (const [k, nome] of FAM_GRUPOS) {
    const t = famContagem(f.contagem[k]);
    if (t) lin.push(`<li><span>${nome}</span><b>${esc(t)}</b></li>`);
  }
  el.innerHTML = `<h4>Família</h4>${lin.length ? `<ul class="fam-lista">${lin.join("")}</ul>
    <p class="item-sub">Lida do save do jogo. O pai é o macho dominante do bando quando o animal nasceu; só aparece quando o jogo gravou um macho.</p>` : `<p class="item-sub">Nenhum parente no save.</p>`}`;
}
