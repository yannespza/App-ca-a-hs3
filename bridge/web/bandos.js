// 06/12 (usuário: "um mod mostra onde os bandos estão no mapa; seria mais um botão no mapa"): camada Bandos.
// Um ícone por bando no centro do território dele (as zonas do bando), como o ícone de bando do mapa do jogo.
// Número = tamanho do bando pelo censo do save (quando o app já aprendeu qual é o bando). Perto de você (~800 m),
// o ícone vai para onde o bando está agora, com um tracejado até o centro do território.
// 06/12 (usuário: "o jogo guarda esses bandos em tempo real"): com o jogo aberto, o app lê a simulação dos bichos
// na memória do jogo (só leitura) e TODOS os bandos da reserva ficam ao vivo (borda verde clara).
// 08/12 21h23 (usuário: "fala de um bando de 10 carneiros, mas só tem uma fêmea"): o bando do jogo se espalha em
// grupos longe um do outro. O ícone fica no maior grupo, com o número de bichos ali; cada outro grupo ganha um ícone
// menor com o número dele.
const grupoBandos = L.layerGroup();
const partesBandos = L.layerGroup().addTo(grupoBandos);
const marcBandos = {};
let bandosDados = null, bandosTimer = null, bandosFiltro = "grandes";

function bandoFichaHtml(b) {
  const lin = (r, v) => `<p class="bd-lin"><span>${r}</span> ${v}</p>`;
  const tam = b.tamanho
    ? `${b.tamanho} animais <small>(${b.machos} machos, ${b.femeas} fêmeas${b.pot_max && !(b.vivo && b.vivo.melhor_visto) ? ` · melhor potencial ${Math.round(b.pot_max * 100)}%` : ""})</small>`
    : `<small>ainda não aprendido</small>`;
  const est = (bandosDados || {}).memoria || "";
  const vivo = !b.vivo
    ? (est === "desligado" ? "longe de você (ao vivo na reserva toda está desligado em Ajustes › No jogo)"
      : est === "procurando" ? "procurando a simulação dos bichos no jogo (até 1 min)…"
      : "longe de você: a simulação do jogo não tem este bando agora")
    : b.vivo.fonte === "memoria"
      ? `${b.vivo.n} ${b.vivo.n > 1 ? "bichos" : "bicho"} na simulação do jogo · ${metros(b.vivo.longe_centro_m)} do centro${b.vivo.estimado ? " <small>(bando ainda não aprendido: ligado pelo território)</small>" : ""}`
      : `${b.vivo.n} à vista${b.vivo.alerta ? `, ${b.vivo.alerta} em alerta` : ""} · ${metros(b.vivo.longe_centro_m)} do centro`;
  // 30/12: o melhor do bando pode estar longe do grupo do ícone: diz o melhor deste grupo e onde está o melhor do bando
  const pc = v => Math.round(v * 100) + "%", sx = m => (m.sexo === 0 ? "macho" : m.sexo === 1 ? "fêmea" : "animal");
  const mv = (b.vivo || {}).melhor_visto, mg = (b.vivo || {}).melhor, sumido = mv && b.pot_max > mv.pot + .005;
  const pot = !mv ? "" : (mg ? lin("Neste grupo", `melhor potencial <b>${pc(mg.pot)}</b> (${sx(mg)})`) : "")
    + (mv.junto ? "" : lin("Melhor à parte", `<b>${pc(mv.pot)}</b> (${sx(mv)}), separado do grupo${mv.dist_m != null ? `, a ${metros(mv.dist_m)} de você` : ""}`))
    + (sumido ? lin("Melhor do bando", `<b>${pc(b.pot_max)}</b> <small>o jogo não mostra onde ele está agora</small>`) : "");
  const partes = (b.vivo && b.vivo.partes) || [];
  const separados = partes.length
    ? lin("Separados", partes.map(p => `${p.n} a ${metros(p.dist_m)}${p.melhor ? ` (até ${pc(p.melhor.pot)})` : ""}`).join(" · ") + " <small>(do grupo maior)</small>") : "";
  return `<div class="bd-ficha"><h4>${silhueta(b.grupo, b.especie)} ${esc(b.nome || "Bando")}</h4>
    ${lin("Tamanho", tam)}
    ${lin("Território", `${b.zonas} zona${b.zonas > 1 ? "s" : ""}${b.descobertas ? ` · ${b.descobertas} descoberta${b.descobertas > 1 ? "s" : ""}` : " · nenhuma descoberta"}`)}
    ${lin("Agora", vivo)}
    ${pot}
    ${separados}
    ${b.dist_m != null ? lin("De você", metros(b.dist_m)) : ""}
    <div class="tv-acoes"><button class="btn-papel verde" onclick='levarAZona(${JSON.stringify(b.vivo ? { x: b.vivo.x, y: b.vivo.y } : { x: b.x, y: b.y })}, ${JSON.stringify("Bando de " + (b.nome || ""))})'>Levar até lá (rota)</button>
      ${mv && !mv.junto ? `<button class="btn-papel" onclick='levarAZona(${JSON.stringify({ x: mv.x, y: mv.y })}, ${JSON.stringify("Melhor do bando de " + (b.nome || ""))})'>Levar até o melhor</button>` : ""}</div>
    ${b.aprendido ? "" : `<p class="item-sub">O tamanho aparece quando o app vê um bicho do bando parado numa zona dele (com o jogo aberto, pela simulação, em poucos minutos).</p>`}</div>`;
}

