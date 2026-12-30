// 14/12 (usuário: "Quero: 1, 5, 6, 7, 11, 12" da lista da caça pequena): aba "Caça pequena".
// Colônias (tocas e codornas), Lagoas (patos), Caderno (seus abates de caça pequena), Álbum (espécies de cada reserva
// com o emblema do jogo) e Pelagens raras (as que o jogo tem para cada espécie pequena). Contratos do Earl só de caça
// pequena: botão no topo (POST /api/pedir_contrato_pequeno). Dados: GET /api/caca_pequena (cacapequena.py).
let pqAba = "colonias", pqDados = null, pqAssin = "", pqReserva = null, pqFiltro = "", pqTodas = false;

const pqHora = ts => ts ? new Date(ts * 1000).toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" }) : "";
const pqEmblema = (tag, cls = "pq-emb") => { const a = iconeTagJogo(tag); return a ? `<img class="${cls}" src="/api/img/${a}" alt="">` : ""; };
const pqMetros = m => m == null ? "" : m >= 1000 ? `${(m / 1000).toFixed(1).replace(".", ",")} km` : `${m} m`;

async function renderPequena(forcar) {
  const el = $("painel-pequena");
  if (!el) return;
  let t = "";
  try { t = await (await fetch("/api/caca_pequena" + (pqReserva ? `?reserva=${encodeURIComponent(pqReserva)}` : ""))).text(); } catch { return; }
  if (!forcar && t === pqAssin && el.innerHTML) return;
  pqAssin = t;
  try { pqDados = JSON.parse(t); } catch { return; }
  const abas = [["colonias", "Colônias"], ["lagoas", "Lagoas"], ["caderno", "Caderno"], ["album", "Álbum"], ["pelagens", "Pelagens raras"]];
  el.innerHTML = `<div class="pq">
    <header class="pag-topo"><h2>Caça pequena</h2>
      <p>Coelhos, lebres, cães-da-pradaria e aves${pqDados.reserva ? ` · ${esc(NOME_RESERVA(pqDados.reserva))}` : ""}.</p>
      <div class="cac-abas" role="tablist">${abas.map(([k, n]) => `<button class="${pqAba === k ? "ativo" : ""}" onclick="pqTrocar('${k}')">${n}</button>`).join("")}</div>
      <div class="pq-earl">${imgMapa("DA_ContractZone_NavigationData", "🚩")} <button class="btn-papel" onclick="pqContrato()">Pedir ao Earl um contrato de caça pequena</button><span id="pq-earl-msg" class="item-sub"></span></div>
    </header>
    <div class="pq-corpo">${({ colonias: pqColonias, lagoas: pqLagoas, caderno: pqCaderno, album: pqAlbum, pelagens: pqPelagens })[pqAba]()}</div></div>`;
}
function pqTrocar(a) { pqAba = a; renderPequena(true); }

async function pqContrato() {
  const m = $("pq-earl-msg");
  if (m) m.textContent = "pedindo…";
  let r;
  try { r = await post("/api/pedir_contrato_pequeno", {}); } catch { r = { ok: false, erro: "Sem resposta do app." }; }
  if (m) m.textContent = r.ok ? `Na mesa do Earl: "${r.titulo}". ${r.descricao}` : r.erro;
  if (r.ok && typeof moAviso === "function") moAviso(`Contrato novo na mesa do Earl: ${r.titulo}`, "ok");
}

// viagem até ~150 m da colônia, do lado de onde você está (perto demais espanta os bichos)
async function pqIr(x, y) {
  const eu = ultimoEstado?.estado?.pos;
  let px = x, py = y;
  if (eu) {
    const dx = eu.x - x, dy = eu.y - y, n = Math.hypot(dx, dy) || 1;
    if (n > 15000) { px = x + dx / n * 15000; py = y + dy / n * 15000; }
  }
  let r;
  try { r = await post("/api/ir", { x: px, y: py }); } catch { r = { ok: false, erro: "Sem resposta do app." }; }
  if (typeof moAviso === "function") moAviso(r.ok ? "Viajando para perto (uns 150 m)." : (r.erro || "Não deu para viajar."), r.ok ? "ok" : "erro");
}

