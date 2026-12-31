// dica flutuante: qualquer elemento com data-dica (texto já escapado) mostra a caixa ao passar o mouse
const dicaCaixa = document.createElement("div");
dicaCaixa.className = "dica-flut";
document.body.appendChild(dicaCaixa);
// dica: passar o mouse (PC) ou tocar (celular)
document.addEventListener("click", (e) => { if (e.target.closest && e.target.closest("[data-dica]")) mostrarDica(e); });
document.addEventListener("mouseover", mostrarDica);
function mostrarDica(e) {
  const el = e.target.closest && e.target.closest("[data-dica]");
  if (!el || !el.dataset.dica) { dicaCaixa.style.display = "none"; return; }
  dicaCaixa.innerHTML = el.dataset.dica;
  dicaCaixa.style.display = "block";
  const r = el.getBoundingClientRect(), w = dicaCaixa.offsetWidth, h = dicaCaixa.offsetHeight;
  let x = Math.min(Math.max(8, r.left), innerWidth - w - 8), y = r.bottom + 8;
  if (y + h > innerHeight - 8) y = r.top - h - 8;
  dicaCaixa.style.left = x + "px"; dicaCaixa.style.top = y + "px";
}
const post = (url, body) => fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) }).then(r => r.json());

// ------------------------------------------------------------------ mapa
const S = 4096;                         // unidades do mapa (pixels da imagem exportada)
let MUNDO = 1224000;                    // largura do mundo em cm (vem do jogo)
const toLL = (p) => [-(p.y / MUNDO + 0.5) * S, (p.x / MUNDO + 0.5) * S];
const fromLL = (ll) => ({ x: (ll.lng / S - 0.5) * MUNDO, y: (-ll.lat / S - 0.5) * MUNDO });

const mapa = L.map("mapa", { crs: L.CRS.Simple, minZoom: -3, maxZoom: 2, zoomSnap: 0.25, attributionControl: false, zoomControl: false });
L.control.zoom({ position: "bottomright" }).addTo(mapa);
const limites = [[-S, 0], [0, S]];
mapa.fitBounds(limites);
let camadaImagem = null, nivelAtual = null;
const grupoPois = L.layerGroup().addTo(mapa);
const grupoEstr = L.layerGroup();
const grupoZonas = L.layerGroup().addTo(mapa);
const grupoTocas = L.layerGroup().addTo(mapa);      // 14/12: tocas e áreas de comer da caça pequena
// zonas de necessidade descobertas (como no mapa do jogo): silhueta da espécie + cor do tipo
const TIPO_ZONA = { Eating: ["Comer", "comer"], Drinking: ["Beber", "beber"], Sleeping: ["Descansar", "dormir"], Roaming: ["Circulação", "circular"] };
let zonasTexto = "";
// 22/12 21h38 (usuário: "um filtro para zonas de animais onde habilite ou não as zonas ainda não descobertas pelo
// jogador"): botão "Zonas a descobrir". Desligado, só ficam no mapa as zonas que você já descobriu no jogo.
try { if (localStorage.getItem("hs3_zonas_nd") === "0") $("f-zonas-nd").checked = false; } catch {}
const mostraZonasNd = () => $("f-zonas-nd").checked;
// 06/12 23h46 (usuário: "o app tá muito pesado"): as zonas (~650 KB) só vêm quando mudam; a página guarda a última
let zonasCache = { v: "", lista: [] };
async function zonasDoApp() {
  try {
    const r = await (await fetch("/api/zonas?v=" + encodeURIComponent(zonasCache.v))).json();
    if (r && !r.igual && Array.isArray(r.zonas)) zonasCache = { v: r.v, lista: r.zonas };
  } catch { return null; }
  return zonasCache;
}
// filtro de espécie da camada Manejo: uma espécie, todas, ou (07/12 17h46, pedido do usuário) só as das missões ativas
const MJ_MISSOES = "__missoes";
let manejoMissoes = [];
// 07/12 22h15 (usuário): filtro dos animais que você feriu e que não morreram
const MJ_FERIDOS = "__feridos";
let feridosEsp = new Set(), feridosN = 0;
function filtroManejo() {
  const v = mapa.hasLayer(grupoManejo) && $("mj-filtro") ? $("mj-filtro").value : "";
  if (v === MJ_FERIDOS) return { chave: v + [...feridosEsp].join(","), ok: t => feridosEsp.has(t), unica: "", missoes: false, feridos: true };
  if (v === MJ_MISSOES) {
    const s = new Set(manejoMissoes);
    return { chave: v + [...s].join(","), ok: t => s.has(t), unica: s.size === 1 ? [...s][0] : "", missoes: true };
  }
  return { chave: v, ok: t => !v || t === v, unica: v, missoes: false };
}
async function carregarZonas() {
  const zc = await zonasDoApp();
  if (!zc) return;
  const texto = zc.v, lista = zc.lista;
  const fm = filtroManejo();
  // zona "ativa agora": os animais foram vistos nela até 1 h antes ou depois da hora atual do jogo (fica maior)
  const hJogo = (ultimoEstado || {}).hora, hh = typeof hJogo === "number" ? Math.floor(hJogo) : null;
  const ativa = z => hh !== null && (z.horas || []).some(x => Math.min(Math.abs(x - hh), 24 - Math.abs(x - hh)) <= 1);
  const nd = mostraZonasNd(), chave = texto + fm.chave + hh + nd;
  if (chave === zonasTexto) return;
  zonasTexto = chave;
  grupoZonas.clearLayers();
  for (const z of lista) {
    // 04/12: zona de bando que o app já aprendeu aparece mesmo sem ter sido descoberta no jogo (borda tracejada)
    if (!(z.descoberta || (nd && z.aprendida)) || !fm.ok(z.especie)) continue;
    const [nome, cls] = TIPO_ZONA[z.tipo] || [z.tipo, "comer"];
    const at = ativa(z), tam = at ? 40 : 22, soApp = !z.descoberta;
    marcadorMapa(toLL(z), { icon: L.divIcon({ className: "", html: `<div class="mk-zona ${cls} ${at ? "ativa" : ""} ${soApp ? "so-app" : ""}">${silhueta(z.grupo || "outro", z.especie)}</div>`, iconSize: [tam, tam], iconAnchor: [tam / 2, tam / 2] }), zIndexOffset: at ? 500 : 0 })
      .bindTooltip(`<b>${esc(z.especie_nome || "")}</b><br>Zona de ${nome.toLowerCase()}${at ? "<br><b>Ativa agora</b>" : ""}${soApp ? "<br><i>Bando aprendido pelo app (no jogo ainda não descoberta)</i>" : ""}`)
      .bindPopup(() => popupZona(z, nome), { maxWidth: 300, autoPanPadding: [20, 60] })
      .on("click", () => marcarSeguindo(false))
      .addTo(grupoZonas);
  }
}
// 07/12 10h44 (usuário: "sempre que tiver algum bando nas zonas, deixe um círculo verde BEM EVIDENTE"); 11h27: o anel ficou
// grande demais -> selo verde pequeno em cima da zona, com quantos bichos, e botão próprio "Zonas com bicho" na barra do mapa
const grupoOcupadas = L.layerGroup().addTo(mapa);
let ocupadasAssin = "";
try { if (localStorage.getItem("hs3_ocupadas") === "0") setTimeout(() => { $("f-ocupadas").checked = false; }, 0); } catch {}
async function carregarOcupadas() {
  const ligado = $("f-ocupadas") ? $("f-ocupadas").checked : true;
  if (!ligado || !mapa.hasLayer(grupoZonas)) { if (ocupadasAssin) { grupoOcupadas.clearLayers(); ocupadasAssin = ""; } return; }
  let r;
  try { r = await (await fetch("/api/zonas_ocupadas")).json(); } catch { return; }
  const fm = filtroManejo();
  const lista = (r.zonas || []).filter(z => fm.ok(z.especie) && (z.descoberta !== false || mostraZonasNd()));
  const assin = JSON.stringify(lista);
  if (assin === ocupadasAssin) return;
  ocupadasAssin = assin;
  grupoOcupadas.clearLayers();
  for (const z of lista) {
    marcadorMapa(toLL(z), { icon: L.divIcon({ className: "", html: `<div class="selo-ocupada">${z.n}</div>`, iconSize: [20, 20], iconAnchor: [10, 34] }),
      zIndexOffset: 800, keyboard: false })
      .bindTooltip(`${esc(z.especie_nome || "")}: ${z.n} na zona agora`).addTo(grupoOcupadas);
  }
}
// 26/12: só com o mapa à vista (irPara pede na hora ao voltar para ele)
setInterval(() => { if (nivelAtual && !document.hidden && abaAtual === "mapa") carregarOcupadas(); }, 5000);
// a cada hora nova do jogo, redesenha as zonas (as ativas mudam)
let hZonasVista = null;
setInterval(() => {
  const h = typeof (ultimoEstado || {}).hora === "number" ? Math.floor(ultimoEstado.hora) : null;
  if (h !== null && h !== hZonasVista) { hZonasVista = h; carregarZonas(); }
}, 15000);
const NOME_TIPO = { Eating: "comer", Drinking: "beber", Sleeping: "descansar", Roaming: "circulação (aves)" };
// ---- camada Manejo: calor de avistamentos por sexo, abates, territórios e corredores dos bandos, zonas não descobertas
const grupoManejo = L.layerGroup();
const grupoSaude = L.layerGroup();   // saúde dos bandos (vai junto com a camada Manejo)
let saudeAssin = "";
function desenharSaude(l) {
  const ligado = mapa.hasLayer(grupoManejo);
  if (!ligado) { if (mapa.hasLayer(grupoSaude)) mapa.removeLayer(grupoSaude); saudeAssin = ""; return; }
  if (!mapa.hasLayer(grupoSaude)) grupoSaude.addTo(mapa);
  const fm = filtroManejo();
  const lista = (l || []).filter(b => fm.ok(b.especie));
  const a = JSON.stringify(lista) + fm.chave; if (a === saudeAssin) return; saudeAssin = a;
  grupoSaude.clearLayers();
  const COR = { verde: "#4f8a34", amarelo: "#d6a531", vermelho: "#b4442a" };
  for (const b of lista) {
    const seta = b.tendencia === "subindo" ? " ▲" : b.tendencia === "caindo" ? " ▼" : "";
    L.marker(toLL(b), { zIndexOffset: 400, icon: L.divIcon({ className: "", iconSize: [46, 22], iconAnchor: [23, -8],
      html: `<div class="mj-saude-pin" style="background:${COR[b.cor]}">${Math.round(b.media * 100)}%${seta}</div>` }) })
      .bindTooltip(`Bando de ${esc(b.especie_nome || "")}: genética média ${Math.round(b.media * 100)}% (${b.n} marcado${b.n === 1 ? "" : "s"})`, { sticky: true })
      .addTo(grupoSaude);
  }
}
let manejoZonas = [], manejoPontos = null, manejoTexto = "";
const corEspecie = tag => { let h = 0; for (const c of tag || "") h = (h * 31 + c.charCodeAt(0)) % 360; return `hsl(${h},55%,58%)`; };
function hull(pts) {
  const p = pts.slice().sort((a, b) => a[1] - b[1] || a[0] - b[0]);
  if (p.length < 3) return p;
  const cr = (o, a, b) => (a[1] - o[1]) * (b[0] - o[0]) - (a[0] - o[0]) * (b[1] - o[1]);
  const lo = [], up = [];
  for (const q of p) { while (lo.length >= 2 && cr(lo[lo.length - 2], lo[lo.length - 1], q) <= 0) lo.pop(); lo.push(q); }
  for (const q of p.slice().reverse()) { while (up.length >= 2 && cr(up[up.length - 2], up[up.length - 1], q) <= 0) up.pop(); up.push(q); }
  return lo.slice(0, -1).concat(up.slice(0, -1));
}
async function carregarManejoMapa() {
  if (!mapa.hasLayer(grupoManejo)) return;
  let pt = "";
  const zc = await zonasDoApp();
  if (!zc) return;
  try { pt = await (await fetch("/api/manejo_mapa")).text(); } catch { return; }
  try { manejoZonas = zc.lista || []; manejoPontos = JSON.parse(pt); } catch { return; }
  // espécies para o filtro
  const sel = $("mj-filtro"), atual = sel.value;
  const esp = new Map();
  manejoZonas.forEach(z => z.especie && esp.set(z.especie, z.especie_nome || z.especie));
  (manejoPontos.avistamentos || []).forEach(a => esp.set(a.especie, a.nome));
  manejoMissoes = manejoPontos.missoes || [];
  // 07/12 22h41: feridos vivos vêm do app do PC (posição pela leitura da reserva), não só dos animais marcados
  const fer = manejoPontos.feridos || [];
  feridosEsp = new Set(fer.map(a => a.especie)); feridosN = fer.length;
  const nMis = manejoMissoes.length;
  const ops = `<option value="">Todas (escolha uma para ver a trilha)</option>`
    + `<option value="${MJ_MISSOES}" ${atual === MJ_MISSOES ? "selected" : ""}>★ Só as das missões ativas${nMis ? ` (${nMis})` : " (nenhuma agora)"}</option>`
    + `<option value="${MJ_FERIDOS}" ${atual === MJ_FERIDOS ? "selected" : ""}>✚ Feridos por você, ainda vivos${feridosN ? ` (${feridosN})` : " (nenhum agora)"}</option>` + [...esp].sort((a, b) => a[1].localeCompare(b[1]))
    .map(([t, n]) => `<option value="${esc(t)}" ${t === atual ? "selected" : ""}>${esc(n)}</option>`).join("");
  if (sel.innerHTML !== ops) sel.innerHTML = ops;
  const chave = zc.v + pt + sel.value;     // pt já traz a lista das espécies das missões
  if (chave === manejoTexto) return;
  manejoTexto = chave;
  desenharManejo();
}
function desenharManejo() {
  grupoManejo.clearLayers();
  if (filtroManejo().feridos) {
    for (const a of manejoPontos.feridos || []) {
      const txt = `<b>Ferido por você: ${esc(a.especie_nome || "animal")}</b><br>${a.tiros} tiro${a.tiros === 1 ? "" : "s"}`
        + (a.orgaos && a.orgaos.length ? ` · acertou: ${esc(a.orgaos.join(", "))}` : "") + (a.vital ? " · órgão vital" : "")
        + (a.prognostico ? `<br>${esc(a.prognostico.texto)}` : "");
      L.marker(toLL(a), { icon: L.divIcon({ className: "mov", html: `<div class="mk-animal ferido">${silhueta(null, a.especie)}</div>`,
        iconSize: [24, 24], iconAnchor: [12, 12] }) }).bindTooltip(txt).addTo(grupoManejo);
    }
  }
  carregarZonas();          // com espécie escolhida, as zonas do mapa mostram só ela
  const fm = filtroManejo();
  const filtro = fm.unica, ok = fm.ok;
  const trilhas = !!filtro || fm.missoes;       // com as missões: poucas espécies, as trilhas não viram rabisco
  // territórios e corredores: as zonas descobertas de cada bando
  const bandos = {};
  for (const z of manejoZonas) if (z.descoberta && z.bando != null && ok(z.especie)) (bandos[z.especie + "|" + z.bando] ||= []).push(z);
  for (const lista of Object.values(bandos)) {
    const cor = corEspecie(lista[0].especie);
    const pts = lista.map(z => toLL(z));
    if (pts.length >= 3) L.polygon(hull(pts), { color: cor, weight: 1, fillColor: cor, fillOpacity: 0.08, interactive: false })
      .addTo(grupoManejo);
    // trilha só com uma espécie escolhida: com todas, as linhas de vários bandos se cruzam e viram rabisco
    if (!trilhas || lista.length < 2) continue;
    const horaMedia = z => (z.horas && z.horas.length) ? z.horas.reduce((t, h) => t + h, 0) / z.horas.length : null;
    const porHora = lista.filter(z => horaMedia(z) != null).length >= 2;
    const ord = porHora ? ordemPorHora(lista, horaMedia) : ordemSemCruzar(lista);
    const rota = ord.map(z => L.latLng(toLL(z)));
    const txt = `${porHora ? "Trilha pelos horários em que você viu o bando" : "Caminho provável entre as zonas (sem horários ainda)"} · ${esc(lista[0].especie_nome || "")}: `
      + ord.map((z, i) => `${i + 1}. ${NOME_TIPO[z.tipo] || z.tipo}${porHora && horaMedia(z) != null ? " " + Math.round(horaMedia(z)) + "h" : ""}`).join(" → ");
    L.polyline(rota, { color: "#1b120b", weight: 6, opacity: 0.35, interactive: false }).addTo(grupoManejo);   // contorno: lê em qualquer fundo
    L.polyline(rota, { color: cor, weight: 3, dashArray: porHora ? null : "8 7", opacity: 0.95 }).bindTooltip(txt, { sticky: true }).addTo(grupoManejo);
    // setas no meio de cada trecho (sentido do caminho) e o número de cada parada
    for (let i = 0; i < rota.length - 1; i++) {
      const p1 = mapa.latLngToLayerPoint(rota[i]), p2 = mapa.latLngToLayerPoint(rota[i + 1]);
      const ang = Math.atan2(p2.y - p1.y, p2.x - p1.x) * 180 / Math.PI;
      const meio = L.latLng((rota[i].lat + rota[i + 1].lat) / 2, (rota[i].lng + rota[i + 1].lng) / 2);
      L.marker(meio, { interactive: false, icon: L.divIcon({ className: "", iconSize: [16, 16], iconAnchor: [8, 8],
        html: `<div class="mj-seta" style="transform:rotate(${ang}deg);color:${cor}">➤</div>` }) }).addTo(grupoManejo);
    }
    ord.forEach((z, i) => L.marker(toLL(z), { zIndexOffset: 500, icon: L.divIcon({ className: "", iconSize: [20, 20], iconAnchor: [10, 26],
      html: `<div class="mj-parada" style="border-color:${cor}">${i + 1}${porHora && horaMedia(z) != null ? `<small>${Math.round(horaMedia(z))}h</small>` : ""}</div>` }) })
      .bindTooltip(txt, { sticky: true }).addTo(grupoManejo));
  }
  // zonas ainda não descobertas (alvo de reconhecimento): só com uma espécie escolhida, senão vira poluição
  for (const z of manejoZonas) {
    if (!trilhas || z.descoberta || !ok(z.especie) || !mostraZonasNd()) continue;
    L.circleMarker(toLL(z), { radius: 8, color: "#e0c070", weight: 2, dashArray: "3 4", fillColor: "#e0c070", fillOpacity: 0.12 })
      .bindTooltip(`Zona não descoberta: ${esc(z.especie_nome || "")} (${esc(NOME_TIPO[z.tipo] || "")})`, { sticky: true })
      .addTo(grupoManejo);
  }
  // calor de avistamentos (azul = macho, rosa = fêmea) e abates
  for (const a of (manejoPontos?.avistamentos || [])) {
    if (!ok(a.especie)) continue;
    const cor = a.sexo === 0 ? "#4a8fd8" : a.sexo === 1 ? "#d86aa8" : "#bbbbbb";
    L.circleMarker(toLL(a), { radius: 16, stroke: false, fillColor: cor, fillOpacity: 0.16, interactive: false }).addTo(grupoManejo);
  }
  for (const a of (manejoPontos?.abates || [])) {
    if (!ok(a.especie)) continue;
    L.circleMarker(toLL(a), { radius: 4, color: "#2a1a0a", weight: 1.5, fillColor: "#e08a2a", fillOpacity: 1 })
      .bindTooltip(`Abate: ${esc(a.nome || "")}${a.sexo ? " · " + esc(a.sexo) : ""}${a.dia != null ? " · dia " + diaR(a.dia, a.reserva) : ""}`)
      .addTo(grupoManejo);
  }
}
// ordem das paradas de uma trilha
function ordemPorHora(lista, horaMedia) {
  const com = lista.filter(z => horaMedia(z) != null).sort((a, b) => horaMedia(a) - horaMedia(b));
  return com;   // zonas sem horário ficam de fora da trilha (aparecem só como ícone)
}
function ordemSemCruzar(lista) {
  // começa por uma zona de comer, vai sempre para a mais perto e depois desfaz cruzamentos (2-opt)
  const d = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
  const resto = lista.slice();
  let atual = resto.find(z => z.tipo === "Eating") || resto[0];
  const rota = [atual]; resto.splice(resto.indexOf(atual), 1);
  while (resto.length) { resto.sort((a, b) => d(atual, a) - d(atual, b)); atual = resto.shift(); rota.push(atual); }
  for (let melhorou = true, voltas = 0; melhorou && voltas < 20; voltas++) {
    melhorou = false;
    for (let i = 0; i < rota.length - 2; i++) for (let k = i + 2; k < rota.length - 1; k++) {
      if (d(rota[i], rota[k]) + d(rota[i + 1], rota[k + 1]) < d(rota[i], rota[i + 1]) + d(rota[k], rota[k + 1]) - 1) {
        rota.splice(i + 1, k - i, ...rota.slice(i + 1, k + 1).reverse()); melhorou = true;
      }
    }
  }
  return rota;
}
function popupZona(z, nome) {
  const horas = (z.horas || []);
  const faixas = horas.length ? horas.map(h => `${String(h).padStart(2, "0")}h`).join(", ") : "ainda sem registro (marque animais aqui com o binóculo)";
  const bando = (z.bando_tipos || []).map(t => NOME_TIPO[t] || t);
  return `<div class="pop-zona">
    <div class="pz-cab"><span class="mk-zona ${(TIPO_ZONA[z.tipo] || [])[1] || "comer"}">${silhueta(z.grupo || "outro", z.especie)}</span>
      <div><b>${esc(z.especie_nome || "")}</b><small>${imgTag("Animals.Zone.Type." + z.tipo, "", "img-jogo")} Zona de ${esc(nome.toLowerCase())}${z.raio ? ` · raio ~${Math.round(z.raio / 100)} m` : ""}</small></div></div>
    <div class="ficha-lin"><span>Bando nº</span><b>${z.bando ?? "–"}</b></div>
    ${dicasPequenoHtml(z.especie)}
    <div class="ficha-lin"><span>Zonas do bando que você achou</span><b>${bando.length ? esc(bando.join(", ")) : "–"}</b></div>
    <div class="ficha-lin"><span>Animais vistos aqui</span><b>${z.vistos || 0}${z.vistos ? ` (${z.machos || 0} ♂ · ${z.femeas || 0} ♀)` : ""}</b></div>
    <div class="ficha-lin"><span>Horários em que você viu</span><b>${esc(faixas)}</b></div>
    ${z.ultimo_dia != null && z.vistos ? `<div class="ficha-lin"><span>Última visita</span><b>dia ${diaR(z.ultimo_dia, z.reserva)} do jogo</b></div>` : ""}
    <button class="btn-papel" style="margin-top:8px;width:100%" onclick="abrirZona(${esc(JSON.stringify({ especie: z.especie }))})">Ver espécie no Diário</button>
  </div>`;
}
let diarioPedido = null;
function abrirZona(z) {
  if (!z.especie) return;
  diarioPedido = z.especie; diarioCat = "animais"; diarioBusca = "";
  irPara("enciclopedia");
  if (diario) desenharDiario();
}
const grupoAnimais = L.layerGroup().addTo(mapa);
const grupoMissoes = L.layerGroup().addTo(mapa);
let marcJogador = null, marcPino = null;
const marcAnimais = {};
let jaCentralizou = false, ultimoEstado = null;

// ícones no estilo do mapa do jogo: desenho branco dentro de um círculo colorido
const SVG_POI = {
  lugar: '<path d="M12 21s-6-5.6-6-10.5a6 6 0 0 1 12 0C18 15.4 12 21 12 21z"/><circle cx="12" cy="10.5" r="2.2"/>',
  torre: '<path d="M7 21l2-11h6l2 11M9 10V6h6v4M8 6l4-3 4 3M10 15h4M9.5 18h5"/>',
  acampamento: '<path d="M3 20L12 5l9 15zM12 20v-6l-3 6M12 14l3 6"/>',
  estrutura: '<path d="M7 21l1.5-9h7L17 21M8 12V8h8v4M7 8h10M10 16h4"/>',
  sede: '<path d="M4 11l8-6 8 6M6 10v10h12V10M10 20v-5h4v5"/>',
  loja: '<path d="M4 5h2l2 10h10l2-7H7"/><circle cx="9" cy="19" r="1.4"/><circle cx="17" cy="19" r="1.4"/>',
  servico: '<path d="M12 4l2.4 5 5.6.6-4.2 3.8 1.2 5.6L12 16.3 7 19l1.2-5.6L4 9.6 9.6 9z"/>',
  relogio: '<circle cx="12" cy="12" r="8"/><path d="M12 7v5l3 2"/>',
  garagem: '<path d="M3 11l9-6 9 6v9H3zM7 20v-6h10v6M7 17h10"/>',
  roupa: '<path d="M8 4l4 2 4-2 4 4-3 3v9H7v-9L4 8z"/>',
  npc: '<circle cx="12" cy="8" r="3.4"/><path d="M5 20c.8-4 3.6-6 7-6s6.2 2 7 6"/>',
  veiculo: '<path d="M3 16V11l2-4h8l3 4h4a1 1 0 0 1 1 1v4M3 16h18"/><circle cx="7.5" cy="17" r="2"/><circle cx="16.5" cy="17" r="2"/>',
  cao: '<circle cx="7" cy="9" r="1.8"/><circle cx="12" cy="6.5" r="1.8"/><circle cx="17" cy="9" r="1.8"/><path d="M12 12c3 0 5.5 3.4 5.5 5.5 0 1.6-1.4 2.5-3 2.5-1 0-1.6-.6-2.5-.6s-1.5.6-2.5.6c-1.6 0-3-.9-3-2.5C6.5 15.4 9 12 12 12z"/>',
  viagem: '<path d="M4 9h13l-3-3M20 15H7l3 3"/>',
  oculto: '<path d="M9.2 9.2a2.9 2.9 0 1 1 3.9 2.7c-.7.3-1.1.9-1.1 1.6v.8"/><circle cx="12" cy="17.6" r=".6"/>',
};
function chaveIcone(p) {
  if (!p.descoberto) return "oculto";
  if (p.categoria === "servico") {
    const t = p.tipo || "";
    if (/Store/.test(t)) return "loja";
    if (/Clock/.test(t)) return "relogio";
    if (/Garage/.test(t)) return "garagem";
    if (/Wardrobe|Customization/.test(t)) return "roupa";
  }
  return SVG_POI[p.categoria] ? p.categoria : "lugar";
}
function iconePoi(p) {
  const k = chaveIcone(p), peq = p.categoria === "estrutura" || !p.descoberto;
  const lado = peq ? 18 : 22;
  const jogo = p.descoberto && iconeMapaJogo(p.tipo);     // 14/12: o ícone que o próprio jogo usa no mapa
  return L.divIcon({ className: "", html: `<div class="mk-poi ${p.descoberto ? p.categoria : "oculto"} ic-${k}" style="width:${lado}px;height:${lado}px">
      ${jogo ? `<img src="${jogo}" alt="">` : `<svg viewBox="0 0 24 24">${SVG_POI[k]}</svg>`}</div>`, iconSize: [lado, lado], iconAnchor: [lado / 2, lado / 2] });
}

// 14/12 (caça pequena, item 2): tocas (pontinhos) e a área de comer de cada grupo (círculo), com a silhueta do bicho.
// O jogo só mostra as tocas perto do caçador: a lista cresce conforme você anda (o app guarda o que já viu).
// 14/12 (conferência): o Texas inteiro tem ~1.650 formas (1.125 tocas). Para o zoom não pesar (pedido do mapa leve, 12/12):
// tudo numa tela só (canvas próprio, abaixo dos ícones) e os pontinhos das tocas só de perto (zoom 0 em diante, quando
// a área de comer de 40 m já tem uns 13 px de raio); de longe ficam só os círculos dos grupos.
let tocasTexto = "", tocasRend = null;
const grupoTocasPontos = L.layerGroup();
function tocasPontosVisiveis() {
  const quer = mapa.hasLayer(grupoTocas) && mapa.getZoom() >= 0;
  if (quer && !mapa.hasLayer(grupoTocasPontos)) grupoTocasPontos.addTo(mapa);
  else if (!quer && mapa.hasLayer(grupoTocasPontos)) mapa.removeLayer(grupoTocasPontos);
}
mapa.on("zoomend", tocasPontosVisiveis);
mapa.on("layeradd layerremove", (e) => { if (e.layer === grupoTocas) tocasPontosVisiveis(); });
async function carregarTocas() {
  let t = "", d;
  try { t = await (await fetch("/api/tocas")).text(); d = JSON.parse(t); } catch { return; }
  if (t === tocasTexto) return;
  tocasTexto = t;
  grupoTocas.clearLayers(); grupoTocasPontos.clearLayers();
  if (!tocasRend) {
    if (!mapa.getPane("tocas")) mapa.createPane("tocas").style.zIndex = 450;
    tocasRend = L.canvas({ pane: "tocas", padding: 0.3 });
  }
  const renderer = tocasRend, pane = "tocas";
  const m = (r) => r * 100 / MUNDO * S;        // metros -> unidades do mapa
  for (const g of d.grupos || []) {
    const tit = `<b>${esc(g.especie_nome || "Caça pequena")}</b><br>${g.tocas.length ? `${g.tocas.length} toca${g.tocas.length > 1 ? "s" : ""} vista${g.tocas.length > 1 ? "s" : ""}` : ""}`;
    for (const c of g.comer) {
      L.circle(toLL(c), { renderer, pane, radius: m(c.raio || 40), color: "#7a9a3a", weight: 1.5, dashArray: "4 4", fillOpacity: 0.10, interactive: true })
        .bindTooltip(`${tit}<br>Área de comer do grupo (~${c.raio || 40} m). Na hora de comer eles ficam a 2–15 m das tocas.`).addTo(grupoTocas);
    }
    for (const c of g.aves) {
      L.circle(toLL(c), { renderer, pane, radius: m(Math.max(c.raio || 10, 10)), color: "#3f7f9c", weight: 1.5, dashArray: "4 4", fillOpacity: 0.10 })
        .bindTooltip(`<b>${esc(g.especie_nome || "Aves")}</b><br>Lugar das aves (~${c.raio || 10} m)`).addTo(grupoTocas);
    }
    for (const p of g.tocas) {
      L.circleMarker(toLL({ x: p[0], y: p[1] }), { renderer, pane, radius: 3, color: "#3b2b18", weight: 1, fillColor: "#c9a23a", fillOpacity: 0.95 })
        .bindTooltip(`${tit}<br>Toca: o cão faz o bicho sair dela`).addTo(grupoTocasPontos);
    }
  }
  tocasPontosVisiveis();
}
setTimeout(carregarTocas, 1500);

let poisTexto = "";
// 14/12: quando chegam os ícones do jogo (ou mudam), redesenha o que usa eles
// 14/12: o botão da aba Caça pequena com o ícone do próprio jogo (coelho da caça pequena)
// 16/12 (usuário: "tudo que tiver imagens do jogo, dê preferência por usar elas"): o menu inteiro com ícones do jogo.
// Ajustes fica com a engrenagem do app: o jogo não tem ícone de configuração.
const ABA_ICONE = { historia: ["mapa", "DA_Lodge_MapIconData"], mapa: ["mapa", "DA_QuickWaypoint_MapIconData"], armario: ["mapa", "DA_LoadoutBench_MapIconData"], loja: ["mapa", "DA_Store_MapIconData"],
  pinturas: ["mapa", "DA_Vehicle_MapIconData"],
  enciclopedia: ["tag", "Inventory.Objects.Opticals"], contratos: ["mapa", "DA_ContractZone_NavigationData"], manejo: ["tag", "Contract.Reward.HerdScoreIncrease"],
  trofeus: ["tag", "Animals.Organs.Antler"], pequena: ["tag", "Animals.HuntType.Small"], cacadas: ["mapa", "DA_HuntHistory_MapIconData"] };
// 22/12 (usuário: "simplificar as abas sem perder informações"): 5 abas no menu; cada uma abre na última parte usada
// 26/12 (usuário: "use telas que temos com as abas"): o painel por cima do jogo tem as mesmas 5 abas, numa faixa no alto
// (no_jogo.js), e as partes de cada uma embaixo, como aqui
const GRUPOS = { mapa: ["mapa"], mochila: ["armario", "loja", "pinturas"], missoes: ["historia", "contratos"],
  animais: ["enciclopedia", "manejo", "pequena", "trofeus", "cameras"], cacadas: ["cacadas"] };
const PARTE_NOME = { mapa: "Mapa", cacadas: "Caçadas", armario: "Mochila", loja: "Loja", historia: "História", contratos: "Contratos do Earl", enciclopedia: "Diário", manejo: "Manejo",
  pequena: "Caça pequena", trofeus: "Troféus vistos", pinturas: "Caminhonete", cameras: "Câmeras" };
const GRUPO_ICONE = { mapa: "mapa", mochila: "armario", missoes: "contratos", animais: "trofeus", cacadas: "cacadas" };
const grupoDe = (aba) => Object.keys(GRUPOS).find(g => GRUPOS[g].includes(aba));
const abaIcone = (aba) => { if (aba === "cameras") return typeof CAM_SVG === "undefined" ? "" : CAM_SVG; const [tipo, id] = ABA_ICONE[aba] || []; return !id ? "" : tipo === "tag" ? imgTag(id, "", "ic-jogo ic-aba") : imgMapa(id, "", "ic-jogo ic-aba"); };
function abrirGrupo(g) {
  let p = null;
  try { p = localStorage.getItem("hs3_parte_" + g); } catch {}
  irPara(GRUPOS[g].includes(p) ? p : GRUPOS[g][0]);
}
// os botões das partes: no alto do painel e, nos contratos do Earl, no alto do quadro dele
function desenharPartes() {
  const aba = document.body.dataset.aba || "mapa", g = grupoDe(aba), partes = GRUPOS[g] || [];
  document.body.classList.toggle("tem-partes", partes.length > 1);
  const html = partes.length < 2 ? "" : partes.map(a => `<button role="tab" aria-selected="${a === aba}" class="${a === aba ? "ativo" : ""}" data-parte="${a}" onclick="irPara('${a}')">${abaIcone(a)}<span>${PARTE_NOME[a]}</span></button>`).join("");
  if (NO_JOGO && typeof njGrupos === "function") njGrupos(g);
  document.querySelectorAll(".partes:not(.nj-barra)").forEach(el => { if (el.innerHTML !== html) el.innerHTML = html; });
  document.querySelectorAll("#abas button[data-grupo]").forEach(b => b.classList.toggle("ativo", b.dataset.grupo === g));
}
function iconeAbaPequena() {
  for (const [g, aba] of Object.entries(GRUPO_ICONE)) {
    const b = document.querySelector(`#abas button[data-grupo="${g}"]`), ic = abaIcone(aba);
    const velho = b && (b.querySelector("svg") || b.querySelector(".ic-aba"));
    if (b && ic && velho && velho.outerHTML !== ic) velho.outerHTML = ic;
  }
  desenharPartes();
}
iconeAbaPequena();          // a lista guardada da última vez já serve
document.addEventListener("icones-jogo", () => {
  poisTexto = ""; zonasTexto = ""; barracasTexto = ""; if (typeof camMapaTexto !== "undefined") camMapaTexto = ""; tocasTexto = ""; marcasTexto = "";
  iconeAbaPequena();
  try { carregarPois(); } catch { /* o ciclo normal redesenha */ }
});
async function carregarPois() {
  let lista = [];
  let texto = "";
  try { texto = await (await fetch("/api/pois")).text(); lista = JSON.parse(texto); } catch { return; }
  if (texto === poisTexto) return;      // nada mudou: não redesenha
  poisTexto = texto;
  grupoPois.clearLayers(); grupoEstr.clearLayers();
  for (const p of lista) {
    // lugar não descoberto: sem ícone "?" (só as estruturas de caça, na camada "Estruturas a descobrir")
    if (!p.descoberto && p.categoria !== "estrutura") continue;
    const m = marcadorMapa(toLL(p), { icon: iconePoi(p), riseOnHover: true })
      .bindTooltip(`<b>${esc(p.descoberto ? p.nome : "Local não descoberto")}</b>${p.descoberto ? "" : "<br><i>Explore para revelar</i>"}`, { direction: "top", offset: [0, -12] });
    m.on("click", () => perguntarPino(L.latLng(toLL(p)), p.descoberto ? p.nome : "Local não descoberto", p.descoberto && PODE_IR.has(p.categoria) ? { x: p.x, y: p.y, z: p.z || 0, cat: p.categoria } : null));
    // estruturas de caça descobertas aparecem com os pontos; as que faltam descobrir ficam na camada "Estruturas"
    (p.categoria === "estrutura" && !p.descoberto ? grupoEstr : grupoPois).addLayer(m);
  }
}

function atualizarMapaBase(info) {
  if (!info || !info.nivel) return;
  MUNDO = info.tamanho_mundo || MUNDO;
  if (info.nivel !== nivelAtual && info.imagem) {
    nivelAtual = info.nivel;
    if (camadaImagem) mapa.removeLayer(camadaImagem);
    // JPEG leve: 2048 px no celular, 4096 px no PC (o PNG original tem ~22 MB)
    const lado = innerWidth <= 820 ? 2048 : 4096;
    camadaImagem = L.imageOverlay(`/api/mapa.jpg?n=${encodeURIComponent(nivelAtual)}&lado=${lado}`, limites, { className: "mapa-img" }).addTo(mapa);
    camadaImagem.bringToBack();
    carregarPois(); carregarZonas();
  }
}

// 09/12 23h21 (usuário: a seta do jogador demorava para virar): a seta é criada uma vez e só gira/anda; a posição e a
// direção vêm a cada 0,2 s de /api/pos. O ângulo não volta de 359° para 0° pelo caminho longo.
let yawSeta = null;
function girarJogador(yaw) {
  const el = marcJogador && marcJogador.getElement() && marcJogador.getElement().querySelector(".mk-jogador");
  if (!el || yaw == null) return;
  if (yawSeta == null) yawSeta = yaw;
  else yawSeta += ((yaw - yawSeta) % 360 + 540) % 360 - 180;
  el.style.transform = `rotate(${yawSeta}deg)`;
}
let posRapidaOk = 0;
setInterval(async () => {
  if (document.hidden || !marcJogador || !nivelAtual || abaAtual !== "mapa") return;     // 26/12: 5 pedidos por segundo só com o mapa à vista
  try {
    const r = await fetch("/api/pos").then(x => x.json());
    if (!r.ok) return;
    posRapidaOk = Date.now();
    marcJogador.setLatLng(toLL(r.pos));
    girarJogador(r.yaw);
  } catch {}
}, 200);
function setaJogador(yaw) {
  return L.divIcon({ className: "mov mov-jogador", iconSize: [30, 30], iconAnchor: [15, 15],
    html: `<div class="mk-jogador" style="transform:rotate(${yaw || 0}deg)"><svg viewBox="0 0 30 30"><path d="M28 15 L4 4 L10 15 L4 26 Z" fill="#d0661f" stroke="#2b1e12" stroke-width="1.5"/></svg></div>` });
}

let pinoPendente = null;
// GPS: rota de carro até o pino, em verde, pelas estradas (o app calcula; trechos fora da estrada tracejados)
let rotaCamada = null, rotaBuscaEm = 0, rotaChave = "";
async function desenharRota(pino, st) {
  if (!pino || !st || !st.pos) {
    if (rotaCamada) { mapa.removeLayer(rotaCamada); rotaCamada = null; rotaChave = ""; }
    return;
  }
  if (Date.now() - rotaBuscaEm < 3000) return;
  rotaBuscaEm = Date.now();
  let r;
  try { r = await (await fetch("/api/rota")).json(); } catch (e) { return; }
  if (!r || !r.ok) { if (rotaCamada) { mapa.removeLayer(rotaCamada); rotaCamada = null; rotaChave = ""; } return; }
  const ll = (p) => toLL({ x: p[0], y: p[1] });
  if (r.trechos) {          // 04/12: modo rota, passando por todas as paradas
    const chaveT = JSON.stringify(r.trechos.map((t) => t.a_pe ? [t.a_pe[0], t.a_pe.length] : [t.estrada[0], t.estrada.length, t.ate_estrada[0]]));
    if (chaveT === rotaChave) return;
    rotaChave = chaveT;
    if (rotaCamada) mapa.removeLayer(rotaCamada);
    const total = r.m_total >= 1000 ? (r.m_total / 1000).toFixed(1).replace(".", ",") + " km" : r.m_total + " m";
    const camadas = [];
    for (const t of r.trechos) {
      if (t.a_pe) { camadas.push(L.polyline(t.a_pe.map(ll), { color: "#38e05a", weight: 3, opacity: 0.9, dashArray: "6 8" }).bindTooltip(`Rota: ${total} no total`, { sticky: true })); continue; }
      camadas.push(L.polyline(t.estrada.map(ll), { color: "#0b3d14", weight: 9, opacity: 0.75, interactive: false }),
        L.polyline(t.estrada.map(ll), { color: "#38e05a", weight: 5, opacity: 0.95 }).bindTooltip(`Rota: ${total} no total`, { sticky: true }),
        L.polyline(t.ate_estrada.map(ll), { color: "#38e05a", weight: 3, opacity: 0.9, dashArray: "6 8", interactive: false }),
        L.polyline(t.da_estrada.map(ll), { color: "#38e05a", weight: 3, opacity: 0.9, dashArray: "6 8", interactive: false }));
    }
    rotaCamada = L.layerGroup(camadas).addTo(mapa);
    return;
  }
  const chave = JSON.stringify([r.estrada[0], r.estrada[r.estrada.length - 1], r.estrada.length, r.ate_estrada[0]]);
  if (chave === rotaChave) return;
  rotaChave = chave;
  if (rotaCamada) mapa.removeLayer(rotaCamada);
  const linha = r.estrada.map(ll);
  const km = r.km_estrada >= 1 ? r.km_estrada.toFixed(1).replace(".", ",") + " km" : Math.round(r.km_estrada * 1000) + " m";
  rotaCamada = L.layerGroup([
    L.polyline(linha, { color: "#0b3d14", weight: 9, opacity: 0.75, interactive: false }),
    L.polyline(linha, { color: "#38e05a", weight: 5, opacity: 0.95 }).bindTooltip(`Rota de carro: ${km} pela estrada` + (r.m_fora > 30 ? ` + ${r.m_fora} m fora dela` : ""), { sticky: true }),
    L.polyline(r.ate_estrada.map(ll), { color: "#38e05a", weight: 3, opacity: 0.9, dashArray: "6 8", interactive: false }),
    L.polyline(r.da_estrada.map(ll), { color: "#38e05a", weight: 3, opacity: 0.9, dashArray: "6 8", interactive: false }),
  ]).addTo(mapa);
}
// animal clicado: no celular o ícone vai para a esquerda da tela, sobrando espaço para o cartão à direita
// centraliza o animal com a ficha (que abre à direita do ícone) inteira à vista
let pausaSeguirAte = 0;
function centrarAnimal(ll, manterSeguir) {
  if (!manterSeguir) marcarSeguindo(false);
  else pausaSeguirAte = Date.now() + 11000;      // ficha automática: o mapa para de seguir você por 10 s
  const tam = mapa.getSize();
  const largFicha = tam.x < 820 ? 230 : 300, altFicha = tam.x < 820 ? 260 : 330;
  const dx = Math.min(tam.x * 0.35, (largFicha + 30) / 2);    // ícone à esquerda do centro, ficha no meio
  const dy = Math.min(tam.y * 0.25, Math.max(0, altFicha / 2 - 40) * 0.3);
  mapa.panTo(mapa.unproject(mapa.project(ll).add([dx, dy])), { animate: true, duration: 0.4 });
}
let destinoIr = null;
// viagem rápida só para pontos com função: agentes, acampamentos e torres (e as barracas do app)
const PODE_IR = new Set(["npc", "acampamento", "torre"]);
async function trazerCarro(ev) {
  ev?.stopPropagation();
  if (!destinoIr) return;
  const r = await post("/api/carro", destinoIr).catch(() => ({ ok: false, erro: "Sem resposta do app." }));
  mapa.closePopup();
  if (!r.ok) perguntar(r.erro || "Não deu para trazer o carro.", "Ok");
}
async function irAte(ev) {
  ev?.stopPropagation();
  if (!destinoIr) return;
  let r;
  try { r = await post("/api/ir", destinoIr); } catch { r = { ok: false, erro: "Sem resposta do app." }; }
  mapa.closePopup();
  if (!r.ok) await perguntar(r.erro || "Não deu para viajar.", "Ok");
  else marcarSeguindo(true);
}
// 26/12 (lista do usuário, item 5: as ações à mão sem tecla nova): o carro até você, como o F8 do jogo
async function carroAqui() {
  const r = await post("/api/carro", { aqui: true }).catch(() => ({ ok: false, erro: "Sem resposta do app." }));
  if (r.ok) moAviso("Pedi o carro ao jogo.", "ok"); else perguntar(r.erro || "Não deu para trazer o carro.", "Ok");
}
// e a viagem rápida numa lista, do ponto mais perto ao mais longe (os mesmos pontos que valem no mapa)
let viagemPontos = [];
function abrirViagem() {
  const eu = ultimoEstado?.estado?.pos;
  let pontos = [];
  try { pontos = JSON.parse(poisTexto || "[]").filter(p => p.descoberto && PODE_IR.has(p.categoria)).map(p => ({ nome: p.nome, tipo: p.categoria, ic: iconePoi(p).options.html, d: { x: p.x, y: p.y, z: p.z || 0, cat: p.categoria } })); } catch {}
  for (const b of (ultimoEstado || {}).barracas || []) if (!b.pendente) pontos.push({ nome: b.nome, tipo: "barraca", ic: imgMapa("DA_Campsite_MapIconData", "⛺", "img-jogo"), barraca: b.id, d: b });
  for (const p of pontos) p.m = eu ? Math.hypot(p.d.x - eu.x, p.d.y - eu.y) / 100 : null;
  viagemPontos = pontos.sort((a, b) => (a.m ?? 0) - (b.m ?? 0) || a.nome.localeCompare(b.nome));
  const TIPO = { npc: "Agente", acampamento: "Acampamento", torre: "Torre", barraca: "Barraca" };
  moModal(`<header class="mo-jan-topo"><div><h3>Viagem rápida</h3><small>${pontos.length ? "Do mais perto ao mais longe" : "Nenhum ponto de viagem descoberto nesta reserva"}</small></div>
      <button class="mo-x" onclick="moFecharModal()" aria-label="Fechar">✕</button></header>
    <div class="mo-jan-corpo"><div class="viagem-lista">${pontos.map((p, n) => `<button class="viagem-item" onclick="viagemIr(${n})"><span class="viagem-ic">${p.ic || ""}</span>
      <span class="viagem-nome"><b>${esc(p.nome)}</b><small>${TIPO[p.tipo] || ""}</small></span><span class="viagem-m">${p.m == null ? "" : metros(p.m)}</span></button>`).join("")}</div></div>
    <footer class="mo-jan-rodape"><button class="sec" onclick="moFecharModal()">Fechar</button></footer>`);
}
async function viagemIr(n) {
  const p = viagemPontos[n];
  if (!p) return;
  moFecharModal();
  if (p.barraca) return barraca("ir", p.barraca);
  let r;
  try { r = await post("/api/ir", p.d); } catch { r = { ok: false, erro: "Sem resposta do app." }; }
  if (!r.ok) perguntar(r.erro || "Não deu para viajar.", "Ok"); else marcarSeguindo(true);
}
function perguntarPino(ll, rotulo, destino) {
  marcarSeguindo(false);
  pinoPendente = { ll, rotulo };
  destinoIr = destino || null;
  const html = `<div class="pp-caixa" style="text-align:center"><b>${esc(rotulo || "Novo pino")}</b><br>
    <button class="btn-papel verde" id="pp-ok" style="margin-top:6px;padding:10px 14px" onclick="confirmarPino(event)">${imgMapa("DA_Waypoint_MapIconData", "📍")} ${temPino() ? "Mudar o pino para cá" : "Colocar pino aqui"}</button>
    ${destino ? `<button class="btn-papel" style="margin-top:6px;padding:10px 14px" onclick="irAte(event)" title="Viagem rápida até este ponto (como no mapa do jogo)">${imgMapa("DA_TravelPoint_MapIconData", "🚶")} Ir até aqui</button>` : ""}
    <br><button class="btn-papel" style="margin-top:6px" onclick="marcarPassagem(event)" title="Ponte ou vau que o mapa pinta como água: as rotas do app passam a usar este lugar para atravessar o rio">Ponte ou passagem aqui</button>
    ${destino && destino.cat === "acampamento" ? `<br><button class="btn-papel" style="margin-top:6px" onclick="trazerCarro(event)" title="Traz o último carro que você usou, com o setup dele, para perto do acampamento">${imgMapa("DA_Vehicle_MapIconData", "🚙")} Trazer o carro para cá</button>` : ""}
    ${marcCao ? `<br><button class="btn-papel" style="margin-top:6px" onclick="caoAqui(event)" title="O cão vai até este ponto (vale dentro da torre e do esconderijo)">${imgMapa("DA_Companion_MapIconData", "🐕")} Mandar o cão aqui</button>` : ""}</div>`;
  // no celular a telemetria fica no alto: o mapa se ajeita para o balão não ficar escondido atrás dela
  const celular = window.matchMedia("(max-width: 820px)").matches;
  L.popup({ autoPanPaddingTopLeft: celular ? [12, 180] : [12, 12], autoPanPaddingBottomRight: celular ? [12, 150] : [12, 12] })
    .setLatLng(ll).setContent(html).openOn(mapa);
  const caixa = document.querySelector(".pp-caixa");
  if (caixa) { L.DomEvent.disableClickPropagation(caixa); L.DomEvent.disableScrollPropagation(caixa); }
}
async function confirmarPino(ev) {
  if (ev) { ev.preventDefault(); ev.stopPropagation(); }
  if (!pinoPendente) return;
  const { ll, rotulo } = pinoPendente; pinoPendente = null;
  const w = fromLL(ll);
  mapa.closePopup();
  await post("/api/pino", { x: w.x, y: w.y, rotulo });
  atualizar();
}
mapa.on("click", (e) => perguntarPino(e.latlng, "Meu pino"));

// ---- andar automático (F6 no jogo). 07/12 (usuário): sem patrulha, a rota com várias paradas saiu; fica só o pino.
let rotaInfo = { modo_rota: false, paradas: [] };
async function rotaAcao(acao, extra) {
  const r = await post("/api/rota_auto", Object.assign({ acao }, extra || {})).catch(() => ({ ok: false, erro: "Sem resposta do app." }));
  mapa.closePopup();
  if (!r.ok) await perguntar(r.erro || "Não deu.", "Ok");
  atualizar();
  return r;
}
function temPino() { const d = ultimoEstado || {}; return !!((d.estado?.pino_jogo && d.estado.pino_jogo.x) || d.pino_app); }
async function marcarPassagem(ev) {
  if (ev) { ev.preventDefault(); ev.stopPropagation(); }
  if (!pinoPendente) return;
  const w = fromLL(pinoPendente.ll); pinoPendente = null;
  const r = await rotaAcao("passagem", { x: w.x, y: w.y });
  if (r.ok) moAviso("Passagem marcada: as rotas passam a atravessar o rio por aqui. (O app também aprende sozinho por onde você atravessa.)", "ok");
}
async function andarSozinho() {
  if (rotaInfo.andando || rotaInfo.pedido) return rotaAcao("parar");
  const r = await rotaAcao("andar");
  if (r.ok) moAviso("Andando sozinho. No jogo: Shift corre, S ou F6 param.", "ok");
}
function desenharParadas(d) {
  rotaInfo = d.rota_auto || { modo_rota: false, paradas: [] };
  const emReserva = d.em_reserva && d.reserva;
  const temDestino = d.estado?.pino_jogo || d.pino_app;
  $("btn-andar").style.display = emReserva && (temDestino || rotaInfo.andando || rotaInfo.pedido) ? "" : "none";
  $("btn-andar").classList.toggle("ativo", !!(rotaInfo.andando || rotaInfo.pedido));
  poeHtml("btn-andar", rotaInfo.andando ? "■ Parar de andar" : rotaInfo.pedido ? "… começando" : `${imgTag("Animals.Zone.Type.Roaming", "🚶")} Andar sozinho`);
}

// ---- barracas (Loja do Earl): até 15 por reserva, pagas com o dinheiro do jogo, viram ponto de viagem
const grupoBarracas = L.layerGroup().addTo(mapa);
let barracasTexto = "", barracasInfo = { preco: 300, max: 10, n: 0 };
// a barraca é montada onde você está agora no jogo
async function modoBarraca() {
  const n = barracasInfo.n;
  if (n >= barracasInfo.max) return perguntar(`Você já tem ${barracasInfo.max} barracas nesta reserva. Desmonte uma primeiro.`, "Ok");
  if (!await perguntar(`Montar uma barraca 10 m à sua frente, por $${fmt(barracasInfo.preco)}?\n(${n} de ${barracasInfo.max} nesta reserva)\n\nDepois é só clicar nela no mapa e escolher "Ir até a barraca".`, "Montar")) return;
  const r = await post("/api/barraca", { acao: "comprar" }).catch(() => ({ ok: false, erro: "Sem resposta do app." }));
  if (!r.ok) perguntar(r.erro || "Não deu para montar.", "Ok");
}
// ---- licenças acabando: aviso no mapa (o jogo só deixa renovar quando zera; aí é pelo Diário)
let licTexto = "";
let cansadasTxt = "", grupoCansadas = null;
function desenharCansadas(d) {
  const lista = d.em_reserva ? (d.cansadas || []) : [];
  const t = JSON.stringify(lista);
  if (t === cansadasTxt) return;
  cansadasTxt = t;
  if (!grupoCansadas) grupoCansadas = L.layerGroup().addTo(mapa);
  grupoCansadas.clearLayers();
  for (const z of lista) {
    L.circleMarker(toLL(z), { radius: 22, color: "#e0b000", weight: 3, dashArray: "6 5", fillColor: "#ffd23f", fillOpacity: 0.22, interactive: true })
      .bindTooltip(`<b>Zona cansada</b><br>${esc(z.especie_nome || "")} · ${z.abates} abates perto<br>Deixe descansar até o dia ${diaR(z.livre_no_dia, z.reserva)}`, { className: "cartao-animal" })
      .addTo(grupoCansadas);
  }
}
function desenharLicencas(d) {
  try { desenharCansadas(d); } catch (e) {}
  const el = $("lic-alerta");
  if (!el) return;
  const lista = d.em_reserva ? (d.licencas_alerta || []) : [];
  const mun = d.em_reserva ? (d.municao_baixa || []) : [];
  const t = JSON.stringify([lista, mun]);
  if (t === licTexto) return;
  licTexto = t;
  el.innerHTML = lista.map(l => `<button class="lic-item ${l.restam === 0 ? "zerou" : ""}" onclick="abrirLicencas()"
      title="Abrir Mochila › Loja › Licenças para comprar outra"><b>${esc(l.especie_nome)}</b>
      <span>${l.restam === 0 ? "licença acabou, compre outra em Mochila › Loja › Licenças" : "resta 1 animal na licença"}</span></button>`).join("")
    + mun.map(m => `<button class="lic-item ${(m.total ?? m.reserva) === 0 ? "zerou" : ""}" onclick="recarregarJa()" title="Recarregar a munição das armas da mochila agora">${imgTag("Inventory.Weapon.Type.Rifle.Bolt", "🎯")} <b>${esc(m.arma)}</b>
      <span>${(m.total ?? 0) === 0 ? "sem munição" : `só ${m.total} ${m.total === 1 ? "tiro" : "tiros"} no total`} · ${m.na_arma} na arma, ${m.reserva} de reserva · toque para recarregar</span></button>`).join("");
  el.style.display = lista.length || mun.length ? "" : "none";
  // 04/12: ao entrar numa reserva com munição baixa, oferece recarregar uma vez (por entrada, em cada aparelho)
  const chaveRes = d.em_reserva ? ((d.estado && d.estado.mapa) || "?") : null;
  if (chaveRes !== munOfertaRes) {
    munOfertaRes = chaveRes;
    munOfertada = false;
  }
  if (chaveRes && mun.length && !munOfertada) {
    munOfertada = true;
    const nomes = mun.map(m => m.arma).slice(0, 3).join(", ");
    setTimeout(async () => {
      if (await perguntar(`Munição baixa: ${nomes}. Recarregar agora? (no jogo a munição não custa nada)`, "Recarregar")) recarregarJa();
    }, 1500);
  }
}
let munOfertaRes = undefined, munOfertada = false;
async function recarregarJa() {
  let r;
  try { r = await post("/api/municao", {}); } catch { return moAviso("O app não respondeu.", "erro"); }
  moAviso(r.ok ? "Recarga pedida ao jogo." : (r.erro || "Não deu certo."), r.ok ? "ok" : "erro");
}
// ---- aviso sonoro (contrato de carcaça novo)
let somCtx = null, avisoVisto = undefined, boletimVisto = undefined, fotoVista = undefined, teclaVista = undefined;
const rastreadoPorId = id => (window._rastreados || []).find(a => String(a.id) === String(id));
document.addEventListener("pointerdown", () => { try { somCtx = somCtx || new (window.AudioContext || window.webkitAudioContext)(); somCtx.resume(); } catch (e) {} }, { passive: true });
const SONS = { carcaca: [[660, 0], [880, 0.18], [990, 0.36]], bom: [[784, 0], [988, 0.12], [1175, 0.24], [1568, 0.36]],
  raro: [[523, 0], [784, 0.1], [1047, 0.2], [1568, 0.3], [2093, 0.4]], foto: [[1800, 0], [1200, 0.05]], tecla: [[880, 0]] };
function tocarAviso(tipo) {
  if (NO_JOGO) return;                                  // 26/12: a janela por cima do jogo não repete sons nem falas
  try {
    somCtx = somCtx || new (window.AudioContext || window.webkitAudioContext)();
    const t0 = somCtx.currentTime;
    (SONS[tipo] || SONS.carcaca).forEach(([f, dt]) => {
      const o = somCtx.createOscillator(), g = somCtx.createGain();
      o.type = "triangle"; o.frequency.value = f;
      g.gain.setValueAtTime(0.0001, t0 + dt);
      g.gain.exponentialRampToValueAtTime(0.35, t0 + dt + 0.02);
      g.gain.exponentialRampToValueAtTime(0.0001, t0 + dt + 0.16);
      o.connect(g).connect(somCtx.destination); o.start(t0 + dt); o.stop(t0 + dt + 0.2);
    });
  } catch (e) {}
  try { navigator.vibrate && navigator.vibrate([120, 60, 120]); } catch (e) {}
}
// ---- novidades da versão: aparece uma vez a cada atualização (vale no PC e no celular)
let novidadesChecadas = false;
async function mostrarNovidades(vista) {
  if (novidadesChecadas || NO_JOGO) return;
  novidadesChecadas = true;
  let lista = [];
  try { lista = await (await fetch("/novidades.json", { cache: "no-store" })).json(); } catch { return; }
  if (!lista.length || lista[0].id === vista) return;
  const i = lista.findIndex(n => n.id === vista);
  const novas = vista && i > 0 ? lista.slice(0, Math.min(i, 15)) : lista.slice(0, 1);
  moModal(`<header class="mo-jan-topo"><div><h3>O que mudou</h3><small>Novidades desta atualização do app</small></div>
      <button class="mo-x" onclick="fecharNovidades('${esc(lista[0].id)}')">✕</button></header>
    <div class="mo-jan-corpo novidades">${novas.map(n => `<h4>${esc(n.titulo)}</h4><ul>${n.itens.map(t => `<li>${esc(t)}</li>`).join("")}</ul>`).join("")}
      <div style="text-align:right;margin-top:12px"><button class="btn-papel verde" onclick="fecharNovidades('${esc(lista[0].id)}')">Entendi</button></div></div>`);
}
function fecharNovidades(id) { moFecharModal(); post("/api/novidade_vista", { id }); }
function vigiarAvisos(d) {
  if ("novidade_vista" in d) mostrarNovidades(d.novidade_vista);
  const fn = d.foto_nova;
  // 07/12 (usuário: "não tem mais aviso sonoro de confirmação da foto do F9"): o som saiu junto com os avisos da caçada
  // (03/12); a foto não é ajuda na caçada, então o som de confirmação voltou
  if (fotoVista !== undefined && fn && fn.ts !== fotoVista) { tocarAviso("foto"); moAviso("Foto enviada para a Sala de troféus.", "ok"); }
  fotoVista = fn ? fn.ts : null;
  const at = d.aviso_tecla;
  if (teclaVista !== undefined && at && at.ts !== teclaVista) { if (!at.silencio) tocarAviso("tecla"); moAviso(at.texto, "ok"); }
  teclaVista = at ? at.ts : null;
  const bn = d.boletim_novo;
  if (boletimVisto !== undefined && bn && bn.ts !== boletimVisto) moAviso(`Bom dia${nomeJogador ? ", " + nomeJogador : ""}! O boletim do dia ${diaR(bn.dia, bn.reserva)} está em Animais › Manejo.`, "ok");
  boletimVisto = bn ? bn.ts : null;
  const a = d.aviso_app;
  if (avisoVisto !== undefined && a && a.ts !== avisoVisto) perguntar(a.texto, "Ok");
  avisoVisto = a ? a.ts : null;
  if (typeof protecaoFaixa === "function") protecaoFaixa(d.protecao);     // instalacao.js
  if (typeof loteAvisos === "function") loteAvisos(d);     // lote.js carrega depois do app.js
}
async function barraca(acao, id) {
  if (acao === "desmontar" && !await perguntar("Desmontar esta barraca? O dinheiro não volta.", "Desmontar")) return;
  mapa.closePopup();
  const r = await post("/api/barraca", { acao, id }).catch(() => ({ ok: false, erro: "Sem resposta do app." }));
  if (!r.ok) perguntar(r.erro || "Não deu certo.", "Ok");
  else if (acao === "ir") marcarSeguindo(true);
}
// 07/12 23h35 (usuário): visita cada barraca e guarda a chegada exata (sem cair do céu nas próximas viagens)
async function registrarBarracas() {
  mapa.closePopup();
  if (!await perguntar("Visitar as barracas desta reserva que ainda não têm a chegada registrada?\n\nO app leva você a cada uma em saltos curtos (sem cair) e guarda onde você ficou de pé. Não se mexa até terminar.", "Visitar")) return;
  const r = await post("/api/barraca", { acao: "registrar_chegadas" }).catch(() => ({ ok: false, erro: "Sem resposta do app." }));
  if (!r.ok) return perguntar(r.erro || "Não deu certo.", "Ok");
  moAviso(r.fila ? `Visitando ${r.fila} barraca${r.fila > 1 ? "s" : ""}. Não se mexa até terminar.` : "Todas as barracas já têm a chegada registrada.", "ok");
  if (r.fila) marcarSeguindo(true);
}
async function pararRegistroBarracas() {
  mapa.closePopup();
  await post("/api/barraca", { acao: "parar_registro" }).catch(() => null);
  moAviso("Visita às barracas parada.", "ok");
}
function desenharBarracas(d) {
  barracasInfo = { preco: d.preco_barraca || 300, max: d.max_barracas || 15, n: (d.barracas || []).length };
  const cont = $("barraca-n");
  if (cont) cont.textContent = `${barracasInfo.n}/${barracasInfo.max}`;
  const t = JSON.stringify(d.barracas || []);
  if (t === barracasTexto) return;
  barracasTexto = t;
  grupoBarracas.clearLayers();
  for (const b of d.barracas || []) {
    L.marker(toLL(b), { icon: L.divIcon({ className: "", html: `<div class="mk-barraca ${b.pendente ? "pendente" : ""}">${imgMapa("DA_Campsite_MapIconData", "⛺", "img-jogo")}</div>`, iconSize: [32, 32], iconAnchor: [16, 16] }), zIndexOffset: 2000 })
      .bindTooltip(esc(b.nome) + (b.pendente ? " (pagando…)" : ""))
      .bindPopup(`<div class="pp-caixa" style="text-align:center"><b>${esc(b.nome)}</b><br>
        <button class="btn-papel verde" style="margin-top:6px;padding:10px 14px" onclick="barraca('ir','${esc(b.id)}')">${imgMapa("DA_TravelPoint_MapIconData", "🚶")} Ir até a barraca</button><br>
        <button class="btn-papel" style="margin-top:6px" onclick="barraca('carro','${esc(b.id)}')" title="Traz o último carro que você usou, com o setup dele, para o lado da barraca">${imgMapa("DA_Vehicle_MapIconData", "🚙")} Trazer o carro para cá</button><br>
        <button class="btn-papel" style="margin-top:6px" onclick="barraca('desmontar','${esc(b.id)}')">Desmontar</button><br>
        <small>${b.chegada && b.chegada.z ? "chegada exata registrada ✔" : "chegada ainda não registrada"}</small><br>
        <button class="btn-papel" style="margin-top:6px" onclick="registrarBarracas()" title="O app leva você a cada barraca (em saltos curtos, sem cair) e guarda onde você ficou de pé">${imgMapa("DA_Waypoint_MapIconData", "📍")} Registrar a chegada de todas</button><br>
        <button class="btn-papel" style="margin-top:6px" onclick="pararRegistroBarracas()" title="Para a visita às barracas onde ela estiver">■ Parar a visita</button></div>`)
      .addTo(grupoBarracas);
  }
}

// ---- comedouros (29/12): tambor de grãos (uapitis e veados), tambor deitado (urso), carcaça (lobos), barril (javali e queixada), feno e sal (antílopes e carneiros) e caça pendurada (felinos, coiote e raposa)
const COMEDOUROS = {
  milho: { nome: "Uapiti e veados", quem: "Uapiti, veado-mula e veado-de-cauda-branca", isca: "milho", encher: "Encher de milho", icone: ["DA_DecoyElk_MapIconData", "🌽"] },
  urso: { nome: "Urso", quem: "Urso-negro", isca: "comida", encher: "Repor a comida", icone: ["", "🐻"] },
  lobo: { nome: "Lobos", quem: "Lobo-cinzento", isca: "carcaça", encher: "Trocar a carcaça", icone: ["DA_DecoyLoneHowler_MapIconData", "🐺"] },
  porco: { nome: "Javali e queixada", quem: "Porco-feral e queixada", isca: "comida", encher: "Repor a comida", icone: ["", "🐗"] },
  antilope: { nome: "Antílopes e carneiros", quem: "Nilgai, órix, antilocapra, carneiro-selvagem e aoudad", isca: "ração", encher: "Repor a ração", icone: ["", "🐏"] },
  felino: { nome: "Felinos, coiote e raposa", quem: "Lince, puma, coiote e raposa", isca: "carne", encher: "Repor a carne", icone: ["", "🐆"] },
};
const grupoComedouros = L.layerGroup().addTo(mapa);
let comedouroTexto = "";
async function comedouro(acao, id, modelo) {
  const c = (ultimoEstado || {}).comedouros || {}, t = COMEDOUROS[((c.lista || []).find((m) => m.id === id) || {}).modelo] || COMEDOUROS.milho;
  if (acao === "desmontar" && !await perguntar("Desmontar este comedouro? O dinheiro não volta.", "Desmontar")) return;
  if (acao === "abastecer" && !await perguntar(`${t.encher} por $${fmt(c.preco_milho)}?`, "Sim")) return;
  mapa.closePopup();
  const r = await post("/api/comedouro", { acao, id, modelo }).catch(() => ({ ok: false, erro: "Sem resposta do app." }));
  if (!r.ok) perguntar(r.erro || "Não deu certo.", "Ok");
}
let comedouroAtual = "milho";
// escolhe o modelo e monta (no jogo, a F3 abre uma tela igual: bridge/comedouro_tela.py)
async function modoComedouro() {
  const c = (ultimoEstado || {}).comedouros || {}, n = (c.lista || []).length;
  let atual = comedouroAtual;
  const fundo = document.createElement("div");
  fundo.className = "pergunta-fundo";
  fundo.innerHTML = `<div class="pergunta com-janela" role="dialog" aria-modal="true" aria-label="Comedouro">
    <div class="com-modelos" role="radiogroup" aria-label="Modelo">${Object.entries(COMEDOUROS).map(([k, t]) =>
      `<button class="com-modelo" role="radio" data-modelo="${k}"><img src="/img/comedouro_${k}.jpg" alt="" width="420" height="280"><b>${t.nome}</b><small>${t.quem}</small></button>`).join("")}</div>
    <p>Montado 10 m à sua frente, por $${fmt(c.preco)} (${n} de ${c.max} nesta reserva). Atrai animais da região, sem som. Com você longe, continua chamando quem está a até 450 m dele. Eles continuam atentos a você: cheiro, barulho e tiro espantam. A isca dura 3 dias do jogo.\n\nNo jogo, a tecla F3 abre esta escolha na tela.\n\nAnimal que veio pelo comedouro pode não valer em contrato que proíbe chamariz.</p>
    <div class="pergunta-botoes"><button class="btn-papel cinza" data-r="0">Fechar</button><button class="btn-papel verde" data-r="1">Montar agora</button></div></div>`;
  const marcar = () => fundo.querySelectorAll(".com-modelo").forEach((b) => { b.classList.toggle("ativo", b.dataset.modelo === atual); b.setAttribute("aria-checked", b.dataset.modelo === atual); });
  const fechar = () => { fundo.remove(); document.removeEventListener("keydown", tecla); };
  const tecla = (e) => { if (e.key === "Escape") fechar(); };
  fundo.addEventListener("click", (e) => {
    const m = e.target.closest(".com-modelo"), r = e.target.dataset && e.target.dataset.r;
    if (m) { atual = comedouroAtual = m.dataset.modelo; marcar(); post("/api/comedouro", { acao: "modelo", modelo: atual }).catch(() => {}); return; }
    if (e.target === fundo || r === "0") return fechar();
    if (r === "1") {
      fechar();
      if (n >= c.max) return perguntar(`Você já tem ${c.max} comedouros nesta reserva. Desmonte um primeiro.`, "Ok");
      comedouro("montar", undefined, atual);
    }
  });
  document.addEventListener("keydown", tecla);
  document.body.appendChild(fundo);
  marcar();
  fundo.querySelector(".com-modelo.ativo").focus();
}
function desenharComedouros(d) {
  const c = d.comedouros || {}, lista = d.em_reserva ? c.lista || [] : [], b = $("btn-comedouro");
  comedouroAtual = c.modelo || "milho";
  if (b) b.style.display = c.ligado ? "" : "none";
  if ($("comedouro-n")) $("comedouro-n").textContent = `${lista.length}/${c.max || 10}`;
  const t = JSON.stringify([lista, c.ligado]);
  if (t === comedouroTexto) return;
  comedouroTexto = t;
  grupoComedouros.clearLayers();
  for (const m of lista) {
    const t = COMEDOUROS[m.modelo] || COMEDOUROS.milho;
    const sit = m.pendente ? "pagando…" : !c.ligado ? "desligado em Ajustes" : m.milho > 0 ? `${t.isca}: ${m.milho}%` : `sem ${t.isca}`;
    L.marker(toLL(m), { icon: L.divIcon({ className: "", html: `<div class="mk-barraca mk-comedouro ${m.pendente || !m.milho || !c.ligado ? "pendente" : ""}">${t.icone[0] ? imgMapa(t.icone[0], t.icone[1], "img-jogo") : t.icone[1]}</div>`, iconSize: [32, 32], iconAnchor: [16, 16] }), zIndexOffset: 390 })
      .bindTooltip(`${esc(m.nome)} (${sit})`)
      .bindPopup(`<div class="pp-caixa" style="text-align:center"><b>${esc(m.nome)}</b><br><small>${sit}${m.milho > 0 && !m.pendente ? `, acaba em ${fmt(Math.ceil(m.resta_h))} h do jogo` : ""}</small><br>
        <button class="btn-papel verde" style="margin-top:6px" onclick="comedouro('abastecer','${esc(m.id)}')" title="Chegue a menos de 30 m dele">${t.encher} ($${fmt(c.preco_milho)})</button><br>
        <button class="btn-papel" style="margin-top:6px" onclick="comedouro('desmontar','${esc(m.id)}')">Desmontar</button></div>`)
      .addTo(grupoComedouros);
  }
}

async function tirarPino() {
  $("btn-tirar-pino").style.display = "none";
  if (marcPino) { mapa.removeLayer(marcPino); marcPino = null; }
  await post("/api/pino/remover"); atualizar();
}

// ---- passar o tempo (igual dormir na cama do acampamento)
function horaTexto(h) { if (h == null) return "–"; h = ((h % 24) + 24) % 24; const m = Math.floor((h % 1) * 60); return `${Math.floor(h)}h${String(m).padStart(2, "0")}`; }
function abrirTempo() {
  const h = ultimoEstado?.estado?.hora;
  const op = (rot, sub, corpo) => `<button class="tempo-op" onclick='passarTempo(${JSON.stringify(corpo)})'><b>${rot}</b><small>${sub}</small></button>`;
  moModal(`<header class="mo-jan-topo"><div><h3>Passar o tempo</h3><small>${h != null ? `Agora no jogo: ${horaTexto(h)}. ` : ""}O jogo mostra a tela do tempo passando, como quando você dorme no acampamento.</small></div>
      <button class="mo-x" onclick="moFecharModal()">✕</button></header>
    <div class="mo-jan-corpo"><div class="tempo-grade">
      ${op("+1 hora", "um cochilo", { horas: 1 })}${op("+2 horas", "", { horas: 2 })}${op("+4 horas", "", { horas: 4 })}${op("+8 horas", "uma noite de sono", { horas: 8 })}
      ${op("Amanhecer", "até 6h20, animais ativos", { ate: 6 + 20 / 60 })}${op("Meio-dia", "até 12h", { ate: 12 })}
      ${op("Fim de tarde", "até 17h, animais ativos", { ate: 17 })}${op("Noite", "até 21h", { ate: 21 })}
    </div></div>`);
}
async function passarTempo(corpo) {
  const r = await post("/api/tempo", corpo);
  moFecharModal();
  if (!r.ok) perguntar(r.erro || "Não consegui passar o tempo.", "Entendi");
}
// o mapa segue o jogador; arrastar solta, o botão "Eu" volta a seguir
let seguindo = true;
function marcarSeguindo(v) { seguindo = v; const b = $("btn-eu"); if (b) b.classList.toggle("ativo", v); }
function centralizar() {
  marcarSeguindo(true);
  if (ultimoEstado?.estado?.pos) mapa.setView(toLL(ultimoEstado.estado.pos), Math.max(mapa.getZoom(), -1));
}
mapa.on("dragstart", () => marcarSeguindo(false));

$("f-pois").onchange = (e) => e.target.checked ? grupoPois.addTo(mapa) : mapa.removeLayer(grupoPois);
try { if (localStorage.getItem("hs3_tocas") === "0") setTimeout(() => { $("f-tocas").checked = false; mapa.removeLayer(grupoTocas); }, 0); } catch {}
$("f-tocas").onchange = (e) => { try { localStorage.setItem("hs3_tocas", e.target.checked ? "1" : "0"); } catch {} e.target.checked ? grupoTocas.addTo(mapa) : mapa.removeLayer(grupoTocas); };
$("f-zonas").onchange = (e) => { e.target.checked ? grupoZonas.addTo(mapa) : mapa.removeLayer(grupoZonas); carregarOcupadas(); };
$("f-zonas-nd").onchange = (e) => {
  try { localStorage.setItem("hs3_zonas_nd", e.target.checked ? "1" : "0"); } catch {}
  if (e.target.checked && !$("f-zonas").checked) { $("f-zonas").checked = true; grupoZonas.addTo(mapa); }   // ligar sem as zonas não mostraria nada
  carregarZonas(); ocupadasAssin = "x"; carregarOcupadas();
  if (mapa.hasLayer(grupoManejo)) carregarManejoMapa();
};
$("f-ocupadas").onchange = (e) => { try { localStorage.setItem("hs3_ocupadas", e.target.checked ? "1" : "0"); } catch {} ocupadasAssin = "x"; carregarOcupadas(); };
$("f-manejo").onchange = (e) => {
  $("mj-filtro").style.display = e.target.checked ? "" : "none";
  if (e.target.checked) { grupoManejo.addTo(mapa); manejoTexto = ""; carregarManejoMapa(); }
  else { mapa.removeLayer(grupoManejo); carregarZonas(); }
};
$("mj-filtro").onchange = () => { manejoTexto = ""; carregarManejoMapa(); };
setInterval(() => { if (!document.hidden) carregarManejoMapa(); }, 20000);
$("f-estr").onchange = (e) => e.target.checked ? grupoEstr.addTo(mapa) : mapa.removeLayer(grupoEstr);
$("f-animais").onchange = (e) => e.target.checked ? grupoAnimais.addTo(mapa) : mapa.removeLayer(grupoAnimais);
function atualizarAnimais(lista) {
  const vistos = new Set();
  const soFeridos = filtroManejo().feridos;
  for (const a of lista) {
    if (!a.pos) continue;
    if (soFeridos && (a.morto || a.alvejado?.estado !== "ferido")) continue;
    vistos.add(String(a.id));
    const sexo = a.sexo === 0 ? " macho" : a.sexo === 1 ? " femea" : "";
    const cls = a.morto ? "mk-animal morto" : `mk-animal${sexo}${a.lendario ? " lendario" : ""}${(a.genetica || 0) >= 0.9 ? " dourado" : ""}${a.ao_vivo ? "" : " velho"}${a.alvejado?.estado === "ferido" ? " ferido" : ""}`;
    const icone = L.divIcon({ className: "mov", html: `<div class="${cls}">${silhueta(a.grupo, a.especie)}${a.morto ? '<b class="mk-x">✕</b>' : ""}</div>`, iconSize: [24, 24], iconAnchor: [12, 12] });
    let m = marcAnimais[a.id];
    if (!m) {
      m = L.marker(toLL(a.pos), { icon: icone, riseOnHover: true });
      m.bindTooltip("", { className: "cartao-animal", direction: "right", offset: [16, 0], opacity: 1 });
      m.on("click", () => {
        if (fichaAuto.id === String(a.id) && m.isTooltipOpen()) { clearTimeout(fichaAuto.timer); fichaAuto.id = null; m.closeTooltip(); return; }
        centrarAnimal(m.getLatLng()); m.openTooltip(); mostrarZonasAnimal(String(a.id));
      });
      grupoAnimais.addLayer(m);
      marcAnimais[a.id] = m;
    } else {
      m.setLatLng(toLL(a.pos));
      if (m._cls !== cls) m.setIcon(icone);
    }
    m._cls = cls;
    m._rotulo = a.especie_nome || a.grupo_nome;
    if (m._morto !== !!a.morto && m.isTooltipOpen && m.isTooltipOpen()) m.closeTooltip();
    m._morto = !!a.morto;
    m.setTooltipContent(fichaAnimal(a));
  }
  for (const id of Object.keys(marcAnimais)) {
    if (!vistos.has(id)) { grupoAnimais.removeLayer(marcAnimais[id]); delete marcAnimais[id]; }
  }
}
// animal avistado agora: a ficha aparece sozinha por 10 s (clicar no ícone fecha); outro avistamento troca
let fichaAuto = { chave: null, timer: null, id: null };
function mostrarAvistado(u) {
  if (!u) return;
  const chave = u.id + ":" + u.ts;
  if (chave === fichaAuto.chave || Date.now() / 1000 - u.ts > 15) return;
  const m = marcAnimais[u.id];
  if (!m) return;                       // o ícone ainda não chegou: tenta no próximo segundo
  fichaAuto.chave = chave;
  const bom = rastreadoPorId(u.id);
  if (bom && ((bom.genetica || 0) >= 0.85 || bom.lendario))      // 03/12 (usuário): só texto, sem som nem voz
    moAviso(`${bom.lendario ? "Pelagem rara" : "Animal bom"}: ${bom.especie_nome || bom.grupo_nome}, genética ${pct(bom.genetica)}`, "ok");
  if (fichaAuto.id && marcAnimais[fichaAuto.id]) marcAnimais[fichaAuto.id].closeTooltip();
  clearTimeout(fichaAuto.timer);
  fichaAuto.id = u.id;
  centrarAnimal(m.getLatLng(), true);
  m.openTooltip();
  fichaAuto.timer = setTimeout(() => { if (marcAnimais[u.id]) marcAnimais[u.id].closeTooltip(); }, 10000);
}
mapa.on("zoomstart", () => $("mapa").classList.add("zoom"));
mapa.on("zoomend", () => setTimeout(() => $("mapa").classList.remove("zoom"), 60));

function atualizarMarcadores(d) {
  const st = d.estado || {};
  if (st.pos) {
    if (!marcJogador) { marcJogador = L.marker(toLL(st.pos), { icon: setaJogador(st.yaw), zIndexOffset: 1000 }).addTo(mapa).bindTooltip("Você"); yawSeta = st.yaw; }
    else if (Date.now() - posRapidaOk > 2000) { marcJogador.setLatLng(toLL(st.pos)); girarJogador(st.yaw); }   // mod antigo: 1 s
    if (seguindo && jaCentralizou && Date.now() > pausaSeguirAte) mapa.panTo(toLL(st.pos), { animate: true, duration: 0.5 });
    if (!jaCentralizou && nivelAtual) { mapa.setView(toLL(st.pos), -1); jaCentralizou = true; }
  }
  if (d.dias_reserva) { diasRes = d.dias_reserva; diasAqui = d.dias_aqui; }
  const pino = st.pino_jogo || d.pino_app;
  $("btn-tirar-pino").style.display = pino ? "" : "none";
  for (const b of ["btn-tempo", "btn-viagem", "btn-carro"]) $(b).style.display = d.em_reserva && d.reserva ? "" : "none";
  // 07/12 10h55: a data do jogo saiu (o jogo deixa o calendário parado em 1º nov, só a hora anda): Dia N do app + hora
  // 18/12: Ano N e Dia N do calendário dos bichos DESTA reserva (save do jogo); o contador do app só sem o save lido
  if (st.hora != null) {
    const an = d.ano_aqui;
    $("btn-tempo-hora").textContent = (an ? `Ano ${an.ano} · Dia ${an.dia} · ` : d.dia_jogo != null ? `Dia ${d.dia_jogo} · ` : "") + horaTexto(st.hora);
    $("btn-tempo").title = "Passar o tempo, como dormir na cama do acampamento" + (an ? `\nAno ${an.ano} dos bichos nesta reserva (${Math.round(an.fracao * 100)}% do ano). A virada vem ${faltaVirada(an.falta_h, an.falta_min_reais)}: todos ficam 1 ano mais velhos.` : "");
  }
  desenharClima(d);
  if (pino) {
    const rot = (d.pino_app && Math.abs(d.pino_app.x - pino.x) < 200 && Math.abs(d.pino_app.y - pino.y) < 200) ? d.pino_app.rotulo : "Ponto de rota rápido";
    if (!marcPino) marcPino = L.marker(toLL(pino), { icon: L.divIcon({ className: "", html: `<div class="mk-pino">${imgMapa("DA_QuickWaypoint_MapIconData", "📍", "img-jogo mk-img")}</div>`, iconSize: [30, 30], iconAnchor: [15, 30] }), zIndexOffset: 900 }).addTo(mapa);
    marcPino.setLatLng(toLL(pino)).bindTooltip(`${esc(rot)} · ${metros(distancia(st.pos, pino))}` + (tempoRotaTxt(d) ? `<br>${tempoRotaTxt(d)}` : ""));
  } else if (marcPino) { mapa.removeLayer(marcPino); marcPino = null; }
  // 04/12: andando sozinho o GPS mostra a rota que ele está fazendo
  const ra = d.rota_auto || {};
  desenharRota((ra.andando || ra.pedido) ? st.pos
    : (ra.modo_rota && ra.paradas.length) ? ra.paradas[0] : pino, st);
  desenharParadas(d);
  window._rastreados = d.rastreados || [];
  desenharBarracas(d);
  desenharComedouros(d);
  desenharCao(d);
  desenharMarcas(d);
  if (typeof desenharCameras === "function") desenharCameras(d);
  desenharLicencas(d);
  vigiarAvisos(d);
  grupoMissoes.clearLayers();
  for (const m of d.ativas) if (m.local && m.local.raio_m) {
    // área de busca (carcaça): círculo no tamanho real
    const c = toLL(m.local), borda = toLL({ x: m.local.x + m.local.raio_m * 100, y: m.local.y });
    L.circle(c, { radius: Math.abs(borda[1] - c[1]), color: "#d39a32", weight: 2, dashArray: "6 5", fillOpacity: 0.12 })
      .bindTooltip(`<b>${esc(m.titulo)}</b><br>${esc(m.local.nome)}`).addTo(grupoMissoes);
  }
  for (const m of d.ativas) if (m.local) {
    L.marker(toLL(m.local), { icon: L.divIcon({ className: "", html: `<div class="mk-missao">${imgMapa("DA_ContractZone_NavigationData", "🚩", "img-jogo mk-img")}</div>`, iconSize: [24, 24], iconAnchor: [4, 24] }) })
      .bindTooltip(`<b>${esc(m.titulo)}</b><br>${esc(m.local.nome)}`).addTo(grupoMissoes);
  }
  atualizarAnimais(d.rastreados || []);
  desenharSaude(d.saude_bandos);
  mostrarAvistado(d.ultimo_marcado);
}

// 04/12 (usuário): tempo real até o pino (ou pelas paradas) pela rota do andar automático: andando e correndo
function minTxt(s) { if (s == null) return "–"; const m = Math.round(s / 60); return m < 1 ? "<1 min" : m < 60 ? `${m} min` : `${Math.floor(m / 60)}h${String(m % 60).padStart(2, "0")}`; }
function tempoRotaTxt(d) { const t = d.rota_auto?.tempo; return t ? `andando ${minTxt(t.andando_s)} · correndo ${minTxt(t.correndo_s)}` : ""; }
function tempoRotaHud(d, pino, st) {
  const t = d.rota_auto?.tempo;
  const paradas = d.rota_auto?.modo_rota && d.rota_auto.paradas.length;
  if (t) return [paradas ? `Rota · ${paradas} parada${paradas === 1 ? "" : "s"}` : "Pino · pela rota", metros(t.m), tempoRotaTxt(d)];
  return ["Pino", pino && pino.x ? metros(distancia(st.pos, pino)) : "–", pino && pino.x ? "até o pino" : "nenhum pino"];
}
function distancia(a, b) { if (!a || !b) return null; return Math.hypot(a.x - b.x, a.y - b.y, (a.z || 0) - (b.z || 0)) / 100; }

// ------------------------------------------------------------------ contratos
function recompensa(m) { return `$${fmt(m.creditos_pagos ?? m.creditos)} <small>+${fmt(m.reputacao)} rep.${m.agente_nome ? ` · ${esc(m.agente_nome)}` : ""}</small>`; }

// 02/12: missão de tocaia do Earl: o alvo lido no jogo (censo do save)
function alvoTocaia(m) {
  const a = m.alvo;
  if (!a) return "";
  const partes = [a.sexo, a.idade, a.potencial != null && m.tocaia_earl !== "predador" ? `potencial ${a.potencial}%` : "", a.lendario ? "pelagem rara" : ""].filter(Boolean);
  const urg = m.urgente ? `<div class="of-meta toc-urgente">${imgMapa("DA_Clock_MapIconData", "⏳")} Urgente: veterano, pode morrer de velhice. ${(m.contados || []).length ? "Abatido ✔ · falta empalhar" : "1) abater · 2) empalhar"}</div>` : "";
  return urg + `<div class="of-meta toc-alvo">${imgMapa("DA_ArcheryRange_MapIconData", "🎯")} Alvo: ${esc(partes.join(" · "))} · o ponto da espreita é sugestão: atire de onde for melhor</div>`;
}
// 03/12: a oferta de tocaia acompanha o bicho (o app confere a cada 15 s): distância e tempos de agora
function indoTocaia(m) {
  if (!m.tocaia_earl) return "";
  let h = "";
  if (m.indo && m.status === "oferta") {
    const t = m.indo.chega_min ? ` · ele chega em ~${m.indo.chega_min} min${m.indo.voce_min != null ? `, você em ~${m.indo.voce_min} min` : ""}` : "";
    const folga = m.indo.chega_min && m.indo.voce_min != null ? m.indo.chega_min - m.indo.voce_min : null;
    const quando = m.indo.ts ? Math.max(0, Math.round(Date.now() / 1000 - m.indo.ts)) : null;
    const nota = folga == null ? "" : folga >= 5 ? "dá tempo com folga" : folga >= 2 ? "dá tempo, mas vá já" : "não dá mais tempo";
    h += `<div class="of-meta toc-indo">${imgTag("Animals.Clues.Type.Footprints", "🐾")} a ${m.indo.dist} m da zona de ${esc(m.indo.zona)} e indo para ela agora${t}${nota ? ` · <b class="toc-folga${folga < 2 ? " ruim" : folga < 5 ? " justa" : ""}">${nota}</b>` : ""}${quando != null ? ` <small>(lido há ${quando < 60 ? quando + " s" : Math.round(quando / 60) + " min"})</small>` : ""}</div>`;
  }
  if (m.prazo_min) {
    if (m.status === "ativa" && m.aceita_em) {
      const falta = Math.max(0, Math.round(m.prazo_min - (Date.now() / 1000 - m.aceita_em) / 60));
      h += `<div class="of-meta">${imgMapa("DA_Clock_MapIconData", "⏱")} faltam ${falta} min · desistir não tem multa</div>`;
    } else h += `<div class="of-meta">${imgMapa("DA_Clock_MapIconData", "⏱")} vale ${m.prazo_min} min depois de aceitar · desistir não tem multa · sai da lista se ele mudar de ideia</div>`;
  }
  return h;
}
function renderOfertas(d) {
  const of = d.ofertas;
  let html = of.map(m => `<div class="oferta">
      <div class="of-titulo">${esc(m.titulo)} ${m.dificuldade ? ` <span class="of-dif ${esc((m.dificuldade || "").normalize("NFD").replace(/[^a-z]/gi, "").toLowerCase())}">${esc(m.dificuldade)}</span>` : ""}</div>
      ${m.pedido ? `<div class="of-pedido"><b>Pedido de ${esc(m.pedido.quem)}.</b> ${esc(m.pedido.motivo)}</div>` : ""}
      <div class="of-fala">“${esc(m.fala)}”</div>
      <div class="of-meta">${esc(m.descricao)}${m.local ? ` · ${imgMapa("DA_ContractZone_NavigationData", "🚩")} ${esc(m.local.nome)}` : ""}</div>
      ${seloContrato(m)}
      ${alvoTocaia(m)}
      ${indoTocaia(m)}
      ${licencaTocaia(m)}
      <div class="of-rodape"><span class="recomp">${recompensa(m)}</span>
        <span>${m.tocaia && typeof verTocaiaMissao === "function" ? `<button class="btn-papel" onclick="verTocaiaMissao('${esc(m.tocaia.especie)}', ${m.tocaia.zona.x}, ${m.tocaia.zona.y}, '${esc(m.id)}')">Ver espreita</button>` : ""}
        <button class="btn-papel cinza" onclick="acao('recusar','${m.id}')">Outro</button>
        <button class="btn-papel verde" onclick="acao('aceitar','${m.id}')">${m.taxa ? `Aceitar · taxa $${fmt(m.taxa)}` : "Aceitar"}</button></span></div>
    </div>`).join("");
  if (of.length) html = `<div class="of-topo"><span>${of.length} contratos ${d.reserva ? "de " + esc(d.reserva) : "na mesa"}</span><button class="btn-papel cinza" onclick="renovarOfertas()">Trocar todos</button></div>` + html;
  if (!of.length) html = `<div class="vazio">${d.gerando ? "O Velho Earl está pensando em novos contratos…" : (d.em_reserva ? "Sem contratos no momento." : "Entre numa reserva para receber contratos.")}</div>`;
  else if (d.gerando) html += `<div class="sub">Preparando mais contratos…</div>`;
  poeHtml("ofertas", temporadaHtml(d.temporada) + html + outrasReservas(d));
}

// cada reserva guarda os próprios contratos; aqui só um resumo das outras
function outrasReservas(d) {
  const o = d.outras_reservas || [];
  if (!o.length) return "";
  return `<div class="outras-res">Guardados em outras reservas: ${o.map(c => `<b>${esc(c.reserva)}</b> ${c.ativas} ativo${c.ativas === 1 ? "" : "s"}, ${c.ofertas} na mesa`).join(" · ")}</div>`;
}

function renderAtivas(d) {
  const lista = d.ativas.map(m => `<div class="ativa">
      <div class="at-titulo"><span>${esc(m.titulo)}</span><span class="recomp">${recompensa(m)}</span></div>${seloContrato(m)}
      ${m.pedido ? `<div class="of-pedido"><b>Pedido de ${esc(m.pedido.quem)}.</b> ${esc(m.pedido.motivo)}</div>` : ""}
      <div class="of-meta">${esc(m.descricao)}</div>
      ${alvoTocaia(m)}${indoTocaia(m)}
      <div class="barra"><div style="width:${Math.min(100, 100 * m.progresso / m.meta)}%"></div></div>
      <div class="at-acoes"><span class="sub" style="margin-right:auto">${m.progresso}/${m.meta}</span>
        ${m.local ? `<button class="btn-papel" onclick="acao('focar','${m.id}')">${imgMapa("DA_QuickWaypoint_MapIconData", "📍")} Pino</button>` : ""}
        ${m.tocaia ? `<button class="btn-papel" onclick="montarMochilaMissao('${esc(m.tocaia.especie)}','${esc((m.alvo && m.alvo.especie_nome) || "o alvo").replace(/'/g, "")}','${m.id}')">${imgMapa("DA_LoadoutBench_MapIconData", "🎒")} Mochila</button>
          <button class="btn-papel verde" onclick="teleporteTocaia('${m.id}')">Teleportar</button>` : ""}
        <button class="btn-papel cinza" onclick="abandonar('${m.id}')" title="${m.tocaia_earl ? "Desistir da espreita não tem multa" : "Abortar tem penalidade de reputação e multa"}">${m.tocaia_earl ? "Desistir" : "Abortar"}</button></div>
    </div>`);
  const fim = d.finalizadas.slice(0, 3).map(m => `<div class="ativa concl"><div class="at-titulo"><span>${esc(m.titulo)}</span>
      <span class="estado-pg ${m.status === "paga" ? "ok" : ""}">${m.status === "paga" ? "Pago" : (m.enviado ? "Pagando…" : "Concluído")}</span></div>${m.pedido && m.pedido.obrigado ? `<div class="of-pedido">“${esc(m.pedido.obrigado)}” <b>${esc(m.pedido.quem)}</b></div>` : ""}</div>`);
  const jogo = (d.contratos_jogo || []).map(c => `<div class="ativa do-jogo">
      <div class="at-titulo"><span><span class="selo-jogo">JOGO</span> ${esc(c.titulo)}</span>${c.rastreado ? `<span class="selo-rastreio">Rastreando</span>` : ""}</div>
      <div class="of-meta">${esc(c.vendedor)}${c.dificuldade ? ` · ${esc(c.dificuldade)}` : ""}${c.reputacao ? ` · <b>+${c.reputacao} de reputação</b>` : ""}${c.sequencia ? ` · +${c.sequencia} na sequência` : ""}${c.tempo_min != null ? ` · ${imgMapa("DA_Clock_MapIconData", "⏱")} ${c.tempo_min} min restantes` : ""}</div>
      ${c.objetivos.map(o => `<div class="obj-jogo ${o.feito ? "feito" : ""}"><span>${o.feito ? "✔" : "▸"} ${esc(o.texto)}</span><b>${o.progresso} / ${o.meta}</b></div>
        <div class="barra"><div style="width:${Math.min(100, 100 * o.progresso / o.meta)}%"></div></div>`).join("")}
    </div>`);
  const partes = lista.concat(fim);
  if (jogo.length) partes.push(`<div class="sep-jogo">Contratos do jogo</div>`, ...jogo);
  poeHtml("ativas", (partes.join("") || `<div class="vazio">${d.reserva ? "Aceite um contrato do Velho Earl." : "Entre numa reserva: cada reserva tem os próprios contratos."}</div>`) + outrasReservas(d));
}

async function renovarOfertas() {
  const ids = (ultimoEstado?.ofertas || []).map(m => m.id);
  for (const id of ids) await post("/api/missoes/recusar", { id });
  await post("/api/missoes/gerar");
  moAviso("O Earl está preparando contratos novos.", "ok");
  atualizar();
}
async function acao(tipo, id) {
  const r = await post("/api/missoes/" + tipo, { id });
  if (!r.ok && r.erro) return moAviso(r.erro, "erro");
  if (tipo === "aceitar") { moAviso("Contrato aceito. Ele está em Em andamento.", "ok"); document.querySelector('.segmentos [data-seg="ativas"]').click(); }
  atualizar();
  // 06/12 (usuário): aceitou uma tocaia -> antes de fechar, mostra a missão com Teleportar e Montar mochila
  if (tipo === "aceitar" && r.tocaia) { tocaiaAceita(r.tocaia); return r; }
  // 04/12: um setup salvo serve melhor para a espécie do contrato: oferece trocar a mochila com um toque
  const s = tipo === "aceitar" && r.setup;
  if (s) {
    const agora = s.agora ? `A melhor arma da mochila agora (${s.arma_agora}) está ${s.agora === "fraca" ? "fraca" : "sem força"} para esse animal.`
      : "Nenhuma arma da mochila serve para esse animal.";
    if (await perguntar(`${agora} O setup "${s.nome}" tem ${s.arma} (${s.nivel === "boa" ? "boa" : "fraca"} a ${s.dist || 150} m). Trocar a mochila para ele?`, "Trocar"))
      moAcao({ acao: "setup_aplicar", idx: s.idx });
  }
  return r;
}

// ---- 06/12 (usuário): tocaia aceita -> missão + teleporte para o ponto + mochila pelas regras + esperar ele chegar
let tocaiaAberta = null;
function voltarTocaia(missao) { moFecharModal(); if (tocaiaAberta && tocaiaAberta.id === missao) tocaiaAceita(tocaiaAberta); }
function tocaiaAceita(t) {
  tocaiaAberta = t;
  const a = t.alvo || {};
  const quem = [t.especie_nome, a.sexo, a.idade, a.potencial != null ? `potencial ${a.potencial}%` : ""].filter(Boolean).join(" · ");
  const ind = t.indo && t.indo.chega_min ? `<p class="of-meta toc-indo">${imgTag("Animals.Clues.Type.Footprints", "🐾")} Ele está indo para a zona de ${esc(t.indo.zona || "")} e chega em ~${t.indo.chega_min} min.</p>` : "";
  moModal(`<header class="mo-jan-topo"><div><h3>Espreita aceita</h3><small>${esc(t.titulo || "")}${t.creditos ? ` · paga $${fmt(t.creditos)}` : ""}</small></div>
      <button class="mo-x" onclick="moFecharModal()">✕</button></header>
    <div class="mo-jan-corpo"><p class="of-meta toc-alvo">${imgMapa("DA_ArcheryRange_MapIconData", "🎯")} Alvo: ${esc(quem)}</p>${ind}
      <p class="mo-dica">O teleporte deixa você no ponto da espreita, do lado em que o vento não leva o seu cheiro até a zona.</p>
      <div id="toc-aceita-res"></div></div>
    <footer class="mo-jan-rodape"><button class="sec" onclick="moFecharModal()">Fechar</button>
      <button class="sec" onclick="montarMochilaMissao('${esc(t.especie)}', '${esc(t.especie_nome || "").replace(/'/g, "")}', '${esc(t.id)}')">Montar mochila</button>
      <button class="ok" onclick="teleporteTocaia('${esc(t.id)}')">Teleportar para o ponto</button></footer>`);
}
async function teleporteTocaia(id) {
  let r;
  try { r = await post("/api/tocaia_teleporte", { missao: id }); } catch { r = { ok: false, erro: "Sem resposta do app." }; }
  if (!r.ok) return moAviso(r.erro || "Não deu para teleportar.", "erro");
  moAviso(r.virou ? "Teleportando: o vento virou, você chega do outro lado da zona, com o vento a favor." : "Teleportando para o ponto da espreita…", "ok");
  if (typeof marcarSeguindo === "function") marcarSeguindo(true);
  const box = $("toc-aceita-res");
  if (box) box.innerHTML = r.esperar_ate != null
    ? `<p class="of-meta">Pelo horário da zona, ele chega por volta das ${esc(r.chegada || "")}.</p>
       <button class="btn-papel verde" onclick="esperarTocaia('${esc(id)}')">Esperar até ele chegar</button>`
    : `<p class="of-meta">Você está indo para o ponto. Espere ali: o jogo mostra o alvo vindo para a zona.</p>`;
}
async function esperarTocaia(id) {
  let r;
  try { r = await post("/api/tocaia_esperar", { missao: id }); } catch { r = { ok: false, erro: "Sem resposta do app." }; }
  moAviso(r.ok ? `Passando ${r.horas} h no jogo até perto da chegada dele…` : (r.erro || "Não deu certo."), r.ok ? "ok" : "erro");
  if (r.ok) moFecharModal();
}
// 06/12 22h43 (usuário): a arma mais forte e o calibre vêm do app; mira, ponta do cano e bipé do rifle o caçador escolhe
function rifleOpcoes() {
  let o = null;
  try { o = JSON.parse(localStorage.getItem("hs3_rifle_opcoes") || "null"); } catch { }
  return o && typeof o === "object" ? o : { mira: true, ponta: "", bipe: false };
}
function rifleOpcoesHtml(o) {
  return `<div class="mo-rifle"><b>No rifle:</b>
    <label><input type="checkbox" id="rf-mira" ${o.mira ? "checked" : ""} onchange="trocarRifleOpcoes()"> Mira</label>
    <label>Ponta do cano <select id="rf-ponta" onchange="trocarRifleOpcoes()">
      <option value="" ${!o.ponta ? "selected" : ""}>nada</option>
      <option value="silenciador" ${o.ponta === "silenciador" ? "selected" : ""}>Silenciador</option>
      <option value="freio" ${o.ponta === "freio" ? "selected" : ""}>Freio de boca</option></select></label>
    <label><input type="checkbox" id="rf-bipe" ${o.bipe ? "checked" : ""} onchange="trocarRifleOpcoes()"> Bipé</label>
    <small>Só entra o que você já tem. Espingarda fica sem mira.</small></div>`;
}
let mochilaAberta = null;
function trocarRifleOpcoes() {
  const o = { mira: !!($("rf-mira") || {}).checked, ponta: ($("rf-ponta") || {}).value || "", bipe: !!($("rf-bipe") || {}).checked };
  try { localStorage.setItem("hs3_rifle_opcoes", JSON.stringify(o)); } catch { }
  if (sugAberta) abrirSugestoes(sugAberta.alvos, sugAberta.missao, true);
  else if (mochilaAberta) montarMochilaMissao(mochilaAberta.tag, mochilaAberta.nome, mochilaAberta.missao, true);
}
// ---- 07/12 (usuário): Mochila automática = sugestões. Cada uma com Confirmar (vai para o jogo na hora), Descartar e
// o espaço (1 e 2 armas, 3 a 8 os outros itens). Abas: as suas e as de comprar. Arma e calibre mais fortes; nunca
// troca binóculo por telêmetro; só o que afeta a espécie. Nada é montado sozinho.
let sugAberta = null;
async function abrirSugestoes(alvos, missao, refazer) {
  alvos = (alvos || []).filter(a => a && a.tag);
  if (!alvos.length) return moAviso("Escolha uma espécie ou um contrato primeiro.", "erro");
  const ant = refazer && sugAberta ? sugAberta : null;
  sugAberta = { alvos, missao: missao || null, aba: ant ? ant.aba : "minhas", dados: {}, feitos: ant ? ant.feitos : {},
                espacos: ant ? ant.espacos : {}, erro: null };
  const rifle = rifleOpcoes();
  for (const a of alvos) {
    let r;
    try { r = await post("/api/mochila", { acao: "sugestoes", tag: a.tag, rifle }); } catch { r = { ok: false, erro: "O app não respondeu." }; }
    if (!r.ok) { sugAberta.erro = r.erro || "Não deu certo."; continue; }
    r.nome = a.nome || r.nome;
    sugAberta.dados[a.tag] = r;
  }
  if (!Object.keys(sugAberta.dados).length) { const e = sugAberta.erro; sugAberta = null; return moAviso(e || "Não deu certo.", "erro"); }
  desenharSugestoes(!refazer || !$("sug-corpo"));
}
function sugChave(tag, s) { return tag + "|" + s.chave; }
function sugLinha(tag, d, s, comprar) {
  const k = sugChave(tag, s), feito = sugAberta.feitos[k];
  if (feito === "descartada") return "";
  const arma = s.tipo === "arma";
  const lista = arma ? d.espacos_arma : d.espacos_obj;
  const esp = sugAberta.espacos[k] || s.espaco || (lista[0] || {}).n;
  const ops = lista.map(e => `<option value="${e.n}" ${e.n === esp ? "selected" : ""}>Espaço ${e.n}${e.nome ? " · sai " + esc(e.nome) : " · livre"}</option>`).join("");
  const titulo = arma ? `${esc(s.tipo_arma || "Arma")} · <b>${esc(s.nome)}</b>` : `${esc({ chamador: "Chamador", chamariz: "Chamariz" }[s.papel] || "Item")} · <b>${esc(s.nome)}</b>`;
  const sub = arma ? `munição ${esc(s.municao_nome || "?")}${s.calibre ? ` (${esc(s.calibre)})` : ""}${s.slot_atual && s.slot_atual !== esp ? ` · hoje no espaço ${s.slot_atual}` : ""}` : "";
  const preco = comprar ? (s.comprar_arma || s.comprar_item ? ` · $${fmt(s.preco || 0)}` : "") + (s.comprar_municao ? " + munição" : "") : "";
  return `<li class="sug-item ${feito ? "feito" : ""}">${moFoto(s)}<div class="sug-info"><span>${titulo}${preco}</span><small>${sub}</small></div>
    <select class="sug-esp" ${feito ? "disabled" : ""} onchange="sugAberta.espacos['${esc(k)}']=+this.value">${ops}</select>
    ${feito ? `<span class="mo-selo sim">enviado</span>`
      : `<button class="btn-papel verde" onclick="sugConfirmar('${esc(tag)}','${esc(s.chave)}',${comprar ? "true" : "false"})">✓ ${comprar ? "Comprar e pôr" : "Confirmar"}</button>
         <button class="btn-papel" onclick="sugAberta.feitos['${esc(k)}']='descartada';desenharSugestoes()">✕ Descartar</button>`}</li>`;
}
function desenharSugestoes(abrir) {
  const S = sugAberta;
  if (!S) return;
  const aba = S.aba;
  let nMinhas = 0, nComprar = 0, corpo = "";
  for (const a of S.alvos) {
    const d = S.dados[a.tag];
    if (!d) continue;
    const vivo = (l) => l.filter(s => S.feitos[sugChave(a.tag, s)] !== "descartada");
    nMinhas += vivo(d.minhas).length; nComprar += vivo(d.comprar).length;
    const lista = aba === "comprar" ? d.comprar : d.minhas;
    const linhas = lista.map(s => sugLinha(a.tag, d, s, aba === "comprar")).join("");
    corpo += `<section class="sug-esp-sec">${S.alvos.length > 1 ? `<h4>${esc(d.nome || a.nome)}</h4>` : ""}
      ${linhas ? `<ul class="sug-lista">${linhas}</ul>` : `<p class="mo-dica">${aba === "comprar" ? "Nada na loja deixa a sua mochila mais forte para esta espécie."
        : "Nada para trocar: a sua mochila já tem a arma e o calibre mais fortes que você tem para esta espécie."}</p>`}</section>`;
  }
  const abas = `<div class="loja-secoes sug-abas"><button class="${aba === "minhas" ? "ativo" : ""}" onclick="sugAberta.aba='minhas';desenharSugestoes()">As suas (${nMinhas})</button>
    <button class="${aba === "comprar" ? "ativo" : ""}" onclick="sugAberta.aba='comprar';desenharSugestoes()">Comprar (${nComprar})</button></div>`;
  const html = `<div id="sug-corpo">${abas}${aba === "minhas" ? rifleOpcoesHtml(rifleOpcoes()) : ""}${corpo}
    <p class="mo-dica">Arma e calibre mais fortes para a espécie, e o chamador e o chamariz dela. Binóculo e telêmetro não saem.
    Cada troca vai para o jogo quando você confirma; nada é montado sozinho.</p></div>`;
  if (!abrir && $("sug-corpo")) { $("sug-corpo").outerHTML = html; return; }
  const nomes = S.alvos.map(a => (S.dados[a.tag] || {}).nome || a.nome).filter(Boolean).join(", ");
  moModal(`<header class="mo-jan-topo"><div><h3>Mochila automática</h3><small>Sugestões para ${esc(nomes)}</small></div>
      <button class="mo-x" onclick="sugAberta = null; moFecharModal()">✕</button></header>
    <div class="mo-jan-corpo">${html}</div>
    <footer class="mo-jan-rodape"><button class="sec" onclick="sugAberta = null; moFecharModal()">Fechar</button></footer>`);
}
async function sugConfirmar(tag, chave, comprar) {
  const S = sugAberta;
  const d = S && S.dados[tag];
  const s = d && [...d.minhas, ...d.comprar].find(x => x.chave === chave);
  if (!s) return;
  const k = sugChave(tag, s);
  const espaco = S.espacos[k] || s.espaco;
  if (!espaco) return moAviso("Escolha o espaço.", "erro");
  if (comprar && !await perguntar(`Comprar ${s.nome}${s.comprar_municao ? " e a munição" : ""} na loja do jogo${s.preco ? ` ($${fmt(s.preco)}${s.comprar_municao ? " + munição" : ""})` : ""} e pôr no espaço ${espaco}?`, "Comprar e pôr")) return;
  let r;
  try { r = await post("/api/mochila", { acao: "sugestao", tag, s: Object.assign({}, s, { espaco }) }); } catch { return moAviso("O app não respondeu.", "erro"); }
  if (!r.ok) return moAviso(r.erro || "Não deu certo.", "erro");
  if (sugAberta === S) { S.feitos[k] = "ok"; desenharSugestoes(); }
  moAviso(r.nada ? "Nada para mudar: já está assim no jogo." : `Enviado para o jogo${r.trocas > 1 ? ` (${r.trocas} trocas)` : ""}…`, "ok");
  const seg = r.segundos || 3;
  if (typeof abaAtual !== "undefined" && abaAtual === "armario") setTimeout(() => renderArmario(true), (seg + 2) * 1000);
}
async function montarMochilaMissao(tag, nome, missao, refazer) {
  if (!refazer) return abrirSugestoes([{ tag, nome }], missao);
  const rifle = rifleOpcoes();
  const espacosEscolhidos = refazer && mochilaAberta ? mochilaAberta.espacos : null;    // escolha do espaço feita aqui
  mochilaAberta = { tag, nome, missao, espacos: espacosEscolhidos };
  let r;
  try { r = await post("/api/mochila", { acao: "kit_previa", tag, rifle }); } catch { return moAviso("O app não respondeu.", "erro"); }
  if (!r.ok) return moAviso(r.erro || "Não deu certo.", "erro");
  // 07/12: você escolhe o espaço de cada arma; refaz a prévia com a escolha
  if (espacosEscolhidos && (r.armas || []).length) {
    moAplicarEspacos(r.escolha, espacosEscolhidos);
    try { r = await post("/api/mochila", { acao: "kit_previa", tag, escolha: r.escolha }); } catch { return moAviso("O app não respondeu.", "erro"); }
    if (!r.ok) return moAviso(r.erro || "Não deu certo.", "erro");
  }
  mochilaAberta.escolha = r.escolha;
  mochilaAberta.armas = (r.armas || []).map(a => ({ arma: a.arma, nome: a.nome, espaco: a.espaco }));
  mochilaAberta.lista_espacos = r.espacos || [];
  if (!tocaiaAberta || tocaiaAberta.id !== missao) tocaiaAberta = null;
  const CL = { predador: "predador: espingarda no espaço 1 e rifle no espaço 2", grande: "animal grande: arma no espaço 2",
    pequeno: "animal pequeno/médio: arma no espaço 1" };
  const linhas = r.resumo.length ? r.resumo.map(x => `<li><span class="mo-li-onde">${esc(x.onde)}</span>${x.sai ? `<s>${esc(x.sai)}</s> → ` : ""}<b>${esc(x.entra)}</b></li>`).join("")
    : `<li>A mochila já está pronta para ${esc(nome)}.</li>`;
  const corpo = `<div class="mo-jan-corpo">${rifleOpcoesHtml(rifle)}${moEspacosHtml(mochilaAberta.armas, mochilaAberta.lista_espacos, "moKitEspaco")}<ul class="mo-lista-plano" id="mo-plano-lista">${linhas}</ul>
      <p class="mo-dica">A arma e o calibre mais fortes que você tem para ele, o chamador e o chamariz da espécie (se ela usa e você tem). Cheiro, isca e o resto ficam como estão.
      ${missao ? "Quando a missão acabar (ou você desistir), a mochila volta sozinha para como está agora." : ""}</p></div>`;
  if (refazer && $("mo-plano-lista")) {
    $("mo-plano-lista").innerHTML = linhas;
    if ($("mo-espacos")) $("mo-espacos").outerHTML = moEspacosHtml(mochilaAberta.armas, mochilaAberta.lista_espacos, "moKitEspaco");
    return;
  }
  moModal(`<header class="mo-jan-topo"><div><h3>Mochila para ${esc(nome)}</h3><small>${esc(CL[r.classe] || "")}</small></div>
      <button class="mo-x" onclick="mochilaAberta = null; moFecharModal()">✕</button></header>${corpo}
    <footer class="mo-jan-rodape"><button class="sec" onclick="mochilaAberta = null; voltarTocaia('${esc(missao || "")}')">Cancelar</button>
      <button class="ok" onclick="moKitMontar()">Montar agora</button></footer>`);
}
function moAplicarEspacos(escolha, espacos) {
  if (!escolha || !espacos) return;
  if (escolha.armas) escolha.armas.forEach(w => { if (espacos[w.arma]) w.espaco = espacos[w.arma]; });
  else if (escolha.arma && espacos[escolha.arma]) escolha.espaco = espacos[escolha.arma];
}
function moKitEspaco(i, n) {
  const m = mochilaAberta;
  if (!m || !m.armas) return;
  moTrocaEspaco(m.armas, i, n);
  m.espacos = Object.fromEntries(m.armas.map(a => [a.arma, a.espaco]));
  montarMochilaMissao(m.tag, m.nome, m.missao, true);
}
function moKitMontar() {
  const m = mochilaAberta;
  if (!m) return;
  mochilaAberta = null;
  voltarTocaia(m.missao || "");
  if (m.espacos) moAplicarEspacos(m.escolha, m.espacos);
  moAcao(Object.assign({ acao: "kit", tag: m.tag, escolha: m.escolha }, m.missao ? { missao: m.missao } : {}));
}
// licença da espécie do alvo, antes de aceitar (06/12)
function licencaTocaia(m) {
  const l = m.licenca;
  if (!l || l.ilimitada || (l.tem && l.restam > 0)) return "";
  const nome = (m.alvo && m.alvo.especie_nome) || "esta espécie";
  return `<div class="of-meta toc-cruza">⚠ ${l.tem ? "A licença desta espécie acabou" : "Você não tem licença desta espécie"} nesta reserva.
    ${l.comprar_aqui ? `<button class="btn-papel verde" onclick="comprarLicencaLoja('${esc(l.tag)}','${esc(nome).replace(/'/g, "")}',${l.preco || 0},${l.max || 0})">Comprar licença · $${fmt(l.preco)}</button>` : ""}</div>`;
}

// ------------------------------------------------------------------ 15/12: Earl › Dicas para iniciantes
// (no lugar da caixa de perguntas ao Earl). Busca ao abrir a aba; a parte "Suas armas" muda com a reserva.
let dicasIniAbertas = new Set(["comeco"]);
async function renderIniciantes() {
  const el = $("dicas-ini");
  if (!el) return;
  let d;
  try { d = await fetch("/api/iniciantes").then(r => r.json()); } catch (e) { return; }
  const lista = it => `<ul class="ini-lista">${(it || []).map(t => `<li>${esc(t)}</li>`).join("")}</ul>`;
  const armas = s => (s.armas || []).map(a => `<div class="ini-arma">
      ${a.arma ? `<div class="ini-arma-topo">${a.imagem ? `<img src="${esc(a.imagem)}" alt="" loading="lazy" onerror="this.remove()">` : ""}
        <b>${esc(a.arma)}</b>${a.inicial ? `<span class="ini-selo">veio com o jogo</span>` : ""}${a.mochila ? `<span class="ini-selo">na mochila</span>` : ""}</div>` : ""}
      <ul class="ini-lista ini-esp">${a.especies.map(e => `<li><b>${esc(e.nome)}</b> · ${esc(e.municao)}</li>`).join("")}</ul></div>`).join("");
  el.innerHTML = `<h3 class="ini-titulo">Dicas para iniciantes</h3>`
    + (d.secoes || []).map(s => `<details class="ini-sec" data-id="${esc(s.id)}" ${dicasIniAbertas.has(s.id) ? "open" : ""}>
        <summary>${esc(s.titulo)}</summary>${armas(s)}${lista(s.itens)}</details>`).join("");
  el.querySelectorAll("details.ini-sec").forEach(x => x.addEventListener("toggle", () => {
    if (x.open) dicasIniAbertas.add(x.dataset.id); else dicasIniAbertas.delete(x.dataset.id);
  }));
}

// ------------------------------------------------------------------ atualização do programa
let ultimaAtualizacao = null, atualizando = false, versaoAntes = null, versaoPagina = null;
let nomeJogador = null;          // nome do caçador no jogo (ex.: Fulano_Silva), vindo do mod
function mostrarAtualizacao(a, versao) {
  ultimaAtualizacao = a;
  $("versao").textContent = "v" + versao;
  const b = $("btn-atualizar");
  if (!a) return;
  b.classList.toggle("nova", !!a.disponivel);
  const m = $("btn-menu"); if (m) m.classList.toggle("tem-nova", !!a.disponivel);   // bolinha no ☰ quando há versão nova
  b.disabled = ["baixando", "reiniciando", "verificando"].includes(a.estado);
  b.title = a.erro || "";
  b.textContent = a.estado === "baixando" ? "Baixando…" : a.estado === "reiniciando" ? "Reiniciando…"
    : a.estado === "verificando" ? "Verificando…" : a.disponivel ? `Atualizar para v${a.nova}${a.teste ? " (teste)" : ""}` : "Procurar atualização";
}
// 08/12: aviso de versão nova assim que o app abre (uma vez por abertura; "Depois" deixa para a próxima)
let avisoVersaoMostrado = false;
function avisarVersaoNova(a) {
  if (avisoVersaoMostrado || atualizando || !a || !a.disponivel || a.estado !== "parado") return;
  if (document.querySelector(".mo-modal")) return;                 // espera fechar a janela que estiver aberta
  if (!a.resumo_pronto) return;                                    // ainda lendo o que a versão traz
  avisoVersaoMostrado = true;
  const r = a.resumo, jogoAberto = !!(ultimoEstado && ultimoEstado.conectado);
  const linha = (icone, titulo, texto, forte) => `<div class="av-linha${forte ? " forte" : ""}"><span>${icone}</span><div><b>${titulo}</b><small>${texto}</small></div></div>`;
  const jogo = !r ? linha(imgMapa("DA_Hub_MapIconData", "🎮"), "Jogo", "Se o jogo estiver aberto, feche e abra depois de atualizar, por garantia.", false)
    : r.jogo ? linha(imgMapa("DA_Hub_MapIconData", "🎮"), "Jogo: precisa fechar e abrir", jogoAberto ? "O jogo está aberto: atualize, feche o jogo e abra de novo para valer tudo." : "Vale na próxima vez que você abrir o jogo.", true)
    : linha(imgMapa("DA_Hub_MapIconData", "🎮"), "Jogo: não precisa fechar", "Pode atualizar com o jogo aberto.", false);
  const cel = !r ? "" : r.celular ? linha("📱", "Celular: precisa reinstalar o app", "Depois de atualizar, abra ☰ → Abrir no celular e instale de novo pelo QR code de baixo.", true)
    : linha("📱", "Celular: não precisa reinstalar", "O app do celular continua o mesmo; só recarrega a tela.", false);
  const novid = r && r.novidades.length ? `<h4 class="av-tit">O que esta versão traz</h4>` + r.novidades.map(n =>
    `<h4>${esc(n.titulo)}</h4><ul>${n.itens.map(t => `<li>${esc(t)}</li>`).join("")}</ul>`).join("") : "";
  moModal(`<header class="mo-jan-topo"><div><h3>Tem versão nova do app</h3><small>v${esc(a.atual)} → v${esc(a.nova)}${a.teste ? " (teste)" : ""}</small></div>
      <button class="mo-x" onclick="moFecharModal()">✕</button></header>
    <div class="mo-jan-corpo novidades"><div class="av-linhas">${jogo}
      ${linha("💻", "App do PC: reinicia sozinho", "Leva alguns minutos para baixar e reabrir. Depois abre a janela O que mudou.", false)}${cel}</div>
      ${novid}
      <div style="text-align:right;margin-top:12px"><button class="btn-papel" onclick="moFecharModal()">Depois</button>
        <button class="btn-papel verde" onclick="moFecharModal();atualizarJa()">Atualizar agora</button></div></div>`);
}
async function atualizarJa() {
  atualizando = true; versaoAntes = ultimoEstado && ultimoEstado.versao;
  await post("/api/atualizar");
}
async function clicarAtualizar() {
  const a = ultimaAtualizacao;
  if (a && a.disponivel) {
    if (!await perguntar(`Atualizar para a versão ${a.nova}?\n\nO programa reinicia sozinho em alguns segundos. A parte do mod vale na próxima vez que você abrir o jogo.`)) return;
    atualizando = true; versaoAntes = ultimoEstado && ultimoEstado.versao;
    await post("/api/atualizar");
  } else {
    $("btn-atualizar").textContent = "Verificando…";
    const r = await post("/api/verificar");
    mostrarAtualizacao(r, r.atual);
    if (r.erro) moAviso(r.erro, "erro");
    else if (!r.disponivel) moAviso(`Você já está na versão mais recente (v${r.atual}).`, "ok");
  }
}
async function abandonar(id) {
  const m = (ultimoEstado?.ativas || []).find(x => x.id === id) || {};
  if (m.tocaia_earl) {           // 03/12: tocaia depende do bicho; desistir não tem multa
    if (await perguntar(`Desistir de "${m.titulo || "esta espreita"}"?\n\nSem multa e sem perder reputação.`, "Desistir da espreita")) acao("abandonar", id);
    return;
  }
  const perda = Math.max(3, Math.floor((m.reputacao || 0) / 2)), multa = Math.max(20, Math.round((m.creditos || 0) * 0.1));
  if (await perguntar(`Abortar "${m.titulo || "este contrato"}"?\n\nPenalidades:\n• −${perda} de reputação com ${m.agente_nome || "o agente"}\n• multa de $${fmt(multa)}\n• o Earl não oferece contratos de ${m.agente_nome || "desse agente"} até o próximo dia do jogo`, "Abortar contrato")) acao("abandonar", id);
}
// confirmação dentro do app (o confirm() do navegador não aparece no app do celular)
function perguntar(texto, sim = "Confirmar") {
  return new Promise((fim) => {
    const fundo = document.createElement("div");
    fundo.className = "pergunta-fundo";
    fundo.innerHTML = `<div class="pergunta" role="dialog" aria-modal="true"><p></p>
      <div class="pergunta-botoes"><button class="btn-papel cinza" data-r="0">Cancelar</button><button class="btn-papel verde" data-r="1"></button></div></div>`;
    fundo.querySelector("p").textContent = texto;
    fundo.querySelector('[data-r="1"]').textContent = sim;
    const fechar = (r) => { fundo.remove(); document.removeEventListener("keydown", tecla); fim(r); };
    const tecla = (e) => { if (e.key === "Escape") fechar(false); if (e.key === "Enter") fechar(true); };
    fundo.addEventListener("click", (e) => { if (e.target === fundo) fechar(false); const r = e.target.dataset && e.target.dataset.r; if (r) fechar(r === "1"); });
    document.addEventListener("keydown", tecla);
    document.body.appendChild(fundo);
    fundo.querySelector('[data-r="1"]').focus();
  });
}
async function sair() {
  if (!await perguntar("Fechar o HS3 Companion?")) return;
  try { await post("/api/sair"); } catch {}
  document.body.innerHTML = '<div style="padding:60px;text-align:center;font-family:Georgia;font-size:22px;color:#e9dcbc">HS3 Companion fechado. Pode fechar esta janela.</div>';
  setTimeout(() => window.close(), 800);
}

// ------------------------------------------------------------------ painel
// 30/12 18h09 (dono: "a ficha acusou dia 60, mas no Texas é dia 17"): o contador do app é um só para todos os mapas; aqui ele vira o dia
// do calendário da reserva do registro (sem reserva: a de agora). A conta é a mesma de bridge/dia_reserva.py
let diasRes = {}, diasAqui = null;
function diaR(n, reserva) {
  if (typeof n !== "number") return n;
  const nv = diasRes[reserva] ? reserva : (reserva && Object.keys(diasRes).find(k => nomeMapa(k) === nomeMapa(reserva))) || diasAqui;
  const t = diasRes[nv];
  if (!t) return n;
  if (t[n] != null) return t[n];
  const ks = Object.keys(t).map(Number).sort((a, b) => a - b), antes = ks.filter(k => k < n).pop(), depois = ks.find(k => k > n);
  if (antes == null) return depois == null ? n : Math.max(1, t[depois] - (depois - n));
  const v = t[antes] + n - antes;
  return depois == null ? v : Math.min(v, t[depois]);
}
function nomeMapa(m) {
  const t = (m || "").toLowerCase();
  return t.includes("texas") ? "Texas" : t.includes("colorado") ? "Colorado" : (t.includes("hub") ? "Cabana" : (m || "–"));
}

async function atualizar() {
  let d;
  try { d = await (await fetch("/api/estado" + (pesadoV ? "?pv=" + pesadoV : ""))).json(); }
  catch {
    $("led").className = "led";
    $("conexao-txt").textContent = atualizando ? "Atualizando, aguarde…" : "HS3Companion.exe fechado";
    return;
  }
  if (atualizando && versaoAntes && d.versao !== versaoAntes) { location.reload(); return; }
  // 12/12 (usuário: "ainda aparece apenas 1 ícone de cachorro"): a atualização feita por outra janela (ou pelo celular)
  // deixava esta com a página antiga. Agora toda janela aberta recarrega quando o app volta com outra versão.
  if (d.versao && versaoPagina && d.versao !== versaoPagina) { location.reload(); return; }
  if (d.versao && !versaoPagina) versaoPagina = d.versao;
  // 06/12 23h46 (usuário: "o app tá muito pesado"): abates e estatísticas só vêm quando mudam
  const pesadoNovo = d.abates !== undefined;
  if (!pesadoNovo && ultimoEstado) { d.abates = ultimoEstado.abates || []; d.estatisticas = ultimoEstado.estatisticas || {}; }
  if (!d.abates) d.abates = [];
  pesadoV = d.pesado_v || null;
  ultimoEstado = d;
  if (typeof hiCirculoPrincipal === "function") hiCirculoPrincipal(d.historia_circulo);
  mostrarAtualizacao(d.atualizacao, d.versao);
  if (novidadesChecadas) avisarVersaoNova(d.atualizacao);          // depois do "O que mudou", se houver
  const st = d.estado || {};
  $("led").className = "led " + (d.em_reserva ? "on" : d.conectado ? "meio" : "");
  nomeJogador = d.jogador || nomeJogador;
  $("conexao-txt").textContent = d.em_reserva ? (nomeJogador ? `${nomeJogador} na reserva` : "Conectado ao jogo") : d.conectado ? "Jogo aberto, fora da reserva" : "Jogo fechado";
  const tc = document.querySelector("#pag-cacadas .pag-topo h2, .pag-topo h2[data-ajuda='cacadas']");
  if (tc && nomeJogador) tc.textContent = `Caçadas de ${nomeJogador}`;
  $("nome-reserva").textContent = d.em_reserva ? nomeMapa(st.mapa) : d.conectado ? "No acampamento" : "Aguardando o jogo";

  // placas
  const moedas = st.moedas || {};
  $("p-saldo").textContent = moedas["Currency.Credits"] !== undefined ? "$" + fmt(moedas["Currency.Credits"]) : "–";
  const pt = d.patente;
  $("p-patente").textContent = pt.patente;
  $("p-patente-barra").style.width = (pt.progresso * 100) + "%";
  $("p-patente-sub").textContent = pt.proxima ? `faltam ${fmt(pt.faltam)} pts para ${pt.proxima}` : `${fmt(pt.pontos)} pts`;
  $("f-voltar").checked = !!d.config?.voltar_ao_ultimo_local;
  $("f-sede").checked = d.config?.carro_pela_sede !== false;
  $("f-abatidos").checked = d.config?.mostrar_abatidos !== false;
  $("f-hud").checked = d.config?.contratos_no_jogo !== false;
  $("aviso-teleporte").textContent = d.aviso_teleporte || "";
  const ag = d.agentes || [];
  agentesDados = ag; earlDados = d.earl || null; agendaDados = d.agenda || [];
  renderReputacao();
  renderFeitos(d.contratos_feitos || []);
  const total = ag.reduce((t, a) => t + a.valor, 0);
  $("p-rep").textContent = ag.length ? `${fmt(total)}` : "–";
  $("p-rep").title = ag.map(a => `${a.nome}: nível ${a.nivel} (${a.valor})`).join("\n");
  const nAndamento = d.ativas.length + (d.contratos_jogo || []).length;
  $("p-contratos").textContent = nAndamento || "";
  $("n-ofertas").textContent = d.ofertas.length || "";
  const campo = Object.entries(st.pontos_campo || {}).find(([k]) => st.mapa && k.toLowerCase().includes(nomeMapa(st.mapa).toLowerCase()));
  $("p-campo").textContent = campo ? fmt(campo[1]) : "–";
  $("p-campo").parentElement.hidden = !campo;           // 03/12: sem pontos da reserva, o quadro some do topo

  // mapa
  atualizarMapaBase(d.mapa);
  let aviso = "";
  if (!d.pasta_mod_existe) aviso = `Pasta do mod não encontrada:<br><small>${esc(d.pasta_mod)}</small>`;
  else if (!d.conectado) aviso = "Abra o jogo para carregar o mapa.";
  else if (!d.mapa?.imagem) aviso = d.em_reserva ? "Preparando o mapa da reserva…" : "Entre numa reserva para ver o mapa.";
  $("mapa-aviso").innerHTML = aviso;
  atualizarMarcadores(d);

  // NPC
  const npc = d.npc;
  $("npc-nome").textContent = npc.nome;
  $("npc-funcao").textContent = npc.funcao;
  $("npc-frase").textContent = "“" + npc.frase + "”";
  renderOfertas(d); renderAtivas(d);

  // telemetria
  const prox = (d.rastreados || []).find(a => a.distancia_m !== null);
  const pino = st.pino_jogo && st.pino_jogo.x ? st.pino_jogo : d.pino_app;
  const hud = [
    ["Posição", st.pos ? `${Math.round(st.pos.x / 100)} · ${Math.round(st.pos.y / 100)}` : "–", st.pos ? `altitude ${Math.round(st.pos.z / 100)} m` : ""],
    ["Animais rastreados", fmt((d.rastreados || []).length), prox ? `mais perto: ${esc(prox.especie_nome || prox.grupo_nome)}, ${metros(prox.distancia_m)}` : "marque com o binóculo"],
    tempoRotaHud(d, pino, st),
  ];
  poeHtml("telemetria", d.em_reserva ? hud.map(([k, v, s]) => `<div class="hud-item"><span>${k}</span><b>${v}</b><small>${s}</small></div>`).join("") : "");
  const s = d.estatisticas || {};
  if (pesadoNovo || !document.getElementById("diario")._h) {
  poeHtml("diario", [
    ["Abates", fmt(s.total_abates)], ["Distância média", metros(s.distancia_media)], ["Tiro mais longo", metros(s.distancia_maxima)],
    ["Melhor genética", s.melhor_genetica ? `${pct(s.melhor_genetica.genetica)}<small>${esc(s.melhor_genetica.especie)}</small>` : "–"],
    ["Contratos concluídos", fmt(s.missoes_concluidas)], ["Créditos de contratos", fmt(s.creditos_ganhos)],
  ].map(([k, v]) => `<span>${k}</span><b>${v}</b>`).join(""));
  }
  const barras = (lista, id) => {
    const max = Math.max(1, ...lista.map(x => x[1]));
    poeHtml(id, lista.slice(0, 8).map(([n, v]) => `<div class="barra-lin"><span>${esc(n)}</span><i style="--p:${100 * v / max}%"></i><b>${v}</b></div>`).join("")
      || `<p class="vazio">Nenhum abate ainda.</p>`);
  };
  const se = d.sessao || {};
  const linhaSessao = (r, titulo) => `<div class="sess"><b>${titulo}</b><span>${r.minutos} min de jogo</span><span>${r.abates} abate${r.abates === 1 ? "" : "s"}</span>
      <span>${r.avistados || 0} marcado${r.avistados === 1 ? "" : "s"} no binóculo</span><span>${r.contratos} contrato${r.contratos === 1 ? "" : "s"} pago${r.contratos === 1 ? "" : "s"}</span>
      ${r.creditos != null ? `<span class="${r.creditos >= 0 ? "pos" : "neg"}">${r.creditos >= 0 ? "+" : "−"}$${fmt(Math.abs(r.creditos))}</span>` : ""}</div>
      ${r.precisao ? `<div class="sess prec"><b>Pontaria</b><span>${r.precisao.acertos} tiro${r.precisao.acertos === 1 ? "" : "s"} no alvo${r.precisao.disparos ? ` de ${r.precisao.disparos} disparado${r.precisao.disparos === 1 ? "" : "s"} (${r.precisao.pontaria}%)` : ""}</span>
        <span>${r.precisao.um_tiro} de ${r.abates} com um tiro só</span><span>${r.precisao.vitais} em órgão vital</span>
        ${r.precisao.orgao_top ? `<span>Mais atingido: ${esc(r.precisao.orgao_top)}</span>` : ""}
        ${r.precisao.feridos_vivos ? `<span class="neg">${r.precisao.feridos_vivos} ferido${r.precisao.feridos_vivos === 1 ? "" : "s"} ainda vivo${r.precisao.feridos_vivos === 1 ? "" : "s"}</span>` : ""}</div>` : ""}`;
  poeHtml("cac-sessao", se.ativa ? linhaSessao(se, "Agora")
    : se.ultima ? linhaSessao(se.ultima, "Última sessão") : `<p class="vazio">O resumo aparece quando você entra numa reserva.</p>`);
  if (!pesadoNovo) return;              // abates e estatísticas não mudaram: o resto da página fica como está
  poeHtml("cac-recordes", (s.recordes || []).length ? `<div class="fichas">${s.recordes.map(r => `<div class="ficha-l">${silCel(r.tag, r.grupo)}
      <div class="fl-txt"><b>${esc(r.especie)}${r.lendario ? ` ${SELO_RARA}` : ""}</b>
      <small>${[r.sexo, r.peso_kg ? Math.round(r.peso_kg) + " kg" : "", r.distancia_m ? metros(r.distancia_m) : "", quando(r.ts), r.reserva ? nomeMapa(r.reserva) : ""].filter(Boolean).map(esc).join(" · ")}</small></div>
      <div class="fl-num"><strong>${r.pontos ? `${fmt(Math.round(r.pontos * 10) / 10)} <small>pts</small>` : `${pct(r.genetica)} <small>genética</small>`}</strong></div></div>`).join("")}</div>`
    : `<p class="vazio">Seus melhores troféus por espécie aparecem aqui.</p>`);
  barras(s.por_grupo || [], "cac-especies");
  barras((s.por_arma || []).map(([n, v]) => [n.replace(/^ID_/, "").replace(/_/g, " "), v]), "cac-armas");
  poeHtml("ultimos", d.abates.length ? `<div class="tabela-rola"><table class="tabela"><thead><tr><th>Animal</th><th class="nr">Peso</th><th class="nr">Troféu</th><th class="nr">Genética</th><th class="nr">Distância</th><th class="nr">Morte</th><th>Órgãos</th><th>De onde</th><th>Arma</th><th>Reserva</th></tr></thead><tbody>` +
    d.abates.slice(0, 15).map(a => `<tr><td><div class="esp">${silCel(a.especie, a.grupo)}<span><b>${esc(a.especie_nome || a.grupo_nome)}</b>${a.sexo_nome && a.sexo_nome !== "?" ? `<small>${esc(a.sexo_nome)}</small>` : ""}</span></div></td>
      <td class="nr">${a.peso_kg ? `${a.peso_kg.toFixed(1).replace(".", ",")} kg` : "–"}</td>
      <td class="nr">${a.pontos_trofeu ? `${a.pontos_trofeu.toFixed(1).replace(".", ",")}${a.lendario ? ` ${SELO_RARA}` : ""}` : "–"}</td>
      <td class="nr">${pct(a.genetica)}</td><td class="nr">${metros(a.distancia_m)}</td>
      <td class="nr" title="Tempo entre o tiro e a morte">${a.segundos_ate_morte == null ? "–" : a.segundos_ate_morte < 1 ? "na hora" : tempoMorte(a.segundos_ate_morte)}</td>
      <td class="col-orgaos ${a.vital ? "orgao-vital" : ""}" title="${a.vital ? "Acertou órgão vital" : ""}">${a.orgaos_nome && a.orgaos_nome.length ? esc(a.orgaos_nome.join(", ")) : "–"}</td><td>${({ torre: "Torre", esconderijo: "Esconderijo", estrutura: "Estrutura" })[a.estrutura_tipo] || (a.torre === false ? "Chão" : "–")}</td><td>${esc(a.arma_nome || (a.arma || "").replace(/^ID_/, "").replace(/_/g, " "))}</td><td>${esc(a.reserva ? nomeMapa(a.reserva) : "–")}</td></tr>`).join("") + `</tbody></table></div>`
    : `<p class="vazio">Nenhum abate ainda. Cada animal recolhido no jogo aparece aqui.</p>`);
  renderSalaTrofeus();                  // 06/12 23h46: só quando os abates mudam (antes pedia /api/trofeus a cada segundo)
  const ultimoAb = (d.abates[0] || {}).ts || 0;
  if (cacAbaAtual === "historico" && ultimoAb !== (histAbates[0] || {}).ts) carregarHistorico();
}

let pesadoV = null;
// troca o HTML só quando ele mudou (refazer a mesma tabela a cada segundo pesava no celular)
function poeHtml(el, html) {
  if (typeof el === "string") el = $(el);
  if (!el || el._h === html) return;
  el.innerHTML = html;
  el._h = html;
}
atualizar();
// 04/12: com a página escondida (minimizada, outra aba, tela do celular apagada) não pergunta nada ao app do PC;
// ao voltar, atualiza na hora
setInterval(() => { if (!document.hidden) atualizar(); }, 1000);
setInterval(() => { if (!document.hidden && abaAtual === "cacadas") renderSalaTrofeus(); }, 20000);   // foto nova do F9
setInterval(() => { if (nivelAtual && !document.hidden) carregarPois(); }, 15000);
setInterval(() => { if (nivelAtual && !document.hidden) carregarZonas(); }, 6000);
setInterval(() => { if (nivelAtual && !document.hidden) carregarTocas(); }, 20000);
document.addEventListener("visibilitychange", () => {
  if (document.hidden) return;
  atualizar();
  if (nivelAtual) { carregarZonas(); carregarPois(); }
});
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js");


// ------------------------------------------------------------------ abas: armário, loja, enciclopédia
let abaAtual = "mapa", filtroLoja = "Todas", secaoLoja = "Roupas", subLoja = "Todas";
let licReserva = null, licFiltro = "todas";   // 05/12: aba Licenças da Loja
document.body.dataset.aba = "mapa";
document.querySelectorAll(".segmentos button").forEach(b => b.onclick = () => {
  document.querySelectorAll(".segmentos button").forEach(x => x.classList.toggle("ativo", x === b));
  document.querySelectorAll(".seg").forEach(s => s.classList.toggle("ativo", s.id === "seg-" + b.dataset.seg));
  if (b.dataset.seg === "chat") renderIniciantes();
});
document.querySelectorAll("#abas button[data-grupo]").forEach(b => b.onclick = () => abrirGrupo(b.dataset.grupo));
function irPara(aba) {
  if (!grupoDe(aba)) return;
  abaAtual = aba;
  document.body.dataset.aba = abaAtual;
  try { localStorage.setItem("hs3_parte_" + grupoDe(aba), aba); if (!NO_JOGO) localStorage.setItem("hs3_aba", aba); } catch {}
  desenharPartes();
  ["armario", "loja", "enciclopedia", "cacadas", "manejo", "trofeus", "pequena", "historia", "pinturas", "cameras"].forEach(a => $("painel-" + a).classList.toggle("ativo", a === abaAtual));
  if (abaAtual === "pequena" && typeof renderPequena === "function") renderPequena(true);     // 14/12: aba Caça pequena
  if (abaAtual === "pinturas" && typeof renderPinturas === "function") renderPinturas(true);  // 22/12: pinturas da F-150
  if (abaAtual === "cameras" && typeof renderCameras === "function") renderCameras(true);      // 23/12: câmeras de trilha
  if (abaAtual === "historia" && typeof renderHistoria === "function") renderHistoria(true);  // 17/12: aba História
  if (abaAtual === "trofeus" && typeof carregarTrofeus === "function") { renderTrofeus(); carregarTrofeus(true); }   // 05/12: aba Troféus
  document.querySelector(".mapa-papel").classList.toggle("so-mapa", abaAtual === "mapa");
  if (abaAtual === "mapa") { setTimeout(() => mapa.invalidateSize(), 50); if (nivelAtual) carregarOcupadas(); if (bandosTimer) carregarBandos(); }
  if (abaAtual === "cacadas") { cacAba(cacAbaAtual); renderSalaTrofeus(); }     // 03/12: Resumo traz os últimos 7 dias (vem com o resto das caçadas)
  if (abaAtual === "armario") {                         // 03/12: abrir a Mochila pede ao jogo uma leitura nova na hora
    post("/api/mochila_ler", {}).catch(() => {});
    setTimeout(() => { if (abaAtual === "armario") renderArmario(true); }, 2500);
  }
  atualizarAba();
}
$("f-voltar").onchange = (e) => post("/api/config", { chave: "voltar_ao_ultimo_local", valor: e.target.checked });
$("f-sede").onchange = (e) => post("/api/config", { chave: "carro_pela_sede", valor: e.target.checked });
$("f-abatidos").onchange = (e) => post("/api/config", { chave: "mostrar_abatidos", valor: e.target.checked });
$("f-hud").onchange = (e) => post("/api/config", { chave: "contratos_no_jogo", valor: e.target.checked });

function barraStat(nome, v) {
  // degradê fixo do vermelho (exposto) ao verde (camuflado); a parte que falta fica coberta
  return `<div class="st"><span>${nome}</span><span class="b"><i style="left:${Math.max(0, Math.min(100, v))}%"></i></span><b>${Math.round(v)}</b></div>`;
}

// ---------------------------------------------------------------- Mochila
let mochilaMissoes = null;  // ids escolhidos (null = todas as ativas)
let mochilaEspecies = [];    // espécies escolhidas para caçar (tags), guardadas neste aparelho
try { mochilaEspecies = JSON.parse(localStorage.getItem("hs3_mo_esp") || "[]"); } catch {}
let mochilaDados = null;
const MO_TIPOS = [
  { tipo: "Inventory.Weapon", nome: "Armas", classe: "armas" },
  { tipo: "Inventory.Objects", nome: "Equipamentos", classe: "objetos" },
  { tipo: "Inventory.GPS", nome: "GPS", classe: "gps" },
];
let moAssinatura = "", moOcupadoAte = 0;
const moTxtIdade = (s) => s == null ? "" : s < 60 ? `há ${s} s` : s < 5400 ? `há ${Math.round(s / 60)} min` : s < 172800 ? `há ${Math.round(s / 3600)} h` : `há ${Math.round(s / 86400)} dias`;
// ícones pequenos e já recortados pelo programa (?p=1): leve no celular, sem recorte no navegador
// foto do item sem a borda vazia (o app recorta com ?p=1, como na Mochila): no Plano as armas ficavam minúsculas
const moFoto = (i, cls) => `<div class="mo-foto ${cls || ""}">${i && i.imagem ? `<img src="${i.imagem}?p=1" alt="" loading="lazy" decoding="async" onload="this.parentElement.classList.add('tem')" onerror="this.remove()">` : ""}
  <span class="mo-foto-ini">${esc(((i && i.nome) || "?").trim()[0] || "?")}</span></div>`;
const moSelo = (i) => i.vazio ? `<span class="mo-selo nao">vazio</span>` : i.serve ? `<span class="mo-selo sim">✔ serve</span>` : i.serve === false ? `<span class="mo-selo nao">não serve</span>` : "";

function lidaJa(d) { return d.lida_ts && d.mochila.length; }
async function moRecarregar() {
  const b = document.querySelector(".mo-recarregar");
  if (b) { b.disabled = true; b.textContent = "Recarregando…"; }
  let r;
  try { r = await (await fetch("/api/municao", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" })).json(); } catch { r = { ok: false, erro: "Sem resposta do app." }; }
  if (b) b.textContent = r.ok ? "✔ Pedido enviado ao jogo" : (r.erro || "Não deu");
  setTimeout(() => renderArmario(true), 2500);
}
let agentesDados = [], earlDados = null, repHtml = "";
// ---- Reputação dentro do escritório do Earl (aba) e layout vertical do PC
function abrirAgentes() {
  document.querySelector('.segmentos button[data-seg="reputacao"]')?.click();
  if (earlEmAba() || getComputedStyle(document.querySelector(".lado")).display === "none") irPara("contratos");
}
function renderReputacao() {
  const el = $("reputacao-lista");
  if (!el) return;
  const ag = (a, extra) => `<div class="rep-ag"><div class="c">${esc(a.nome)}<em>Nível ${a.nivel}${a.nivel >= (a.max || 5) ? " (máximo)" : ""} · ${fmt(a.valor)} pts</em></div>
    <div class="b"><i style="width:${Math.round(a.progresso * 100)}%"></i></div>
    <small>${extra ? extra + " · " : ""}${a.proximo ? `faltam ${fmt(a.proximo - a.valor)} para o nível ${a.nivel + 1}` : "nível máximo"}</small>
    ${a.sequencia != null ? `<div class="rep-seq" title="Sequência do jogo: cada contrato concluído soma; falhar ou abortar zera. Dá bônus de reputação, até 25."><span>Sequência</span><div class="b"><i style="width:${Math.round(100 * Math.min(25, a.sequencia) / 25)}%"></i></div><b>${a.sequencia}/25</b></div>` : ""}
    ${a.historia ? `<details class="rep-hist" data-ag="${esc(a.nome)}"><summary>Contratos de história: <b>${a.historia.feitos} de ${a.historia.total}</b></summary>
      ${a.historia.lista.map(h => `<div class="${h.feito ? "feito" : ""}">${h.feito ? "✔" : "○"} ${esc(h.titulo)}</div>`).join("")}
      <small>Os novos destravam com o nível de reputação deste agente.</small></details>` : ""}</div>`;
  const e = earlDados;
  const html = (agentesDados.length ? `<div class="rep-sec">Agentes desta reserva</div>${agentesDados.map(a => ag(a)).join("")}` : `<p class="vazio">Entre numa reserva para ver os agentes.</p>`)
    + (e ? `<div class="rep-sec" style="margin-top:12px">Earl · todas as reservas</div>${ag(Object.assign({}, e, { nome: "Earl Whitaker" }), `${e.contratos} contrato${e.contratos === 1 ? "" : "s"} pago${e.contratos === 1 ? "" : "s"}`)}` : "")
    + `<p class="sub" style="margin-top:10px">Cada nível dos agentes pede 200 pontos (até 1000). Contrato diário do jogo dá 10 (fácil), 25 (médio) ou 50 (difícil). O Earl ganha pontos com os contratos dele e perde quando você aborta. A patente soma os agentes de todas as reservas e o Earl.</p>`;
  // 29/12 15h (usuário: "quando clico em contratos de história, ele abre e fecha rápido, não dá tempo de ler"): a tela era
  // comparada com o que o navegador guarda, que nunca é igual ao texto montado aqui (lista aberta ganha "open"), e por
  // isso era refeita a cada atualização, fechando a lista. Agora compara com o último texto montado e, quando refaz,
  // deixa abertas as listas que estavam abertas.
  if (html === repHtml && el.firstChild) return;
  const abertos = new Set([...el.querySelectorAll("details[open]")].map(d => d.dataset.ag));
  el.innerHTML = html;
  repHtml = html;
  el.querySelectorAll("details").forEach(d => { if (abertos.has(d.dataset.ag)) d.open = true; });
}
// ---- menu ☰ do topo (03/12)
function alternarMenuTopo(ev) {
  if (ev) ev.stopPropagation();
  const m = $("topo-menu"), b = $("btn-menu");
  m.hidden = !m.hidden;
  b.setAttribute("aria-expanded", String(!m.hidden));
  // 09/12 21h58 (usuário, tela vertical: o ☰ fica na beirada esquerda e o menu abria para fora da tela): abre para
  // o lado onde cabe
  if (!m.hidden) {
    m.style.left = ""; m.style.right = "";
    const r = m.getBoundingClientRect();
    if (r.left < 4) { m.style.left = "0"; m.style.right = "auto"; }
    else if (r.right > innerWidth - 4) { m.style.right = "0"; m.style.left = "auto"; }
  }
}
function fecharMenuTopo() { const m = $("topo-menu"); if (m && !m.hidden) { m.hidden = true; $("btn-menu").setAttribute("aria-expanded", "false"); } }
document.addEventListener("click", (e) => { if (!e.target.closest("#topo-menu")) fecharMenuTopo(); });
document.addEventListener("keydown", (e) => { if (e.key === "Escape") fecharMenuTopo(); });

function alternarNoite(forcar) {
  const v = forcar !== undefined ? forcar : !document.body.classList.contains("noite");
  document.body.classList.toggle("noite", v);
  try { localStorage.setItem("hs3_noite", v ? "1" : "0"); } catch {}
  const b = $("btn-noite"); if (b) b.innerHTML = v ? 'Dia' : 'Noite';
  if (typeof visualAvisar === "function") visualAvisar();
}
try { if (localStorage.getItem("hs3_noite") === "1") setTimeout(() => alternarNoite(true), 0); } catch {}
const earlEmAba = () => window.innerWidth <= 1000 || document.body.classList.contains("vertical");
function alternarVertical(forcar) {
  const v = forcar !== undefined ? forcar : !document.body.classList.contains("vertical");
  if (NO_JOGO) return;
  document.body.classList.toggle("vertical", v && window.innerWidth > 820);
  try { localStorage.setItem("hs3_vertical", v ? "1" : "0"); } catch {}
  const b = $("btn-vertical"); if (b) b.textContent = v ? "⇆ Horizontal" : "⇅ Vertical";
  setTimeout(() => mapa.invalidateSize(), 80);
}
try { if (localStorage.getItem("hs3_vertical") === "1") setTimeout(() => alternarVertical(true), 0); } catch {}
// 30/12 (usuário: "o app deve sempre abrir do mesmo jeito que foi fechado"): a aba em que você parou e as camadas do
// mapa ficam guardadas neste aparelho. Depois de todos os scripts (cada camada já tem o seu "onchange").
const CAMADAS_LEMBRADAS = ["f-pois", "f-zonas", "f-manejo", "f-estr", "f-animais", "f-trofeus"];
addEventListener("DOMContentLoaded", () => {
  if (NO_JOGO) return;                        // o painel dentro do jogo tem a memória dele (no_jogo.js)
  CAMADAS_LEMBRADAS.forEach(id => {
    const el = $(id);
    if (!el) return;
    let v = null;
    try { v = localStorage.getItem("hs3_c_" + id); } catch {}
    if (v !== null && (v === "1") !== el.checked) { el.checked = v === "1"; try { el.dispatchEvent(new Event("change")); } catch (e) { console.error(e); } }
    el.addEventListener("change", () => { try { localStorage.setItem("hs3_c_" + id, el.checked ? "1" : "0"); } catch {} });
  });
  let aba = null;
  try { aba = localStorage.getItem("hs3_aba"); } catch {}
  if (aba && aba !== abaAtual && grupoDe(aba)) { try { irPara(aba); } catch (e) { console.error(e); } }
});
// a janela do app do PC conta onde está (lugar, tamanho e se está maximizada): o app abre igual da próxima vez
// (bridge/janela.py). Escondida ou minimizada não conta.
(() => {
  if (!/[?&]janela=1/.test(location.search)) return;
  let t, ult = "";
  const manda = () => {
    if (document.hidden || outerWidth < 400 || outerHeight < 300 || screenX < -10000 || screenY < -10000) return;
    const j = { x: screenX, y: screenY, w: outerWidth, h: outerHeight, max: outerWidth >= screen.availWidth && outerHeight >= screen.availHeight };
    const s = JSON.stringify(j);
    if (s === ult) return;
    ult = s;
    fetch("/api/janela", { method: "POST", headers: { "Content-Type": "application/json" }, body: s }).catch(() => { ult = ""; });
  };
  setTimeout(manda, 3000);
  addEventListener("resize", () => { clearTimeout(t); t = setTimeout(manda, 800); });
  setInterval(manda, 5000);                   // mudar de lugar não avisa "resize"
})();
// 09/12 (usuário: "o layout do app muda ao entrar no jogo", com o jogo em janela sem borda): o app anota no
// registro cada mudança de tamanho, escala e posição da janela, para ver o que o jogo muda ao abrir.
(() => {
  let t, ult = "";
  const manda = () => {
    if (NO_JOGO) return;                      // as páginas montadas para o jogo não são a janela do app
    const s = `${innerWidth}x${innerHeight} escala=${devicePixelRatio} tela=${screen.width}x${screen.height} ` +
      `pos=${screenX},${screenY} vertical=${document.body.classList.contains("vertical")} topo=${Math.round($("btn-menu")?.closest(".topo")?.offsetHeight || 0)}`;
    if (s === ult) return;
    ult = s;
    fetch("/api/tela", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ t: s }) }).catch(() => {});
  };
  setTimeout(manda, 1500);
  addEventListener("resize", () => { clearTimeout(t); t = setTimeout(manda, 800); });
  setInterval(manda, 20000);   // a posição muda sem "resize"; e o topo muda quando o jogo conecta
})();
const moMunSel = {};   // munição escolhida no carrossel (ainda não mandada para o jogo), por arma
const moMunRes = {};   // aba de reserva aberta na lista "serve para", por arma
const moMunAberta = {};   // por cima do jogo a lista de animais da munição abre só quando pedida (26/12)
function moMunVer(arma) { moMunAberta[arma] = !moMunAberta[arma]; renderArmario(true); }
function moMunEscolher(arma, k) { moMunSel[arma] = k; renderArmario(true); }
function moMunAba(arma, i) { moMunRes[arma] = i; renderArmario(true); }
async function renderArmario(forcar) {
  const p = $("painel-armario");
  if (!forcar && (document.querySelector(".mo-modal") || p.contains(document.activeElement) && ["SELECT", "INPUT"].includes(document.activeElement.tagName))) return;
  const params = [];
  if (mochilaMissoes) params.push("missoes=" + encodeURIComponent(mochilaMissoes.join(",")));
  if (mochilaEspecies.length) params.push("especies=" + encodeURIComponent(mochilaEspecies.join(",")));
  const q = params.length ? "?" + params.join("&") : "";
  let d;
  try { d = await (await fetch("/api/mochila" + q)).json(); } catch { return; }
  const assin = JSON.stringify(d);
  if (!forcar && assin === moAssinatura && p.innerHTML) return;
  moAssinatura = assin;
  mochilaDados = d;
  // espécies escolhidas ficam guardadas no app do PC: valem no PC e no celular
  if (!moEspSincronizado && Array.isArray(d.especies_salvas)) {
    moEspSincronizado = true;
    if (JSON.stringify(d.especies_salvas) !== JSON.stringify(mochilaEspecies)) {
      mochilaEspecies = d.especies_salvas;
      try { localStorage.setItem("hs3_mo_esp", JSON.stringify(mochilaEspecies)); } catch {}
      return renderArmario(true);
    }
  }
  if (!d.pronto) {
    p.innerHTML = `<div class="mo-vazio-grande"><b>Falta ler os dados do jogo</b><span>Abra <b>Animais › Diário</b> e clique em “Ler dados do jogo” com o jogo aberto numa reserva.</span></div>`;
    return;
  }
  const ocupado = Date.now() < moOcupadoAte || d.fila;
  const lida = d.lida_ts && d.mochila.length;
  const status = !d.em_reserva ? `<span class="mo-status off">● Jogo fora da reserva — entre numa reserva para mexer na mochila</span>`
    : ocupado ? `<span class="mo-status ocupado">● Arrumando a mochila no jogo…</span>`
    : lida ? `<span class="mo-status on">● Mochila do jogo · atualizada ${moTxtIdade(d.lida_idade)}</span>`
    : `<span class="mo-status ocupado">● Lendo a mochila do jogo…</span>`;
  const plano = d.plano || [];
  const pode = d.em_reserva && lida && !ocupado;
  // 07/12 (usuário: "aba muito bagunçada"): um botão só. Um alvo só (uma espécie): regras da espécie (arma e calibre
  // mais fortes, chamador, chamariz, opções do rifle); vários alvos: a sugestão que cobre todos
  const unico = d.alvo_unico;
  const botaoMontar = !lida ? "" : (plano.length || unico)
    ? `<button class="mo-principal" ${pode ? "" : "disabled"} onclick="moMontarAuto()"><span class="mo-principal-ico">★</span>
         <span><b>Montar mochila automática</b><small>${unico ? `para ${esc(unico.nome)}: arma, munição, chamador e chamariz` : `${plano.length} troca${plano.length > 1 ? "s" : ""} para o que você escolheu`}</small></span></button>`
    : `<div class="mo-pronta">✔ A mochila já está pronta para o que você escolheu</div>`;

  const contratos = d.ativas.length ? d.ativas.map(m => `<button class="mo-contrato ${m.escolhida ? "on" : ""}" onclick="moMissao('${esc(m.id)}')">
      <span class="mo-check">${m.escolhida ? "✔" : ""}</span><span class="mo-origem ${m.do_jogo ? "ori-jogo" : "ori-earl"}">${m.do_jogo ? "JOGO" : "EARL"}</span>${esc(m.titulo)}</button>`).join("")
    : `<span class="mo-dica">Nenhum contrato ativo.</span>`;
  const escolhidas = (d.especies || []).filter(e => e.escolhida);
  // o que o setup da mochila (arma + munição carregada) cobre; o que fica de fora aparece apagado
  const cobertura = {};
  (d.alvos || []).forEach(a => { if (!a.sem_dados) [a.chave, ...(a.tags || [])].forEach(t => cobertura[t] = a.coberta); });
  const alvosValidos = (d.alvos || []).filter(a => !a.sem_dados);
  const nCobertos = alvosValidos.filter(a => a.coberta).length;
  const coberturaHtml = alvosValidos.length && lidaJa(d) ? `<div class="mo-cobertura"><span>Seu setup cobre ${nCobertos} de ${alvosValidos.length}:</span>
      ${alvosValidos.map(a => `<b class="${a.coberta ? "ok" : "fora"}" title="${a.coberta ? "Coberto por " + esc(a.por.join(" e ")) : "Nenhuma arma da mochila, com a munição carregada, serve para este animal"}">${a.coberta ? "✔" : "○"} ${esc(a.nome)}</b>`).join("")}</div>` : "";
  // "O que precisa" repetia os alvos: fica só o que não é alvo (tiro longo, tipo de arma, sem ser percebido…)
  const nomesAlvo = new Set((d.alvos || []).map(a => a.nome));
  const extrasReq = (d.requisitos || []).filter(r => !nomesAlvo.has(r));
  // licença: só quando falta
  const licHtml = (d.licencas_faltam || []).map(l => `<div class="mo-lic-falta">⚠ ${l.tem ? "Acabou a licença" : "Você não tem licença"} de <b>${esc(l.nome)}</b>
      ${l.comprar_aqui ? `<button class="btn-papel verde" onclick="comprarLicencaLoja('${esc(l.tag)}','${esc(l.nome).replace(/'/g, "")}',${l.preco || 0},${l.max || 0})">Comprar · $${fmt(l.preco)}</button>` : `<small>compre na reserva dela</small>`}</div>`).join("");
  const especiesHtml = `<div class="mo-esp">
      <div class="mo-esp-linha"><input class="mo-esp-busca" placeholder="Procurar espécie (ex.: veado, pato, javali)…" oninput="moEspFiltrar(this.value)" autocomplete="off">
        <button class="kit-btn sec" onclick="moEspVarias()">Escolher várias</button></div>
      <div id="mo-esp-res" class="mo-esp-res"></div>
      ${escolhidas.length ? `<div class="mo-esp-chips">${escolhidas.map(e => `<button class="mo-esp-chip ${cobertura[e.tag] === false ? "fora" : ""}" onclick="moEspAlternar('${esc(e.tag)}')" title="${cobertura[e.tag] === false ? "Nenhuma arma da mochila com a munição carregada serve para esta espécie. Toque para tirar da lista." : "Tirar da lista"}">${esc(e.nome)}${e.reservas.length ? ` <small>${esc(e.reservas.join(", "))}</small>` : ""} <b>×</b></button>`).join("")}
        <button class="mo-esp-limpar" onclick="mochilaEspecies=[];moEspSalvar()">Limpar</button></div>`
        : `<span class="mo-dica">Nenhuma espécie escolhida. Sem espécie e sem contrato, a sugestão vale para qualquer animal.</span>`}
    </div>`;

  // espaços da mochila
  const porTipo = (t) => d.mochila.filter(m => m.tipo === t);
  const mudancas = {};
  plano.filter(x => x.acao === "por").forEach(x => mudancas[x.tipo + ":" + x.idx] = x);
  const secao = (T) => {
    const itens = porTipo(T.tipo), n = Math.max(d.slots[T.tipo] || 0, itens.length);
    const cel = [];
    for (let k = 0; k < n; k++) {
      const num = moNumero(T.tipo, k);
      const selo = num ? `<b class="kit-num mo-num">${num}</b>` : "";
      const it = itens.find(x => x.idx === k);
      const mud = mudancas[T.tipo + ":" + k];
      const sug = mud ? `<div class="mo-sugere">Sugestão: <b>${esc(mud.nome)}</b></div>` : "";
      if (!it) {
        cel.push(`<div class="mo-slot vazio ${pode ? "clic" : ""}" ${pode ? `onclick="moEscolher('${T.tipo}',${k})"` : ""}>${selo}
          <div class="mo-mais">+</div><div class="mo-slot-nome">Espaço livre</div>${pode ? `<small>Clique para escolher</small>` : ""}${sug}</div>`);
        continue;
      }
      let mun = "";
      if (it.municoes) {
        // carrossel: ◀ munição ▶ só escolhe aqui; "Mandar para o jogo" troca de verdade
        const ms = it.municoes, kAtual = ms.findIndex(m => m.atual);
        let k = moMunSel[it.id] ?? kAtual;
        if (k < 0 || k >= ms.length) k = Math.max(0, kAtual);
        const m = ms[k], mudou = k !== kAtual;
        const esp = (m.especies || []);
        // opção B: um botão por munição + abas por reserva com os animais em 2 colunas
        const grupos = (m.por_mapa || []).filter(g => (g.especies || []).length);
        let ga = moMunRes[it.id] ?? 0;
        if (ga >= grupos.length) ga = 0;
        // 07/12 (usuário: "as munições não mostram os animais certos"): o ✔/✖ é para o que você escolheu caçar; a lista
        // abaixo é onde o JOGO permite esta munição (tabela do próprio jogo, conferida nos seus abates)
        const tit = `<p class="mo-serve-tit"><b>${esc(m.nome)}</b>: ${m.serve ? "✔ serve para o que você escolheu" : m.serve === false ? "✖ não serve para o que você escolheu" : ""}${m.serve != null ? " · " : ""}o jogo permite em:</p>`;
        const lista = l => `<ul class="mo-esp-lista">${l.map(e => `<li>${esc(e)}</li>`).join("")}</ul>`;
        const serve = grupos.length
          ? tit + `${grupos.length > 1 ? `<div class="mo-abas">${grupos.map((g, i) => `<button class="${i === ga ? "sel" : ""}" onclick="moMunAba('${esc(it.id)}', ${i})">${esc(g.reserva)} <b>${g.especies.length}</b></button>`).join("")}</div>` : `<div class="mo-abas"><span class="sel">${esc(grupos[0].reserva)} <b>${grupos[0].especies.length}</b></span></div>`}${lista(grupos[ga].especies)}`
          : esp.length ? tit + lista(esp) : `<small class="mo-serve-nada">Não serve para nenhum animal desta lista</small>`;
        mun = ms.length ? `<div class="mo-pilulas" onclick="event.stopPropagation()">${ms.map((x, i) =>
              `<button class="mo-pil ${i === k ? "sel" : ""} ${x.serve ? "" : "ruim"}" onclick="moMunEscolher('${esc(it.id)}', ${i})">${x.serve ? "✔" : "✖"} ${esc(x.nome)}${x.atual ? ` <small>carregada</small>` : ""}</button>`).join("")}</div>
            ${NO_JOGO ? `<button class="mo-ver-esp" onclick="event.stopPropagation();moMunVer('${esc(it.id)}')">${moMunAberta[it.id] ? "▾" : "▸"} Animais do ${esc(m.nome)}${esp.length ? ` (${esp.length})` : ""}</button>` : ""}
            ${!NO_JOGO || moMunAberta[it.id] ? `<div class="mo-serve" onclick="event.stopPropagation()">${serve}</div>` : ""}
            ${mudou ? `<button class="btn-papel verde mo-mun-ok" ${pode ? "" : "disabled"} onclick="event.stopPropagation();delete moMunSel['${esc(it.id)}'];moAcao({acao:'municao',arma:'${esc(it.id)}',municao:'${esc(m.id)}'})">Mandar ${esc(m.nome)} para o jogo</button>` : ""}`
          : `<div class="mo-aviso">Você não tem munição para esta arma</div>`;
      }
      const aces = (it.acessorios || []).length ? `<div class="mo-aces">${it.acessorios.map(e =>
          `<span class="${e.atual ? "tem" : ""}"><em>${esc(e.nome)}</em>${e.atual ? esc(e.atual_nome || "montado") : "nada"}</span>`).join("")}</div>` : "";
      cel.push(`<div class="mo-slot ${it.vazio ? "nao" : it.serve ? "serve" : it.serve === false ? "nao" : ""}">${selo}
          ${moFoto(it, T.classe === "armas" ? "larga" : "")}
          <div class="mo-slot-info"><div class="mo-slot-nome">${esc(it.nome)}</div>${moSelo(it)}
            ${it.motivo ? `<small class="mo-motivo">${esc(it.motivo)}</small>` : ""}${it.vazio ? `<small class="mo-vazio-tag">Acabaram os usos. Compre mais na Loja ou troque o item</small>` : it.usos != null ? `<small class="mo-usos">${it.usos} ${it.usos === 1 ? "uso" : "usos"}</small>` : ""}${sug}</div>
          ${mun || aces ? `<div class="mo-slot-baixo">${mun}${aces}</div>` : ""}
          ${pode ? `<div class="mo-slot-botoes">${(it.acessorios || []).length ? `<button class="aces" onclick="moAcessorios('${esc(it.item)}')">Acessórios</button>` : ""}<button onclick="moEscolher('${T.tipo}',${k})">Trocar</button>
            <button class="sec" onclick="moAcao({acao:'tirar',item:'${esc(it.item)}'})">Tirar</button></div>` : ""}
        </div>`);
    }
    return `<section class="mo-sec ${T.classe}"><header><h4>${T.nome}</h4><span>${itens.length}/${n}</span></header><div class="mo-grade">${cel.join("")}</div></section>`;
  };

  // 03/12 (opção A do usuário): três passos. O passo 2 (o que serve) fica num quadro próprio, que não é refeito
  // a cada leitura da mochila (o kit da espécie tem os próprios botões e se atualiza sozinho)
  // 07/12: o antigo passo 2 ("O que serve" por espécie) saiu: repetia a arma, a munição e os chamadores do passo da
  // mochila (a balística continua no Diário). Ficam dois blocos.
  if (!p.querySelector("#mo-p1") || p.querySelector("#mo-p2")) p.innerHTML = `<div class="mochila"><div id="mo-p1"></div><div id="mo-p3"></div></div>`;
  $("mo-p1").innerHTML = `
<div class="mo-topo">
      <div><h2>Mochila ${ajuda("mochila")}</h2>${status}${d.em_reserva ? ` <button class="btn-papel mo-recarregar" onclick="moRecarregar()" title="Enche a reserva de munição das armas da mochila até o máximo do jogo">↻ Recarregar munição</button>` : ""}</div>
      <div class="mo-setups">
        <button class="btn-papel" ${pode && d.tem_anterior ? "" : "disabled"} onclick="moAcao({acao:'setup_voltar'})" title="Desfaz a última troca feita pelo app">↶ Setup anterior</button>
        ${(d.setups || []).map((n, i) => `<span class="mo-setup"><button class="btn-papel" ${pode ? "" : "disabled"} onclick="moAcao({acao:'setup_aplicar', idx:${i}})" title="Enviar este setup para a mochila">${esc(n)}</button><button class="mo-setup-x" onclick="moSetup('apagar', ${i})" title="Apagar">×</button></span>`).join("")}
        <span class="mo-setup-novo"><input id="mo-setup-nome" maxlength="40" placeholder="Nome do setup (ex.: Cervos Colorado)"><button class="btn-papel" ${lida ? "" : "disabled"} onclick="moSetup('salvar')">Salvar setup atual</button></span>
      </div>
    </div>
    <div class="mo-bloco">
      <div class="mo-rotulo">${NO_JOGO ? "" : "1 · "}O que você vai caçar? ${ajuda("mochila_especies")}</div>
      ${especiesHtml}
      <div class="mo-sub-rotulo">Contratos ${ajuda("mochila_contratos")}</div>
      <div class="mo-contratos">${contratos}</div>
      ${coberturaHtml}
      ${extrasReq.length ? `<div class="mo-precisa"><span>Também pede:</span>${extrasReq.map(r => `<b>${esc(r)}</b>`).join("")}</div>` : ""}
      ${licHtml}
      ${NO_JOGO && lida ? secao(MO_TIPOS[2]) : ""}
    </div>`;
  $("mo-p3").innerHTML = `<div class="mo-bloco">
      <div class="mo-rotulo">${NO_JOGO ? "" : "2 · "}Sua mochila no jogo <span class="mo-dica">verde = serve para o que você escolheu</span></div>
      <div class="mo-montar">${botaoMontar}${plano.length ? ajuda("mochila_montar") : ""}</div>
      ${lida ? `<div class="mo-tabuleiro">${secao(MO_TIPOS[0])}${secao(MO_TIPOS[1])}${NO_JOGO ? "" : secao(MO_TIPOS[2])}</div>`
             : `<div class="mo-vazio-grande"><b>${d.em_reserva ? "Lendo a mochila…" : "Entre numa reserva no jogo"}</b><span>Os espaços aparecem aqui assim que o jogo responder.</span></div>`}
    </div>
`;
}

// Diário › "Montar a caçada na Mochila": marca a espécie e abre a Mochila nela
function cacarNaMochila(tag) {
  if (!mochilaEspecies.includes(tag)) mochilaEspecies = [...mochilaEspecies, tag];
  moEspSalvar();
  irPara("armario");
}

// espaços numerados como no Diário: 1 e 2 armas, 3 a 8 equipamentos (o GPS fica à parte)
function moNumero(tipo, idx) {
  const nArmas = (mochilaDados && mochilaDados.slots && mochilaDados.slots["Inventory.Weapon"]) || 2;
  return tipo === "Inventory.Weapon" ? idx + 1 : tipo === "Inventory.Objects" ? nArmas + idx + 1 : null;
}
const moOnde = (tipo, idx) => { const n = moNumero(tipo, idx); return n ? `espaço ${n}` : "GPS"; };

// ---- espécies escolhidas para a mochila
let moEspSincronizado = false;
function moEspSalvar() {
  try { localStorage.setItem("hs3_mo_esp", JSON.stringify(mochilaEspecies)); } catch {}
  moEspSincronizado = true;
  post("/api/mo_especies", { lista: mochilaEspecies }).catch(() => {});
  renderArmario(true);
}
function moEspAlternar(tag) {
  mochilaEspecies = mochilaEspecies.includes(tag) ? mochilaEspecies.filter(t => t !== tag) : [...mochilaEspecies, tag];
  moEspSalvar();
}
const semAcento = (t) => (t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
function moEspFiltrar(txt) {
  const caixa = $("mo-esp-res");
  const q = semAcento(txt.trim());
  if (!q) { caixa.innerHTML = ""; return; }
  const lista = (mochilaDados.especies || []).filter(e => semAcento(e.nome + " " + e.reservas.join(" ")).includes(q)).slice(0, 12);
  caixa.innerHTML = lista.length ? lista.map(e => `<button class="mo-esp-op ${mochilaEspecies.includes(e.tag) ? "on" : ""}" onmousedown="event.preventDefault()" onclick="moEspAlternar('${esc(e.tag)}')">
      <span class="mo-check">${mochilaEspecies.includes(e.tag) ? "✔" : ""}</span>${esc(e.nome)} <small>${esc(e.reservas.join(", "))}${e.aqui ? " · nesta reserva" : ""}</small></button>`).join("")
    : `<span class="mo-dica">Nenhuma espécie com esse nome.</span>`;
}
function moEspVarias() {
  const grupos = {};
  (mochilaDados.especies || []).forEach(e => (grupos[e.aqui ? "Nesta reserva" : (e.reservas[0] || "Outras")] ||= []).push(e));
  const ordem = Object.keys(grupos).sort((a, b) => (a === "Nesta reserva" ? -1 : b === "Nesta reserva" ? 1 : a.localeCompare(b)));
  moModal(`<header class="mo-jan-topo"><div><h3>O que você vai caçar?</h3><small>Toque em quantas espécies quiser; a mochila é sugerida para todas juntas</small></div>
      <button class="mo-x" onclick="moFecharModal();renderArmario(true)">✕</button></header>
    <div class="mo-jan-corpo">${ordem.map(g => `<h4>${esc(g)}</h4><div class="mo-esp-grade">${grupos[g].map(e => `
        <label class="mo-esp-card"><input type="checkbox" ${mochilaEspecies.includes(e.tag) ? "checked" : ""} onchange="moEspMarcar('${esc(e.tag)}', this.checked)">
          <span>${esc(e.nome)}</span></label>`).join("")}</div>`).join("")}</div>
    <footer class="mo-jan-rodape"><button class="sec" onclick="mochilaEspecies=[];document.querySelectorAll('.mo-esp-card input').forEach(i=>i.checked=false)">Desmarcar todas</button>
      <button class="ok" onclick="moFecharModal();moEspSalvar()">Pronto</button></footer>`);
}
function moEspMarcar(tag, sim) {
  mochilaEspecies = sim ? [...new Set([...mochilaEspecies, tag])] : mochilaEspecies.filter(t => t !== tag);
}

function moMissao(id) {
  const todas = mochilaDados.ativas.map(m => m.id);
  let sel = mochilaMissoes || todas.slice();
  sel = sel.includes(id) ? sel.filter(x => x !== id) : [...sel, id];
  mochilaMissoes = sel.length === todas.length ? null : (sel.length ? sel : ["nenhuma"]);
  renderArmario(true);
}

function moFecharModal() {
  const tinhaTocaia = !!document.getElementById("emb-plano");
  document.querySelectorAll(".mo-modal").forEach(m => m.remove());
  // 02/12: fechar a janela da Tocaia tira a prévia do mapa (a tocaia em uso continua)
  if (tinhaTocaia && typeof tirarPrevia === "function" && typeof emboscadaPrevia !== "undefined" && emboscadaPrevia) tirarPrevia();
}
function moModal(html) {
  moFecharModal();
  const m = document.createElement("div");
  m.className = "mo-modal";
  m.innerHTML = `<div class="mo-janela">${html}</div>`;
  m.onclick = (e) => { if (e.target === m) moFecharModal(); };
  document.body.appendChild(m);
  return m;
}
document.addEventListener("keydown", (e) => { if (e.key === "Escape") moFecharModal(); });

function moAviso(txt, tipo) {
  const t = document.createElement("div");
  t.className = "mo-toast " + (tipo || "");
  t.textContent = txt;
  document.body.appendChild(t);
  setTimeout(() => t.classList.add("sai"), 3200);
  setTimeout(() => t.remove(), 3800);
}

function moEscolher(tipo, idx) {
  const d = mochilaDados;
  const T = MO_TIPOS.find(x => x.tipo === tipo);
  const atual = d.mochila.find(x => x.tipo === tipo && x.idx === idx);
  const lista = d.possuidos.filter(i => i.slot === tipo);
  const naMochila = new Set(d.mochila.map(x => x.item));
  const cat = (i) => {
    if (tipo !== "Inventory.Weapon") return i.grupo;
    const t = i.tipo || "";
    return /Bow|Crossbow/.test(t) ? "Arcos" : /Shotgun/.test(t) ? "Espingardas" : /Handgun|Pistol|Revolver/.test(t) ? "Pistolas" : "Rifles";
  };
  const cats = [...new Set(lista.map(cat))];
  const cartao = (i) => {
    const ja = naMochila.has(i.item);
    return `<button class="mo-opcao ${i.serve ? "serve" : ""} ${ja ? "ja" : ""}" data-nome="${esc(i.nome.toLowerCase())}" data-cat="${esc(cat(i))}" ${ja ? "disabled" : `onclick="moPor('${esc(i.item)}','${tipo}',${idx})"`}>
      ${moFoto(i, T.classe === "armas" ? "larga" : "")}
      <span class="mo-opcao-nome">${esc(i.nome)}</span>
      <span class="mo-opcao-sub">${ja ? "já está na mochila" : esc(i.motivo || i.grupo)}</span>${i.serve && !ja ? `<span class="mo-selo sim">✔ serve</span>` : ""}
    </button>`;
  };
  const porUso = (a, b) => naMochila.has(a.item) - naMochila.has(b.item);   // o que já está na mochila vai para o fim
  const arma = tipo === "Inventory.Weapon";
  // 07/12 (usuário: "na escolha das armas, coisas repetidas ou muito parecidas"): a mesma arma em versões (acabamento,
  // edição especial) vira um cartão só; o "serve para…" (igual em todas) aparece uma vez, no topo
  const grupos = [];
  if (arma) {
    const chave = i => { const w = (i.nome || "").split(/\s+/); return [cat(i), (i.calibres || []).map(c => c.id).sort().join(","), /^model$/i.test(w[0]) ? w.slice(0, 2).join(" ") : w[0]].join("|"); };
    const mapa = new Map();
    lista.forEach(i => { const k = chave(i); if (!mapa.has(k)) { mapa.set(k, []); grupos.push(mapa.get(k)); } mapa.get(k).push(i); });
  }
  const comum = (l) => {
    const ws = l.map(i => (i.nome || "").split(/\s+/));
    const out = [];
    for (let k = 0; ws.every(w => k < w.length && w[k] === ws[0][k]); k++) out.push(ws[0][k]);
    return out.join(" ") || ws[0][0];
  };
  const cartaoArma = (g) => {
    const i = g[0];
    const cals = (i.calibres || []).filter(c => c.serve !== false).map(c => c.nome).join(", ") || (i.calibres || []).map(c => c.nome).join(", ");
    const semMun = g.every(x => !(x.municoes || []).length);
    if (g.length === 1) {
      const ja = naMochila.has(i.item);
      return `<button class="mo-opcao ${i.serve ? "serve" : ""} ${ja ? "ja" : ""}" data-nome="${esc(i.nome.toLowerCase())}" data-cat="${esc(cat(i))}" ${ja ? "disabled" : `onclick="moPor('${esc(i.item)}','${tipo}',${idx})"`}>
        ${moFoto(i, "larga")}<span class="mo-opcao-nome">${esc(i.nome)}</span>
        <span class="mo-opcao-sub">${ja ? "já está na mochila" : esc(cals)}${semMun ? " · sem munição sua" : ""}</span>${i.serve && !ja ? `<span class="mo-selo sim">✔ serve</span>` : ""}</button>`;
    }
    const nomes = g.map(x => x.nome.toLowerCase()).join(" ");
    return `<div class="mo-opcao mo-familia ${i.serve ? "serve" : ""}" data-nome="${esc(nomes)}" data-cat="${esc(cat(i))}">
        <button class="mo-familia-topo" onclick="this.parentElement.classList.toggle('aberta')">${moFoto(i, "larga")}<span class="mo-opcao-nome">${esc(comum(g))}</span>
        <span class="mo-opcao-sub">${esc(cals)}${semMun ? " · sem munição sua" : ""} · <b>${g.length} versões</b> ▾</span>${i.serve ? `<span class="mo-selo sim">✔ serve</span>` : ""}</button>
        <div class="mo-versoes">${g.map(x => { const ja = naMochila.has(x.item);
          return `<button ${ja ? "disabled" : `onclick="moPor('${esc(x.item)}','${tipo}',${idx})"`}>${esc(x.nome)}${ja ? " <small>na mochila</small>" : ""}</button>`; }).join("")}</div></div>`;
  };
  const servem = lista.filter(i => i.serve).sort(porUso), outros = lista.filter(i => !i.serve).sort(porUso);
  const gServem = grupos.filter(g => g[0].serve), gOutros = grupos.filter(g => !g[0].serve);
  const alvosNomes = ((d.alvos || []).filter(a => !a.sem_dados)).map(a => a.nome);
  moModal(`<header class="mo-jan-topo"><div><h3>Escolher ${T.classe === "armas" ? "arma" : T.classe === "gps" ? "GPS" : "equipamento"}</h3>
      <small>${T.nome} · ${moOnde(tipo, idx)}${atual ? ` · hoje: ${esc(atual.nome)}` : ""}</small></div>
      <input class="mo-busca" placeholder="Procurar…" oninput="moFiltrar(this.value)">${arma ? `<button class="btn-papel" onclick="abrirComparar()" title="Força das armas em joules, lado a lado">Comparar</button>` : ""}<button class="mo-x" onclick="moFecharModal()">✕</button></header>
    ${cats.length > 1 ? `<div class="mo-cats"><button class="on" onclick="moCat(this,'')">Todos</button>${cats.map(c => `<button onclick="moCat(this,'${esc(c)}')">${esc(c)}</button>`).join("")}</div>` : ""}
    <div class="mo-jan-corpo">
      ${arma ? `${gServem.length ? `<h4>Servem${alvosNomes.length ? ` para ${esc(alvosNomes.join(", "))}` : ""} (${gServem.length})</h4><div class="mo-opcoes">${gServem.map(cartaoArma).join("")}</div>` : ""}
        ${gOutros.length ? `<h4>${gServem.length ? "Outras armas suas" : "Suas armas"} (${gOutros.length})</h4><div class="mo-opcoes">${gOutros.map(cartaoArma).join("")}</div>` : ""}`
      : `${servem.length ? `<h4>Servem para os contratos (${servem.length})</h4><div class="mo-opcoes">${servem.map(cartao).join("")}</div>` : ""}
      ${outros.length ? `<h4>${servem.length ? "Outros itens seus" : "Seus itens"} (${outros.length})</h4><div class="mo-opcoes">${outros.map(cartao).join("")}</div>` : ""}`}
      ${lista.length ? "" : `<p class="mo-dica">Você não tem itens deste tipo.</p>`}
    </div>`);
  moFiltroCat = ""; moFiltroTxt = "";
  setTimeout(() => document.querySelector(".mo-busca")?.focus(), 30);
}
let moFiltroCat = "", moFiltroTxt = "";
function moAplicarFiltro() {
  document.querySelectorAll(".mo-opcoes > .mo-opcao").forEach(b => b.style.display =
    (!moFiltroTxt || b.dataset.nome.includes(moFiltroTxt)) && (!moFiltroCat || b.dataset.cat === moFiltroCat) ? "" : "none");
  document.querySelectorAll(".mo-jan-corpo h4").forEach(h => {
    const g = h.nextElementSibling;
    h.style.display = g && [...g.children].some(c => c.style.display !== "none") ? "" : "none";
  });
}
function moFiltrar(t) { moFiltroTxt = t.trim().toLowerCase(); moAplicarFiltro(); }
function moCat(btn, c) {
  moFiltroCat = c;
  btn.parentElement.querySelectorAll("button").forEach(b => b.classList.toggle("on", b === btn));
  moAplicarFiltro();
}
function moAcessorios(item) {
  const a = mochilaDados.mochila.find(x => x.item === item);
  if (!a) return;
  const secao = (e) => {
    const sem = `<button class="mo-opcao ${!e.atual ? "montado" : ""}" ${!e.atual ? "disabled" : `onclick="moAcessorio('${esc(a.id)}','${esc(e.atual)}',true)"`}>
        <div class="mo-foto"><span class="mo-foto-ini">∅</span></div><span class="mo-opcao-nome">Sem ${esc(e.nome.toLowerCase())}</span>
        <span class="mo-opcao-sub">${!e.atual ? "assim está agora" : "tira o que está montado"}</span></button>`;
    return `<h4>${esc(e.nome)} <small>${e.atual ? "montado: " + esc(e.atual_nome || "") : "nada montado"}</small></h4>
      <div class="mo-opcoes">${sem}${e.opcoes.map(o => `<button class="mo-opcao ${o.atual ? "montado" : ""} ${o.recomendado ? "serve" : ""}"
          ${o.atual ? "disabled" : `onclick="moAcessorio('${esc(a.id)}','${esc(o.id)}',false,${o.comprar ? o.preco : 0},'${esc(o.nome).replace(/'/g, "")}')"`} title="${esc(o.recomendado || "")}">
        ${moFoto(o)}<span class="mo-opcao-nome">${esc(o.nome)}</span><span class="mo-opcao-sub">${esc(o.tipo)}${o.comprar ? ` · $${fmt(o.preco)}${o.dlc ? " · DLC" : ""}` : ""}</span>
        ${o.atual ? `<span class="mo-selo sim">montado</span>` : o.comprar ? `<span class="mo-selo venda">comprar e montar</span>` : o.recomendado ? `<span class="mo-selo rec">recomendado</span>` : ""}</button>`).join("")
        || `<p class="mo-dica">Você não tem acessórios deste tipo. Compre na loja do jogo.</p>`}</div>`;
  };
  moModal(`<header class="mo-jan-topo"><div><h3>Acessórios da arma</h3><small>${esc(a.nome)} · clique para montar; a troca vale no jogo na hora</small></div>
      <button class="mo-x" onclick="moFecharModal()">✕</button></header>
    <div class="mo-jan-corpo">${a.acessorios.map(secao).join("")}</div>`);
}
async function moAcessorio(arma, acessorio, tirar, preco, nome) {
  if (preco && !await perguntar(`Comprar "${nome}" por $${fmt(preco)} na loja do jogo e montar na arma?`)) return;
  moFecharModal();
  moAcao({ acao: tirar ? "tirar_acessorio" : "acessorio", arma, acessorio });
}
function moPor(item, tipo, idx) { moFecharModal(); moAcao({ acao: "por", item, tipo, idx }); }

async function moAcao(corpo) {
  let r;
  try { r = await post("/api/mochila", corpo); } catch { return moAviso("O app não respondeu.", "erro"); }
  if (!r.ok) return moAviso(r.erro || "Não deu certo.", "erro");
  if (r.nada) return moAviso("A mochila já está pronta.");
  const seg = r.segundos || 3;
  moOcupadoAte = Date.now() + seg * 1000;
  moAviso(r.trocas > 1 ? `Enviando ${r.trocas} trocas para o jogo…` : "Enviado para o jogo…", "ok");
  renderArmario(true);
  setTimeout(() => { moOcupadoAte = 0; renderArmario(true); }, (seg + 1.5) * 1000);
  setTimeout(() => renderArmario(true), (seg + 5) * 1000);
}

async function moSetup(acao, idx) {
  if (acao === "apagar" && !await perguntar("Apagar este setup salvo?", "Apagar")) return;
  const nome = acao === "salvar" ? ($("mo-setup-nome")?.value || "") : undefined;
  let r;
  try { r = await post("/api/setups", { acao, idx, nome }); } catch { return moAviso("O app não respondeu.", "erro"); }
  moAviso(r.ok ? (acao === "salvar" ? "Setup salvo." : "Setup apagado.") : (r.erro || "Não deu certo."), r.ok ? "ok" : "erro");
  renderArmario(true);
}
// 07/12 (usuário): "Montagem automática: mostra as armas que escolheu e um botão para direcionar para qual espaço vai
// cada uma (2 armas); se for uma arma, só a escolha do espaço". Escolher o espaço de uma arma que já é o da outra troca
// as duas de lugar.
function moEspacosHtml(armas, espacos, fn) {
  if (!armas.length) return "";
  const escolhidas = new Set(armas.map(a => a.nome));
  return `<div class="mo-espacos" id="mo-espacos"><b>${armas.length > 1 ? "Para qual espaço vai cada arma" : "Para qual espaço vai a arma"}</b>
    ${armas.map((a, i) => `<div class="mo-esp-arma"><span class="mo-esp-nome">${esc(a.nome)}</span><span class="mo-esp-bts">${espacos.map(e => {
      const sai = e.nome && !escolhidas.has(e.nome) ? e.nome : "";
      return `<button class="${a.espaco === e.n ? "sel" : ""}" onclick="${fn}(${i},${e.n})">Espaço ${e.n}${sai ? `<small>sai ${esc(sai)}</small>` : ""}</button>`; }).join("")}</span></div>`).join("")}</div>`;
}
function moTrocaEspaco(armas, i, n) {
  const velho = armas[i].espaco;
  armas.forEach((a, k) => { if (k !== i && a.espaco === n) a.espaco = velho; });
  armas[i].espaco = n;
}
function moMontarAuto() {
  const d = mochilaDados;
  // 07/12: sugestões por espécie (uma seção para cada alvo); só grupos (sem espécie): o plano de antes
  if (d && d.alvos_tags && d.alvos_tags.length) return abrirSugestoes(d.alvos_tags, null);
  if (d && d.alvo_unico) return abrirSugestoes([d.alvo_unico], null);
  moConfirmarMontar();
}
let moMontArmas = null;
function moConfirmarMontar(refazer) {
  const plano = mochilaDados.plano || [];
  const tipoNome = (t) => (MO_TIPOS.find(x => x.tipo === t) || {}).nome || t;
  const nArmas = (mochilaDados.slots || {})["Inventory.Weapon"] || 2;
  const atualEm = (idx) => (mochilaDados.mochila.find(x => x.tipo === "Inventory.Weapon" && x.idx === idx) || {}).nome || "";
  if (!refazer) moMontArmas = plano.filter(x => x.acao === "por" && x.tipo === "Inventory.Weapon").map(x => ({ item: x.item, nome: x.nome, espaco: x.idx + 1 }));
  const espacos = Array.from({ length: nArmas }, (_, k) => ({ n: k + 1, nome: atualEm(k) }));
  const linhas = plano.map(x => {
    if (x.acao !== "por") return `<li><span class="mo-li-onde">Munição · ${esc(x.arma_nome)}</span><b>${esc(x.nome)}</b></li>`;
    const w = moMontArmas.find(a => a.item === x.item);
    const idx = w ? w.espaco - 1 : x.idx;
    const sai = w ? atualEm(idx) : x.sai;
    return `<li><span class="mo-li-onde">${tipoNome(x.tipo)} · ${moOnde(x.tipo, idx)}</span>${sai && sai !== x.nome ? `<s>${esc(sai)}</s> → ` : ""}<b>${esc(x.nome)}</b></li>`;
  }).join("");
  moModal(`<header class="mo-jan-topo"><div><h3>Montar mochila automática</h3><small>O que vai mudar no jogo</small></div>
      <button class="mo-x" onclick="moFecharModal()">✕</button></header>
    <div class="mo-jan-corpo">${moEspacosHtml(moMontArmas, espacos, "moMontEspaco")}<ul class="mo-lista-plano">${linhas}</ul>
      <p class="mo-dica">As trocas são feitas uma por segundo para o jogo não travar. Leva uns ${plano.length + 2} segundos.</p></div>
    <footer class="mo-jan-rodape"><button class="sec" onclick="moFecharModal()">Cancelar</button>
      <button class="ok" onclick="moFecharModal();moAcao({acao:'montar',missoes:mochilaMissoes||[],especies:mochilaEspecies,slots:Object.fromEntries(moMontArmas.map(a => [a.item, a.espaco - 1]))})">Montar agora</button></footer>`);
}
function moMontEspaco(i, n) { moTrocaEspaco(moMontArmas, i, n); moConfirmarMontar(true); }

async function renderLoja() {
  const d = await (await fetch("/api/loja")).json();
  const secoes = ["Roupas", "Armas", "Munição", "Acessórios", "Equipamentos", "Câmeras", "Licenças"];
  const abas = `<div class="loja-secoes">${secoes.map(x => `<button class="${x === secaoLoja ? "ativo" : ""}" onclick="secaoLoja='${x}';subLoja='Todas';renderLoja()">${x}</button>`).join("")}</div>`;
  if (secaoLoja === "Licenças") return renderLojaLicencas(abas);
  if (secaoLoja === "Câmeras") return renderLojaCameras(abas, d);
  if (secaoLoja !== "Roupas") return renderLojaEquip(d, abas);
  const det = d.deteccao || {};
  const med = (nome, v, dica) => `<div class="medidor"><div class="item-sub">${nome}</div><div class="v">${v == null ? "–" : Math.round(v * 100) + "%"}</div>
      <div class="b"><i style="left:${Math.min(100, (v || 0) * 100)}%"></i></div><div class="item-sub">${dica}</div></div>`;
  let html = `<header class="pag-topo"><h2>Loja · roupas e camuflagem ${ajuda("loja")}</h2><p>Sua camuflagem agora e o que dá para comprar. Em tudo aqui, <b>quanto maior, melhor</b>: mais escondido, mais silencioso, menos cheiro, mais rápido.</p></header>${abas}
    <h3>Sua camuflagem agora</h3><div class="medidores">
      ${med("Visual", det.visual, "quanto maior, menos os animais te veem")}${med("Silêncio", det.som, "quanto maior, menos te ouvem")}${med("Cheiro", det.cheiro, "quanto maior, menos te sentem pelo faro")}</div>
    <p class="item-sub">O jogo soma as 6 peças que você veste (blusa, calça, calçado, luvas, cabeça e mochila) e transforma em porcentagem.
      Postura, movimento, vento e vegetação contam por fora: agachado, devagar e com o vento no rosto você some ainda mais.</p>`;
  html += `<h3>Você está vestindo</h3>` + (d.vestidos.length ? `<div class="grade-itens">${d.vestidos.map(itemLoja).join("")}</div>` : `<p class="vazio">–</p>`);
  const partes = ["Todas", ...new Set(d.itens.map(i => i.parte))];
  html += `<h3>Catálogo (${d.itens.length} peças) · saldo $${fmt(d.creditos)}</h3><div class="filtros">${partes.map(p =>
      `<button class="${p === filtroLoja ? "ativo" : ""}" onclick="filtroLoja='${p}';renderLoja()">${esc(p)}</button>`).join("")}</div>`;
  const lista = d.itens.filter(i => filtroLoja === "Todas" || i.parte === filtroLoja);
  html += `<div class="grade-itens">${lista.map(itemLoja).join("")}</div>
    <p class="item-sub">Os números (0 a 100) vêm do próprio jogo: quanto maior, melhor (menos o animal te vê, ouve ou sente; “Corrida” = mais rápido). A compra é feita na loja do jogo com seus créditos.</p>`;
  $("painel-loja").innerHTML = html;
}
function renderLojaEquip(d, abas) {
  const todos = (d.equipamentos || []).filter(i => i.categoria === secaoLoja);
  const subs = ["Todas", ...new Set(todos.map(i => i.sub))];
  if (!subs.includes(subLoja)) subLoja = "Todas";
  const lista = todos.filter(i => subLoja === "Todas" || i.sub === subLoja);
  const seus = todos.filter(i => i.comprado).length;
  let html = `<header class="pag-topo"><h2>Loja · ${esc(secaoLoja.toLowerCase())}</h2><p>Compre aqui com os créditos do jogo; a compra é feita na loja do próprio jogo e o item vai para o seu armário.</p></header>${abas}
    <h3>${todos.length} itens · ${seus} já são seus · saldo $${fmt(d.creditos)}</h3>
    <div class="filtros">${subs.map(p => `<button class="${p === subLoja ? "ativo" : ""}" onclick="subLoja='${esc(p)}';renderLoja()">${esc(p)}</button>`).join("")}</div>
    <div class="grade-itens">${lista.map(itemLojaEquip).join("") || `<p class="vazio">Nada aqui.</p>`}</div>
    <p class="item-sub">Itens de DLC só são aceitos pelo jogo se você tiver o pacote.</p>`;
  $("painel-loja").innerHTML = html;
}
function itemLojaEquip(i) {
  const usos = i.usos != null ? `<span class="item-tag ${i.usos ? "" : "cinza"}" title="Soma de todas as embalagens deste produto">${i.usos ? `Você tem ${i.usos} uso${i.usos === 1 ? "" : "s"}` : "Acabou"}</span> ` : "";
  const acao = i.comprado ? `<span class="item-tag cinza">Já é seu</span>`
    : `${usos}<button class="btn-papel verde" onclick="comprarItem('${esc(i.id)}','${esc(i.nome).replace(/'/g, "")}',${i.preco})">${i.usos ? "Comprar mais" : "Comprar"} $${fmt(i.preco)}</button>`;
  return `<div class="item loja-eq ${i.comprado ? "seu" : ""}">${i.imagem ? `<img class="loja-eq-img" src="${esc(i.imagem)}" alt="" loading="lazy" onerror="this.remove()">` : ""}
    <div class="item-nome">${esc(i.nome)}</div>
    <div class="item-sub">${esc(i.sub)}${i.marca ? " · " + esc(i.marca) : ""}${i.cargas ? ` · embalagem com ${i.cargas} uso${i.cargas === 1 ? "" : "s"}` : ""}${i.dlc ? " · DLC" : ""}</div>
    ${i.descricao ? `<div class="item-sub">${esc(i.descricao)}</div>` : ""}
    <div style="margin-top:6px">${acao}</div></div>`;
}
function itemLoja(i) {
  const acao = i.vestido ? `<span class="item-tag">Vestindo</span>` : i.comprado ? `<span class="item-tag cinza">Já é seu · vista no guarda-roupa</span>`
    : `<button class="btn-papel verde" onclick="comprarItem('${i.id}','${esc(i.nome).replace(/'/g, "")}',${i.preco})">Comprar $${fmt(i.preco)}</button>`;
  return `<div class="item ${i.vestido ? "vestido" : ""}">${i.imagem ? `<img class="loja-eq-img" src="${esc(i.imagem)}" alt="" loading="lazy" onerror="this.remove()">` : ""}<div class="item-nome">${esc(i.nome)}</div>
    <div class="item-sub">${esc(i.parte)}${i.marca ? " · " + esc(i.marca) : ""} · camuflagem <b>${i.camuflagem}</b></div>
    ${barraStat("Visual", i.stats.visual)}${barraStat("Som", i.stats.som)}${barraStat("Cheiro", i.stats.cheiro)}${barraStat("Corrida", i.stats.corrida)}
    <div style="margin-top:6px">${acao}</div></div>`;
}
function abrirLicencas() {          // 05/12: atalho do aviso de licença no mapa
  secaoLoja = "Licenças"; licReserva = null; licFiltro = "comprar";
  irPara("loja");
}
// ---- 05/12: Loja › Licenças, todas as espécies separadas por reserva (o jogo só vende na reserva onde você está)
const LIC_SIT = { sem: ["Sem licença", "lic-sem"], esgotada: ["Esgotada", "lic-esgotada"], acabando: ["Acabando", "lic-acabando"],
  ok: ["Em dia", ""], ilimitada: ["Ilimitada", ""] };
async function renderLojaLicencas(abas) {
  let d;
  try { d = await (await fetch("/api/licencas_loja")).json(); } catch { d = { reservas: [] }; }
  if (secaoLoja !== "Licenças" || abaAtual !== "loja") return;
  const rs = d.reservas || [];
  if (!rs.some(r => r.mapa === licReserva)) licReserva = (rs.find(r => r.aqui) || rs[0] || {}).mapa || null;
  const res = rs.find(r => r.mapa === licReserva);
  let html = `<header class="pag-topo"><h2>Loja · licenças de caça ${ajuda("licenca")}</h2>
      <p>Todas as espécies com licença, separadas por reserva. O jogo só vende a licença <b>dentro da reserva</b> onde a espécie vive:
      o botão de comprar fica ativo na reserva em que você está.</p></header>${abas}`;
  if (!res) {
    $("painel-loja").innerHTML = html + `<p class="vazio">Entre numa reserva com o jogo aberto: o app lê as licenças de lá e elas aparecem aqui.</p>`;
    return;
  }
  html += `<div class="filtros">${rs.map(r => `<button class="${r.mapa === licReserva ? "ativo" : ""}" onclick="licReserva='${esc(r.mapa)}';renderLoja()">${esc(r.nome)}${r.aqui ? " · você está aqui" : ""}${r.precisa ? ` <span class="lic-conta">${r.precisa}</span>` : ""}</button>`).join("")}</div>`;
  const filtros = [["todas", "Todas"], ["comprar", "Precisa comprar"], ...((d.grupos || []).map(g => [g.id, g.nome]))];
  if (!filtros.some(f => f[0] === licFiltro)) licFiltro = "todas";
  html += `<div class="filtros lic-filtros">${filtros.map(([k, n]) => `<button class="${k === licFiltro ? "ativo" : ""}" onclick="licFiltro='${k}';renderLoja()">${n}</button>`).join("")}</div>`;
  const lista = res.especies.filter(e => licFiltro === "todas" || (licFiltro === "comprar" ? ["sem", "esgotada", "acabando"].includes(e.situacao) : e.grupo === licFiltro));
  html += `<h3>${esc(res.nome)} · ${res.especies.length} espécies${res.precisa ? ` · ${res.precisa} precisam de licença` : ""} · saldo $${fmt(d.creditos)}</h3>`;
  if (!res.aqui) html += `<p class="item-sub lic-aviso">Você não está em ${esc(res.nome)}: dá para ver tudo, mas para comprar entre na reserva. ${res.lida_em ? `Situação lida no jogo em ${quando(res.lida_em)}.` : ""}</p>`;
  html += `<div class="grade-itens">${lista.map(e => itemLicenca(e, res, d.creditos)).join("") || `<p class="vazio">Nada neste filtro.</p>`}</div>
    <p class="item-sub">A licença vale para um número de animais da espécie nesta reserva. Bisão e outras espécies com licença ilimitada não precisam comprar de novo.</p>`;
  $("painel-loja").innerHTML = html;
}
function itemLicenca(e, res, creditos) {
  const [rot, cor] = LIC_SIT[e.situacao] || ["", ""];
  const marcas = e.ilimitada || !e.tem ? "" : `<div class="kit-lic-marcas">${Array.from({ length: e.max }, (_, i) => `<i class="${i < e.usados ? "usada" : "livre"}"></i>`).join("")}</div>`;
  const sit = e.ilimitada ? "Ilimitada" : !e.tem ? "Você não tem licença" : e.restam === 0 ? `Usou os ${e.max} animais` : `Restam ${e.restam} de ${e.max} animais`;
  const caro = creditos != null && e.preco > creditos;
  const precisa = ["sem", "esgotada", "acabando"].includes(e.situacao);
  const acao = e.ilimitada ? "" : e.comprar_aqui
    ? `<button class="btn-papel ${precisa ? "verde" : ""}" ${caro ? "disabled title='Créditos insuficientes'" : ""} onclick="comprarLicencaLoja('${esc(e.tag)}','${esc(e.nome).replace(/'/g, "")}',${e.preco},${e.max})">${e.tem ? "Comprar outra" : "Comprar"} $${fmt(e.preco)}</button>`
    : `<span class="item-tag cinza">Compre em ${esc(res.nome)} · $${fmt(e.preco)}</span>`;
  return `<div class="item loja-eq lic-${e.situacao}">${e.imagem ? `<img class="loja-eq-img" src="${esc(e.imagem)}" alt="" loading="lazy" onerror="this.remove()">` : ""}
    <div class="item-nome">${esc(e.nome)}</div>
    <div class="item-sub">${e.max} animais por licença · $${fmt(e.preco)}${e.preco_base && e.preco !== e.preco_base ? ` (normal $${fmt(e.preco_base)}${e.motivo_preco ? ": " + esc(e.motivo_preco) : ""})` : ""}</div>
    <div class="item-sub"><span class="item-tag ${cor}">${rot}</span> ${sit}</div>
    ${marcas}<div style="margin-top:6px">${acao}</div></div>`;
}
async function comprarLicencaLoja(tag, nome, preco, max) {
  if (!await perguntar(`Comprar a licença de ${nome} por $${fmt(preco)}? Ela vale para ${max} animais nesta reserva.`)) return;
  let r;
  try { r = await post("/api/licenca", { tag }); } catch { return moAviso("O app não respondeu.", "erro"); }
  if (!r.ok) return moAviso(r.erro || "Não deu certo.", "erro");
  moAviso("Comprando a licença no jogo…");
  for (let i = 0; i < 12; i++) {
    await new Promise(ok => setTimeout(ok, 1000));
    let s;
    try { s = await (await fetch("/api/compra?ref=" + r.ref)).json(); } catch { continue; }
    if (!s.pronto) continue;
    moAviso(s.ok ? `Licença de ${nome} comprada. Saldo agora $${fmt(s.saldo)}.` : "O jogo não aceitou a compra da licença.", s.ok ? "ok" : "erro");
    setTimeout(() => { if (abaAtual === "loja") renderLoja(); }, 2500);     // o app relê as licenças do jogo
    return;
  }
  moAviso("O jogo não confirmou a compra. Confira as licenças no jogo.", "erro");
}

async function comprarItem(id, nome, preco) {
  if (!await perguntar(`Comprar "${nome}" por $${fmt(preco)} na loja do jogo?`)) return;
  let r;
  try { r = await post("/api/comprar", { id }); } catch { return moAviso("O app não respondeu.", "erro"); }
  if (!r.ok) return moAviso(r.erro, "erro");
  moAviso("Comprando no jogo…");
  for (let i = 0; i < 12; i++) {           // o jogo responde em 1–3 s
    await new Promise(ok => setTimeout(ok, 1000));
    let s;
    try { s = await (await fetch("/api/compra?ref=" + r.ref)).json(); } catch { continue; }
    if (!s.pronto) continue;
    if (s.ok) moAviso(`Comprado: ${nome}. Saldo agora $${fmt(s.saldo)}.`, "ok");
    else moAviso(`O jogo recusou a compra de ${nome}. Ele pode ser de um DLC que você não tem.`, "erro");
    setTimeout(() => { if (abaAtual === "loja") renderLoja(); if (abaAtual === "enciclopedia" && diario) renderEnciclopedia(); }, 1500);
    return;
  }
  moAviso("O jogo não confirmou a compra. Confira na loja do jogo.", "erro");
}

// ---------------------------------------------------------------- Diário de campo
let diario = null, diarioCat = "animais", diarioSel = null, diarioBusca = "", diarioAberto = false, diarioReserva = null;   // aberto: no celular mostra a página no lugar da lista
const moedaFmt = (i) => i.preco == null ? "" : (i.moeda === "pontos de campo" ? `${fmt(i.preco)} pts de campo` : `$${fmt(i.preco)}`);
const chips = (l, cls = "") => (l || []).map(x => `<span class="chip ${cls}">${esc(x)}</span>`).join("") || `<span class="item-sub">–</span>`;
const quando = (ts) => ts ? new Date(ts * 1000).toLocaleDateString("pt-BR") : "";

function semFoto(i, cat, grande) {
  if (cat === "animais") return silhueta(i.grupo || "outro", i.tag);
  // 14/12: o ícone do próprio jogo para cada categoria; sem ele, o símbolo de antes
  const jogo = { armas: imgTag("Inventory.Weapon.Type.Rifle.Bolt", "", "ic-jogo ic-jogo-g"), municao: imgTag("Inventory.Ammo.Bullet.308.Win", "", "ic-jogo ic-jogo-g"), roupas: imgMapa("DA_Wardrobe_MapIconData", "", "ic-jogo ic-jogo-g"),
    itens: imgTag("Inventory.Objects.Misc", "", "ic-jogo ic-jogo-g"), caes: imgMapa("DA_Kennel_MapIconData", "", "ic-jogo ic-jogo-g") }[cat];
  const ic = jogo || { guia: imgMapa("DA_HuntHistory_MapIconData", "", "ic-jogo ic-jogo-g") }[cat] || "•";
  return `<span class="ic-vazio${grande ? " g" : ""}">${ic}</span>`;
}
function fotoDiario(i, cat, grande) {
  if (!i.imagem) return semFoto(i, cat, grande);
  return `<img src="${i.imagem}${grande ? "" : "?p=1"}" alt="" loading="lazy" onerror="this.outerHTML=this.dataset.sil" data-sil="${esc(semFoto(i, cat, grande))}">`;
}

async function renderEnciclopedia() {
  const d = await (await fetch("/api/enciclopedia")).json();
  if (!d.pronto) {
    $("painel-enciclopedia").innerHTML = `<div class="diario-vazio"><h3>Diário de campo ${ajuda("ler_dados")}</h3>
      <p>Os dados do diário (fotos, hábitos, calibres, armas, roupas, cães) são lidos do jogo uma única vez.</p>
      <p>Com o jogo aberto <b>dentro de uma reserva</b>, clique no botão abaixo. A leitura é feita aos poucos (uns 10 a 15 minutos,
      sem travar o jogo) e esta página se completa sozinha no fim. Se sair da reserva no meio, é só clicar de novo: continua de onde parou.</p>
      <button class="btn-papel verde" onclick="post('/api/exportar_dados',{}).then(r=>{if(r.ok)this.textContent='Lendo dados do jogo… (uns 10 a 15 minutos)';else moAviso(r.erro||'O jogo não respondeu.','erro')})">Ler dados do jogo</button></div>`;
    setTimeout(() => { if (abaAtual === "enciclopedia") renderEnciclopedia(); }, 15000);
    return;
  }
  diario = d;
  desenharDiario();
}

// 06/12: Diário › Agenda (quando cada bicho come e dorme, do jogo) e Diário › Tocaias (relatório de cada tocaia)
const DIARIO_EXTRAS = [{ id: "agenda", nome: "Agenda" }, { id: "tocaias", nome: "Espreitas" }, { id: "objetivos", nome: "Objetivos" }];
let agendaReserva = null;
function botoesCatDiario(atual) {
  return `${ajuda("diario")}${diario.categorias.map(c => `<button data-cat="${c.id}" class="${c.id === atual ? "ativo" : ""}">${esc(c.nome)} <small>${c.itens.length}</small></button>`).join("")}`
    + DIARIO_EXTRAS.map(c => `<button data-cat="${c.id}" class="dm-extra ${c.id === atual ? "ativo" : ""}">${esc(c.nome)}</button>`).join("");
}
function ligarCatsDiario(p) {
  p.querySelectorAll(".dm-cats button").forEach(b => b.onclick = () => {
    diarioCat = b.dataset.cat; diarioSel = null; diarioBusca = "";
    diarioAberto = DIARIO_EXTRAS.some(c => c.id === diarioCat);      // no celular: Agenda e Tocaias abrem direto
    desenharDiario();
  });
}
function desenharDiarioExtra() {
  const extra = DIARIO_EXTRAS.find(c => c.id === diarioCat);
  $("painel-enciclopedia").innerHTML = `<div class="diario ${diarioAberto ? "aberto" : ""}">
    <aside class="diario-menu"><div class="dm-cats">${botoesCatDiario(extra.id)}</div>
      <div class="dm-lista"><p class="item-sub" style="padding:10px 12px">${extra.id === "agenda"
        ? "Quando cada bicho come e dorme, com os horários que o jogo usa. Espécies com a mesma rotina ficam juntas."
        : extra.id === "objetivos" ? "Os objetivos do Diário de Campo do jogo nesta reserva: o que você já cumpriu e quanto falta em cada um."
        : "O resumo de cada espreita: quanto você esperou, se o bicho chegou na hora prevista, por qual lado veio e se abateu."}</p></div></aside>
    <article class="diario-pagina"><button class="dp-voltar" onclick="diarioAberto=false;desenharDiario()">← Diário</button>
      <div id="diario-extra"><p class="item-sub">Carregando…</p></div></article>
  </div>`;
  ligarCatsDiario($("painel-enciclopedia"));
  ({ agenda: carregarAgenda, objetivos: carregarObjetivosDiario }[extra.id] || carregarRelatoriosTocaia)();
}

// barra de 24 h: verde = comendo, escura = dormindo, clara = andando; risco = hora do jogo agora
function barraAgenda(g, hora) {
  const pedacos = (ivs, cls) => ivs.flatMap(([a, b]) => b >= a ? [[a, b]] : [[a, 24], [0, b]])
    .map(([a, b]) => `<i class="${cls}" style="left:${(a / 24 * 100).toFixed(2)}%;width:${((b - a) / 24 * 100).toFixed(2)}%"></i>`).join("");
  const marcas = [0, 6, 12, 18, 24].map(h => `<b style="left:${h / 24 * 100}%">${h}h</b>`).join("");
  return `<div class="ag-barra">${pedacos(g.dormir, "ag-dorme")}${pedacos(g.comer, "ag-come")}
    ${typeof hora === "number" ? `<u style="left:${(hora / 24 * 100).toFixed(2)}%"></u>` : ""}</div><div class="ag-horas">${marcas}</div>`;
}
async function carregarAgenda() {
  let d;
  try { d = await (await fetch("/api/agenda")).json(); } catch { return; }
  const caixa = $("diario-extra");
  if (!caixa || diarioCat !== "agenda") return;
  if (!d.reservas || !d.reservas.length) {
    caixa.innerHTML = `<h2>Agenda dos bichos</h2><p class="item-sub">A agenda aparece depois de entrar numa reserva com o jogo aberto (o mod lê os horários de cada espécie e o app guarda uma cópia).</p>`;
    return;
  }
  if (!d.reservas.some(r => r.reserva === agendaReserva)) agendaReserva = d.reservas[0].reserva;
  const r = d.reservas.find(x => x.reserva === agendaReserva);
  caixa.innerHTML = `<h2>Agenda dos bichos</h2>
    ${d.reservas.length > 1 ? `<div class="ag-reservas">${d.reservas.map(x => `<button class="btn-papel ${x.reserva === agendaReserva ? "verde" : ""}" data-res="${esc(x.reserva)}">${esc(x.reserva)}</button>`).join("")}</div>` : ""}
    <p class="item-sub">${esc(r.reserva)}${r.atual && d.hora_txt ? ` · agora ${esc(d.hora_txt)} no jogo` : ""} ·
      <span class="ag-leg ag-come"></span> comendo <span class="ag-leg ag-dorme"></span> dormindo <span class="ag-leg ag-anda"></span> andando</p>
    ${r.grupos.map(g => `<section class="dp-sec ag-grupo ${g.agora ? "ag-" + g.agora : ""}">
      <h4>${esc(g.periodo_nome ? g.periodo_nome[0].toUpperCase() + g.periodo_nome.slice(1) : "Rotina")} <small>· ${g.especies.length} espécie${g.especies.length > 1 ? "s" : ""}</small></h4>
      ${barraAgenda(g, r.atual ? d.hora : null)}
      <p>Comem: <b>${esc(g.comer_txt.join(" e ") || "–")}</b>${g.dormir_txt.length ? ` · dormem: ${esc(g.dormir_txt.join(" e "))}` : ""}</p>
      ${g.agora_txt ? `<p class="ag-agora">${esc(g.agora_txt)}</p>` : ""}
      <div class="ag-esp">${g.especies.map(e => `<span class="chip cinza">${esc(e.nome)}</span>`).join("")}</div>
    </section>`).join("")}
    <p class="item-sub">Os horários vêm do próprio jogo. O bicho vai para a zona de comer ou de dormir perto do começo de cada faixa; a espreita usa esses mesmos horários.</p>`;
  caixa.querySelectorAll(".ag-reservas button").forEach(b => b.onclick = () => { agendaReserva = b.dataset.res; carregarAgenda(); });
}

const PERIODO_UM = { Crepuscular: "crepuscular", Diurnal: "diurno", Nocturnal: "noturno" };
// 06/12 (sugestão 4): a agenda do dia na página da espécie (reserva escolhida no Diário primeiro)
async function carregarAgendaAnimal(tag) {
  let d;
  try { d = await (await fetch("/api/agenda")).json(); } catch { return; }
  const caixa = $("agenda-animal");
  if (!caixa || caixa.dataset.tag !== tag) return;
  const mesma = (t) => t === tag || t.startsWith(tag + ".") || tag.startsWith(t + ".");
  const ordem = [...(d.reservas || [])].sort((a, b) => (b.reserva === diarioReserva) - (a.reserva === diarioReserva));
  for (const r of ordem) {
    const g = r.grupos.find(x => x.especies.some(e => mesma(e.tag)));
    if (!g) continue;
    const outras = g.especies.filter(e => !mesma(e.tag)).map(e => e.nome);
    caixa.innerHTML = `<section class="dp-sec ag-grupo ${r.atual && g.agora ? "ag-" + g.agora : ""}"><h4>Agenda do dia <small>· ${esc(r.reserva)}${PERIODO_UM[g.periodo] ? ` · ${PERIODO_UM[g.periodo]}` : ""}</small></h4>
      ${barraAgenda(g, r.atual ? d.hora : null)}
      <p>Come: <b>${esc(g.comer_txt.join(" e ") || "–")}</b>${g.dormir_txt.length ? ` · dorme: ${esc(g.dormir_txt.join(" e "))}` : ""}</p>
      ${r.atual && g.agora_txt ? `<p class="ag-agora">${esc(g.agora_txt)}</p>` : ""}
      ${outras.length ? `<p class="item-sub">Mesma rotina: ${esc(outras.join(", "))}.</p>` : ""}</section>`;
    return;
  }
  caixa.innerHTML = "";
}

const FIM_TOCAIA_TXT = { abate: "abate", abandonada: "abandonada", parada: "parada por você", expirou: "passou de 3 h", prazo: "prazo acabou", trocada: "trocada por outra" };
async function carregarRelatoriosTocaia() {
  let d;
  try { d = await (await fetch("/api/relatorios_tocaia")).json(); } catch { return; }
  const caixa = $("diario-extra");
  if (!caixa || diarioCat !== "tocaias") return;
  if (!d.total) {
    caixa.innerHTML = `<h2>Relatório das espreitas</h2><p class="item-sub">Ainda não há relatórios. Cada espreita (da janela da Espreita ou missão do Earl) gera um quando acaba: no abate, ao parar, ao abandonar a missão ou quando o prazo acaba.</p>`;
    return;
  }
  const pct = (a, b) => b ? Math.round(100 * a / b) + "%" : "–";
  caixa.innerHTML = `<h2>Relatório das espreitas</h2>
    <p class="mh-melhor">${d.total} espreita${d.total > 1 ? "s" : ""}, <b>${d.abatidos} com abate (${d.taxa}%)</b>.</p>
    <section class="dp-sec"><h4>Acerto por espécie</h4>
      <div class="fichas rt-fichas">${d.especies.map(s => `<div class="ficha-l com-extra">${silCel(s.especie !== "?" ? s.especie : null, null)}
        <div class="fl-txt"><b>${esc(s.nome)}</b><small>${s.total} espreita${s.total === 1 ? "" : "s"} · <em>${s.abatidos} abate${s.abatidos === 1 ? "" : "s"} (${s.taxa}%)</em></small></div>
        <div class="fl-extra"><span>Bicho veio: <b>${pct(s.chegou, s.total)}</b></span>
          <span>Na hora prevista: <b>${s.com_previsao ? `${pct(s.no_horario, s.com_previsao)}` : "–"}</b>${s.com_previsao ? ` de ${s.com_previsao}` : ""}</span>
          <span>Espera média: <b>${s.espera_media != null ? s.espera_media + " min" : "–"}</b></span></div></div>`).join("")}</div>
      <p class="item-sub">“Na hora prevista”: chegou até 30 min de jogo antes ou depois da previsão da espreita.</p></section>
    <section class="dp-sec"><h4>Últimas espreitas</h4>
      ${d.lista.map(r => `<div class="rt-item ${r.abatido ? "ok" : ""}">
        <div class="rt-topo"><b>${esc(r.especie_nome || "?")}</b> <span class="chip ${r.abatido ? "" : "cinza"}">${r.abatido ? "abatido" : "sem abate"}</span>
          ${r.alvo ? `<span class="chip latao">missão</span>` : ""}<small>${esc(r.reserva || "")} · dia ${diaR(r.dia, r.reserva) ?? "?"}${r.inicio ? ` · começou ${esc(r.inicio)}` : ""} · ${esc(FIM_TOCAIA_TXT[r.fim] || r.fim || "")}</small></div>
        <p>${esc(r.texto || "")}</p></div>`).join("")}</section>`;
}

function desenharDiario() {
  if (DIARIO_EXTRAS.some(c => c.id === diarioCat)) return desenharDiarioExtra();
  const cat = diario.categorias.find(c => c.id === diarioCat) || diario.categorias[0];
  const q = diarioBusca.trim().toLowerCase();
  // animais: primeiro a reserva (começa na reserva em que você está)
  const reservas = cat.id === "animais" ? [...new Set(cat.itens.flatMap(i => i.reservas || []))].sort() : [];
  if (reservas.length && !reservas.includes(diarioReserva)) {
    const aqui = nomeMapa((ultimoEstado && ultimoEstado.estado && ultimoEstado.estado.mapa) || "");
    diarioReserva = reservas.includes(aqui) ? aqui : reservas[0];
  }
  const daReserva = (i) => !reservas.length || (i.reservas || []).includes(diarioReserva);
  const lista = cat.itens.filter(i => daReserva(i) && (!q || (i.nome + " " + (i.sub || i.cabecalho || "") + " " + (i.calibre || "")).toLowerCase().includes(q)));
  if (diarioPedido && cat.id === "animais") {      // aberto pelo mapa (zona de um animal)
    const alvo = cat.itens.find(i => i.tag === diarioPedido);
    if (alvo) { diarioSel = alvo.id; diarioAberto = true; if (!lista.includes(alvo)) lista.unshift(alvo); }
    diarioPedido = null;
  }
  if (!diarioSel || !lista.some(i => i.id === diarioSel)) diarioSel = (lista[0] || {}).id;
  const grupos = {};
  lista.forEach(i => (grupos[i.cabecalho || i.sub || cat.nome] ||= []).push(i));
  const menu = Object.entries(grupos).map(([g, its]) => `<div class="dm-grupo">${esc(g)} <small>${its.length}</small></div>` + its.map(i => `
      <button class="dm-item ${i.id === diarioSel ? "sel" : ""}" data-id="${esc(i.id)}">
        <span class="dm-foto">${fotoDiario(i, cat.id)}</span>
        <span class="dm-nome">${esc(i.nome)}${i.tem ? ` <i class="dm-tem" title="Você tem">✔</i>` : ""}${i.abates ? ` <i class="dm-tem" title="Abatidos">${i.abates}</i>` : ""}</span>
      </button>`).join("")).join("") || `<p class="item-sub" style="padding:8px">Nada encontrado.</p>`;
  const it = cat.itens.find(i => i.id === diarioSel);
  $("painel-enciclopedia").innerHTML = `<div class="diario ${diarioAberto ? "aberto" : ""}">
    <aside class="diario-menu">
      <div class="dm-cats">${botoesCatDiario(cat.id)}</div>
      ${reservas.length ? `<div class="dm-reservas">${reservas.map(r => `<button data-res="${esc(r)}" class="${r === diarioReserva ? "ativo" : ""}">${esc(r)} <small>${cat.itens.filter(i => (i.reservas || []).includes(r)).length}</small></button>`).join("")}</div>` : ""}
      <input class="dm-busca" placeholder="Buscar…" value="${esc(diarioBusca)}">
      <div class="dm-lista">${menu}</div>
    </aside>
    <article class="diario-pagina"><button class="dp-voltar" onclick="diarioAberto=false;desenharDiario()">← ${esc(cat.nome)}</button>${it ? (cat.id === "animais" ? paginaAnimal(it) : paginaItem(it, cat)) : ""}</article>
  </div>`;
  const p = $("painel-enciclopedia");
  ligarCatsDiario(p);
  p.querySelectorAll(".dm-reservas button").forEach(b => b.onclick = () => { diarioReserva = b.dataset.res; diarioSel = null; diarioAberto = false; desenharDiario(); });
  p.querySelectorAll(".dm-item").forEach(b => b.onclick = () => { diarioSel = b.dataset.id; diarioAberto = true; desenharDiario(); p.querySelector(".diario-pagina").scrollTop = 0; });
  const busca = p.querySelector(".dm-busca");
  busca.oninput = () => { diarioBusca = busca.value; const pos = busca.selectionStart; desenharDiario(); const n = $("painel-enciclopedia").querySelector(".dm-busca"); n.focus(); n.setSelectionRange(pos, pos); };
  const sel = p.querySelector(".dm-item.sel"); if (sel) sel.scrollIntoView({ block: "nearest" });
  if (cat.id === "animais" && it) { carregarMelhorHora(it.tag); carregarAgendaAnimal(it.tag); carregarCalibresDiario(it.tag); carregarObjetivosAnimal(it.tag); }
}


// ---- 07/12 (usuário): clima de agora, o próximo e quanto falta, num selo junto do relógio do mapa (a tabela de
// visão/som/cheiro que ficava num card por cima do mapa saiu a pedido do usuário: "não funcionou, pode retirar")
function desenharClima(d) {
  const el = $("clima-chip");
  if (!el) return;
  const c = d.clima;
  if (!d.em_reserva || !c) { el.hidden = true; return; }
  const icClima = (ICONES_JOGO.extras || {}).clima;
  const html = `${icClima ? _icOuImg(`/api/img/${icClima}`, "ic-jogo") : c.icone} ${esc(c.agora)}${c.proximo ? ` <small>→ ${icClima ? "" : c.proximo.icone + " "}${esc(c.proximo.texto)} em ${esc(c.proximo.em_jogo)} (~${esc(c.proximo.em_real)} reais)</small>` : ""}`;
  if (el.innerHTML !== html) el.innerHTML = html;
  el.hidden = false;
}
// ---- 07/12 (usuário): objetivos do Diário de Campo do jogo (Scripts\carreira.lua lê a meta de cada um e os cumpridos)
const OBJ_GRUPOS = { caca: "Caça por espécie", rastros: "Rastros", armas: "Por tipo de arma", caminhada: "Caminhada", outros: "Outros" };
let carreiraDados = null, carreiraEm = 0;
async function lerCarreira() {
  if (carreiraDados && Date.now() - carreiraEm < 20000) return carreiraDados;
  try { carreiraDados = await (await fetch("/api/carreira")).json(); carreiraEm = Date.now(); } catch {}
  return carreiraDados;
}
function linhaObjetivo(o) {
  const pct = o.meta ? Math.min(100, Math.round(100 * (o.progresso || 0) / o.meta)) : (o.feito ? 100 : 0);
  return `<div class="obj-jogo ${o.feito ? "feito" : ""}"><span>${o.feito ? "✔" : "▸"} ${esc(o.texto)}</span>${o.meta ? `<b>${fmt(o.progresso || 0)} / ${fmt(o.meta)}</b>` : ""}</div>
    <div class="barra"><div style="width:${pct}%"></div></div>`;
}
const metrosObj = (o) => o.grupo === "caminhada" ? Object.assign({}, o, { progresso: Math.round((o.progresso || 0) / 100) / 10, meta: o.meta / 1000 }) : o;
async function carregarObjetivosDiario() {
  const d = await lerCarreira();
  const caixa = $("diario-extra");
  if (!caixa || diarioCat !== "objetivos") return;
  const ob = d && d.objetivos;
  if (!ob || !ob.lista || !ob.lista.length) {
    caixa.innerHTML = `<h2>Objetivos do diário</h2><p class="item-sub">Aparecem depois de entrar numa reserva com o jogo aberto (o mod lê uma vez por minuto).</p>`;
    return;
  }
  const porGrupo = {};
  for (const o of ob.lista) (porGrupo[o.grupo] ||= []).push(o);
  caixa.innerHTML = `<h2>Objetivos do diário <small>· ${esc(nomeReserva(ob.reserva))}</small></h2>
    <p class="item-sub">${ob.feitos} de ${ob.total} cumpridos. Cada um dá pontos de campo no jogo. Os que faltam vêm primeiro.</p>
    ${ob.gerais.map(linhaObjetivo).join("")}
    ${Object.entries(OBJ_GRUPOS).filter(([g]) => porGrupo[g]).map(([g, nome]) => {
      const l = porGrupo[g], f = l.filter(o => o.feito).length;
      return `<section class="dp-sec"><h4>${esc(nome)} <small>· ${f} de ${l.length}</small></h4>${l.map(o => linhaObjetivo(metrosObj(o))).join("")}</section>`;
    }).join("")}`;
}
async function carregarObjetivosAnimal(tag) {
  const d = await lerCarreira();
  const caixa = $("dp-objetivos");
  if (!caixa || caixa.dataset.tag !== tag) return;
  const l = ((d && d.objetivos && d.objetivos.lista) || []).filter(o => o.especie && (o.especie === tag || o.especie.startsWith(tag + ".") || tag.startsWith(o.especie + ".")));
  caixa.innerHTML = l.length ? `<section class="dp-sec"><h4>Objetivos do diário <small>· ${esc(nomeReserva(d.objetivos.reserva))}</small></h4>${l.map(linhaObjetivo).join("")}</section>` : "";
}
function nomeReserva(n) { n = n || ""; return /Colorado/i.test(n) ? "Colorado" : /Texas/i.test(n) ? "Texas" : /Poland/i.test(n) ? "Polônia" : n; }
// ---- 07/12 (usuário): carreira guardada pelo jogo, de cada reserva (Caçadas › Resumo)
async function carregarCarreiraJogo() {
  const el = $("cac-carreira");
  if (!el) return;
  const d = await lerCarreira();
  if (!d || !d.reservas || !d.reservas.length) { el.innerHTML = `<p class="vazio">Aparece depois de entrar numa reserva com o jogo aberto.</p>`; return; }
  el.innerHTML = `<div class="car-reservas">${d.reservas.map(r => {
    const max = Math.max(1, ...r.especies.map(e => e.n));
    return `<div class="car-res"><h4>${esc(nomeReserva(r.nivel))}</h4>
      <div class="car-num"><div><b>${fmt(r.abates)}</b><span>abatidos</span></div><div><b>${fmt(r.vendidos)}</b><span>vendidos</span></div>
        <div><b>${fmt(r.empalhados)}</b><span>empalhados</span></div><div><b>${String(r.km).replace(".", ",")} km</b><span>a pé</span></div></div>
      <div class="item-sub" style="margin:8px 0 4px">Por espécie (abatidos · vendidos · empalhados)</div>
      ${r.especies.map(e => `<div class="car-lin"><span>${esc(e.nome)}</span><i style="width:${Math.round(60 * e.n / max)}%"></i><b>${e.n} · ${e.vendidos} · ${e.empalhados}</b></div>`).join("")}
      <div class="item-sub" style="margin:8px 0 4px">Por tipo de arma</div>
      ${r.armas.map(a => `<div class="car-lin"><span>${esc(a.nome)}</span><b>${a.n}</b></div>`).join("")}</div>`;
  }).join("")}</div>`;
}
// 12 (02/12): melhor hora e a zona com mais chance de achar a espécie
// ---- 07/12 (usuário): calibres sugeridos da espécie, separados por tipo de arma. Clicar abre as armas daquele calibre
// (abas: as suas e as da loja) e a escolha do espaço, 1 ou 2.
let dpKit = null, dpCal = null;
async function carregarCalibresDiario(tag) {
  const caixa = $("dp-calibres");
  if (!caixa) return;
  let k;
  try { k = await (await fetch("/api/kit?tag=" + encodeURIComponent(tag))).json(); } catch { return; }
  if (!$("dp-calibres") || $("dp-calibres").dataset.tag !== tag || !k || !k.pronto) return;
  dpKit = k;
  const nomeCal = Object.fromEntries((k.balistica || []).map(b => [b.id, b.nome]));
  const ordem = (k.balistica || []).map(b => b.id);
  const porTipo = {};
  for (const a of k.armas || []) for (const c of a.cargas || []) {
    const t = (porTipo[a.tipo] ||= {});
    (t[c] ||= { suas: 0, total: 0 }).total++;
    if (a.tem) t[c].suas++;
  }
  const tipos = Object.keys(porTipo).sort();
  if (!tipos.length) { caixa.innerHTML = ""; return; }
  caixa.innerHTML = `<section class="dp-sec"><h4>Calibres para ${esc(k.nome || "esta espécie")} <small>clique para escolher a arma e o espaço</small></h4>
    ${tipos.map(t => `<div class="dp-cal-tipo"><span>${esc(t)}</span>${Object.keys(porTipo[t]).sort((x, y) => ordem.indexOf(x) - ordem.indexOf(y)).map(c =>
      `<button class="kit-cal ${porTipo[t][c].suas ? "" : "sem"}" onclick="dpCalibreArmas('${esc(t)}','${esc(c)}')">${esc(nomeCal[c] || c.split(".").slice(-2).join(" "))}
        <small>${porTipo[t][c].suas ? porTipo[t][c].suas + " sua" + (porTipo[t][c].suas > 1 ? "s" : "") : "só na loja"}</small></button>`).join("")}</div>`).join("")}
    ${(k.proibidos || []).length ? `<p class="mo-dica">Proibido para esta espécie: ${esc(k.proibidos.join(", "))}</p>` : ""}</section>`;
}
function dpCalibreArmas(tipo, carga, aba) {
  const k = dpKit;
  if (!k) return;
  const lista = (k.armas || []).filter(a => a.tipo === tipo && (a.cargas || []).includes(carga));
  const suas = lista.filter(a => a.tem), loja = lista.filter(a => !a.tem);
  aba = aba || (suas.length ? "minhas" : "comprar");
  dpCal = dpCal && dpCal.carga === carga && dpCal.tipo === tipo ? Object.assign(dpCal, { aba }) : { tipo, carga, aba, espaco: {} };
  const espacos = (k.slots || []).filter(s => s.tipo === "Inventory.Weapon");
  const nomeCal = ((k.balistica || []).find(b => b.id === carga) || {}).nome || carga;
  const linha = (a) => {
    const casa = (m) => m.calibre === carga ? 2 : (m.calibre && (m.calibre.startsWith(carga) || carga.startsWith(m.calibre))) ? 1 : 0;
    const mun = (a.municoes || []).filter(casa).sort((x, y) => (casa(y) - casa(x)) || ((y.tem ? 1 : 0) - (x.tem ? 1 : 0)))[0];
    const esp = dpCal.espaco[a.id] || a.slot || (tipo === "Espingarda" ? 1 : 2);
    const bts = espacos.map(s => `<button class="${esp === s.n ? "sel" : ""}" onclick="dpCal.espaco['${esc(a.id)}']=${s.n};dpCalibreArmas('${esc(tipo)}','${esc(carga)}','${aba}')">Espaço ${s.n}${s.item && s.item !== a.item ? `<small>sai ${esc(s.nome || "")}</small>` : ""}</button>`).join("");
    const pode = k.em_reserva && k.lida && mun;
    return `<div class="dp-cal-arma">${moFoto(a)}<div><b>${esc(a.nome)}</b><small>${mun ? `munição ${esc(mun.nome)}${mun.tem ? "" : " (da loja)"}` : "sem munição deste calibre"}${a.slot ? ` · hoje no espaço ${a.slot}` : ""}</small></div>
      <span class="mo-esp-bts dp-esp">${bts}</span>
      ${pode ? `<button class="btn-papel verde" onclick="dpCalPor('${esc(a.id)}','${esc(mun.id)}',${esp},${a.tem ? "false" : "true"},'${esc(a.nome).replace(/'/g, "")}',${a.preco || 0})">${a.tem ? "Pôr no espaço " + esp : "Comprar e pôr · $" + fmt(a.preco || 0)}</button>`
        : `<span class="mo-dica">${!k.em_reserva ? "entre numa reserva" : !k.lida ? "lendo a mochila…" : ""}</span>`}</div>`;
  };
  const corpo = (aba === "minhas" ? suas : loja).map(linha).join("")
    || `<p class="mo-dica">${aba === "minhas" ? "Você não tem arma deste tipo para este calibre." : "Nenhuma na loja."}</p>`;
  const html = `<div id="dp-cal-corpo"><div class="loja-secoes sug-abas">
      <button class="${aba === "minhas" ? "ativo" : ""}" onclick="dpCalibreArmas('${esc(tipo)}','${esc(carga)}','minhas')">As suas (${suas.length})</button>
      <button class="${aba === "comprar" ? "ativo" : ""}" onclick="dpCalibreArmas('${esc(tipo)}','${esc(carga)}','comprar')">Comprar (${loja.length})</button></div>${corpo}</div>`;
  if ($("dp-cal-corpo")) { $("dp-cal-corpo").outerHTML = html; return; }
  moModal(`<header class="mo-jan-topo"><div><h3>${esc(tipo)} · ${esc(nomeCal)}</h3><small>${esc(k.nome || "")} · escolha a arma e o espaço (1 ou 2)</small></div>
      <button class="mo-x" onclick="moFecharModal()">✕</button></header>
    <div class="mo-jan-corpo">${html}</div>`);
}
async function dpCalPor(arma, municao, espaco, comprar, nome, preco) {
  if (comprar && !await perguntar(`Comprar ${nome} na loja do jogo ($${fmt(preco)}) e pôr no espaço ${espaco}?`, "Comprar e pôr")) return;
  let r;
  try { r = await post("/api/mochila", { acao: "sugestao", tag: dpKit.tag, s: { tipo: "arma", arma, municao, espaco, chave: "diario" } }); }
  catch { return moAviso("O app não respondeu.", "erro"); }
  if (!r.ok) return moAviso(r.erro || "Não deu certo.", "erro");
  moFecharModal();
  moAviso(r.nada ? "Nada para mudar: já está assim no jogo." : `Enviado para o jogo${r.trocas > 1 ? ` (${r.trocas} trocas)` : ""}…`, "ok");
  setTimeout(() => { if (dpKit) carregarCalibresDiario(dpKit.tag); }, ((r.segundos || 3) + 3) * 1000);
}
async function carregarMelhorHora(tag) {
  const caixa = $("melhor-hora");
  if (!caixa || caixa.dataset.tag !== tag) return;
  let d;
  try { d = await (await fetch("/api/melhor_hora?especie=" + encodeURIComponent(tag))).json(); } catch { return; }
  if (!$("melhor-hora") || $("melhor-hora").dataset.tag !== tag) return;
  if (!d.ok) { caixa.innerHTML = ""; return; }
  if (!d.melhor) { caixa.innerHTML = `<section class="dp-sec mh"><h4>Melhor hora para caçar</h4><p class="item-sub">${esc(d.dica || "")}</p></section>`; return; }
  const m = d.melhor, h = typeof d.hora === "number" ? `${Math.floor(d.hora)}h${String(Math.round((d.hora % 1) * 60)).padStart(2, "0")}` : "";
  const quando = m.falta_h === 0 ? "<b>agora</b>" : m.falta_h != null ? `daqui a ${m.falta_h < 1 ? Math.round(m.falta_h * 60) + " min" : m.falta_h.toFixed(1).replace(".", ",") + " h"} de jogo (≈ ${d.falta_real_min} min reais)` : "horário ainda desconhecido";
  const linha = (z, i) => `<li><b>${i + 1}.</b> Área de ${esc(z.tipo_nome || "")} · ${z.bando ? `${z.bando} no bando` : `${z.vistos} vistos`}${z.faixas.length ? ` · ${esc(z.faixas.join(", "))}` : ""}${z.dist ? ` · ${metros(z.dist)}` : ""}
      <button class="btn-papel" onclick='levarAZona(${JSON.stringify({ x: z.x, y: z.y })}, ${JSON.stringify("Melhor zona: " + (d.especie_nome || ""))})'>Levar</button></li>`;
  caixa.innerHTML = `<section class="dp-sec mh"><h4>Melhor hora para caçar ${h ? `<small>· agora ${h} no jogo</small>` : ""}</h4>
    <p class="mh-melhor">Melhor aposta: <b>área de ${esc(m.tipo_nome || "")}</b>${m.bando ? `, ${m.bando} ${esc((d.especie_nome || "").toLowerCase())} no bando` : ""}${m.dist ? `, a ${metros(m.dist)}` : ""}.<br>
      ${m.faixas.length ? `Horário: ${esc(m.faixas.join(" e "))} · ` : ""}${quando}</p>
    <button class="btn-papel verde" onclick='levarAZona(${JSON.stringify({ x: m.x, y: m.y })}, ${JSON.stringify("Melhor zona: " + (d.especie_nome || ""))})'>Levar até lá (rota)</button>
    ${d.zonas.length > 1 ? `<details><summary>Outras zonas</summary><ol class="mh-lista">${d.zonas.slice(1).map((z, i) => linha(z, i + 1)).join("")}</ol></details>` : ""}</section>`;
}
// põe o pino na zona (a rota verde pelas estradas vai até ele) e abre o mapa
async function levarAZona(p, rotulo) {
  await post("/api/pino", { x: p.x, y: p.y, rotulo });
  verNoMapa(Object.assign({ txt: rotulo }, p));
  atualizar();
}

function secao(titulo, corpo) { return corpo ? `<section class="dp-sec"><h4>${esc(titulo)}</h4>${corpo}</section>` : ""; }
function paragrafos(l) { return (l || []).filter(Boolean).map(t => `<p>${esc(t)}</p>`).join(""); }

function paginaAnimal(a) {
  const dados = [
    a.preco_kg != null && ["Preço por kg", `$${a.preco_kg.toFixed(2)}`],
    a.taxidermia != null && ["Taxidermia", `$${fmt(a.taxidermia)}`],
    a.chamado_m && ["Chamado ouvido a", `${fmt(a.chamado_m)} m`],
    a.tipo_caca && ["Tipo de caça", esc(a.tipo_caca)],
    // 19/12 23h14 (usuário: "estimativa de vida de cada animal em anos, do jogo"): idade em que morrem de velho, do save
    a.vida && ["Vida no jogo", (() => { const r = x => Math.round(x), mn = r(a.vida.min), mx = r(a.vida.max), md = r(a.vida.media);
      return `${mn === mx ? `${mn}` : `${mn} a ${mx}`} anos <small>(média ${md} ${md === 1 ? "ano" : "anos"}, ${fmt(a.vida.n)} bichos do seu save)</small>`; })()],
  ].filter(Boolean);
  const meus = [["Avistados", a.vistos], ["Abatidos", a.abates],
    a.melhor_genetica != null && ["Melhor genética", pct(a.melhor_genetica)],
    a.tiro_mais_longo && ["Tiro mais longo", metros(a.tiro_mais_longo)]].filter(Boolean);
  return `<header class="dp-topo">
      <div class="dp-foto animal">${fotoDiario(a, "animais", true)}</div>
      <div><div class="dp-cab">${esc(a.cabecalho)}</div><h2>${esc(a.nome)}</h2>
        <div>${(a.reservas || []).map(r => `<span class="chip latao">${esc(r)}</span>`).join("")}</div>
        ${a.descricao ? `<p class="dp-desc">${esc(a.descricao)}</p>` : ""}</div>
    </header>
    <div id="melhor-hora" class="melhor-hora" data-tag="${esc(a.tag)}"></div>
    <div id="agenda-animal" data-tag="${esc(a.tag)}"></div>
    <div id="dp-calibres" class="dp-calibres" data-tag="${esc(a.tag)}"></div>
    <div id="dp-objetivos" data-tag="${esc(a.tag)}"></div>
    <div class="dp-cacar"><button class="mo-principal" onclick="cacarNaMochila('${esc(a.tag)}')"><span class="mo-principal-ico">★</span>
      <span><b>Montar a caçada na Mochila</b><small>balística, armas, munição, chamadores e licença desta espécie</small></span></button></div>
    <div class="dp-colunas">
      <div>
        ${secao(a.secoes_titulo || "Aparência e hábitos", paragrafos(a.secoes))}
        ${secao(a.habitat_titulo || "Habitat / bioma preferido", paragrafos(a.habitat))}
      </div>
      <div>
        ${secao("Dados de caça", dados.length ? `<table class="dp-tab">${dados.map(([k, v]) => `<tr><td>${k}</td><td>${v}</td></tr>`).join("")}</table>` : "")}
        ${a.medalhas.length ? secao("Medalhas (pontuação do troféu)", `<table class="dp-tab">${a.medalhas.map(m => `<tr><td><span class="medalha ${esc(m.nome)}"></span>${esc(m.nome)}</td><td>${m.pontos}+</td></tr>`).join("")}</table>`) : ""}
        ${secao("Seus registros", `<table class="dp-tab">${meus.map(([k, v]) => `<tr><td>${k}</td><td>${v}</td></tr>`).join("")}</table>` +
          (a.ultimos_abates.length ? `<div class="item-sub" style="margin-top:6px">${a.ultimos_abates.map(x => `${quando(x.ts)} · ${metros(x.distancia_m)} · ${x.calibre || "?"} · genética ${pct(x.genetica || 0)}`).join("<br>")}</div>` : ""))}
        ${a.licencas.length ? secao("Licenças", `<div class="dp-licencas">${a.licencas.map(l => `<figure><img src="${l.imagem}" loading="lazy" onerror="this.closest('figure').remove()"><figcaption>${esc(l.reserva)}</figcaption></figure>`).join("")}</div>`) : ""}
      </div>
    </div>`;
}

function paginaItem(i, cat) {
  const linhas = [
    i.sub && ["Tipo", esc(i.sub)], i.raca && ["Raça", esc(i.raca)], i.marca && ["Marca", esc(i.marca)],
    i.preco != null && ["Preço", moedaFmt(i)], i.cargas && ["Quantidade por compra", i.cargas],
    i.calibre && ["Calibre", esc(i.calibre)],
    i.usos != null ? ["Usos que restam", i.usos ? `${i.usos} (somando todas as embalagens)` : "Acabou · compre mais"]
      : i.tem != null && ["Situação", i.em_uso ? "Em uso agora" : i.tem ? "Você tem" : "Não tem"],
  ].filter(Boolean);
  if (cat.id === "guia") return `<header class="dp-topo"><div class="dp-foto">${fotoDiario(i, cat.id, true)}</div>
      <div><div class="dp-cab">${esc(i.sub)}</div><h2>${esc(i.nome)}</h2>${i.descricao ? `<p class="dp-desc">${esc(i.descricao)}</p>` : ""}</div></header>`;
  const compravel = (!i.tem || i.usos != null) && i.preco && i.moeda === "créditos" && (cat.id === "roupas" || cat.id === "itens" || cat.id === "armas" || cat.id === "municao");
  return `<header class="dp-topo">
      <div class="dp-foto">${fotoDiario(i, cat.id, true)}</div>
      <div><div class="dp-cab">${esc(cat.nome)} · ${esc(i.sub || "")}</div><h2>${esc(i.nome)}</h2>
        ${i.usos != null ? `<span class="chip">${i.usos ? `${i.usos} usos restando` : "Acabou"}</span>` : i.tem ? `<span class="chip">✔ ${i.em_uso ? "Em uso" : "Você tem"}</span>` : ""}
        ${i.descricao ? `<p class="dp-desc">${esc(i.descricao)}</p>` : ""}
        ${compravel ? `<button class="btn-papel verde" onclick="comprarItem('${esc(i.id)}','${esc(i.nome).replace(/'/g, "")}',${i.preco})">Comprar ${moedaFmt(i)}</button>` : ""}</div>
    </header>
    <div class="dp-colunas">
      <div>
        ${secao("Ficha", `<table class="dp-tab">${linhas.map(([k, v]) => `<tr><td>${k}</td><td>${v}</td></tr>`).join("")}</table>`)}
        ${i.stats ? secao(`Camuflagem ${i.camuflagem}/100`, barraStat("Visual", i.stats.visual) + barraStat("Som", i.stats.som) + barraStat("Cheiro", i.stats.cheiro) + barraStat("Corrida", i.stats.corrida)) : ""}
        ${i.atributos ? secao("Características", `<table class="dp-tab">${Object.entries(i.atributos).map(([k, v]) => `<tr><td>${esc(k)}</td><td>${v}</td></tr>`).join("")}</table>`) : ""}
      </div>
      <div>
        ${(i.calibres || []).map(c => secao(`${cat.id === "armas" ? "Calibre " : ""}${c.nome} — espécies permitidas`, chips(c.especies)) +
          (c.proibidas.length ? `<div class="dp-proib"><b>Proibido para:</b> ${chips(c.proibidas, "vermelho")}</div>` : "")).join("")}
      </div>
    </div>`;
}

function atualizarAba() {
  if (abaAtual === "armario") renderArmario();
  else if (abaAtual === "loja") renderLoja();
  else if (abaAtual === "enciclopedia") renderEnciclopedia();
  else if (abaAtual === "manejo") renderManejo();
}
setInterval(() => { if (!document.hidden && (abaAtual === "armario" || abaAtual === "loja" || abaAtual === "manejo")) atualizarAba(); }, 8000);

// ---------------------------------------------------------------- Manejo da reserva (só no app: nada aqui mexe no jogo)
let manejoAssin = "", agendaDados = [];
function agendaHtml() {
  if (!agendaDados.length) return `<h3>Agenda de agora</h3><p class="item-sub">Marque animais nas zonas com o binóculo: o app aprende os horários de cada bando e mostra aqui onde eles costumam estar nesta hora do jogo.</p>`;
  const NT = { Eating: "comendo", Drinking: "bebendo", Sleeping: "descansando", Roaming: "circulando" };
  return `<h3>Agenda de agora</h3><p class="item-sub">Pelos horários que você já viu: onde os bandos costumam estar nesta hora do jogo.</p>
    <div class="agenda">${agendaDados.map(a => `<button class="ag-i" onclick='verNoMapa(${JSON.stringify({ x: a.x, y: a.y, z: 0 })})'>
      ${silhueta(a.grupo || "outro", a.especie)}<span><b>${esc(a.especie_nome || "")}</b><small>${NT[a.tipo] || ""}${a.dist ? " · " + metros(a.dist) : ""}</small></span></button>`).join("")}</div>`;
}
const NOME_RESERVA = r => /Colorado/i.test(r || "") ? "Colorado" : /Texas/i.test(r || "") ? "Texas" : /Poland|Polonia/i.test(r || "") ? "Polônia" : /Alaska/i.test(r || "") ? "Alasca" : (r || "–");
let salaAssin = "";
async function renderSalaTrofeus() {
  let l;
  try { l = await (await fetch("/api/trofeus")).json(); } catch { return; }
  const a = JSON.stringify(l);
  if (a === salaAssin) return;
  salaAssin = a;
  const origem = t => t.origem === "modo_foto" ? "modo foto" : t.origem === "f9" || t.manual ? "F9" : "foto antiga";
  $("sala-trofeus").innerHTML = (l.length ? `<div class="sala">${l.map(t => `<figure class="sala-i">
      ${t.arquivo ? `<a href="/api/trofeu/${esc(t.arquivo)}" target="_blank"><img src="/api/trofeu/${esc(t.arquivo)}" loading="lazy" alt="Troféu" onerror="this.parentElement.outerHTML='<div class=&quot;sala-sem&quot;>foto apagada do PC</div>'"></a>` : `<div class="sala-sem">sem foto</div>`}
      <button class="sala-apagar" title="Apagar esta foto" onclick="apagarFoto(${t.ts})">✕</button>
      ${t.arquivo ? `<button class="sala-partilhar" title="Imagem com os dados do troféu, para mandar" onclick="compartilharTrofeu('${esc(t.arquivo)}')">Compartilhar</button>` : ""}
      <figcaption>${quando(t.ts)}${t.dia != null ? ` · dia ${diaR(t.dia, t.reserva)}` : ""}${t.reserva ? " · " + esc(nomeMapa(t.reserva)) : ""} · ${origem(t)}</figcaption></figure>`).join("")}</div>`
    : `<p class="vazio">Nenhuma foto ainda.</p>`)
    + `<p class="item-sub">Aperte <b>F9</b> no jogo para tirar a foto: o app do PC tira o print da tela e coloca aqui. Vale no estande de troféus ou no campo, com o animal abatido. Dica: abra o modo foto do jogo (menu de pausa), arrume o enquadramento e aperte F9.</p>`;
}
async function apagarFoto(ts) {
  if (!(await perguntar("Apagar esta foto da Sala de troféus?\n\nA foto original do jogo continua onde estava.", "Apagar foto"))) return;
  const r = await post("/api/trofeus/apagar", { ts });
  if (r.ok) { salaAssin = ""; renderSalaTrofeus(); } else moAviso("Não achei essa foto.", "erro");
}
// ---- cão no mapa (posição, estado e energia lidos do jogo)
const ESTADO_CAO = { 1: "vindo", 2: "ganhando petisco", 3: "examinando a região", 4: "junto", 5: "buscando a caça", 6: "indo ao ponto", 7: "examinando a região", 8: "parado (fica)",
  9: "subindo no carro", 10: "no carro", 11: "descendo do carro", 12: "voltando", 13: "farejando", 14: "na trilha", 15: "perseguindo",
  // 09/12 (Advanced Dogs, enum ECompanionState do jogo)
  16: "acuou a caça", 17: "perdeu a caça", 18: "ferido", 19: "rastreando", 20: "voltando para você", 21: "procurando", 22: "tocando a caça", 23: "levantando a caça" };
const CAO_FERIDO = { 1: "ferido na pata esquerda", 2: "ferido na pata direita" };
// 12/12 (usuário: "1 ícone só de cachorro mesmo com 2 ou 3 no mapa; um ícone pra cada um na cor do colete"):
// um marcador por cão (estado.caes), pintado com a cor do colete que o mod lê (CompanionData.Cosmetics, ou a coleira)
const CORES_COLETE = { yellow: "#f2c230", orange: "#f26b1d", red: "#d63a2f", green: "#3f9b3f", blue: "#2f74d6", pink: "#e05aa8",
  purple: "#8a4fc9", black: "#2a2a2a", white: "#f2f2f2", camo: "#6f6a3c", coyote: "#a8875a", tan: "#b89a6a", brown: "#7a5232", grey: "#8a8a8a", gray: "#8a8a8a" };
const CORES_CAO_RESERVA = ["#f26b1d", "#2f74d6", "#3f9b3f"];
const RACAS_CAO = { Labrador: "Labrador", CoonHound: "Coonhound", FoxHound: "Foxhound", Beagle: "Beagle", Braque: "Braco", Bavarian: "Bávaro" };
function corDoCao(c, i) {
  const partes = String(c.colete || "").split("_").map(x => x.toLowerCase());
  for (let k = partes.length - 1; k >= 0; k--) if (CORES_COLETE[partes[k]]) return CORES_COLETE[partes[k]];
  return CORES_CAO_RESERVA[i % CORES_CAO_RESERVA.length];
}
function racaDoCao(c) {
  const p = String(c.raca || "").split(".");   // Companion.Type.Retriever.Labrador.Black
  const r = p[3] || p[2] || "";
  return RACAS_CAO[r] || Object.entries(RACAS_CAO).find(([k]) => r.toLowerCase().includes(k.toLowerCase()))?.[1] || r;
}
function nomeDoCao(c) {
  const raca = racaDoCao(c);
  return `${c.nome || "Seu cão"}${raca ? ` (${raca})` : ""}`;
}
let marcCao = null;          // o primeiro marcador (outros trechos só perguntam se há cão no mapa)
const marcCaes = new Map();  // id do cão -> marcador
function desenharCao(d) {
  const lista = d.em_reserva ? (d.caes && d.caes.length ? d.caes : ((d.estado || {}).cao ? [d.estado.cao] : [])).filter(c => c && c.estado !== 10) : [];
  const vistos = new Set();
  const jogador = (d.estado || {}).pos;
  lista.forEach((c, i) => {
    const id = c.id || `cao${i}`;
    vistos.add(id);
    const dist = jogador ? distancia(jogador, c) : null;
    const cor = corDoCao(c, i);
    // colado em você (até 12 m) o ícone ficava escondido embaixo da sua seta (02/12): desloca para o lado; com 2 ou 3 cães
    // juntos, cada um vai para um lado para não ficar um embaixo do outro
    const perto = lista.slice(0, i).filter(o => distancia(o, c) < 5).length;
    const colado = dist != null && dist < 12;
    const ancora = colado ? [[-8, -8], [34, -8], [13, -30]][i % 3] : [13 - perto * 20, 13];
    const chave = `${cor}|${ancora}`;
    const txt = `<b>${esc(nomeDoCao(c))}</b><br>${esc(ESTADO_CAO[c.estado] || (c.estado != null ? `estado ${c.estado}` : "em campo"))}${c.energia != null ? ` · energia ${Math.round(c.energia * 100)}%` : ""}${dist != null ? ` · ${metros(dist)}` : ""}${CAO_FERIDO[c.ferido] ? `<br>${CAO_FERIDO[c.ferido]}` : ""}`;
    let m = marcCaes.get(id);
    if (!m) {
      m = L.marker(toLL(c), { icon: L.divIcon({ className: "", html: `<div class="mk-cao" style="background:${cor};border-color:#1b140c">${imgMapa("DA_Companion_MapIconData", "🐕", "img-jogo")}</div>`, iconSize: [26, 26], iconAnchor: ancora }), zIndexOffset: 1100 }).addTo(mapa);
      m.bindPopup(popupCao, { minWidth: 230 });
      m._chave = chave;
      marcCaes.set(id, m);
    } else if (m._chave !== chave) {
      m.setIcon(L.divIcon({ className: "", html: `<div class="mk-cao" style="background:${cor};border-color:#1b140c">${imgMapa("DA_Companion_MapIconData", "🐕", "img-jogo")}</div>`, iconSize: [26, 26], iconAnchor: ancora }));
      m._chave = chave;
    }
    m._cao = Object.assign({}, c, { dist });
    m.setLatLng(toLL(c)).bindTooltip(txt);
  });
  for (const [id, m] of marcCaes) if (!vistos.has(id)) { mapa.removeLayer(m); marcCaes.delete(id); }
  marcCao = marcCaes.size ? marcCaes.values().next().value : null;
  if (!caoAtual || !vistos.has(caoAtual.id)) caoAtual = marcCao ? Object.assign({}, marcCao._cao) : null;
}
// comandos do cão pelo app (02/12): valem também dentro da torre e do esconderijo, onde o jogo desliga a roda
let caoAtual = null;
const CAO_ALCANCE = 70;
const CAO_BOTOES = [["Callback", "Vem"], ["Heel", "Junto"], ["Stay", "Fica"], ["Retrieve", "Traz"], ["Trail", "Rastrear"], ["Follow", "Examinar"], ["Treat", "Carinho"]];
// 09/12: até 3 cães; 12/12: cada um tem o seu marcador, e a janela de um mostra os outros
function caoOutros() {
  const caes = (ultimoEstado || {}).caes || [];
  const outros = caes.filter(o => o.id !== (caoAtual || {}).id);
  if (!outros.length || caes.length < 2) return "";
  return `<p>${outros.map(o => `<b>${esc(nomeDoCao(o))}</b> · ${esc(ESTADO_CAO[o.estado] || "em campo")}${o.energia != null ? ` · energia ${Math.round(o.energia * 100)}%` : ""}${CAO_FERIDO[o.ferido] ? ` · ${CAO_FERIDO[o.ferido]}` : ""}`).join("<br>")}</p>`;
}
function popupCao(marcador) {
  if (marcador && marcador._cao) caoAtual = Object.assign({}, marcador._cao);   // 12/12: a janela é do cão que você tocou
  const c = caoAtual || {};
  const longe = c.dist != null && c.dist > CAO_ALCANCE;
  return `<div class="cao-pop"><b>${esc(nomeDoCao(c))}</b> · ${esc(ESTADO_CAO[c.estado] || "em campo")}${c.dist != null ? ` · ${metros(c.dist)}` : ""}
    ${CAO_FERIDO[c.ferido] ? `<p class="cao-longe">${esc(c.nome || "Seu cão")} está ${CAO_FERIDO[c.ferido]}.</p>` : ""}
    ${caoOutros()}
    ${longe ? `<p class="cao-longe">Longe demais: o jogo só aceita comandos até ${CAO_ALCANCE} m. Ao tocar num comando, o app chama ele para perto e manda o comando quando ele chegar.</p>` : ""}
    <div class="cao-cmds">${CAO_BOTOES.map(([k, n]) => `<button class="btn-papel" onclick="mandarCao('${k}')">${n}</button>`).join("")}
      ${((ultimoEstado || {}).cao_especiais || []).filter(e => !CAO_BOTOES.some(([k]) => k === e.k)).map(e => `<button class="btn-papel" title="Comando especial: ${esc(e.tipo)}" onclick="mandarCao('${esc(e.k)}')">${esc(e.nome)}</button>`).join("")}
      ${((ultimoEstado || {}).cao_comandos_novos || []).map(c => `<button class="btn-papel cao-novo" title="Comando novo do jogo (${esc(c.k)})" onclick="mandarCao('${esc(c.k)}')">${esc(c.nome)} <small>novo</small></button>`).join("")}
      <button class="btn-papel verde cao-mira" onclick="mandarCao('mira')">Lá: onde você mira</button></div>
    <small>Funciona também dentro da torre e do esconderijo. Para mandar a um ponto, toque no mapa.</small></div>`;
}
async function mandarCao(acao, ev, ponto) {
  ev?.stopPropagation();
  const r = await post("/api/cao", Object.assign({ acao }, ponto || {})).catch(() => ({ ok: false, erro: "Sem resposta do app." }));
  mapa.closePopup();
  if (!r.ok) moAviso(r.erro || "O cão não recebeu o comando.", "erro");
  else if (r.aviso) moAviso(r.aviso, "ok");
}
function caoAqui(ev) {
  if (!pinoPendente) return;
  const w = fromLL(pinoPendente.ll);
  mandarCao("ir", ev, { x: w.x, y: w.y });
}
// ---- marcas do F7 no mapa
const grupoMarcas = L.layerGroup().addTo(mapa);
let marcasTexto = "";
function desenharMarcas(d) {
  const l = d.em_reserva ? (d.marcas || []) : [];
  const t = JSON.stringify(l.map(m => m.id));
  if (t === marcasTexto) return;
  marcasTexto = t;
  grupoMarcas.clearLayers();
  l.forEach((m, i) => L.marker(toLL(m), { icon: L.divIcon({ className: "", html: `<div class="mk-marca">${i + 1}</div>`, iconSize: [22, 22], iconAnchor: [11, 11] }), zIndexOffset: 800 })
    .bindPopup(`<b>Marca ${i + 1} (F7)</b><br>${quando(m.ts)}${m.dia != null ? ` · dia ${diaR(m.dia, m.reserva)}` : ""}${m.hora != null ? ` · ${horaTexto(m.hora)}` : ""}
      <div style="margin-top:8px;display:flex;gap:6px"><button class="btn-papel" onclick="apagarMarca('${m.id}')">Apagar</button></div>`).addTo(grupoMarcas));
}
async function apagarMarca(id) { mapa.closePopup(); await post("/api/marca", { id }); marcasTexto = ""; }
function verNoMapa(pos) {
  irPara("mapa");
  setTimeout(() => { marcarSeguindo(false); mapa.setView(toLL(pos), Math.max(mapa.getZoom(), 2)); L.popup().setLatLng(toLL(pos)).setContent(pos.txt || "Último lugar onde você viu o animal").openOn(mapa); }, 120);
}
// 06/12 (usuário: "quero tudo"): manejo ao vivo pela simulação dos bichos lida na memória do jogo
function manejoAoVivoHtml(v) {
  if (!v || !v.ligado) return "";
  const mortes = (v.mortes || []).map(m => `<div class="mj-mon-i"><b>${esc(m.especie_nome || "Animal")}</b> ${m.sexo === 0 ? "macho" : m.sexo === 1 ? "fêmea" : ""}
      <span>sumiu ${m.dia != null ? `no dia ${diaR(m.dia, m.reserva)}` : ""}${m.hora != null ? ` às ${horaTexto(m.hora)}` : ""}${m.predador_nome ? ` · ${esc(m.predador_nome.toLowerCase())} por perto` : ""}${m.dist != null ? ` · ${metros(m.dist)} de você` : ""}</span>
      <button class="btn-papel" onclick='verNoMapa(${JSON.stringify({ x: m.x, y: m.y, txt: "Onde " + (m.especie_nome || "o animal") + " sumiu da simulação" })})'>Ver</button></div>`).join("");
  const preds = (v.predadores || []).map(o => `<div class="mj-mon-i"><b>${esc(o.predador_nome || "Predador")}</b> perto de um bando de ${esc((o.presa_nome || "").toLowerCase())}
      <span>a ${metros(o.dist)} do bando (${o.n} ${o.n === 1 ? "animal" : "animais"})${o.de_voce != null ? ` · ${metros(o.de_voce)} de você` : ""}</span></div>`).join("");
  return `<div class="mj-aovivo"><h4>Ao vivo na simulação do jogo</h4>
    ${!v.lendo ? `<p class="item-sub">Com o jogo aberto numa reserva, o app lê a simulação dos bichos (até 1 min para começar).</p>` : ""}
    ${v.lendo ? `<h5>Predadores encostando nos bandos agora</h5>${preds || `<p class="item-sub">Nenhum predador a menos de 250 m de um bando que ele caça.</p>`}` : ""}
    <h5>Sumiram da simulação (provável morte)</h5>${mortes || `<p class="item-sub">Nenhum ainda. Quem some sem ser abate seu aparece aqui antes de o save do jogo mostrar.</p>`}</div>`;
}
// 13/12 (usuário): aba "Abates × reserva" dentro do Manejo: cruza os seus abates com quem ainda vive na reserva, os que
// entraram e os que morreram de velhice (dia do jogo), com a idade atual estimada. Por mapa, sem localização.
let manejoVista = "geral", cruzReserva = null, cruzEspecie = null, cruzAssin = "";
const manejoVistasHtml = () => `<div class="cac-abas mj-vistas">
    <button class="${manejoVista === "geral" ? "ativo" : ""}" onclick="trocarVistaManejo('geral')">Visão geral</button>
    <button class="${manejoVista === "controle" ? "ativo" : ""}" onclick="trocarVistaManejo('controle')">Controle populacional</button>
    <button class="${manejoVista === "cruzado" ? "ativo" : ""}" onclick="trocarVistaManejo('cruzado')">Abates × reserva</button></div>`;
function trocarVistaManejo(v) { manejoVista = v; manejoAssin = ""; cruzAssin = ""; ctrlAssin = ""; $("painel-manejo").innerHTML = ""; renderManejo(); }
function cruzIdade(dias, classe) {
  if (dias == null) return classe ? esc(classe) : "–";
  const anos = dias / 365;
  return `${classe ? esc(classe) + " · " : ""}${anos >= 1 ? num1(Math.round(anos * 10) / 10) + " ano" + (anos >= 2 ? "s" : "") : fmt(dias) + " dias"}`;
}
// 13/12 12h08 (ideia 6): uma série por gráfico (potencial e idade têm escalas diferentes: dois gráficos, nunca dois eixos)
function miniSerie(pontos, titulo, fmtY, fmtTip) {
  const W = 420, H = 150, ml = 46, mr = 12, mt = 12, mb = 26;
  if (pontos.length < 2) return `<div class="cz-graf"><h5>${titulo}</h5><p class="vazio">O gráfico aparece com pelo menos 2 dias de censo${pontos.length ? " (por enquanto 1)" : ""}.</p></div>`;
  const xs = pontos.map(p => p[0]), ys = pontos.map(p => p[1]);
  let x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  if (x1 === x0) x1 = x0 + 1;
  const pad = (y1 - y0) * 0.15 || Math.abs(y1) * 0.05 || 1;
  y0 -= pad; y1 += pad;
  const X = v => ml + (v - x0) / (x1 - x0) * (W - ml - mr), Y = v => mt + (1 - (v - y0) / (y1 - y0)) * (H - mt - mb);
  const linha = pontos.map((p, i) => `${i ? "L" : "M"}${X(p[0]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join("");
  const grade = [y0 + (y1 - y0) * 0.1, (y0 + y1) / 2, y1 - (y1 - y0) * 0.1].map(v => `<line x1="${ml}" x2="${W - mr}" y1="${Y(v)}" y2="${Y(v)}" class="cz-g-grade"/><text x="${ml - 6}" y="${Y(v) + 4}" text-anchor="end" class="cz-g-txt">${fmtY(v)}</text>`).join("");
  const pts = pontos.map(p => `<g class="cz-g-ponto"><circle cx="${X(p[0])}" cy="${Y(p[1])}" r="12" class="cz-g-alvo"/><circle cx="${X(p[0])}" cy="${Y(p[1])}" r="4" class="cz-g-marca"/><title>Dia ${diaR(p[0])}: ${fmtTip(p[1])}</title></g>`).join("");
  const ult = pontos[pontos.length - 1];
  return `<div class="cz-graf"><h5>${titulo} <small>agora ${fmtTip(ult[1])}</small></h5>
    <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(titulo)}">${grade}
      <line x1="${ml}" x2="${W - mr}" y1="${H - mb}" y2="${H - mb}" class="cz-g-eixo"/>
      <text x="${ml}" y="${H - 8}" class="cz-g-txt">dia ${diaR(x0)}</text><text x="${W - mr}" y="${H - 8}" text-anchor="end" class="cz-g-txt">dia ${diaR(Math.max(...xs))}</text>
      <path d="${linha}" class="cz-g-linha"/>${pts}</svg></div>`;
}
function serieManejoHtml(serie) {
  if (!serie || !serie.length) return "";
  const pot = serie.filter(p => p[1] != null).map(p => [p[0], p[1]]);
  const idade = serie.filter(p => p[2] != null).map(p => [p[0], p[2] / 365]);
  const anos = v => num1(Math.round(v * 10) / 10) + " anos";
  const pc1 = v => num1(Math.round(v * 1000) / 10) + "%";
  return `<div class="cz-grafs">${miniSerie(pot, "Potencial médio dos vivos", pc1, pc1)}
    ${miniSerie(idade, "Idade média dos vivos", v => num1(Math.round(v * 100) / 100), anos)}</div>
    <p class="item-sub">Um ponto por dia do jogo em que o app leu o censo. A idade média começou a ser guardada em 13/12; o potencial, desde o início do censo. Passe o mouse num ponto para ver o valor.</p>`;
}
// 13/12 12h08 (ideia 4): líderes de bando que você abateu e o que aconteceu com o bando
function lideresAbatidosHtml(l) {
  if (!l || !l.length) return "";
  return `<h3>Líderes de bando que você abateu</h3><div class="tabela-rola"><table class="tabela"><thead><tr><th>Espécie</th><th>Quando</th><th class="nr">Seguiam</th>
      <th class="nr" title="Distância mediana de cada bicho ao centro do bando, pela simulação do jogo">Bando espalhado</th><th>Novo líder</th></tr></thead><tbody>
    ${l.map(x => `<tr><td><b>${esc(x.especie_nome || "Animal")}</b></td><td>${x.dia != null ? "dia " + diaR(x.dia, x.reserva) : quando(x.ts)}</td>
      <td class="nr">${x.seguidores}${x.vivos != null && x.vivos < x.seguidores ? `<br><small>${x.vivos} ainda vivos</small>` : ""}</td>
      <td class="nr">${x.esp_antes != null ? `${x.esp_antes} m${x.esp_agora != null ? ` → ${x.esp_agora} m` : ""}<br><small>${x.acompanhando ? "acompanhando" : "acompanhado"} · ${num1(x.horas)} h</small>` : "–"}</td>
      <td>${x.novo_lider ? esc(x.novo_lider) + (x.novo_lider_dia != null ? ` <small>(dia ${diaR(x.novo_lider_dia, x.reserva)})</small>` : "") : `<small>${x.acompanhando ? "ainda não visto (precisa estar perto do bando)" : "não visto"}</small>`}</td></tr>`).join("")}
    </tbody></table></div>
    <p class="item-sub">O app acompanha o bando por 6 horas de jogo aberto: a cada 5 min mede o quanto os que seguiam o líder estão espalhados (pela simulação do jogo, mesmo longe de você). O novo líder só aparece quando você está perto do bando de novo.</p>`;
}
// 18/12: ano dos bichos da reserva (save do jogo): barra do ano, quanto falta para a virada e o que ela muda
function anoReservaHtml(a, reserva) {
  if (!a) return "";
  const nome = esc(NOME_RESERVA(reserva));
  const pv = a.previsao || {};
  const muda = [pv.mudam ? `${fmt(pv.mudam)} mudam de classe de idade` : "", pv.machos_bons_adultos ? `${fmt(pv.machos_bons_adultos)} machos de potencial 60%+ viram adultos` : "",
    pv.viram_veteranos ? `${fmt(pv.viram_veteranos)} viram veteranos` : ""].filter(Boolean);
  const esp = (pv.por_especie || []).map(e => `${esc(e.nome)} ${fmt(e.n)}`).join(" · ");
  const vir = (a.viradas_vistas || []).slice(0, 4).map(v => `ano ${v.ano} em ${new Date(v.ts * 1000).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" })}`).join(" · ");
  return `<section class="cz-ano">
    <div class="cz-ano-topo"><b>Ano ${a.ano} dos bichos</b><span>Dia ${a.dia} do calendário do ${nome}${a.aqui ? "" : " · parado enquanto você não estiver nesta reserva"}</span></div>
    <div class="cz-ano-barra" title="${Math.round(a.fracao * 100)}% do ano"><span style="width:${Math.round(a.fracao * 100)}%"></span></div>
    <p>A virada para o ano ${a.ano + 1} vem ${a.aqui ? faltaVirada(a.falta_h, a.falta_min_reais) : "depois de mais " + faltaVirada(a.falta_h, a.falta_min_reais).replace(/^em /, "") + " jogando aqui"}. Na virada todos ficam 1 ano mais velhos${muda.length ? ": " + muda.join(", ") : ""}.</p>
    ${esp ? `<p class="item-sub">Quem mais muda de classe: ${esp}.</p>` : ""}
    ${vir ? `<p class="item-sub">Viradas que o app viu: ${vir}.</p>` : ""}
    <details><summary>Como o jogo conta o ano</summary><p class="item-sub">Cada reserva tem o seu calendário, que só anda com você nela. O ano dos bichos dura 3 dias do jogo (18 h reais jogadas na reserva) e vira sempre à meia-noite. Todo save começa no ano 1. Os números vêm do save do jogo; a hora, do relógio do jogo.</p></details>
  </section>`;
}
async function renderCruzado() {
  const p = $("painel-manejo");
  const q = new URLSearchParams();
  if (cruzReserva) q.set("reserva", cruzReserva);
  let d, det = null;
  try { d = await (await fetch("/api/manejo_cruzado?" + q)).json(); } catch { return; }
  if (manejoVista !== "cruzado") return;
  cruzReserva = d.reserva;
  if (cruzEspecie) {
    q.set("reserva", d.reserva); q.set("especie", cruzEspecie);
    try { det = await (await fetch("/api/manejo_cruzado?" + q)).json(); } catch { det = null; }
    if (!det || !det.ok) { cruzEspecie = null; det = null; }
  }
  const assin = JSON.stringify([d, det]);
  if (assin === cruzAssin && p.innerHTML) return;
  cruzAssin = assin;
  const pc = v => v == null ? "–" : Math.round(v * 100) + "%";
  const dia = v => v == null ? "–" : "dia " + diaR(v);
  const mapas = (d.reservas || []).map(r => `<button class="${r.id === d.reserva ? "ativo" : ""}" onclick="cruzReserva='${esc(r.id)}';cruzEspecie=null;cruzAssin='';renderCruzado()">${esc(r.nome)}</button>`).join("");
  const t = d.totais || {};
  const linhas = (d.especies || []).map(e => `<tr class="${e.tag === cruzEspecie ? "cz-sel" : ""}${e.no_censo ? "" : " cz-fora"}" onclick="cruzEspecie=${e.tag === cruzEspecie ? "null" : `'${esc(e.tag)}'`};cruzAssin='';renderCruzado()">
      <td class="cz-esp"><span>${silhueta(e.grupo, e.tag)}</span><b>${esc(e.nome)}</b>${e.no_censo ? "" : `<small>fora do censo do jogo</small>`}</td>
      <td class="nr">${e.no_censo ? `<b>${fmt(e.vivos)}</b><br><small>♂ ${e.machos} · ♀ ${e.femeas}</small>` : "–"}</td>
      <td class="nr">${e.idade_media ? cruzIdade(e.idade_media) : "–"}</td>
      <td class="nr">${e.vivos ? `${pc(e.pot_medio)}<br><small>melhor ${pc(e.pot_max_vivo)}</small>` : "–"}</td>
      <td class="nr">${e.novos ? fmt(e.novos) : "–"}</td>
      <td class="nr">${e.velhice ? `${fmt(e.velhice)}<br><small>último no ${dia(e.ultimo_velhice)}</small>` : "–"}</td>
      <td class="nr"><b>${fmt(e.abatidos)}</b>${e.abatidos ? `<br><small>${[e.machos_abatidos ? e.machos_abatidos + " ♂" : "", e.parcela_abatida != null && e.no_censo ? pc(e.parcela_abatida) + " do total" : "", e.ultimo_abate_dia != null ? "último no " + dia(e.ultimo_abate_dia) : ""].filter(Boolean).join("<br>")}</small>` : ""}</td>
      <td class="nr">${e.abatidos ? `${pc(e.pot_medio_abatidos)}<br><small>melhor ${pc(e.melhor_abatido)}${e.no_censo && e.melhor_abatido != null ? `<br>${fmt(e.vivos_melhores)} vivo${e.vivos_melhores === 1 ? "" : "s"} acima` : ""}</small>` : "–"}</td></tr>`).join("");
  let detHtml = "";
  if (det) {
    const vivo = x => `<tr><td>${esc(x.sexo || "?")}${x.lendario ? " " + SELO_RARA : ""}</td><td>${cruzIdade(x.idade, x.classe)}</td><td class="nr">${pc(x.pot)}</td>
      <td>${x.entrou_dia != null ? `entrou no ${dia(x.entrou_dia)}` : "já estava"}</td></tr>`;
    const abat = x => `<tr><td>${esc(x.sexo || "?")}</td><td>${cruzIdade(x.idade, x.classe)}</td><td class="nr">${pc(x.pot)}</td>
      <td>${x.dia != null ? dia(x.dia) : x.ts ? new Date(x.ts * 1000).toLocaleDateString("pt-BR") : "antes do app"}</td><td class="nr">${x.pontos ? num1(x.pontos) + " pts" : "–"}</td><td class="nr">${x.peso ? num1(x.peso) + " kg" : "–"}</td></tr>`;
    const velho = x => `<tr><td>${esc(x.sexo || "?")}</td><td>${x.idade != null ? cruzIdade(x.idade, x.classe) : "–"}</td><td class="nr">${pc(x.pot)}</td><td>${dia(x.dia)}</td></tr>`;
    const tab = (tit, cab, lst, f, vazio) => `<div><h4>${tit} (${lst.length})</h4>${lst.length ? `<div class="tabela-rola cz-lista"><table class="tabela"><thead><tr>${cab}</tr></thead><tbody>${lst.map(f).join("")}</tbody></table></div>` : `<p class="vazio">${vazio}</p>`}</div>`;
    detHtml = `<section class="cz-det"><h3>${esc(det.especie_nome)} · ${esc(NOME_RESERVA(d.reserva))}</h3>
      ${serieManejoHtml(det.serie)}
      <div class="cz-det-grade">
        ${tab("Vivos na reserva", "<th>Sexo</th><th>Idade atual (estimada)</th><th class='nr'>Potencial</th><th>Origem</th>", det.vivos, vivo, "Nenhum vivo no censo.")}
        ${tab("Abatidos por você", "<th>Sexo</th><th>Idade no abate</th><th class='nr'>Potencial</th><th>Quando</th><th class='nr'>Troféu</th><th class='nr'>Peso</th>", det.abatidos, abat, "Nenhum abate desta espécie aqui.")}
        ${tab("Morreram de velhice", "<th>Sexo</th><th>Idade ao morrer</th><th class='nr'>Potencial</th><th>Quando</th>", det.velhice, velho, "Nenhuma morte de velhice registrada desde que o app acompanha o censo.")}
      </div></section>`;
  }
  const rolagem = p.scrollTop;
  p.innerHTML = `<header class="pag-topo"><h2>Manejo · Abates × reserva</h2>
      <p>Seus abates comparados com quem ainda vive na reserva, quem entrou na renovação da população e quem morreu de velhice. Sem localização: nada aqui mostra onde os animais estão.</p></header>
    ${manejoVistasHtml()}
    ${d.ok ? `<div class="cac-abas cz-mapas">${mapas}</div>
    ${anoReservaHtml(d.ano, d.reserva)}
    <div class="cz-totais"><span><b>${fmt(t.vivos)}</b> vivos</span><span><b>${fmt(t.novos)}</b> entraram</span><span><b>${fmt(t.velhice)}</b> morreram de velhice</span><span><b>${fmt(t.abatidos)}</b> abatidos por você</span></div>
    <div class="tabela-rola"><table class="tabela cz-tab"><thead><tr><th>Espécie</th><th class="nr">Vivos</th><th class="nr">Idade média<br>atual</th><th class="nr">Potencial<br>dos vivos</th>
      <th class="nr">Entraram</th><th class="nr">Morreram<br>de velhice</th><th class="nr" title="% do total = abatidos ÷ (abatidos + vivos)">Você abateu</th><th class="nr" title="“vivos acima”: vivos com potencial maior que o melhor que você já abateu desta espécie">Potencial<br>dos abatidos</th></tr></thead>
      <tbody>${linhas}</tbody></table></div>
    <p class="item-sub">Clique numa espécie para ver os animais um a um. Idade atual: a do save do jogo, com o ano do jogo somado (estimada). "Entraram" e "morreram de velhice" contam desde que o app começou a ler o censo; o dia é o do contador do app. Abates de antes do app vêm do save, sem dia. Caça pequena (aves, coelhos) não entra no censo do jogo.</p>
    ${detHtml}
    ${lideresAbatidosHtml(d.lideres_abatidos)}` : `<p class="vazio">${esc(d.erro || "Sem dados ainda.")}</p>`}`;
  p.scrollTop = rolagem;
}
async function renderManejo() {
  if (manejoVista === "cruzado") return renderCruzado();
  if (manejoVista === "controle") return renderControle();
  let d;
  try { d = await (await fetch("/api/manejo")).json(); } catch { return; }
  if (manejoVista !== "geral") return;      // trocou de vista enquanto a resposta vinha
  const assin = JSON.stringify(d);
  const p = $("painel-manejo");
  if (assin === manejoAssin && p.innerHTML) return;
  manejoAssin = assin;
  const pct = v => v == null ? "–" : Math.round(v * 100) + "%";
  const chipP = { "alta": "verm", "média": "amb", "baixa": "verde", "sem dados": "" };
  const esp = d.especies.map(l => {
    const tot = l.machos + l.femeas;
    const dem = l.demanda >= 1.05 ? `<span class="mj-chip verde">açougue paga +${Math.round((l.demanda - 1) * 100)}%</span>`
      : l.demanda <= 0.95 ? `<span class="mj-chip">açougue paga −${Math.round((1 - l.demanda) * 100)}%</span>` : "";
    return `<div class="mj-esp ${l.defeso ? "defeso" : ""}">
      <div class="mj-esp-cab"><button class="lnk" onclick="abrirZona(${esc(JSON.stringify({ especie: l.tag }))})">${silhueta(l.grupo, l.tag)} ${esc(l.nome)}</button>
        <span class="mj-chip ${chipP[l.pressao] || ""}">pressão ${esc(l.pressao)}</span>${l.defeso ? `<span class="mj-chip verm">defeso sugerido</span>` : ""}${dem}</div>
      <div class="mj-esp-num"><span><b>${l.vistos}</b> vistos (7 dias)</span><span>♂ ${l.machos} · ♀ ${l.femeas}</span>
        <span>genética média <b>${pct(l.genetica_media)}</b></span><span>melhor potencial <b>${pct(l.potencial_max)}</b></span>
        <span><b>${l.abates_7d}</b> abates na semana · ${l.abates} no total</span></div>
      ${tot ? `<div class="mj-sexo"><i class="m" style="width:${l.machos / tot * 100}%"></i><i class="f" style="width:${l.femeas / tot * 100}%"></i></div>` : ""}
      ${l.alertas.length ? `<ul class="mj-alertas">${l.alertas.map(a => `<li>${esc(a)}</li>`).join("")}</ul>` : ""}</div>`;
  }).join("");
  const TIPO_Z = { comer: "comer", beber: "beber", descansar: "descansar", Eating: "comer", Drinking: "beber", Sleeping: "descansar", Roaming: "passar" };
  const tz = t => TIPO_Z[t] || "passar";
  const agora = (d.cacar_hoje || []).length || (d.agora || []).length ? `<div class="mj-agora">
      ${(d.cacar_hoje || []).length ? `<div class="mj-hoje"><h4>O que caçar hoje</h4>${d.cacar_hoje.map((c, i) => `<div class="mj-hoje-i">
        <b>${i + 1}. ${silhueta(c.grupo, c.tag)} ${esc(c.nome)}</b><small>${esc(c.porque.join(" · "))}</small>${c.perfil ? `<small>${esc(c.perfil)}</small>` : ""}</div>`).join("")}</div>` : ""}
      ${(d.agora || []).length ? `<div class="mj-prox"><h4>O que fazer agora</h4>${d.agora.map(a => `<div class="mj-prox-i">
        <span>${a.falta_h < 0.5 ? "<b>Agora</b>" : `Às <b>${a.hora}h</b>`} · ${esc(a.especie_nome || "Bando")} vai ${tz(a.tipo)}</span>
        <small>${a.dist != null ? metros(a.dist) + " de você" : ""}</small>
        <button class="btn-papel" onclick='verNoMapa(${JSON.stringify({ x: a.x, y: a.y, txt: "Zona de " + (a.especie_nome || "animais") })})'>Ver</button></div>`).join("")}
        <p class="item-sub">Pelos horários em que você viu animais nas zonas. Horas do relógio do jogo.</p></div>` : ""}
    </div>` : "";
  const cansadas = (d.cansadas || []).length ? `<div class="mj-mon">${d.cansadas.map(z => `<div class="mj-mon-i"><b>${esc(z.especie_nome || "Zona")}</b> · ${tz(z.tipo)}
      <span>${z.abates} abates perto · descansa até o dia ${diaR(z.livre_no_dia, z.reserva)}</span>
      <button class="btn-papel" onclick='verNoMapa(${JSON.stringify({ x: z.x, y: z.y, txt: "Zona cansada: deixe descansar" })})'>Ver no mapa</button></div>`).join("")}</div>
    <p class="item-sub">Zona com 2 abates ou mais a até 300 m em 2 dias do jogo. Caçar longe delas rende o contrato "Rodízio de área".</p>` : "";
  // a tela é refeita quando chega dado novo: guarda o que estava aberto (bandos, explicações) e a rolagem
  const abertos = new Set([...p.querySelectorAll("details[open] > summary")].map(s => s.textContent.trim().slice(0, 80)));
  const rolagem = p.scrollTop;
  p.innerHTML = `<header class="pag-topo"><h2>Manejo · ${esc(NOME_RESERVA(d.reserva))}</h2>
      <p>Censo, equilíbrio e pressão de caça calculados com o que você avistou no binóculo e abateu. Dia ${diaR(d.dia, d.reserva)} desta reserva. Nada aqui mexe no jogo.</p></header>
    ${manejoVistasHtml()}
    ${agora}
    ${manejoAoVivoHtml(d.ao_vivo)}
    ${agendaHtml()}
    <details class="mj-trilhas"><summary>Como ler a camada Manejo do mapa</summary>
      <ul>
        <li><b>Mancha colorida</b>: o território de um bando, desenhado em volta das zonas dele que você já descobriu. Cada espécie tem uma cor.</li>
        <li><b>Trilha</b> (só aparece quando você escolhe uma espécie no seletor ao lado de "Manejo"): liga as zonas do mesmo bando na ordem em que ele anda.
          Os <b>números</b> são as paradas (1, 2, 3…) e as <b>setas</b> mostram o sentido.</li>
        <li><b>Linha cheia</b> com hora embaixo do número: ordem pelos horários em que você viu o bando em cada zona. Ex.: 1 come às 6h, 2 bebe às 10h, 3 descansa às 14h.
          Para isso, marque os animais com o binóculo dentro das zonas em horários diferentes.</li>
        <li><b>Linha tracejada</b>: ainda não há horários; o app liga as zonas pelo caminho mais curto, começando numa de comer. É só um palpite.</li>
        <li><b>Bolinhas claras tracejadas</b>: zonas da espécie que você ainda não descobriu. <b>Calor azul/rosa</b>: onde você viu machos/fêmeas. <b>Ponto laranja</b>: abates.</li>
        <li>Dica: espere numa parada um pouco antes da hora marcada; o bando costuma passar pela trilha entre uma parada e a próxima.</li>
      </ul></details>
    ${censoHtml(d.censo, d.censo_extra)}
    <div id="mj-pop" class="mj-pop"></div>
    ${manejoBandosHtml(d, planoAbateHtml(d.censo_extra), cansadas ? `<h3>Zonas cansadas</h3>${cansadas}` : "")}
    <h3>Espécies (${d.especies.length})</h3>
    <p class="item-sub">${d.totais.avistados} animais diferentes avistados e ${d.totais.abates} abates nesta reserva. A procura do açougue sobe com os dias sem abater a espécie e muda o valor dos contratos do Açougueiro.</p>
    <div class="mj-lista">${esp || `<p class="vazio">Use o binóculo para começar o censo.</p>`}</div>`;
  if (abertos.size) p.querySelectorAll("details > summary").forEach(s => { if (abertos.has(s.textContent.trim().slice(0, 80))) s.parentElement.open = true; });
  if (popGraf && Date.now() - (popGraf._em || 0) < 60000) desenharPopGrafico(); else carregarPopGrafico().then(() => { if (popGraf) popGraf._em = Date.now(); });
  p.scrollTop = rolagem;
}


// ---- card da semana (imagem para divulgar): desenhado no navegador com as fontes do app e salvo na pasta Divulgacao
async function cardSemana() {
  let d;
  try { d = await (await fetch("/api/card_semana")).json(); } catch { return moAviso("Sem resposta do app.", "erro"); }
  if (!d.reserva) return moAviso("Faça alguns abates numa reserva para montar o card.", "erro");
  try { await Promise.all(["64px Rye", "700 30px Oswald", "500 30px Oswald", "700 40px Slab", "38px Yellowtail"].map(f => document.fonts.load(f))); } catch (e) {}
  const W = 1080, H = 1350, c = document.createElement("canvas");
  c.width = W; c.height = H;
  const g = c.getContext("2d");
  const papel = "#ece4cc", tinta = "#3a2316", ferrugem = "#a3441c";
  g.fillStyle = "#3a2316"; g.fillRect(0, 0, W, H);
  g.fillStyle = papel; g.fillRect(40, 40, W - 80, H - 80);
  g.strokeStyle = tinta; g.lineWidth = 6; g.strokeRect(58, 58, W - 116, H - 116);
  g.lineWidth = 2; g.strokeRect(72, 72, W - 144, H - 144);
  g.textAlign = "center"; g.fillStyle = tinta;
  if (nomeJogador) { g.font = "500 28px Oswald, sans-serif"; g.fillStyle = ferrugem; g.fillText(`CAÇADOR: ${nomeJogador.toUpperCase()}`, W / 2, 112); g.fillStyle = tinta; }
  g.font = "64px Rye, serif"; g.fillText("Painel do Caçador HS3", W / 2, 170);
  g.font = "700 34px Oswald, sans-serif"; g.fillStyle = ferrugem;
  const dIni = Math.max(0, d.dia - 6);
  g.fillText(`BOLETIM DA SEMANA · ${NOME_RESERVA(d.reserva).toUpperCase()} · ${dIni === d.dia ? "DIA " + diaR(d.dia, d.reserva) : `DIAS ${diaR(dIni, d.reserva)}–${diaR(d.dia, d.reserva)}`}`, W / 2, 230);
  g.strokeStyle = tinta; g.lineWidth = 3; g.beginPath(); g.moveTo(140, 262); g.lineTo(W - 140, 262); g.stroke();
  const caixa = (x, y, w, h, num, rot) => {
    g.fillStyle = "#e2d6b4"; g.fillRect(x, y, w, h); g.strokeStyle = tinta; g.lineWidth = 3; g.strokeRect(x, y, w, h);
    g.fillStyle = tinta; g.font = "700 88px Oswald, sans-serif"; g.fillText(String(num), x + w / 2, y + 112);
    g.font = "500 28px Oswald, sans-serif"; g.fillStyle = ferrugem; g.fillText(rot.toUpperCase(), x + w / 2, y + 156);
  };
  const bw = 270, gap = 30, x0 = (W - (bw * 3 + gap * 2)) / 2;
  caixa(x0, 300, bw, 190, d.abates, d.abates === 1 ? "abate" : "abates");
  caixa(x0 + bw + gap, 300, bw, 190, d.limpos, "com um tiro");
  caixa(x0 + 2 * (bw + gap), 300, bw, 190, d.avistados, "avistados");
  g.textAlign = "left"; let y = 560;
  const linha = (rot, val) => {
    g.font = "500 30px Oswald, sans-serif"; g.fillStyle = ferrugem; g.fillText(rot.toUpperCase(), 140, y);
    // valor comprido (02/12: "Ganso-canadense-gigante" saía cortado na borda): diminui a letra e, se ainda
    // não couber, corta com reticências
    const larg = W - 280;
    let tam = 40;
    g.fillStyle = tinta;
    do { g.font = `700 ${tam}px Slab, serif`; } while (g.measureText(val).width > larg && (tam -= 2) >= 28);
    let v = val;
    while (g.measureText(v).width > larg && v.length > 4) v = v.slice(0, -2).trimEnd() + "…";
    g.fillText(v, 140, y + 46); y += 100;
  };
  if (d.melhor) linha("Melhor troféu", `${d.melhor.especie} · ${fmt(Math.round(d.melhor.pontos))} pts${d.melhor.peso_kg ? " · " + Math.round(d.melhor.peso_kg) + " kg" : ""}`);
  if (d.especies.length) linha("Espécies abatidas", d.especies.map(([n, q]) => `${n} ${q}`).join(" · "));
  linha("Índice de manejo", d.indice == null ? "ainda sem dados" : `${d.indice} de 100${d.selo ? " · Reserva Modelo" : ""}`);
  if (d.patente) linha("Patente", d.patente);
  // gráfico dos últimos 7 dias: avistados (claro) e abates (ferrugem)
  const sem = d.semana || [];
  if (sem.length) {
    // a legenda do gráfico ficava em cima da frase do Earl quando havia 4 linhas: o gráfico sobe e encolhe
    const gh = 120, gx = 140, gw = 560, gy = Math.min(Math.max(y + 40, 900), H - 170 - 63 - gh), mx = Math.max(1, ...sem.map(x => Math.max(x.abates, x.avistados)));
    g.font = "500 28px Oswald, sans-serif"; g.fillStyle = ferrugem; g.textAlign = "left"; g.fillText("ÚLTIMOS 7 DIAS", gx, gy - 16);
    const col = gw / 7;
    sem.forEach((x, i) => {
      const cx = gx + i * col;
      const ha = x.avistados / mx * gh, hb = x.abates / mx * gh;
      g.fillStyle = "#c9b48a"; g.fillRect(cx + 8, gy + gh - ha, col / 2 - 10, ha);
      g.fillStyle = ferrugem; g.fillRect(cx + col / 2, gy + gh - hb, col / 2 - 10, hb);
      g.fillStyle = tinta; g.font = "500 22px Oswald, sans-serif"; g.textAlign = "center"; g.fillText(String(diaR(x.dia, d.reserva)), cx + col / 2, gy + gh + 28);
    });
    g.strokeStyle = tinta; g.lineWidth = 2; g.beginPath(); g.moveTo(gx, gy + gh); g.lineTo(gx + gw, gy + gh); g.stroke();
    g.textAlign = "left"; g.font = "500 22px Oswald, sans-serif";
    g.fillStyle = "#c9b48a"; g.fillRect(gx, gy + gh + 46, 18, 18); g.fillStyle = tinta; g.fillText("AVISTADOS", gx + 26, gy + gh + 63);
    g.fillStyle = ferrugem; g.fillRect(gx + 170, gy + gh + 46, 18, 18); g.fillStyle = tinta; g.fillText("ABATES", gx + 196, gy + gh + 63);
  }
  if (d.selo) {
    g.save(); g.translate(W - 240, H - 300); g.rotate(-0.18);
    g.strokeStyle = ferrugem; g.lineWidth = 8; g.beginPath(); g.arc(0, 0, 120, 0, Math.PI * 2); g.stroke();
    g.lineWidth = 3; g.beginPath(); g.arc(0, 0, 100, 0, Math.PI * 2); g.stroke();
    g.fillStyle = ferrugem; g.textAlign = "center"; g.font = "30px Rye, serif"; g.fillText("RESERVA", 0, -8); g.fillText("MODELO", 0, 32);
    g.restore();
  }
  g.textAlign = "center"; g.fillStyle = tinta; g.font = "38px Yellowtail, cursive";
  g.fillText("“O vento não mente. Quem mente é caçador apressado.” — Earl", W / 2, H - 104);
  const png = c.toDataURL("image/png");
  const nome = `semana-${NOME_RESERVA(d.reserva)}-dia${d.dia}`;
  const r = await post("/api/salvar_card", { png, nome }).catch(() => ({ ok: false }));
  const div = document.createElement("div");
  div.className = "mo-modal";
  div.innerHTML = `<div class="mo-janela card-semana"><button class="mo-x" onclick="this.closest('.mo-modal').remove()">✕</button>
    <h3>Card da semana</h3><img src="${png}" alt="Card da semana">
    <p class="item-sub">${r.ok ? `Salvo no PC em <b>${esc(r.arquivo)}</b>.` : "Não deu para salvar no PC."}</p>
    <div class="cs-botoes"><button class="btn-papel" id="cs-partilhar">Compartilhar</button>
    <a class="btn-papel" href="${png}" download="${nome}.png">Baixar imagem</a></div></div>`;
  div.onclick = e => { if (e.target === div) div.remove(); };
  document.body.appendChild(div);
  div.querySelector("#cs-partilhar").onclick = async () => compartilharImagem(await (await fetch(png)).blob(), nome + ".png", "Boletim da semana · Painel do Caçador HS3");
}

// No celular (WebView), tocar num botão de uma fileira que rola de lado faz o navegador "rolar" a caixa do mapa,
// que tem overflow escondido: o mapa ia para o canto e não voltava. Essas caixas nunca devem rolar.
for (const sel of ["#mapa", ".mapa-papel", ".palco", ".barra-mapa"]) {
  const el = document.querySelector(sel);
  if (el) el.addEventListener("scroll", () => { if (el.scrollLeft || el.scrollTop) { el.scrollLeft = 0; el.scrollTop = 0; } }, { passive: true });
}
// 06/12: a faixa de camadas e botões fica em cima do mapa (fora da imagem): o mapa começa embaixo dela
(function () {
  const barra = document.querySelector(".barra-mapa"), caixa = document.querySelector(".mapa-papel");
  if (!barra || !caixa || !window.ResizeObserver) return;
  let ult = -1;
  new ResizeObserver(() => {
    const h = document.body.classList.contains("v-mapa") ? 0 : barra.offsetHeight;
    if (h === ult) return;
    ult = h;
    caixa.style.setProperty("--barra-h", h + "px");
    try { mapa.invalidateSize(); } catch { /* mapa ainda não existe */ }
  }).observe(barra);
})();
// 22/12: a faixa das partes (Mochila | Loja…) fica no alto do painel; o conteúdo começa embaixo dela
(function () {
  const faixa = document.querySelector(".mapa-papel > .partes");
  if (!faixa || !window.ResizeObserver) return;
  new ResizeObserver(() => faixa.parentElement.style.setProperty("--partes-h", faixa.offsetHeight + "px")).observe(faixa);
})();

// ---- Caçadas: Resumo | Histórico de abates (todos, com filtro)
// 22/12 (usuário): de 10 partes para 5; as que se juntaram ficam nos botões menores, e cada uma abre na última usada
const CAC_PARTES = [["resumo", "Resumo", [["resumo", "Resumo"], ["dinheiro", "Dinheiro"]]],
  ["abates", "Abates", [["historico", "Histórico de abates"], ["diario", "Diário da caçada"]]],
  ["trofeus", "Troféus", [["trofeus", "Troféus"]]],
  ["recordes", "Recordes", [["recordes", "Recordes"], ["caes", "Cães"], ["placar", "Placar"]]],
  ["jornal", "Jornal", [["jornal", "Jornal"], ["linha", "Linha do tempo"]]]];
const cacUltima = {};
function cacParte(p) { const it = CAC_PARTES.find(x => x[0] === p); cacAba(cacUltima[p] || it[2][0][0]); }
function cacBotoes(a) {
  const it = CAC_PARTES.find(x => x[2].some(s => s[0] === a)) || CAC_PARTES[0];
  cacUltima[it[0]] = a;
  $("cac-abas").innerHTML = CAC_PARTES.map(([p, n]) => `<button role="tab" class="${p === it[0] ? "ativo" : ""}" onclick="cacParte('${p}')">${n}</button>`).join("");
  $("cac-sub").innerHTML = it[2].length < 2 ? "" : it[2].map(([k, n]) => `<button role="tab" class="${k === a ? "ativo" : ""}" onclick="cacAba('${k}')">${n}</button>`).join("");
}
let cacAbaAtual = "resumo", histAbates = [], histVer = 60, histFiltro = { esp: "", res: "", txt: "" };
function cacAba(a) {
  cacAbaAtual = a;
  cacBotoes(a);
  $("cac-resumo").style.display = a === "resumo" ? "" : "none";
  $("cac-historico").style.display = a === "historico" ? "" : "none";
  $("cac-trofeus").style.display = a === "trofeus" ? "" : "none";
  $("cac-extra").style.display = ["dinheiro", "caes"].includes(a) ? "" : "none";
  // 09/12: Recordes (recordes, armas, ética), Diário da caçada e Placar com os amigos (progresso.js)
  for (const [aba, id] of [["recordes", "cac-rec"], ["diario", "cac-diario"], ["placar", "cac-placar"], ["jornal", "cac-jornal"], ["linha", "cac-linha"]]) {
    const el_ = $(id);
    if (el_) el_.style.display = a === aba ? "" : "none";
  }
  if (a === "recordes") renderRecordesAba();
  if (a === "diario") renderDiarioAba();
  if (a === "placar") renderPlacarAba();
  if (a === "jornal") renderJornalAba();             // 16/12: Jornal da reserva (marcos.js)
  if (a === "linha") renderLinhaAba();               // 16/12: Linha do tempo da carreira (marcos.js)
  if (a === "trofeus") renderCasarao();
  // 03/12 (limpeza): 5 sub-abas. Resumo traz os últimos 7 dias; Troféus junta Sala, Coleção e Conquistas;
  // Dinheiro junta o balanço por sessão e o lucro por espécie
  if (a === "resumo") carregarCarreiraJogo();
  if (a === "historico") carregarHistorico();
  else if (["dinheiro", "caes", "resumo", "trofeus"].includes(a)) carregarCacExtra();
  if (a === "trofeus") carregarColecao();
}
async function carregarColecao() {
  const el = $("cac-colecao");
  if (!el) return;
  try { el.innerHTML = colecaoHtml(await (await fetch("/api/colecao")).json()); } catch { el.innerHTML = `<p class="vazio">O app não respondeu.</p>`; }
}
// ---- Caçadas: Semana · Conquistas · Dinheiro · Cães (02/12)
let cacExtra = null;
async function carregarCacExtra() {
  try { cacExtra = await (await fetch("/api/cacadas_extra")).json(); } catch { return; }
  renderCacExtra();
}
function renderCacExtra() {
  const el = $("cac-extra"), d = cacExtra;
  if (!el || !d) return;
  const MED = { 1: "bronze", 2: "prata", 3: "ouro", 4: "platina" };
  const dinheiro = v => v == null ? "–" : (v < 0 ? "−$" : "$") + fmt(Math.abs(Math.round(v)));
  const s = d.semana;
  const sem = $("cac-semana");
  if (sem && s) sem.innerHTML = [
    ["Abates", fmt(s.abates)], ["Abates limpos", fmt(s.limpos)],
    ["Tiro mais longo", s.maior_distancia ? metros(s.maior_distancia) : "–"],
    ["Contratos pagos", `${s.contratos} · ${dinheiro(s.creditos_contratos)}`],
    ["Melhor troféu", s.melhor ? `${num1(s.melhor.pontos)} pts${s.melhor.medalha ? " · " + MED[s.melhor.medalha] : ""}<small>${esc(s.melhor.especie || "")}</small>` : "–"],
  ].map(([k, v]) => `<span>${k}</span><b>${v}</b>`).join("");
  const cq = $("cac-conquistas");
  if (cq && d.conquistas) {
    const feitas = d.conquistas.filter(c => c.feita).length;
    cq.innerHTML = `<p class="item-sub">${feitas} de ${d.conquistas.length} conquistas.</p><div class="conq-grade">${d.conquistas.map(c => `<div class="conq ${c.feita ? "feita" : ""}">
      <span class="conq-ic">${c.feita ? imgMedalha("ouro", "🏅", "Hunt") : "○"}</span><div><b>${esc(c.nome)}</b><small>${esc(c.desc)}</small>
      ${c.meta > 1 ? `<div class="conq-barra"><i style="width:${Math.round(100 * c.atual / c.meta)}%"></i></div><small>${c.atual} de ${c.meta}</small>` : ""}</div></div>`).join("")}</div>`;
  }
  if (cacAbaAtual === "dinheiro") {
    // 16/12: sessões em que não entrou nem saiu dinheiro não aparecem (eram muitas linhas "$0 · $0")
    const todas = d.dinheiro.slice().reverse();
    const l = todas.filter(x => x.atual || (x.ganhos || 0) || (x.gastos || 0));
    const paradas = todas.length - l.length;
    const max = Math.max(1, ...l.map(x => Math.max(x.ganhos || 0, x.gastos || 0)));
    el.innerHTML = l.length ? `<p class="item-sub">Cada sessão de jogo: quanto entrou e quanto saiu do seu dinheiro.${paradas ? ` Outras ${paradas} sessões sem movimento de dinheiro ficam de fora.` : ""}</p>
      <div class="din-lista">${l.map(x => `<div class="din-i ${x.atual ? "atual" : ""}"><div class="din-cab"><b>${x.atual ? "Agora" : quando(x.inicio)}</b><small>${x.minutos != null ? x.minutos + " min" : ""}</small><b class="${(x.saldo || 0) >= 0 ? "sobe" : "desce"}">${dinheiro(x.saldo)}</b></div>
        <div class="din-barras"><span class="g" style="width:${Math.round(100 * (x.ganhos || 0) / max)}%"></span><span class="p" style="width:${Math.round(100 * (x.gastos || 0) / max)}%"></span></div>
        <small>Entrou ${dinheiro(x.ganhos)} · saiu ${dinheiro(x.gastos)}${x.contratos ? ` · contratos ${dinheiro(x.contratos)}` : ""}${x.compras_app ? ` · compras pelo app ${dinheiro(x.compras_app)}` : ""}${x.multas ? ` · multas ${dinheiro(x.multas)}` : ""}</small></div>`).join("")}</div>`
      : `<p class="item-sub">Jogue uma sessão com o app aberto para ver o balanço aqui.</p>`;
    el.innerHTML += `<h3 class="din-tit">Lucro por espécie</h3><div id="cac-lucro"><p class="item-sub">Carregando…</p></div>`;
    fetch("/api/lucro").then(r => r.json()).then(x => { const lc = $("cac-lucro"); if (lc && cacAbaAtual === "dinheiro") lc.innerHTML = lucroHtml(x); })
      .catch(() => { const lc = $("cac-lucro"); if (lc) lc.innerHTML = `<p class="vazio">O app não respondeu.</p>`; });
  } else if (cacAbaAtual === "caes") {
    el.innerHTML = `<div id="cac-fichas"></div><h3>Raças</h3><div class="caes-grade">${d.caes.map(c => `<div class="cao-card ${c.atual ? "atual" : c.seu ? "seu" : ""}">
      ${c.imagem ? `<img class="cao-rosto" src="/api/img/${esc(c.imagem)}?r=1" alt="" onerror="if(!this.dataset.p){this.dataset.p=1;this.classList.remove('cao-rosto');this.src='/api/img/${esc(c.imagem)}?p=1'}else{this.outerHTML='<span class=&quot;cao-sem&quot;>🐕</span>'}">` : `<span class="cao-sem">${imgMapa("DA_Companion_MapIconData", "🐕")}</span>`}<div><b>${esc(c.nome_atual || c.nome || "")}</b>
      <small>${esc(c.nome || "")}${c.atual ? " · com você agora" : c.seu ? " · seu" : ""}</small>
      ${c.funcao ? `<p class="item-sub">${esc(c.funcao)}${c.especial ? ` Comando especial: <b>${esc(c.especial)}</b>` : ""}${c.voz && c.voz.length ? ` · voz: ${c.voz.map(v => `“${esc(v)}”`).join(", ")}` : ""}</p>` : ""}
      ${c.abates_junto ? `<p>${c.abates_junto} abates com ele junto${c.aves_junto ? ` (${c.aves_junto} aves)` : ""}</p><small>${esc(c.especies.join(", "))}</small>` : (c.seu || c.atual) ? `<p class="item-sub">Os abates com ele junto começam a contar a partir desta versão.</p>` : ""}</div></div>`).join("") || `<p class="item-sub">Os cães aparecem depois de ler os dados do jogo (Diário).</p>`}</div>`;
    renderFichasCaes();
  }
}
async function carregarHistorico() {
  try { histAbates = await (await fetch("/api/abates")).json(); } catch { return; }
  try { ptResumo = await (await fetch("/api/pontuacao")).json(); } catch { ptResumo = null; }
  renderHistorico();
}
// 22/12: o save guarda segundos do relógio do jogo, que anda 4 vezes mais rápido; aqui sai o tempo de verdade
const segReais = t => t == null ? null : t / 4;
const tempoMorte = t => { const s = segReais(t); return s == null ? "" : t >= 3600 ? (t < 86400 ? `${Math.round(t / 3600)} h do jogo (achado depois)` : "mais de 1 dia do jogo (achado depois)") : s < 90 ? `${Math.max(1, Math.round(s))} s` : `${Math.round(s / 60)} min`; };
const num1 = v => v == null ? "–" : (Math.round(v * 10) / 10).toString().replace(".", ",");
let ptResumo = null;
function pontuacaoResumoHtml() {
  const r = ptResumo;
  if (!r || !r.itens || !r.itens.length) return "";
  const perde = r.itens.filter(i => i.perda > 0.05);
  return `<details class="pt-resumo"><summary><b>Onde você perde pontos na nota da caçada</b> <small>(${fmt(r.abates)} abates da carreira)</small></summary>
    <table class="tabela"><thead><tr><th>Item</th><th>Sua média</th><th>Perdeu ponto em</th><th>Como pontua</th></tr></thead><tbody>
    ${(perde.length ? perde : r.itens).map(i => `<tr><td><b>${esc(i.nome)}</b></td><td>${num1(i.media)} de ${num1(i.max)}</td><td>${fmt(i.perdeu)} de ${fmt(i.abates)}</td><td><small>${esc(i.dica)}</small></td></tr>`).join("")}
    </tbody></table></details>`;
}
// 14/12 (usuário, com a tela do HS3 Atlas de exemplo: "quero algo parecido, não igual, com imagens e ícones do próprio
// jogo"): cada abate do Histórico abre uma ficha própria. Imagens que o mod já exportou (emblema da espécie no Diário,
// etiqueta de licença, arma, munição, cão: /api/abates → figuras). Sem vista de cima nem trajetória da bala (ficam
// para quando houver um modelo 3D bom).
const MED_NOME = { 1: "Bronze", 2: "Prata", 3: "Ouro", 4: "Platina" };
const MED_CLASSE = { 1: "bronze", 2: "prata", 3: "ouro", 4: "platina" };
let histFicha = null, histFichaScroll = 0;
function abrirFichaAbate(id, ts) {
  histFichaScroll = window.scrollY || 0;
  histFicha = { id, ts };
  renderHistorico();
  window.scrollTo(0, 0);
}
function fecharFichaAbate() {
  histFicha = null;
  renderHistorico();
  window.scrollTo(0, histFichaScroll);
}
const horaJogo = h => h == null ? "" : `${String(Math.floor(h)).padStart(2, "0")}h${String(Math.round((h % 1) * 60) % 60).padStart(2, "0")}`;
function faGalhada(g) {
  const lados = g ? [g.esq, g.dir].filter(Boolean) : [];
  if (!lados.length) return "";
  const ehGalhada = lados.some(x => x.pontas != null);
  const val = x => ehGalhada ? (x.pontas != null ? x.pontas : "?") : (x.tamanho != null ? `tamanho ${x.tamanho}` : "?");
  if (ehGalhada) return lados.length === 2 ? `${val(g.esq)} + ${val(g.dir)} pontas` : `${val(lados[0])} pontas`;
  return `Chifres ${val(lados[0])}`;
}
// 22/12 (usuário aprovou a ficha nova): resumo numa frase, arma uma vez só, tiros lado a lado com a mesma escala de dano,
// a nota da caçada com o motivo deste abate, e "O animal" mais curto.
// O relógio do jogo anda 4 vezes mais rápido: o save guarda segundos do jogo, a tela mostra segundos de verdade.
const FA_ARTIGO = { "Pulmão": "o pulmão", "Coração": "o coração", "Estômago": "o estômago", "Fígado": "o fígado", "Coluna": "a coluna",
  "Artéria": "a artéria", "Cérebro": "o cérebro", "Vísceras": "as vísceras" };
const FA_SEM_VALOR = ["Carne", "Costelas", "Osso", "Ossos"];
const faLista = l => l.length < 2 ? l.join("") : `${l.slice(0, -1).join(", ")} e ${l[l.length - 1]}`;
const faOrgaos = t => (t.orgaos_dano || []).map(o => o[0]).filter(n => !FA_SEM_VALOR.includes(n));
const faPegou = t => { const o = faOrgaos(t); return o.length ? "pegou " + faLista(o.map(n => FA_ARTIGO[n] || n.toLowerCase())) : (t.orgaos_dano || []).length ? "pegou só carne" : ""; };
// o tiro que matou: o de maior dano em órgão. Se nenhum pegou órgão (ou só há um tiro), não marca nada.
function faTiroFatal(tiros) {
  if (tiros.length < 2) return -1;
  const dano = tiros.map(t => (t.orgaos_dano || []).filter(o => !FA_SEM_VALOR.includes(o[0])).reduce((s, o) => s + o[1], 0));
  const m = Math.max(...dano);
  return m > 0 ? dano.indexOf(m) : -1;
}
function faFrase(a, tiros) {
  const s = a.segundos_ate_morte, n = tiros.length;
  if (!n) return "";
  const naHora = s != null && s < 1, voando = tiros[0].estado === "voando";
  const correu = a.andou_m > 0 && !naHora && !voando ? `correu ${metros(a.andou_m)}` : "";
  const morreu = s == null ? "" : naHora ? "caiu na hora" : s >= 3600 ? "foi achado bem depois" : `morreu ${n > 1 ? `${tempoMorte(s)} depois do primeiro tiro` : `em ${tempoMorte(s)}`}`;
  const fim = faLista([correu, morreu].filter(Boolean));
  const dist = tiros[0].distancia_m != null ? ` de ${metros(tiros[0].distancia_m)}` : "";
  const ini = n === 1 ? `Um tiro${dist}${faPegou(tiros[0]) ? ` que ${faPegou(tiros[0])}` : ""}`
    : n === 2 ? `2 tiros: ${tiros.map((t, i) => [`o ${i + 1}º`, faPegou(t) || "acertou"].join(" ")).join(", ")}`
      : `${n} tiros${(k => k >= 0 ? `: o ${k + 1}º ${faPegou(tiros[k])}` : "")(faTiroFatal(tiros))}`;
  return `${ini}.${fim ? ` ${fim[0].toUpperCase()}${fim.slice(1)}.` : ""}`;
}
// por que este abate perdeu pontos em cada item da nota
function faMotivo(i, a, tiros) {
  const orgs = [...new Set(tiros.flatMap(faOrgaos))];
  switch (i.item) {
    case "Age": return a.idade_classe ? `${a.idade_classe.toLowerCase()}: só pontua de adulto jovem em diante` : "novo demais para pontuar";
    case "License": return "sem a licença da espécie";
    // em ~15 dos abates o jogo tira o ponto com o bicho parado no 1º tiro: ou ele se mexia em outro, ou não dá para saber
    case "Movement": {
      const k = tiros.findIndex(x => x.bicho_ms > 0.3), x = tiros[k];
      return x ? `${k > 0 ? `no ${k + 1}º tiro ` : ""}estava ${x.estado || "em movimento"} a ${num1(x.bicho_ms * 3.6)} km/h` : "o jogo contou como em movimento";
    }
    case "Caliber": return `${a.calibre_nome || "o calibre"} não é indicado para a espécie`;
    case "TimeOfSuffering": return a.segundos_ate_morte == null ? "demorou a morrer" : a.segundos_ate_morte >= 3600 ? "foi achado bem depois" : `levou ${tempoMorte(a.segundos_ate_morte)}; cheio é até 4 s`;
    case "NeededShots": return `${tiros.length || a.tiros || "mais de 1"} tiros`;
    case "ShotPlacement": return orgs.length ? `pegou ${faLista(orgs.map(n => FA_ARTIGO[n] || n.toLowerCase()))}${orgs.includes("Coração") ? "" : "; o coração vale 30"}` : "só carne e osso";
  }
  return "";
}
function faNotaHtml(a, p, f, tiros) {
  const itens = (p.caca || []).slice().sort((x, y) => (y.max - y.pts) - (x.max - x.pts));
  return `<section class="fa-caixa fa-nota">
    <div class="fa-med ${({ Bronze: "bronze", Prata: "prata", Ouro: "ouro", Platina: "platina" })[f.med_caca_nome] || "nota"}">
      ${faSelo(f.med_caca, Math.round(100 * p.total / (p.max || 1)) + "%")}
      <div><span>Nota da caçada</span><b>${num1(p.total)} de ${num1(p.max)}</b><small>${f.med_caca_nome ? esc(f.med_caca_nome) : ""}${itens.some(i => i.pts < i.max) ? "" : `${f.med_caca_nome ? " · " : ""}nota cheia`}</small></div></div>
    <ul class="fa-itens">${itens.map(i => { const cheio = i.pts >= i.max; return `<li class="${cheio ? "ok" : i.pts > 0 ? "meio" : "zero"}" title="${esc(i.dica || "")}"><i aria-hidden="true"></i><span><b>${esc(i.nome)}</b>${cheio ? "" : `<small>${esc(faMotivo(i, a, tiros))}</small>`}</span><em>${num1(i.pts)}/${num1(i.max)}</em></li>`; }).join("")}</ul>
  </section>`;
}
function faArmasHtml(a, tiros, f) {
  const usos = [];
  (tiros.length ? tiros : [{ arma_nome: a.arma_nome, calibre_nome: a.calibre_nome, img_arma: f.arma, img_municao: f.municao }]).forEach(t => {
    const nome = t.arma_nome || a.arma_nome || "Arma", cal = t.calibre_nome || (nome === a.arma_nome || !a.arma_nome ? a.calibre_nome : "") || "";
    if (!usos.some(u => u.nome === nome && u.cal === cal)) usos.push({ nome, cal, img: t.img_arma, mun: t.img_municao });
  });
  return usos.map(u => `<div class="fa-arma">
      ${u.img ? `<img class="fa-arma-img" src="${esc(u.img)}" alt="" onerror="this.remove()">` : ""}
      <div class="fa-arma-nome"><b>${esc(u.nome)}</b>${a.tem_luneta && usos.length === 1 ? "<small>com luneta</small>" : ""}</div>
      ${u.mun || u.cal ? `<div class="fa-mun">${u.mun ? `<img class="fa-mun-img" src="${esc(u.mun)}" alt="" onerror="this.remove()">` : ""}${u.cal ? `<div><b>${esc(u.cal)}</b><small>munição</small></div>` : ""}</div>` : ""}
    </div>`).join("");
}
function faTiroHtml(t, i, fatal, maxDano, variasArmas) {
  const lin = (rot, v, sub) => v ? `<div><dt>${rot}</dt><dd>${v}${sub ? ` <small>${sub}</small>` : ""}</dd></div>` : "";
  const orgs = t.orgaos_dano || [];
  return `<article class="fa-tiro${fatal ? " fatal" : ""}">
    <header><b>${t.n || i + 1}º tiro${t.distancia_m != null ? ` · ${metros(t.distancia_m)}` : ""}</b>${fatal ? `<span class="fa-fatal">O que matou</span>` : ""}</header>
    ${variasArmas ? `<div class="fa-tiro-arma">${esc(t.arma_nome || "")}</div>` : ""}
    ${orgs.length ? `<div class="fa-orgaos">${orgs.map(o => `<span>${imgTag(orgaoTag(o[2]), "", "ic-jogo fa-org-ic")}${esc(o[0])}</span><div class="fa-barra"><i class="${FA_SEM_VALOR.includes(o[0]) ? "leve" : ""}" style="width:${Math.max(2, Math.round(100 * o[1] / maxDano))}%"></i></div><b>${fmt(o[1])}</b>`).join("")}</div>`
      : (t.orgaos_nome || []).length ? `<div class="fa-tiro-arma">${esc(t.orgaos_nome.join(", "))}</div>` : ""}
    <dl class="fa-dados">
      ${lin("O bicho", t.estado ? esc(t.estado) + (t.bicho_ms > 0.3 ? `, ${num1(t.bicho_ms * 3.6)} km/h` : "") : "")}
      ${lin("Ângulo", t.lado ? esc(t.lado) : "", t.angulo != null ? `(${t.angulo}°)` : "")}
      ${lin("A bala", t.atravessou == null ? "" : t.atravessou ? "atravessou" : "ficou dentro", [t.penetrou_cm ? `${Math.round(t.penetrou_cm)} cm no corpo` : "", t.energia_saida_j ? `saiu com ${fmt(t.energia_saida_j)} J` : ""].filter(Boolean).join(" · "))}
      ${lin("Bagos", t.bagos ? `${t.bagos} pegaram` : "")}
      ${lin("Chegou com", t.energia_j ? `${fmt(t.energia_j)} J` : "", t.velocidade_ms ? `a ${fmt(t.velocidade_ms)} m/s` : "")}
      ${lin("Você", t.postura ? `${esc(t.postura)}${t.torre ? " na torre" : ""}${t.acima_m != null && Math.abs(t.acima_m) >= 1 ? `, ${num1(Math.abs(t.acima_m))} m ${t.acima_m > 0 ? "acima" : "abaixo"}` : ""}` : "")}
      ${lin("Vento", t.vento ? (t.vento === "sem vento" ? "sem vento" : `${num1(t.vento_kmh)} km/h ${esc(t.vento)}`) : "")}
    </dl>
  </article>`;
}
// medalha com a imagem do próprio jogo (tela de abate); sem a imagem, o selo desenhado pelo app
const faSelo = (img, txt) => `${img ? `<img class="fa-med-img" src="${esc(img)}" alt="" onerror="this.nextElementSibling.hidden=false;this.remove()">` : ""}<div class="fa-selo" aria-hidden="true"${img ? " hidden" : ""}>${esc(txt)}</div>`;
// 22/12: o recorde vem do servidor e conta a carreira inteira naquela reserva, com os abates de antes do app
function faRecordeHtml(a) {
  const r = a.recorde_especie, esp = esc(a.especie_nome || "espécie");
  if (!r || !a.pontos_trofeu) return "";
  const onde = a.reserva ? ` no ${esc(nomeMapa(a.reserva))}` : "";
  if (r.id === a.id || a.pontos_trofeu >= r.pontos) return `<div class="fa-recorde">${r.n > 1 ? `É o seu recorde de ${esp}${onde}, o maior troféu entre ${r.n} abates.` : `É o seu primeiro ${esp} com pontos${onde}.`}</div>`;
  return `<div class="fa-recorde">Seu recorde${onde}: <b>${num1(r.pontos)} pts</b>${r.peso_kg ? `, ${num1(r.peso_kg)} kg` : ""}${r.do_save ? " (de antes do app)" : r.ts ? ` (${quando(r.ts)})` : ""}. Este ficou a ${num1(r.pontos - a.pontos_trofeu)} pts.
    ${r.do_save || !r.ts ? "" : `<button class="btn-papel" onclick="abrirFichaAbate(${Number(r.id || 0)}, ${Number(r.ts || 0)})">Abrir o recorde</button>`}</div>`;
}
function fichaAbateHtml(a) {
  const f = a.figuras || {}, p = a.pontuacao, med = a.medalha_nivel || 0, tiros = a.tiros_save || [];
  const ml = (f.medalhas && f.medalhas.lista) || [];
  const prox = a.pontos_trofeu ? ml.find(m => m[1] > a.pontos_trofeu) : null;
  const licItem = p ? (p.caca || []).find(i => i.item === "License") : null;
  const chips = [
    a.rank_reserva ? `<span class="fa-chip forte">${a.rank_reserva.posicao}º melhor macho da reserva (de ${a.rank_reserva.de})</span>` : "",
    faGalhada(a.galhada) ? `<span class="fa-chip">${esc(faGalhada(a.galhada))}</span>` : "",
    a.lendario ? `<span class="fa-chip forte">Pelagem rara</span>` : a.pelo && a.pelo.tom && a.pelo.tom !== "comum" ? `<span class="fa-chip">Pelo ${esc(a.pelo.tom)}</span>` : "",
    a.multa_fiscal ? `<span class="fa-chip ruim">Multa do fiscal $${fmt(a.multa_fiscal.valor)}</span>` : "",
  ].filter(Boolean).join("");
  // 19/12: "você no torre" → "você na torre" (o artigo vai junto com o lugar)
  const onde = ({ torre: "na torre", esconderijo: "no esconderijo", estrutura: "na estrutura de caça" })[a.estrutura_tipo] || (a.torre === false ? "no chão" : "");
  const frase = faFrase(a, tiros), fatal = faTiroFatal(tiros);
  const maxDano = Math.max(1, ...tiros.flatMap(t => (t.orgaos_dano || []).map(o => o[1])));
  const variasArmas = new Set(tiros.map(t => t.arma_nome)).size > 1;
  const ci = a.censo_info, vida = ci && ci.vida && ci.vida.dias_jogo;
  const dado = (rot, v, sub) => v ? `<div class="fa-stat"><span>${rot}</span><b>${v}</b>${sub ? `<small>${sub}</small>` : ""}</div>` : "";
  const creditos = p && p.creditos != null ? p.creditos : a.creditos_jogo, xp = p && p.xp != null ? p.xp : a.xp_jogo;
  const extras = [
    a.clima ? `<span>${esc(a.clima)}</span>` : "",
    licItem ? `<span class="${licItem.pts > 0 ? "" : "ruim"}">${f.licenca ? `<img src="${esc(f.licenca)}" alt="" onerror="this.remove()">` : ""}${licItem.pts > 0 ? "Com licença" : "Sem licença"}</span>` : "",
    a.calibre_nome && a.calibre_compativel != null ? `<span class="${a.calibre_compativel ? "" : "ruim"}">Calibre ${a.calibre_compativel ? "certo" : "errado"}</span>` : "",
    a.cao && a.cao.nome ? `<span title="${esc(f.cao_raca || "")}">${f.cao ? `<img src="${esc(f.cao)}" alt="" onerror="this.remove()">` : ""}${a.caes && a.caes.length > 1 ? "Com os cães " + esc(a.caes.map(c => c.nome).join(" e ")) : "Com o cão " + esc(a.cao.nome)}</span>` : "",
  ].filter(Boolean).join("");
  return `<div class="fa">
  <div class="fa-topo">
    <button class="btn-papel" onclick="fecharFichaAbate()">‹ Histórico</button>
    ${a.pos ? `<button class="btn-papel" onclick='verNoMapa(${JSON.stringify({ x: a.pos.x, y: a.pos.y, z: a.pos.z || 0 })})'>Ver no mapa</button>` : ""}
  </div>
  <section class="fa-cab">
    <div class="fa-id">
      ${f.emblema ? `<img class="fa-emblema" src="${esc(f.emblema)}" alt="" onerror="this.remove()">` : silhueta(a.grupo || "outro", a.especie)}
      <div class="fa-id-txt">
        <div class="fa-sobre">Ficha do abate${a.reserva ? ` · ${esc(nomeMapa(a.reserva))}` : ""}</div>
        <h2 class="fa-nome">${esc(a.especie_nome || a.grupo_nome || "Animal")}</h2>
        <div class="fa-resumo">${[a.sexo_nome && a.sexo_nome !== "?" ? a.sexo_nome : "", a.idade_classe || "", a.peso_kg ? num1(a.peso_kg) + " kg" : ""].filter(Boolean).map(esc).join(" · ")}</div>
        <div class="fa-quando">${[a.dia_jogo != null ? `dia ${diaR(a.dia_jogo, a.reserva)} do jogo` : "", horaJogo(a.hora_jogo), quando(a.ts), a.id ? `animal ${a.id}` : "", a.acao_nome ? a.acao_nome.toLowerCase() : ""].filter(Boolean).map(esc).join(" · ")}</div>
        ${chips ? `<div class="fa-chips">${chips}</div>` : ""}
      </div>
    </div>
    ${frase ? `<p class="fa-frase">${esc(frase)}</p>` : ""}
    <div class="fa-mini">
      ${creditos != null ? `<div><span>${imgTag("Currency.Credits", "", "img-jogo fa-moeda")}Rendeu</span><b>$ ${fmt(creditos)}</b></div>` : ""}
      ${xp != null ? `<div><span>${imgTag("Currency.Experience", "", "ic-jogo fa-moeda")}Experiência</span><b>${fmt(xp)} XP</b></div>` : ""}
      ${a.nota_manejo ? `<div><span>Manejo</span><b class="${a.nota_manejo.pontos < 0 ? "ruim" : a.nota_manejo.pontos > 0 ? "bom" : ""}">${a.nota_manejo.pontos > 0 ? "+" : ""}${a.nota_manejo.pontos} ponto${Math.abs(a.nota_manejo.pontos) === 1 ? "" : "s"}</b>${(a.nota_manejo.motivos || []).length ? `<small>${esc(a.nota_manejo.motivos.map(m => m.replace(/^[+-]?\d+ /, "")).join(" · "))}</small>` : ""}</div>` : ""}
    </div>
  </section>
  <div class="fa-corpo">
    <div class="fa-col">
      ${a.pontos_trofeu ? `<section class="fa-caixa fa-trofeu"><div class="fa-med ${MED_CLASSE[med] || "sem"}">
        ${faSelo(f.med_trofeu, (MED_NOME[med] || "–").toUpperCase())}
        <div><span>Troféu</span><b>${num1(a.pontos_trofeu)} pts</b><small>${med ? esc(MED_NOME[med]) : "Sem medalha"}${prox ? ` · ${esc(prox[0].toLowerCase())} a partir de ${num1(prox[1])}` : f.medalhas && f.medalhas.max ? ` · máximo ${num1(f.medalhas.max)}` : ""}</small></div></div>
        ${faRecordeHtml(a)}</section>` : ""}
      <section class="fa-caixa fa-animal">
        <h3>O animal</h3>
        <div class="fa-stats">
          ${dado("Genética", a.genetica != null ? pct(a.genetica) : "")}
          ${dado("Potencial", a.potencial != null ? pct(a.potencial) : "")}
          ${dado("Bando", ci ? `${ci.n} animais` : "", ci ? `${ci.machos} ♂ · ${ci.femeas} ♀` : "")}
          ${dado("Idade", a.idade_dias ? esc(idadeAnos(a.idade_dias)) : "", vida != null ? `viveria mais ${num1(vida)} dia${vida === 1 ? "" : "s"} do jogo` : "")}
        </div>
        ${extras ? `<div class="fa-extras">${extras}</div>` : ""}
        ${a.multa_fiscal ? `<div class="fa-manejo ruim"><b>Multa do fiscal $${fmt(a.multa_fiscal.valor)}:</b> ${esc(a.multa_fiscal.motivo)}</div>` : ""}
        ${a.id != null && a.reserva ? `<div class="fa-familia" id="fam-${esc(String(a.id))}"><button class="btn-papel" onclick="famAbrir('${esc(a.reserva)}', '${esc(String(a.id))}')">Família</button></div>` : ""}
      </section>
    </div>
    ${p && (p.caca || []).length ? faNotaHtml(a, p, f, tiros) : ""}
  </div>
  <section class="fa-caixa fa-tiros">
    <div class="fa-h3"><h3>${tiros.length > 1 ? `Os ${tiros.length} tiros` : "O tiro"}</h3><small>${[!tiros.length && a.distancia_m != null ? metros(a.distancia_m) : "", !tiros.length && a.tiros > 1 ? `${a.tiros} tiros` : "", onde ? `você ${onde}` : ""].filter(Boolean).map(esc).join(" · ")}</small></div>
    ${faArmasHtml(a, tiros, f)}
    ${tiros.length ? `<div class="fa-lado">${tiros.map((t, i) => faTiroHtml(t, i, i === fatal, maxDano, variasArmas)).join("")}</div>`
      : `${(a.orgaos_nome || []).length ? `<div><b>${esc(a.orgaos_nome.join(", "))}</b>${a.vital ? " (vital)" : ""}</div>` : ""}<p class="item-sub">Os detalhes de cada tiro aparecem quando o jogo salvar este abate.</p>`}
  </section>
</div>`;
}
function renderHistorico() {
  const el = $("cac-historico");
  if (histFicha) {
    const a = histAbates.find(x => x.ts === histFicha.ts && x.id === histFicha.id);
    if (a) { el.innerHTML = fichaAbateHtml(a); return; }
    histFicha = null;
  }
  const especies = [...new Set(histAbates.map(a => a.especie_nome || a.grupo_nome).filter(Boolean))].sort();
  const reservas = [...new Set(histAbates.map(a => a.reserva).filter(Boolean))];
  const f = histFiltro, txt = f.txt.trim().toLowerCase();
  const lista = histAbates.filter(a => (!f.esp || (a.especie_nome || a.grupo_nome) === f.esp) && (!f.res || a.reserva === f.res)
    && (!txt || JSON.stringify([a.especie_nome, a.arma_nome, a.calibre_nome, a.orgaos_nome, a.sexo_nome]).toLowerCase().includes(txt)));
  const card = a => `<button type="button" class="hist-i hist-btn" onclick="abrirFichaAbate(${Number(a.id || 0)}, ${Number(a.ts || 0)})">
    ${a.figuras && a.figuras.emblema ? `<img class="hist-emb" src="${esc(a.figuras.emblema)}" alt="" loading="lazy" onerror="this.remove()">` : silhueta(a.grupo || "outro", a.especie)}<span class="hist-nome"><b>${esc(a.especie_nome || a.grupo_nome || "Animal")}</b>
      <small>${[a.sexo_nome && a.sexo_nome !== "?" ? a.sexo_nome : "", a.idade_classe || "", a.peso_kg ? num1(a.peso_kg) + " kg" : "", a.pontos_trofeu ? num1(a.pontos_trofeu) + " pts" : "", metros(a.distancia_m)].filter(x => x && x !== "–").map(esc).join(" · ")}</small></span>
      ${a.medalha_nivel ? `<span class="med-selo ${MED_CLASSE[a.medalha_nivel] || ""}">${esc(MED_NOME[a.medalha_nivel] || "")}</span>` : ""}
      <span class="hist-quando">${quando(a.ts)}${a.dia_jogo != null ? `<small>dia ${diaR(a.dia_jogo, a.reserva)}</small>` : ""}</span></button>`;
  el.innerHTML = `${pontuacaoResumoHtml()}<div class="hist-filtros">
      <select onchange="histFiltro.esp=this.value;histVer=60;renderHistorico()"><option value="">Todas as espécies</option>${especies.map(e => `<option ${e === f.esp ? "selected" : ""}>${esc(e)}</option>`).join("")}</select>
      <select onchange="histFiltro.res=this.value;histVer=60;renderHistorico()"><option value="">Todas as reservas</option>${reservas.map(r => `<option value="${esc(r)}" ${r === f.res ? "selected" : ""}>${esc(nomeMapa(r))}</option>`).join("")}</select>
      <input placeholder="Buscar arma, órgão…" value="${esc(f.txt)}" oninput="histFiltro.txt=this.value;clearTimeout(window._ht);window._ht=setTimeout(renderHistorico,250)">
      <span class="hist-n">${lista.length} de ${histAbates.length} abate${histAbates.length === 1 ? "" : "s"}</span></div>
    ${lista.length ? `<div class="hist-lista">${lista.slice(0, histVer).map(card).join("")}</div>` : `<p class="vazio">Nenhum abate com esse filtro.</p>`}
    ${lista.length > histVer ? `<button class="btn-papel hist-mais" onclick="histVer+=60;renderHistorico()">Mostrar mais (${lista.length - histVer})</button>` : ""}`;
  const i = el.querySelector(".hist-filtros input");
  if (i && txt) { i.focus(); i.setSelectionRange(i.value.length, i.value.length); }
}

// ---- Earl: últimos contratos concluídos (do app e do jogo)
let feitosAssin = "";
function renderFeitos(l) {
  const a = JSON.stringify(l); if (a === feitosAssin) return; feitosAssin = a;
  const el = $("feitos-lista"); if (!el) return;
  el.innerHTML = l.length ? l.map(c => `<div class="feito">
      <div class="feito-t"><span class="mo-origem ${c.do_jogo ? "ori-jogo" : "ori-earl"}">${c.do_jogo ? "JOGO" : "EARL"}</span><b>${esc(c.titulo || "Contrato")}</b></div>
      <div class="feito-v">
        <span class="feito-din">${c.creditos != null ? "$" + fmt(c.creditos) : "$ ?"}</span>
        <span>${c.reputacao != null ? "+" + fmt(c.reputacao) + " pts" : "pts ?"}</span>
        <span>para <b>${esc(c.vendedor || "?")}</b></span>
        <small>${[quando(c.ts), c.reserva ? nomeMapa(c.reserva) : "", c.pendente ? "pagamento a caminho" : ""].filter(Boolean).map(esc).join(" · ")}</small>
      </div></div>`).join("")
    : `<p class="vazio">Nenhum contrato concluído ainda. Os do jogo passam a contar a partir desta versão.</p>`;
}

// ---- Manejo: saúde dos bandos, ano de manejo (cotas, nota, relatório) e notas dos abates
function sparkline(pts, i = 1) {
  const v = (pts || []).map(p => p[i]).filter(x => x != null);
  if (v.length < 2) return "";
  const w = 70, h = 18, mn = Math.min(...v), mx = Math.max(...v), r = mx - mn || 1;
  const xy = v.map((y, k) => `${(k / (v.length - 1) * w).toFixed(1)},${(h - 2 - (y - mn) / r * (h - 4)).toFixed(1)}`).join(" ");
  const cor = v[v.length - 1] >= v[0] ? "#4f8a34" : "#b5502a";
  return `<svg class="mj-spark" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}"><polyline fill="none" stroke="${cor}" stroke-width="1.6" points="${xy}"/></svg>`;
}

function deltaPct(d) {
  if (d == null) return "–";
  const p = Math.round(d * 1000) / 10;
  return p > 0 ? `<span class="mj-up">▲ ${p}</span>` : p < 0 ? `<span class="mj-down">▼ ${-p}</span>` : "■ 0";
}

// 03/12 (limpeza do Manejo): do censo ficam o defeso (no Censo) e o plano de abate por bando
function defesoHtml(x) {
  if (!x) return "";
  const dfs = x.defesos || [];
  const dfHtml = dfs.length ? `<div class="mj-alerta-censo"><b>Defeso</b><ul>${dfs.map(d => `<li><b>${esc(d.especie_nome)}</b> fechada até o dia ${diaR(d.ate, d.reserva)}. <small>${esc(d.motivo)}</small></li>`).join("")}</ul>
      <small>Abater em defeso dá multa do fiscal ($250). A licença custa o dobro e o açougue paga menos.</small></div>` : "";
  return dfHtml;
}
function planoAbateHtml(x) {
  if (!x) return `<h3>Plano de abate</h3><p class="vazio">Aparece quando o jogo salvar com você nesta reserva.</p>`;
  const pc = v => v == null ? "–" : Math.round(v * 100) + "%";
  const plano = (x.plano || []).filter(e => e.abater.length || e.bandos > 1);
  const planoHtml = plano.length ? `<div class="mj-plano">${plano.map(e => `<details><summary><b>${esc(e.especie_nome)}</b>
        <span>${e.bandos} bando${e.bandos === 1 ? "" : "s"} · nota média ${e.nota_media ?? "–"}</span>
        <span>${e.abater.length ? `<b class="mj-down">${e.abater.length} macho${e.abater.length === 1 ? "" : "s"} para abater</b>` : "nenhum macho para abater"}</span></summary>
      ${e.abater.length ? `<ul>${e.abater.map(t => `<li>Bando ${t.bando}: abater o macho de ${pc(t.pot)} <small>(pior de ${t.n} machos adultos; o binóculo mostra PROCURADO)</small></li>`).join("")}</ul>` : ""}
      <p class="item-sub">Melhores bandos: ${e.melhores.map(b => `nº ${b.bando} (nota ${b.nota}, ${b.n} animais)`).join(", ") || "–"}
      ${e.piores.length ? `<br>Piores: ${e.piores.map(b => `nº ${b.bando} (nota ${b.nota}, ${b.n} animais)`).join(", ")}` : ""}</p>
      ${(e.lista || []).map(b => `<details class="mj-bando"><summary>Bando ${b.bando} · ${b.n} animais · nota ${b.nota} · potencial médio ${pc(b.pot)}</summary>
        <div class="tabela-rola"><table class="tabela mj-censo"><thead><tr><th>Nº</th><th>Sexo</th><th>Idade</th><th>Potencial</th><th>Chifre</th><th>Mãe</th><th></th></tr></thead><tbody>
        ${b.membros.map(m => `<tr><td>${m.id}${m.lendario ? " " + SELO_RARA : ""}</td><td>${m.sexo === 0 ? "♂ macho" : "♀ fêmea"}</td><td>${esc(m.classe || m.faixa)}</td><td>${pc(m.pot)}</td>
          <td>${m.chifre != null ? pc(m.chifre) : "–"}</td><td>${m.mae || "–"}</td>
          <td>${e.abater.some(t => t.id === m.id) ? `<b class="mj-down">PROCURADO</b>` : e.proteger.some(t => t.id === m.id) ? `<b class="mj-up">PROTEGER</b>` : ""}</td></tr>`).join("")}
        </tbody></table></div></details>`).join("")}</details>`).join("")}</div>
    <p class="item-sub">Em cada bando com 2 ou mais machos adultos, o pior sai (se estiver 5 pontos abaixo do melhor) e o melhor fica. A ficha do binóculo mostra ABATER/PROTEGER nesses animais.
      Nota do bando (0–100): potencial médio (40), 1 macho para 2 fêmeas (30) e mistura de idades (30).</p>`
    : `<p class="vazio">Sem bandos com machos para comparar.</p>`;
  return `<h3>Plano de abate</h3>${planoHtml}`;
}

// classes de idade do jogo agrupadas para a tabela; o detalhe das 6 classes fica na dica (passar o mouse)
const CLASSES_IDADE = ["Filhote", "Jovem", "Adulto jovem", "Adulto", "Adulto maduro", "Veterano"];
function idadesCenso(e) {
  const k = e.classes;
  if (!k) return `<td>${e.jovem} · ${e.adulto} · ${e.velho}</td>`;
  const dica = CLASSES_IDADE.map((n, i) => `${n}: ${k[i]}`).join(" | ");
  return `<td title="${esc(dica)}">${k[0] + k[1]} · ${k[2] + k[3] + k[4]} · ${k[5]}</td>`;
}
function censoHtml(c, x) {
  if (!c) return `<h3>Censo da reserva</h3><p class="vazio">O app lê todos os animais da reserva no save do jogo. Aparece quando o jogo salvar (ao dormir, passar o dia ou sair da reserva).</p>`;
  const hora = new Date(c.lido_em * 1000).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
  const pc = v => v == null ? "–" : Math.round(v * 100) + "%";
  const hist = {};
  ((x || {}).historico || []).forEach(h => { hist[h.especie] = h.pontos; });
  const linhas = c.especies.map(e => `<tr><td><div class="esp">${silCel(e.especie, e.grupo)}<span><b>${esc(e.especie_nome || e.especie)}</b>${e.lendarios ? ` <b class="mj-lend" title="com pelagem rara">${e.lendarios} rara${e.lendarios === 1 ? "" : "s"}</b>` : ""}</span></div></td>
      <td>${e.total} ${sparkline(hist[e.especie])}</td><td>${e.machos}♂ ${e.femeas}♀</td>${idadesCenso(e)}
      <td>${pc(e.pot_medio)} <small>máx. ${pc(e.pot_max)}</small> ${e.delta_pot != null ? deltaPct(e.delta_pot) : ""}</td><td>${e.bons}</td><td>${e.bandos}</td></tr>`).join("");
  const al = c.alertas || [];
  const alHtml = al.length ? `<div class="mj-alerta-censo"><b>Alertas do censo</b><ul>${al.map(a => `<li>${esc(a.texto)}</li>`).join("")}</ul>
      <small>O Guarda-florestal passa a oferecer contratos de recuperação ("Deixe crescer" e controle de predadores).</small></div>` : "";
  // 08/12: bons machos que morrem de velho em até 2 dias do jogo (o save guarda a idade máxima de cada bicho)
  const vel = c.velhice || [];
  const quandoVel = t => t.resta_h_jogo <= 0 ? "já passou da idade: a qualquer momento" : t.resta_h_jogo < 24 ? `em ~${t.resta_h_jogo} h do jogo` : `em ~${String(t.resta_dias_jogo).replace(".", ",")} ${t.resta_dias_jogo === 1 ? "dia" : "dias"} do jogo`;
  const velHtml = vel.length ? `<div class="mj-alerta-censo"><b>Vão morrer de velho</b><ul>${vel.map(t => `<li><b>${esc(t.especie_nome)}</b> macho ${esc((t.classe || "").toLowerCase())},
      potencial ${pc(t.pot)}${t.pontos_est ? ` (troféu estimado ${fmt(t.pontos_est)} pts)` : ""}${t.acima_ouro ? " · acima de ouro" : ""}${t.pelagem_rara ? " · pelagem rara" : ""} · ${t.bando ? "bando " + t.bando : "sozinho"} · <b>${quandoVel(t)}</b>
      ${t.x != null ? `<button class="btn-papel" onclick='verNoMapa(${JSON.stringify({ x: t.x, y: t.y, txt: t.especie_nome + " (morre de velho " + quandoVel(t) + ")" })})'>Ver</button>` : ""}</li>`).join("")}</ul>
      <small>Machos adultos com potencial de 60% ou mais (ou troféu acima de ouro, ou pelagem rara) que chegam à idade máxima em até 2 dias do jogo. Depois de passar da idade, o bicho some em até 1 dia do jogo (o jogo tira os velhos de tempos em tempos e na virada do ano dos bichos) e o troféu se perde. 1 dia do jogo = 6 h de jogo seu.</small></div>` : "";
  // 12/12: renovações da população (o ano do jogo vira: entram animais novos e os velhos morrem)
  const rv = c.renovacoes || [];
  const listaEsp = l => l.slice(0, 6).map(e => `${e.n} ${esc((e.especie_nome || "").toLowerCase())}`).join(", ") + (l.length > 6 ? ` e mais ${l.slice(6).reduce((s, e) => s + e.n, 0)}` : "");
  const rvHtml = rv.length ? `<div class="mj-alerta-censo mj-renov"><b>Renovações da população</b><ul>${rv.map(g => `<li><b>${g.ts ? new Date(g.ts * 1000).toLocaleDateString("pt-BR") : ""}${g.dia != null ? ` · dia ${diaR(g.dia, g.reserva)} do jogo` : ""}</b>:
      chegaram <b>${fmt(g.novos)}</b> (${listaEsp(g.novos_especies)})${g.naturais ? ` · morreram de velhice <b>${fmt(g.naturais)}</b> (${listaEsp(g.naturais_especies)})` : ""}${g.abates ? ` · ${fmt(g.abates)} abatidos por você` : ""}</li>`).join("")}</ul>
      <small>O jogo não faz nascer filhote um a um: quando o ano do jogo vira, tira os animais mais velhos e põe animais novos, já com 1, 2 ou 3 anos. O app compara cada leitura do save com a anterior e avisa quando isso acontece.</small></div>` : "";
  return `<h3>Censo da reserva · ${fmt(c.total)} animais em ${fmt(c.bandos)} bandos</h3>${defesoHtml(x)}${alHtml}${velHtml}${rvHtml}
    <div class="tabela-rola"><table class="tabela mj-censo"><thead><tr><th>Espécie</th><th>Total</th><th>Sexo</th><th>Jovens · adultos · veteranos</th>
      <th>Potencial médio</th><th>Bons (60%+)</th><th>Bandos</th></tr></thead><tbody>${linhas}</tbody></table></div>
    <p class="item-sub">Lido do save do jogo em ${hora} (o app só lê o arquivo, fora do jogo). Conta todos os animais vivos, até os que você nunca viu. O selo "rara" = pelagem rara (albino, melânico, malhado). A linha ao lado do total mostra a população nos últimos saves; ▲▼ é a variação do potencial médio em pontos.
      Aves e bichos pequenos que o jogo cria na hora não entram. Idade pelas classes do jogo (jovens = filhotes e jovens; adultos = adulto jovem, adulto e adulto maduro); passe o mouse na coluna para ver as 6 classes. Com o censo, a ficha mostra ABATER/PROTEGER pelo bando inteiro, e o Guarda-florestal oferece contratos de controle de população.</p>`;
}

function manejoBandosHtml(d, plano = "", cansadas = "") {
  const sd = d.saude || [], ano = d.ano || {}, cotas = d.cotas || [], rel = d.relatorios || [], notas = d.notas || [];
  const seta = t => t === "subindo" ? "▲ subindo" : t === "caindo" ? "▼ caindo" : t === "estável" ? "■ estável" : "sem histórico";
  const saude = sd.length ? `<div class="mj-mon">${sd.map(b => `<div class="mj-mon-i mj-saude ${b.cor}">
      <b>${esc(b.especie_nome || "Bando")}${b.bando != null ? ` · bando ${b.bando}` : ""}</b>
      <span><em class="mj-bolinha ${b.cor}"></em>genética média ${Math.round(b.media * 100)}% · ${b.n} marcado${b.n === 1 ? "" : "s"} (${b.machos} ♂ · ${b.femeas} ♀) · ${seta(b.tendencia)}</span>
      <button class="btn-papel" onclick='verNoMapa(${JSON.stringify({ x: b.x, y: b.y, txt: "Bando de " + (b.especie_nome || "") })})'>Ver no mapa</button></div>`).join("")}</div>
    <p class="item-sub">Média da genética dos animais vivos que você marcou em cada bando (verde 50%+, amarelo 35–49%, vermelho abaixo de 35%). Como no Way of the Hunter 2, os filhotes nascem perto da média do bando: tire o pior macho (ficha "ABATER") e deixe o melhor ("PROTEGER") para a média subir.</p>`
    : `<p class="vazio">Marque animais no binóculo perto das zonas que você já descobriu: o app junta cada um ao seu bando e mostra a saúde dele aqui.</p>`;
  const cot = cotas.length ? `<div class="mj-cotas">${cotas.map(c => `<div class="mj-cota ${c.situacao.replace(" ", "-")}"><b>${esc(c.nome || c.tag)}</b>
      <span>${c.feitos} de ${c.cota} abate${c.cota === 1 ? "" : "s"}</span><small>${c.fonte === "censo" ? `população ${c.contados}` : `${c.contados} contado${c.contados === 1 ? "" : "s"} no binóculo`}${c.situacao === "estourou" ? " · passou da cota" : ""}</small></div>`).join("")}</div>`
    : `<p class="vazio">Marque animais no binóculo neste ano de manejo para ter cota.</p>`;
  const rels = rel.length ? rel.map(r => `<div class="mj-rel"><b>Ano ${r.ano} (dias ${r.dias[0]}–${r.dias[1]})</b>
      <span>${r.abates} abates · nota ${r.nota >= 0 ? "+" : ""}${r.nota} · ${r.carcacas} carcaça${r.carcacas === 1 ? "" : "s"} recolhida${r.carcacas === 1 ? "" : "s"}</span>
      <span>${r.bandos_melhoraram.length ? "Melhoraram: " + esc(r.bandos_melhoraram.join(", ")) : "Nenhum bando melhorou de forma clara"}</span>
      ${r.cotas_estouradas.length ? `<span class="mj-ruim">Passou da cota: ${esc(r.cotas_estouradas.join(", "))}</span>` : ""}
      ${r.censo ? `<span>População ${fmt(r.censo.pop_ini)} → ${fmt(r.censo.pop_fim)} · ${r.censo.novos} novos · ${r.censo.naturais} mortes naturais · potencial médio ${Math.round(r.censo.pot_ini * 100)}% → ${Math.round(r.censo.pot_fim * 100)}%${r.bonus_genetica ? ` (genética ${r.bonus_genetica > 0 ? "+" : "−"}$${fmt(Math.abs(r.bonus_genetica))})` : ""}</span>` : ""}
      <span class="mj-bonus">Bônus: $${fmt(r.bonus)}${r.pago ? " (pago)" : ""}</span></div>`).join("") : "";
  const multas = (d.multas || []).length ? `<div class="mj-notas">${d.multas.map(m => `<div class="mj-nota ruim"><b class="mj-multa">−$${fmt(m.valor)}</b><span>${esc(m.especie_nome || "")}<small>${esc(m.motivo)}</small></span></div>`).join("")}</div>` : "";
  const nts = notas.length ? `<div class="mj-notas">${notas.map(n => `<div class="mj-nota ${n.pontos > 0 ? "boa" : n.pontos < 0 ? "ruim" : ""}">
      <b>${n.pontos > 0 ? "+" : ""}${n.pontos}</b><span>${esc(n.especie_nome || "")}<small>${esc((n.motivos || []).join(" · "))}</small></span></div>`).join("")}</div>` : "";
  return `<h3>Saúde dos bandos</h3>${saude}
    ${plano}
    ${cansadas}
    <h3>Ano de manejo ${ano.numero || 1} · dia ${diaR(ano.dia, ano.reserva) ?? "–"} (até o dia ${diaR(ano.fim, ano.reserva) ?? "–"})</h3>
    <p class="item-sub">Nota de manejo do ano: <b>${(ano.nota || 0) >= 0 ? "+" : ""}${ano.nota || 0}</b> · carcaças naturais recolhidas: <b>${ano.carcacas || 0}</b> ($80 cada).
      No fim do ano (30 dias do jogo) sai o relatório com bônus em créditos: $300 + $40 por ponto de nota + $100 por carcaça − $250 por cota estourada, mais $200 por ponto de potencial médio que a reserva ganhou no ano (até $4.000).
      Com o censo, a cota é 15% dos machos adultos + 5% das fêmeas adultas de cada espécie, pela população do início do ano.</p>
    ${cot}
    ${nts ? `<h3>Nota dos últimos abates</h3>${nts}<p class="item-sub">Pior macho do bando +3, macho maduro de genética fraca +2, troféu maduro +1, abate limpo +1; melhor do bando −3, jovem −2, fêmea de bando pequeno −1. A nota também soma na patente.</p>` : ""}
    <h3>Fiscal do manejo</h3><p class="item-sub">${d.fiscal === false ? "Desligado em Ajustes › No jogo." : "Ligado (desligue em Ajustes › No jogo). Multa $300 por abater o macho marcado PROTEGER e $200 por fêmea de espécie com poucas fêmeas (menos de 6, ou menos fêmeas que machos). Acima da cota do ano: $1.000, $2.000 e $3.000 do terceiro animal em diante, menos para o pior macho do bando e para o que um contrato aceito pede."}</p>${multas}
    ${rels ? `<h3>Relatórios anuais</h3>${rels}` : ""}`;
}



// 03/12 (usuário: "crie um histórico permanente desses avisos para não se perderem"): todos os avisos do app,
// guardados na carreira, com filtro; no filtro Bandos, quantos bandos de cada reserva o app já aprendeu.
let havDados = null, havFiltro = "todos";
async function abrirHistoricoAvisos(filtro) {
  if (filtro) havFiltro = filtro;
  try { havDados = await (await fetch("/api/historico_avisos")).json(); } catch { return moAviso("O app não respondeu.", "erro"); }
  desenharHistoricoAvisos();
}
// 03/12 (usuário: aviso do bisão "não foi pro histórico"; estava guardado, a janela aberta é que não atualizava):
// com a janela aberta, confere a cada 5 s e redesenha quando chega aviso novo, sem perder a rolagem
setInterval(async () => {
  if (!document.querySelector(".hav-filtros")) return;
  let d;
  try { d = await (await fetch("/api/historico_avisos")).json(); } catch { return; }
  if (!havDados || d.total !== havDados.total || JSON.stringify(d.bandos) !== JSON.stringify(havDados.bandos)) {
    havDados = d;
    if (document.querySelector(".hav-filtros")) desenharHistoricoAvisos();
  }
}, 5000);
function desenharHistoricoAvisos() {
  const corpo0 = document.querySelector(".hav-filtros")?.closest(".mo-jan-corpo");
  const rolagem = corpo0 ? corpo0.scrollTop : 0;
  setTimeout(() => { const c = document.querySelector(".hav-filtros")?.closest(".mo-jan-corpo"); if (c) c.scrollTop = rolagem; }, 0);
  const d = havDados || { avisos: [], bandos: [] };
  const nomes = { todos: "Todos", bandos: "Bandos", tocaia: "Espreita", geral: "Outros" };
  const lista = d.avisos.filter(a => havFiltro === "todos" || a.tipo === havFiltro);
  const quando = (a) => {
    const real = new Date(a.ts * 1000).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
    const h = a.hora != null ? `${Math.floor(a.hora)}h${String(Math.round((a.hora % 1) * 60) % 60).padStart(2, "0")}` : "";
    const jogo = a.dia != null ? `dia ${diaR(a.dia, a.reserva)}${h ? " · " + h : ""}` : "";
    return [real, jogo, a.reserva_nome].filter(Boolean).join(" · ");
  };
  const bandos = havFiltro === "bandos" || havFiltro === "todos" ? (d.bandos || []).map(r => `<div class="hav-bandos">
      <b>${esc(r.reserva_nome || r.reserva)}: ${r.sabe} de ${r.total} bandos aprendidos</b>
      <div class="hav-barra"><div style="width:${r.total ? Math.round(100 * r.sabe / r.total) : 0}%"></div></div>
      ${havFiltro === "bandos" ? `<small>${r.especies.map(e => `${esc(e.nome)} ${e.sabe}/${e.total}`).join(" · ")}</small>` : ""}</div>`).join("") : "";
  moModal(`<header class="mo-jan-topo"><div><h3>Histórico de avisos</h3><small>${d.total || 0} avisos guardados nesta carreira</small></div>
      <button class="mo-x" onclick="moFecharModal()">✕</button></header>
    <div class="mo-jan-corpo">
      <div class="hav-filtros">${Object.entries(nomes).map(([k, t]) => `<button class="${k === havFiltro ? "on" : ""}" onclick="havFiltro='${k}';desenharHistoricoAvisos()">${t}</button>`).join("")}</div>
      ${bandos}
      ${lista.length ? `<div class="hav-lista">${lista.map(a => `<div class="hav-i hav-t-${esc(a.tipo || "geral")}">
          <small>${esc(quando(a))}</small>${a.titulo ? `<b>${esc(a.titulo)}</b>` : ""}<p>${esc(a.texto || "")}</p></div>`).join("")}</div>`
        : `<div class="vazio">Nenhum aviso ${havFiltro === "todos" ? "" : "deste tipo "}ainda.</div>`}
    </div>`);
}
