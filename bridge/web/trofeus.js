// 05/12 (pedido do usuário): aba "Troféus" — só os avistamentos de possíveis troféus.
// Cada um aparece no mapa (camada "Troféus vistos") no último lugar onde foi visto, com os dados do animal,
// e tem o botão para viajar ao ponto de viagem rápida mais perto da zona onde ele estava.
// Carregado depois do app.js (usa mapa, toLL, post, moAviso, silhueta, esc, pct, fmt, metros, horaTexto, irPara).
const grupoTrofeus = L.layerGroup().addTo(mapa);
const marcTrofeus = {};
let trofeusDados = null, trofeusAssin = "", trofeusFiltro = "todos";

const nivelTrofeu = { forte: "Troféu provável", promessa: "Promessa" };
function trofeuIdade(a) {
  return a.idade_classe ? `${a.idade_classe}${a.idade_dias ? ` (${idadeAnos(a.idade_dias)})` : ""}` : (a.idade_dias ? idadeAnos(a.idade_dias) : "idade ?");
}
function trofeuMedalha(a) {
  if (a.pontos_est == null) return "–";
  return `~${fmt(a.pontos_est)} pts${a.medalha_est ? ` · ${a.medalha_est === "diamante" ? "platina" : a.medalha_est}` : ""}${a.pontos_ouro && a.medalha_est !== "ouro" && a.medalha_est !== "platina" && a.medalha_est !== "diamante" ? ` (ouro a partir de ${fmt(a.pontos_ouro)})` : ""}`;
}
function trofeuVisto(a) {
  return `dia ${diaR(a.dia, a.reserva) ?? "?"}${a.hora != null ? ` às ${horaTexto(a.hora)}` : ""}`;
}
function trofeuViagemHtml(a, aqui) {
  if (!aqui) return `<p class="item-sub">Entre nesta reserva no jogo para viajar até lá.</p>`;
  if (!a.viagem) return `<p class="item-sub">Nenhum ponto de viagem rápida descoberto nesta reserva ainda.</p>`;
  const v = a.viagem;
  return `<button class="btn-papel verde" onclick="viajarTrofeu('${esc(String(a.id))}')" title="Viagem rápida até o ponto mais perto da zona onde o animal foi visto">${imgMapa("DA_TravelPoint_MapIconData", "🚶")} Viajar para ${esc(v.nome)}</button>
    <small class="tv-viagem">${metros(v.metros)} da ${a.zona ? "zona" : "posição"}${v.ate_avistamento_m != null && a.zona ? ` · ${metros(v.ate_avistamento_m)} de onde foi visto` : ""}</small>`;
}
// 06/12 (usuário): o mapa mostra só onde você o viu; por trás, o app acompanha o troféu pela simulação do jogo
function trofeuSimHtml(a) {
  const s = a.sim;
  if (!s) return "";
  if (s.estado === "sumiu") return `<p class="tv-sim ruim">Sumiu da simulação do jogo: provavelmente morreu (predador ou natural).</p>`;
  const t = s.tocaia;
  return `<p class="tv-sim">Vivo · acompanhado pela simulação do jogo${t ? (t.indo ? ` · indo para uma zona de ${esc((t.tipo_nome || "").toLowerCase())}` : ` · numa zona de ${esc((t.tipo_nome || "").toLowerCase())}`) : ""}</p>
    ${t ? `<button class="btn-papel" onclick="verTocaiaMissao('${esc(a.especie)}', ${t.x}, ${t.y})" title="Planeja a espreita na zona para onde ele vai (ou onde está), sem mostrar onde ele está">${imgMapa("DA_DeployableBlind_MapIconData", "🎯")} Espreita para ele</button>` : ""}`;
}
function trofeuFichaHtml(a, aqui) {
  const lin = (r, v) => v ? `<div class="ficha-lin"><span>${r}</span><b>${v}</b></div>` : "";
  return `<div class="tv-ficha">
    <div class="tv-cab">${silhueta(a.grupo, a.especie)}<div><small>${esc(nivelTrofeu[a.nivel] || "")}</small>
      <b>${esc(a.especie_nome || a.grupo_nome)}${a.lendario ? " " + SELO_RARA : ""}</b><span>${esc(a.sexo_nome)} · ${esc(trofeuIdade(a))}</span></div></div>
    ${lin("Genética", pct(a.genetica))}${lin("Potencial genético", pct(a.potencial))}${lin("Pelagem", esc(pelagemTexto(a.lendario)))}
    ${lin("Troféu estimado", esc(trofeuMedalha(a)))}
    ${a.posicao ? lin("Na reserva", `${a.posicao}º de ${a.de} machos`) : ""}
    ${lin("Visto por último", esc(trofeuVisto(a)))}
    ${a.vezes > 1 ? lin("Marcado", `${a.vezes}× desde o dia ${diaR(a.primeiro_dia, a.reserva)}`) : ""}
    ${a.zona ? lin("Zona", `${esc(a.zona.tipo_nome || "zona")}${a.zona.descoberta ? "" : " (não descoberta)"} · ${metros(a.zona.dist_m)}`) : lin("Zona", "nenhuma da espécie por perto")}
    ${a.distancia_m != null ? lin("De você", metros(a.distancia_m)) : ""}
    ${trofeuSimHtml(a)}
    <ul class="tv-motivos">${(a.motivos || []).map(m => `<li>${esc(m)}</li>`).join("")}</ul>
    <div class="tv-acoes">${trofeuViagemHtml(a, aqui)}</div></div>`;
}