function pqCabLinha(o) {
  const ult = o.ultima_ts ? `última passagem ${pqHora(o.ultima_ts)}${o.ultima_dia ? ` (dia ${diaR(o.ultima_dia, o.reserva)})` : ""}` : "você ainda não passou aqui";
  const conh = o.conhecidos ? `${o.conhecidos} bicho${o.conhecidos > 1 ? "s" : ""} reconhecido${o.conhecidos > 1 ? "s" : ""} (${o.machos_vistos} ♂ · ${o.femeas_vistas} ♀)${o.voltaram ? `, ${o.voltaram} já voltaram` : ""}` : "nenhum bicho reconhecido ainda";
  return `<div class="pq-lin"><span>${ult}</span><span>${conh}</span><span>${o.abates ? `${o.abates} abatido${o.abates > 1 ? "s" : ""} aqui` : "nenhum abate aqui"}</span></div>`;
}
function pqAcoes(o) {
  return `<div class="pq-acoes"><button class="btn-papel" onclick='verNoMapa(${JSON.stringify({ x: o.x, y: o.y, z: 0 })})'>Ver no mapa</button>
    ${pqDados.reserva && o.dist_m != null ? `<button class="btn-papel verde" onclick="pqIr(${o.x}, ${o.y})">Viajar para perto</button>` : ""}</div>`;
}

function pqFiltrar(v) { pqFiltro = v; pqTodas = false; renderPequena(true); }
function pqColonias() {
  const tudo = pqDados.colonias || [];
  if (!tudo.length) return `<p class="item-sub">Ainda não há colônias desta reserva no app. O jogo só mostra as tocas perto de você: elas aparecem aqui conforme você anda pela reserva (com o jogo aberto).</p>`;
  const esp = [...new Map(tudo.map(c => [c.especie, c.especie_nome])).entries()];
  const filtradas = pqFiltro ? tudo.filter(c => c.especie === pqFiltro) : tudo;
  const l = pqTodas ? filtradas : filtradas.slice(0, 24);
  return `<div class="hist-filtros"><select onchange="pqFiltrar(this.value)"><option value="">Todas as espécies (${tudo.length})</option>
      ${esp.map(([t, n]) => `<option value="${esc(t)}" ${t === pqFiltro ? "selected" : ""}>${esc(n || t)} (${tudo.filter(c => c.especie === t).length})</option>`).join("")}</select>
      <span class="item-sub">${pqDados.reserva && tudo[0].dist_m != null ? "da mais perto para a mais longe" : ""}</span></div>
    <p class="item-sub">Cada toca é um buraco: o cão faz o bicho sair dela. Na hora de comer eles ficam a 2–15 m das tocas. Aves (codorna, faisão, peru): os pontos onde o jogo põe o grupo.</p>
    <div class="pq-lista">${l.map(c => `<article class="pq-card">
      <div class="pq-cab">${pqEmblema(c.especie) || `<span class="pq-sil">${silhueta(c.grupo_ic, c.especie)}</span>`}
        <div><b>${esc(c.especie_nome || "")}</b><small>${c.lugar ? `perto de ${esc(c.lugar)}` : "grupo " + esc(c.grupo)}${c.dist_m != null ? ` · ${pqMetros(c.dist_m)}` : ""}</small></div>
        <span class="pq-tag">${c.tipo === "toca" ? `${c.tocas} toca${c.tocas > 1 ? "s" : ""}` : c.pontos > 1 ? `${c.pontos} pontos das aves` : "ponto das aves"}</span></div>
      <div class="pq-lin"><span>Come ${esc(c.horario.comer || "–")}</span>${c.horario.comendo_agora === true ? `<span class="pq-agora">comendo agora</span>` : c.horario.comendo_agora === false ? `<span>fora da hora de comer</span>` : ""}</div>
      ${pqCabLinha(c)}${pqAcoes(c)}</article>`).join("")}</div>
    ${filtradas.length > l.length ? `<p><button class="btn-papel" onclick="pqTodas=true;renderPequena(true)">Mostrar todas (${filtradas.length})</button></p>` : ""}`;
}

