// 23/12 (usuário: "uma câmera na reserva que registre em imagens mesmo eu estando longe"): Animais › Câmeras, a compra na
// Loja e as câmeras no mapa. As regras ficam em bridge/cameras.py.
const CAM_SVG = `<svg class="cam-ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h12a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1Z"/><circle cx="12" cy="14.5" r="3.4"/><path d="M8.5 6.8h7M2.5 9.5H5m14 0h2.5"/></svg>`;
let camDados = null, camTexto = "", camOcupado = false, camMapaTexto = "", camAvisoVisto = 0, camAbrirVisto = 0, camFoco = null, camGuiaAberto = null;
const grupoCameras = L.layerGroup().addTo(mapa);

// ---- mapa: a câmera e para onde ela olha
function desenharCameras(d) {
  const c = d.cameras || {}, l = d.em_reserva ? (c.lista || []) : [], est = c.estoque || {};
  const n = $("camera-n"), tem = (est.simples || 0) + (est.sinal || 0);
  if (n) n.textContent = `${l.length}/${c.max || 10}`;
  const b = $("btn-camera");
  if (b) b.classList.toggle("tem", tem > 0);
  const t = JSON.stringify(l);
  if (t !== camMapaTexto) {
    camMapaTexto = t;
    grupoCameras.clearLayers();
    for (const m of l) {
      const a = m.yaw * Math.PI / 180, p = [];
      for (let g = -26; g <= 26; g += 6.5) p.push(toLL({ x: m.x + Math.cos(a + g * Math.PI / 180) * 2500, y: m.y + Math.sin(a + g * Math.PI / 180) * 2500 }));
      L.polygon([toLL(m), ...p], { color: "#f5b000", weight: 1, fillOpacity: 0.18, interactive: false }).addTo(grupoCameras);
      L.marker(toLL(m), { icon: L.divIcon({ className: "", html: `<div class="mk-camera">${CAM_SVG}${m.novas ? `<b>${m.novas}</b>` : ""}</div>`, iconSize: [34, 34], iconAnchor: [17, 17] }), zIndexOffset: 700 })
        .bindPopup(`<b>${esc(m.nome)}</b><br>${m.tipo === "sinal" ? (m.novas ? `${m.novas} foto${m.novas > 1 ? "s" : ""} nova${m.novas > 1 ? "s" : ""}` : "Com sinal") : "Simples: vá até ela para buscar as fotos"}<br>
          <button class="btn-papel verde" style="margin-top:6px;padding:10px 14px" onclick="verCamera('${esc(m.id)}')">Ver as fotos</button>`).addTo(grupoCameras);
    }
  }
  if (c.aviso && c.aviso.ts > camAvisoVisto) {
    if (camAvisoVisto && Date.now() / 1000 - c.aviso.ts < 30) { moAviso(c.aviso.texto, c.aviso.erro ? "erro" : "ok"); if (abaAtual === "cameras") renderCameras(true); }
    camAvisoVisto = c.aviso.ts;
  } else if (!camAvisoVisto) camAvisoVisto = 1;
  // tecla E na câmera, no jogo: o app abre nela
  if (c.abrir && c.abrir.ts > camAbrirVisto) {
    const novo = camAbrirVisto && Date.now() / 1000 - c.abrir.ts < 20;
    camAbrirVisto = c.abrir.ts;
    if (novo) verCamera(c.abrir.id);
  } else if (!camAbrirVisto) camAbrirVisto = 1;
}
function verCamera(id) { mapa.closePopup(); camFoco = id; irPara("cameras"); }