function bandoPassaFiltro(b) {
  if (bandosFiltro === "todos") return true;
  if (bandosFiltro === "grandes") return b.grande;
  return b.especie === bandosFiltro;
}

function desenharBandos() {
  const d = bandosDados;
  const vistos = new Set();
  partesBandos.clearLayers();
  for (const b of (d && d.bandos) || []) {
    if (!bandoPassaFiltro(b)) continue;
    vistos.add(b.id);
    const pos = b.vivo || b;
    const mem = b.vivo && b.vivo.fonte === "memoria";
    const cls = `mk-bando ${b.descobertas ? "" : "nd"} ${b.vivo ? "vivo" : ""} ${mem ? "mem" : ""}`;
    const num = b.vivo ? b.vivo.n : b.tamanho;
    const icone = L.divIcon({ className: "", html: `<div class="${cls}">${silhueta(b.grupo, b.especie)}${num ? `<b>${num}</b>` : ""}</div>`,
      iconSize: [28, 28], iconAnchor: [14, 14] });
    for (const p of (b.vivo && b.vivo.partes) || []) {
      const ip = L.divIcon({ className: "", html: `<div class="${cls} parte">${silhueta(b.grupo, b.especie)}<b>${p.n}</b></div>`,
        iconSize: [20, 20], iconAnchor: [10, 10] });
      partesBandos.addLayer(marcadorMapa(toLL(p), { icon: ip, zIndexOffset: 600, interactive: false }));
    }
    let m = marcBandos[b.id];
    if (!m) {
      m = { mk: marcadorMapa(toLL(pos), { icon: icone, zIndexOffset: b.vivo ? 650 : 300, riseOnHover: true }), linha: null };
      m.mk.bindPopup("", { maxWidth: 300, minWidth: 230, autoPanPaddingTopLeft: [20, 130], autoPanPaddingBottomRight: [20, 110] });
      m.mk.on("popupopen", () => { const c = m.mk.getPopup().getElement(); if (c) { L.DomEvent.disableClickPropagation(c); L.DomEvent.disableScrollPropagation(c); } });
      grupoBandos.addLayer(m.mk);
      marcBandos[b.id] = m;
    } else {
      m.mk.setLatLng(toLL(pos));
      m.mk.setIcon(icone);
      m.mk.setZIndexOffset(b.vivo ? 650 : 300);
    }
    m.mk.setPopupContent(bandoFichaHtml(b));
    if (b.vivo && !mem && b.vivo.longe_centro_m > 40) {      // tracejado só perto de você (a reserva toda viraria um emaranhado)
      const pts = [toLL(b.vivo), toLL(b)];
      if (m.linha) m.linha.setLatLngs(pts);
      else { m.linha = L.polyline(pts, { color: "#f3e6c4", weight: 1.5, opacity: .7, dashArray: "4 5", interactive: false }); grupoBandos.addLayer(m.linha); }
    } else if (m.linha) { grupoBandos.removeLayer(m.linha); m.linha = null; }
  }
  for (const id of Object.keys(marcBandos)) {
    if (!vistos.has(id)) {
      grupoBandos.removeLayer(marcBandos[id].mk);
      if (marcBandos[id].linha) grupoBandos.removeLayer(marcBandos[id].linha);
      delete marcBandos[id];
    }
  }
}