function pqLagoas() {
  const l = pqDados.lagoas || [];
  if (!l.length) return `<p class="item-sub">Ainda não há lagoas com pato desta reserva no app. Elas aparecem conforme você anda perto delas com o jogo aberto.</p>`;
  return `<p class="item-sub">${l.length} lagoas com pato. Pato não deixa rastro: procure pelo lugar e pela hora.</p>
    <div class="pq-lista">${l.map(g => `<article class="pq-card">
      <div class="pq-cab">${pqEmblema((g.especies[0] || {}).especie) || ""}
        <div><b>${g.lugar ? `Lagoa perto de ${esc(g.lugar)}` : "Lagoa"}</b><small>${g.zonas} ponto${g.zonas > 1 ? "s" : ""} de pato${g.dist_m != null ? ` · ${pqMetros(g.dist_m)}` : ""}</small></div></div>
      ${g.especies.map(e => `<div class="pq-lin"><span>${pqEmblema(e.especie, "pq-emb-p")}<b>${esc(e.especie_nome || "")}</b></span><span>come ${esc(e.horario.comer || "–")}</span>${e.horario.comendo_agora ? `<span class="pq-agora">comendo agora</span>` : ""}</div>`).join("")}
      ${pqCabLinha(g)}${pqAcoes(g)}</article>`).join("")}</div>`;
}

function pqCaderno() {
  const c = pqDados.caderno || {};
  if (!c.total) return `<p class="item-sub">Nenhum abate de caça pequena ainda.</p>`;
  const lista = (l, u = "") => (l || []).map(([n, k]) => `${esc(n)} (${k}${u})`).join(", ") || "–";
  return `<p class="item-sub">${c.total} abates de caça pequena.</p>
    <div class="pq-lista">${c.especies.map(e => `<article class="pq-card">
      <div class="pq-cab">${pqEmblema(e.especie) || `<span class="pq-sil">${silhueta(e.grupo_ic, e.especie)}</span>`}
        <div><b>${esc(e.especie_nome || "")}</b><small>${e.n} abate${e.n > 1 ? "s" : ""} · ${e.machos} ♂ · ${e.femeas} ♀ · ${Object.entries(e.reservas).map(([r, n]) => `${esc(NOME_RESERVA(r))} ${n}`).join(", ")}</small></div></div>
      <div class="ficha-lin"><span>Armas</span><b>${lista(e.armas)}</b></div>
      <div class="ficha-lin"><span>Munição</span><b>${lista(e.municoes)}</b></div>
      <div class="ficha-lin"><span>Distância</span><b>${e.dist_media_m != null ? `média ${e.dist_media_m} m · mais longe ${e.mais_longe_m} m` : "–"}</b></div>
      <div class="ficha-lin"><span>Um tiro só</span><b>${e.um_tiro} de ${e.n}</b></div>
      ${e.maior_peso ? `<div class="ficha-lin"><span>Mais pesado</span><b><a href="#" onclick="pqAbate(${e.maior_peso.id}, ${e.maior_peso.ts});return false">${String(e.maior_peso.kg).replace(".", ",")} kg</a></b></div>` : ""}
      ${e.melhor_pontos ? `<div class="ficha-lin"><span>Maior troféu</span><b><a href="#" onclick="pqAbate(${e.melhor_pontos.id}, ${e.melhor_pontos.ts});return false">${String(e.melhor_pontos.pts).replace(".", ",")} pts</a></b></div>` : ""}
    </article>`).join("")}</div>
    <h3>Últimos abates</h3>
    <div class="pq-recentes">${c.recentes.map(a => `<button class="pq-rec" onclick="pqAbate(${a.id}, ${a.ts})">${pqEmblema(a.especie, "pq-emb-p")}<b>${esc(a.especie_nome || "")}</b>
      <small>${esc(a.sexo_nome || "")}${a.dia != null ? ` · dia ${diaR(a.dia, a.reserva)}` : ""}${a.dist_m != null ? ` · ${a.dist_m} m` : ""}${a.peso_kg != null ? ` · ${String(a.peso_kg).replace(".", ",")} kg` : ""}${a.arma ? ` · ${esc(a.arma)}` : ""}</small></button>`).join("")}</div>`;
}
// abre a ficha do abate (Caçadas › Histórico)
function pqAbate(id, ts) {
  irPara("cacadas"); cacAba("historico");
  setTimeout(() => { try { abrirFichaAbate(id, ts); } catch (e) {} }, 600);
}