// ---- ações
async function camAcao(corpo, aviso) {
  if (camOcupado) return null;
  camOcupado = true;
  let r = null;
  try { r = await post("/api/camera", corpo); if (r && typeof r.json === "function") r = await r.json(); } catch { r = null; }
  camOcupado = false;
  if (!r || !r.ok) { moAviso((r && r.erro) || "O app do PC não respondeu.", "erro"); return null; }
  if (r.cameras) { camDados = r.cameras; camTexto = ""; if (abaAtual === "cameras") pintarCameras(); }
  if (aviso) moAviso(aviso, "ok");
  return r;
}
async function porCamera() {
  const c = (ultimoEstado || {}).cameras || {}, est = c.estoque || {};
  if (!((est.simples || 0) + (est.sinal || 0))) {
    if (await perguntar("Você não tem câmera de trilha guardada. Quer ver as câmeras na Loja do Earl?", "Ir para a Loja")) { secaoLoja = "Câmeras"; subLoja = "Todas"; irPara("loja"); }
    return;
  }
  if (!await perguntar("Pôr uma câmera aqui?\n\nNo jogo, fique a 10 a 15 m do centro da zona, de costas para ela. A câmera fica virada para você, com a zona atrás. Com uma árvore a até 3 m à sua frente, ela vai no tronco; sem árvore, numa estaca.", "Pôr a câmera")) return;
  camAcao({ acao: "por" });
}
async function comprarCamera(tipo, nome, preco) {
  if (!await perguntar(`Comprar ${nome} por $${fmt(preco)}?`, "Comprar")) return;
  const r = await camAcao({ acao: "comprar", tipo });
  if (r) { moAviso("Compra enviada ao jogo. A câmera entra no seu estoque em instantes.", "ok"); setTimeout(() => { if (abaAtual === "loja") renderLoja(); else if (abaAtual === "cameras") renderCameras(true); }, 2500); }
}
async function tirarCamera(id, nome) { if (await perguntar(`Tirar a ${nome}? Ela volta para o seu estoque e as fotos ficam no app.`, "Tirar")) camAcao({ acao: "tirar", id }); }
async function apagarFotoCamera(id, arq) { if (await perguntar("Apagar esta foto?", "Apagar") && await camAcao({ acao: "apagar_foto", id, arq })) moFecharModal(); }
function nomearCamera(id, nome) {
  moModal(`<header class="mo-jan-topo"><div><h3>Nome da câmera</h3></div><button class="mo-fechar" onclick="moFecharModal()" aria-label="Fechar">✕</button></header>
    <form class="cam-nome" onsubmit="event.preventDefault(); const v = $('cam-nome').value; camAcao({ acao: 'nome', id: '${id}', nome: v }).then(r => r && moFecharModal())">
    <label for="cam-nome">Até 24 letras</label><input id="cam-nome" maxlength="24" value="${esc(nome)}"><button class="btn-papel verde">Guardar</button></form>`);
  $("cam-nome").select();
}
function abrirFotoCamera(id, arq) {
  const cam = camAchar(id), f = cam && cam.fotos.find(x => x.arq === arq);
  if (!f) return;
  const i = cam.fotos.indexOf(f), ant = cam.fotos[i - 1], prox = cam.fotos[i + 1];
  moModal(`<header class="mo-jan-topo"><div><h3>${esc(f.nome)}${f.n > 1 ? ` · ${f.n} animais` : ""}</h3><small>${esc(cam.nome)} · dia ${diaR(f.dia, f.reserva)}, ${esc(f.hora)}${f.motivo ? ` · ${esc(f.motivo)}` : ""}</small></div><button class="mo-fechar" onclick="moFecharModal()" aria-label="Fechar">✕</button></header>
    <img class="cam-grande" src="/api/camera_foto/${esc(f.arq)}" alt="${esc(f.nome)}, foto da ${esc(cam.nome)}">
    ${(f.detalhes || []).length ? `<section class="cam-det"><h4>Detalhes</h4><dl>${f.detalhes.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join("")}</dl></section>` : ""}
    <div class="cam-botoes">
      <button class="btn-papel" ${ant ? `onclick="abrirFotoCamera('${id}','${esc(ant.arq)}')"` : "disabled"}>Mais nova</button>
      <button class="btn-papel" ${prox ? `onclick="abrirFotoCamera('${id}','${esc(prox.arq)}')"` : "disabled"}>Mais antiga</button>
      <button class="btn-papel ${f.fav ? "verde" : ""}" aria-pressed="${f.fav}" onclick="camAcao({ acao: 'favorita', id: '${id}', arq: '${esc(f.arq)}' }).then(r => r && abrirFotoCamera('${id}','${esc(f.arq)}'))">${f.fav ? "★ Favorita" : "☆ Favoritar"}</button>
      <button class="btn-papel cinza" onclick="apagarFotoCamera('${id}','${esc(f.arq)}')">Apagar</button></div>`);
}
function camAchar(id) { for (const m of (camDados || {}).mapas || []) for (const c of m.cameras) if (c.id === id) return c; return null; }