function preencherFiltroBandos() {
  const sel = $("bd-filtro");
  if (!sel || !bandosDados) return;
  const esp = bandosDados.especies || [];
  const grandes = esp.filter(e => e.grande).reduce((t, e) => t + e.bandos, 0);
  const total = esp.reduce((t, e) => t + e.bandos, 0);
  const opc = [`<option value="grandes">Caça grande e predadores (${grandes})</option>`, `<option value="todos">Todas as espécies (${total})</option>`]
    .concat(esp.map(e => `<option value="${esc(e.especie)}">${esc(e.nome || e.especie)} (${e.bandos}${e.aprendidos ? ` · ${e.animais} animais` : ""})</option>`));
  const atual = bandosFiltro;
  sel.innerHTML = opc.join("");
  sel.value = [...sel.options].some(o => o.value === atual) ? atual : "grandes";
  bandosFiltro = sel.value;
}

async function carregarBandos() {
  let d;
  try { d = await (await fetch("/api/bandos")).json(); } catch { return; }
  if (!d || !d.ok) return;
  const nova = !bandosDados || bandosDados.nivel !== d.nivel;
  bandosDados = d;
  if (nova) {
    for (const id of Object.keys(marcBandos)) delete marcBandos[id];
    grupoBandos.clearLayers();
  }
  preencherFiltroBandos();
  desenharBandos();
  const e = $("bd-estado");
  if (e) {
    e.textContent = d.ao_vivo_memoria ? `${d.ao_vivo_memoria} ao vivo` : d.memoria === "procurando" ? "procurando no jogo…" : "";
    e.title = d.ao_vivo_memoria ? "Bandos com a posição lida agora da simulação do jogo (a reserva toda)" : "";
  }
}

function ligarBandos(ligado) {
  const sel = $("bd-filtro"), est = $("bd-estado");
  if (sel) sel.style.display = ligado ? "" : "none";
  if (est) est.style.display = ligado ? "" : "none";
  if (ligado) {
    grupoBandos.addTo(mapa);
    carregarBandos();
    clearInterval(bandosTimer);
    bandosTimer = setInterval(() => { if (abaAtual === "mapa") carregarBandos(); }, 4000);      // 08/12 (usuário: "pode ler mais rápido"): relê a cada 4 s (antes 10 s)
  } else {
    mapa.removeLayer(grupoBandos);
    clearInterval(bandosTimer);
    bandosTimer = null;
  }
  try { localStorage.setItem("hs3_bandos", ligado ? "1" : "0"); } catch { /* sem armazenamento */ }
}

(function () {
  const f = $("f-bandos"), sel = $("bd-filtro");
  if (!f) return;
  if (sel) sel.onchange = () => { bandosFiltro = sel.value; desenharBandos(); };
  f.onchange = (e) => ligarBandos(e.target.checked);
  let ligado = false;
  try { ligado = localStorage.getItem("hs3_bandos") === "1"; } catch { /* sem armazenamento */ }
  f.checked = ligado;
  if (ligado) ligarBandos(true);
})();