function desenharTrofeusMapa(d) {
  const vistos = new Set();
  const lista = d && d.aqui ? d.itens : [];          // fora da reserva o mapa é outro: não desenha
  for (const a of lista) {
    if (!a.pos) continue;
    const id = String(a.id);
    vistos.add(id);
    const icone = L.divIcon({ className: "", html: `<div class="mk-trofeu ${a.nivel}">${silhueta(a.grupo, a.especie)}<b>${imgMapa("DA_HuntHistory_MapIconData", "🏆", "img-jogo")}</b></div>`, iconSize: [30, 30], iconAnchor: [15, 15] });
    let m = marcTrofeus[id];
    if (!m) {
      m = L.marker(toLL(a.pos), { icon: icone, zIndexOffset: 700, riseOnHover: true });
      m.bindPopup("", { maxWidth: 300, minWidth: 240, autoPanPaddingTopLeft: [20, 130], autoPanPaddingBottomRight: [20, 110] });
      m.on("popupopen", () => { const c = m.getPopup().getElement(); if (c) { L.DomEvent.disableClickPropagation(c); L.DomEvent.disableScrollPropagation(c); } });
      grupoTrofeus.addLayer(m);
      marcTrofeus[id] = m;
    } else {
      m.setLatLng(toLL(a.pos));
      m.setIcon(icone);
    }
    m.setPopupContent(trofeuFichaHtml(a, d.aqui));
  }
  for (const id of Object.keys(marcTrofeus)) {
    if (!vistos.has(id)) { grupoTrofeus.removeLayer(marcTrofeus[id]); delete marcTrofeus[id]; }
  }
}

async function carregarTrofeus(forcar) {
  let d;
  try { d = await (await fetch("/api/trofeus_vistos")).json(); } catch { return; }
  if (!d || !d.ok) return;
  const assin = JSON.stringify(d);
  if (!forcar && assin === trofeusAssin) return;
  trofeusAssin = assin;
  trofeusDados = d;
  desenharTrofeusMapa(d);
  if (abaAtual === "trofeus") renderTrofeus();
}