// 28/12 (usuário: "reforce essas orientações no app na parte das câmeras")
const CAM_GUIA = [
  ["Escolha a zona", "De comer ou beber, de animal médio ou grande, como veado e alce. Ave e bicho pequeno só saem na foto com você por perto."],
  ["Vá quando o bando não estiver lá", "A câmera não assusta os animais, mas você assusta."],
  ["Fique de costas para a zona e aperte F5", "A 10 a 15 m do centro dela. A câmera fica virada para você, com a zona atrás."],
  ["Árvore ou estaca", "Com uma árvore a até 3 m à sua frente, ela vai no tronco. Sem árvore, vai numa estaca de madeira (o toco), que funciona igual."],
  ["Confira a foto de teste", "A zona tem que aparecer atrás de você. Se saiu torta, fique onde quer fotografar, olhe para a câmera e toque em “Virar para mim”."],
  ["Respeite o alcance", "Ela fotografa até 25 m de dia e 20 m de noite. Se a zona está mais longe, segure E na câmera: ela volta para o estoque sem custo e você põe mais perto."],
];
function camGuia(aberto) {
  return `<details class="cam-guia" ${aberto ? "open" : ""}><summary onclick="camGuiaAberto = !this.parentNode.open">Onde e como pôr a câmera</summary>
    <ol>${CAM_GUIA.map(([t, x]) => `<li><b>${t}.</b> ${x}</li>`).join("")}</ol></details>`;
}