function pqAlbum() {
  const l = pqDados.album || [];
  if (!l.length) return `<p class="item-sub">O app ainda não leu as espécies do jogo.</p>`;
  return l.map(r => `<h3>${esc(NOME_RESERVA(r.reserva))} <small class="item-sub">${r.feitas} de ${r.total} espécies</small></h3>
    <div class="pq-album">${r.especies.map(e => `<div class="pq-alb ${e.abates ? "feita" : "falta"}" title="${esc(e.especie_nome || "")}">
      ${pqEmblema(e.tag, "pq-emb-g") || `<span class="pq-sil">${silhueta(e.grupo_ic, e.tag)}</span>`}
      <b>${esc(e.especie_nome || "")}</b>
      <small>${e.abates ? `${e.abates} abate${e.abates > 1 ? "s" : ""} · ${e.machos} ♂ · ${e.femeas} ♀` : "falta"}</small>
      ${e.pelagens.length ? `<small>${e.pelagens.map(p => `<span class="pq-pel ${p.abatida ? "abatida" : p.vista ? "vista" : ""}">${esc(p.nome)}</span>`).join("")}</small>` : ""}
    </div>`).join("")}</div>`).join("");
}

function pqPelagens() {
  const l = (pqDados.album || []).flatMap(r => r.especies.map(e => Object.assign({ reserva: r.reserva }, e)));
  const vistos = new Set();
  const esps = l.filter(e => !vistos.has(e.tag) && vistos.add(e.tag));
  const com = esps.filter(e => e.pelagens.length), sem = esps.filter(e => !e.pelagens.length && e.pelagens_lidas);
  const naoLidas = esps.filter(e => !e.pelagens_lidas);
  const faixa = f => ({ jovem: "jovem", adulto: "adulto", maduro: "maduro" })[f] || f;
  const quem = p => {
    const todos = l => l.length >= 3;
    if (todos(p.macho) && todos(p.femea)) return "machos e fêmeas de todas as idades";
    const s = (l, n) => l.length ? (todos(l) ? `${n} de todas as idades` : `${n} (${l.map(faixa).join(", ")})`) : `sem ${n}`;
    return `${s(p.macho, "machos")} · ${s(p.femea, "fêmeas")}`;
  };
  return `<p class="item-sub">As pelagens raras que o próprio jogo tem para cada espécie pequena (lidas do jogo). Verde: você já abateu; amarelo: o app já viu uma.</p>
    <div class="pq-lista">${com.map(e => `<article class="pq-card">
      <div class="pq-cab">${pqEmblema(e.tag) || ""}<div><b>${esc(e.especie_nome || "")}</b><small>${esc(NOME_RESERVA(e.reserva))}</small></div></div>
      ${e.pelagens.map(p => `<div class="pq-lin"><span class="pq-pel ${p.abatida ? "abatida" : p.vista ? "vista" : ""}">${esc(p.nome)}</span>
        <span>${quem(p)}</span>
        <span>${p.abatida ? `${p.abatida} abatida${p.abatida > 1 ? "s" : ""}` : p.vista ? "já vista" : "ainda não vista"}</span></div>`).join("")}</article>`).join("")}</div>
    ${sem.length ? `<p class="item-sub">Sem pelagem rara no jogo: ${sem.map(e => esc(e.especie_nome || "")).join(", ")}.</p>` : ""}
    ${naoLidas.length ? `<p class="item-sub">Ainda não lidas do jogo: ${naoLidas.map(e => esc(e.especie_nome || "")).join(", ")}.</p>` : ""}`;
}

setInterval(() => { if (!document.hidden && abaAtual === "pequena") renderPequena(); }, 15000);