function renderTrofeus() {
  const p = $("painel-trofeus");
  if (!p) return;
  const d = trofeusDados;
  if (!d) { p.innerHTML = `<header class="pag-topo"><h2>Troféus vistos</h2><p>Carregando…</p></header>`; return; }
  const todos = d.itens || [];
  const itens = trofeusFiltro === "todos" ? todos : todos.filter(a => a.nivel === trofeusFiltro);
  const n = k => todos.filter(a => a.nivel === k).length;
  const filtros = [["todos", `Todos (${todos.length})`], ["forte", `Troféu provável (${n("forte")})`], ["promessa", `Promessas (${n("promessa")})`]]
    .map(([k, t]) => `<button class="${trofeusFiltro === k ? "ativo" : ""}" onclick="trofeusFiltro='${k}';renderTrofeus()">${t}</button>`).join("");
  const cards = itens.map(a => `<div class="tv-card ${a.nivel}">
      ${trofeuFichaHtml(a, d.aqui)}
      ${d.aqui && a.pos ? `<button class="btn-papel" onclick="verTrofeu('${esc(String(a.id))}')">${imgMapa("DA_QuickWaypoint_MapIconData", "🗺")} Ver no mapa</button>` : ""}</div>`).join("");
  const rolagem = p.scrollTop;
  p.innerHTML = `<header class="pag-topo"><h2>Troféus vistos · ${esc(NOME_RESERVA(d.reserva))}</h2>
      <p>Os possíveis troféus que você marcou no binóculo, no último lugar onde foram vistos. "Ver no mapa" mostra onde foi; Viajar leva ao ponto de viagem rápida mais perto da zona onde ele estava.</p>
      <details class="tv-como"><summary>Como a lista é feita</summary><p class="item-sub">Entra quem tem pelagem rara, genética que dá ouro ou mais, é um dos 3 melhores machos da reserva pelo censo, ou é promessa (potencial genético de 75% para cima).
      Em cervos, carneiros, antílopes e bisões só os machos. Quem você já abateu ou que morreu sai da lista.
      A medalha é estimativa (genética × pontos máximos da espécie), não a do jogo.${d.censo ? "" : " O censo do save ainda não foi lido: a posição na reserva aparece quando ler."}</p></details>
      <div class="cac-abas tv-filtros">${filtros}</div></header>
    ${!d.aqui && todos.length ? `<p class="item-sub">Você não está nesta reserva agora: o mapa e a viagem voltam quando entrar nela.</p>` : ""}
    ${cards ? `<div class="tv-grade">${cards}</div>` : `<p class="item-sub">Nenhum possível troféu avistado ${trofeusFiltro === "todos" ? "nesta reserva ainda. Marque os animais no binóculo" : "neste filtro"}.</p>`}`;
  p.scrollTop = rolagem;
}

function verTrofeu(id) {
  const m = marcTrofeus[id];
  if (!m) return;
  if (!mapa.hasLayer(grupoTrofeus)) { grupoTrofeus.addTo(mapa); const f = $("f-trofeus"); if (f) f.checked = true; }
  irPara("mapa");
  setTimeout(() => {
    marcarSeguindo(false);
    const z = Math.max(mapa.getZoom(), 1), tam = mapa.getSize();
    // o ícone fica embaixo e a ficha (alta) cabe acima dele, abaixo dos botões do mapa
    const centro = mapa.unproject(mapa.project(m.getLatLng(), z).subtract([0, tam.y * 0.3]), z);
    mapa.setView(centro, z, { animate: false });
    m.openPopup();
  }, 150);
}

async function viajarTrofeu(id) {
  const a = (trofeusDados?.itens || []).find(x => String(x.id) === String(id));
  if (!a || !a.viagem) return;
  let r;
  try { r = await post("/api/ir", { x: a.viagem.x, y: a.viagem.y, z: a.viagem.z || 0 }); } catch { r = { ok: false, erro: "Sem resposta do app." }; }
  mapa.closePopup();
  if (!r.ok) return moAviso(r.erro || "Não deu para viajar.", "erro");
  moAviso(`Viajando até ${a.viagem.nome}…`, "ok");
  if (typeof marcarSeguindo === "function") marcarSeguindo(true);
}

$("f-trofeus").onchange = (e) => e.target.checked ? grupoTrofeus.addTo(mapa) : mapa.removeLayer(grupoTrofeus);
carregarTrofeus();
// 06/12 23h46: só com a aba Troféus aberta ou a camada no mapa ligada
setInterval(() => { if (!document.hidden && (abaAtual === "trofeus" || ($("f-trofeus") || {}).checked)) carregarTrofeus(); }, 15000);