// ---- a tela
async function renderCameras(forcar) {
  let texto;
  try { texto = await (await fetch("/api/cameras")).text(); } catch { return; }
  if (camOcupado || (!forcar && texto === camTexto)) return;
  camTexto = texto;
  try { camDados = JSON.parse(texto); } catch { return; }
  if (abaAtual === "cameras") pintarCameras();
}
function camCartao(c, aqui) {
  const novas = c.fotos.filter(f => f.nova).length;
  const onde = c.tirada != null ? `guardada no dia ${diaR(c.tirada, c.reserva)}` : `${c.apoio === "arvore" ? "no tronco" : "na estaca"}${c.dist != null ? ` · a ${fmt(c.dist)} m de você` : ""}`;
  const buscar = c.tipo === "simples" && c.tirada == null
    ? `<p class="cam-buscar">${c.colhida_em ? `Fotos recolhidas no dia ${diaR(c.colhida_em.dia)}. ` : ""}${c.pode_mexer ? `<button class="btn-papel verde" onclick="camAcao({ acao: 'recolher', id: '${c.id}' }).then(r => r && moAviso(r.novas ? r.novas + ' foto' + (r.novas > 1 ? 's recolhidas' : ' recolhida') + '.' : 'Nenhuma foto nova.', 'ok'))">Recolher as fotos</button>` : "Vá até ela no jogo (tecla E) para buscar as novas."}</p>` : "";
  const fotos = c.fotos.length ? `<div class="cam-fotos">${c.fotos.slice(0, 24).map(f => `<button class="cam-foto${f.nova ? " nova" : ""}" onclick="abrirFotoCamera('${c.id}','${esc(f.arq)}')">
      <img src="/api/camera_foto/${esc(f.arq)}" alt="" loading="lazy" decoding="async" width="960" height="580"><span><b>${f.fav ? "★ " : ""}${esc(f.nome)}${f.n > 1 ? ` (${f.n})` : ""}</b><small>dia ${diaR(f.dia, f.reserva)}, ${esc(f.hora)}</small></span></button>`).join("")}</div>
      ${c.fotos.length > 24 ? `<p class="item-sub">E mais ${c.fotos.length - 24} fotos antigas.</p>` : ""}` : `<p class="vazio">Nenhuma foto ainda.</p>`;
  const rel = (c.hoje ? [{ dia: "Hoje", texto: c.hoje }] : []).concat(c.relatorios.map(r => ({ dia: `Dia ${diaR(r.dia, r.reserva)}`, texto: r.texto })));
  const relatorio = rel.length ? `<details class="cam-rel" ${c.id === camFoco ? "open" : ""}><summary>Relatório</summary><dl>${rel.map(r => `<dt>${esc(r.dia)}</dt><dd>${esc(r.texto)}</dd>`).join("")}</dl></details>` : "";
  // 29/12 (usuário: "peça registro de todos"): cada tentativa, com os animais em volta e o que faltou para a foto
  const tent = (c.registros || []).length ? `<details class="cam-rel"><summary>Tentativas de foto</summary><dl>${c.registros.map(r => `<dt>Dia ${diaR(r.dia, r.reserva)}, ${esc(r.hora)}</dt><dd>${r.ok ? "<b>Foto tirada.</b> " : ""}${esc(r.texto)}</dd>`).join("")}</dl></details>` : "";
  const botoes = c.tirada != null ? "" : `<div class="cam-botoes">${c.pode_mexer ? `<button class="btn-papel" onclick="camAcao({ acao: 'girar', id: '${c.id}' })" title="No jogo, fique onde quer fotografar e olhe para a câmera">Virar para mim</button>
      <button class="btn-papel" onclick="tirarCamera('${c.id}','${esc(c.nome).replace(/'/g, "")}')">Tirar</button>` : ""}<button class="btn-papel" onclick="nomearCamera('${c.id}','${esc(c.nome).replace(/'/g, "")}')">Mudar o nome</button></div>`;
  return `<section class="cam-item${c.id === camFoco ? " foco" : ""}" id="cam-${c.id}"><header><h3>${CAM_SVG}${esc(c.nome)}${novas ? ` <span class="cam-novas">${novas} nova${novas > 1 ? "s" : ""}</span>` : ""}</h3>
      <p class="item-sub">${esc(c.tipo_nome)} · ${onde}</p></header>${c.so_pequenos ? `<p class="cam-buscar">Virada só para zona de ${esc(c.so_pequenos.slice(0, 3).join(", "))}. O jogo só cria esses bichos perto de você: fique a até uns 300 m, ou vire a câmera para outra zona.</p>` : ""}${buscar}${fotos}${relatorio}${tent}${botoes}</section>`;
}
function pintarCameras() {
  const d = camDados, el = $("painel-cameras");
  if (!d || !el) return;
  const tem = d.tipos.reduce((s, t) => s + t.estoque, 0), aqui = d.mapas.find(m => m.aqui), postas = aqui ? aqui.postas : 0;
  const aberto = [...el.querySelectorAll("details[open]")].map(x => { const i = x.closest(".cam-item"); return i && [i.id, [...i.querySelectorAll("details")].indexOf(x)]; });
  const sel = (k, atual, ops) => `<div class="cam-escolha" role="group">${ops.map(([v, n]) => `<button aria-pressed="${v === atual}" class="${v === atual ? "ativo" : ""}" onclick="camAcao({ acao: 'preferida', ${k}: '${v}' })">${n}</button>`).join("")}</div>`;
  el.innerHTML = `<header class="pag-topo"><h2>Câmeras de trilha ${ajuda("cameras")}</h2><p>${d.em_reserva ? `${postas} de ${d.max} nesta reserva.` : "Entre numa reserva para pôr ou tirar câmeras."} ${tem ? `${tem} guardada${tem > 1 ? "s" : ""}.` : ""}</p></header>
    ${d.ligada ? "" : `<p class="vazio">As câmeras estão desligadas em Ajustes › No jogo.</p>`}
    ${d.simulacao === false && postas ? `<p class="cam-buscar">O app ainda está lendo os animais da reserva. As fotos começam quando a leitura terminar.</p>` : ""}
    <section class="cam-por"><div class="cam-estoque">${d.tipos.map(t => `<div><b>${t.estoque}</b><span>${esc(t.curto)}</span><button class="btn-papel" onclick="comprarCamera('${t.id}','${esc(t.nome)}',${t.preco})">Comprar $${fmt(t.preco)}</button></div>`).join("")}</div>
      ${tem ? `<div class="cam-f5"><p>No jogo, de costas para a zona, aperte <b>F5</b>. A câmera fica virada para você.</p>
        <div><span>Pôr primeiro</span>${sel("tipo", d.f5_tipo, [["simples", "Simples"], ["sinal", "Com sinal"]])}</div>
        <div><span>Altura</span>${sel("altura", d.f5_altura, [["normal", "Normal"], ["baixa", "Baixa, para bicho pequeno"]])}</div>
        <button class="btn-papel verde" onclick="porCamera()" ${d.em_reserva && postas < d.max ? "" : "disabled"}>Pôr a câmera aqui</button></div>` : ""}</section>
    ${camGuia(camGuiaAberto ?? (tem > 0 || !postas))}
    ${d.mapas.map(m => `<h3 class="cam-mapa">${esc(m.nome || m.nivel)}${m.aqui ? "" : " · outra reserva"}</h3><div class="cam-lista">${m.cameras.map(c => camCartao(c, m.aqui)).join("")}</div>`).join("")
      || `<p class="vazio">Você ainda não pôs nenhuma câmera. Compre uma, siga os passos acima e volte depois para ver quem passou.</p>`}
    <p class="item-sub">As fotos ficam ${d.guarda} dias do jogo; as favoritas não se apagam. O relatório fica guardado.</p>`;
  aberto.forEach(p => { const x = p && document.getElementById(p[0]); const dt = x && x.querySelectorAll("details")[p[1]]; if (dt) dt.open = true; });
  if (camFoco) { const x = $("cam-" + camFoco); if (x) x.scrollIntoView({ block: "start" }); camFoco = null; }
  if (d.mapas.some(m => m.cameras.some(c => c.fotos.some(f => f.nova)))) post("/api/camera", { acao: "vistas" }).catch(() => {});
}
setInterval(() => { if (!document.hidden && abaAtual === "cameras" && !document.querySelector(".mo-modal")) renderCameras(); }, 4000);

// ---- Loja › Câmeras
const CAM_TEXTO = { simples: "Fotografa quem passa e guarda as 30 últimas fotos. Você vai até ela para buscar.",
  sinal: "Manda as fotos na hora para o app, no PC e no celular, e avisa no jogo quando passa algo importante." };
async function renderLojaCameras(abas, loja) {
  let d;
  try { d = await (await fetch("/api/cameras")).json(); } catch { return; }
  if (secaoLoja !== "Câmeras" || abaAtual !== "loja") return;
  $("painel-loja").innerHTML = `<header class="pag-topo"><h2>Loja · câmeras de trilha ${ajuda("cameras")}</h2><p>Vendidas pelo Velho Earl, pagas com os créditos do jogo. Ficam guardadas no app até você pôr numa árvore ou numa estaca.</p></header>${abas}
    <h3>Saldo $${fmt(loja.creditos)}</h3><div class="grade-itens">${d.tipos.map(t => `<div class="item loja-eq cam-loja">${CAM_SVG}<div class="item-nome">${esc(t.nome)}</div>
      <div class="item-sub">${CAM_TEXTO[t.id]}</div><div class="item-sub">Você tem <b>${t.estoque}</b> guardada${t.estoque === 1 ? "" : "s"}</div>
      <div style="margin-top:6px"><button class="btn-papel verde" ${d.em_reserva && loja.creditos >= t.preco ? "" : "disabled"} onclick="comprarCamera('${t.id}','${esc(t.nome)}',${t.preco})">Comprar $${fmt(t.preco)}</button></div></div>`).join("")}</div>
    ${d.em_reserva ? "" : `<p class="item-sub">Para comprar, entre numa reserva com o jogo aberto.</p>`}
    <p class="item-sub">Até ${d.max} câmeras por reserva, somando as duas. Tirar uma câmera devolve ela para o estoque.</p>${camGuia(false)}`;
}
