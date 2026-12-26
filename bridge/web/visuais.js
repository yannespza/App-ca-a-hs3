// ---------------------------------------------------------------- Visual do app
// 04/12: 6 visuais trocáveis na hora (sem fechar o app nem o jogo). Cada aparelho guarda o seu (localStorage).
// Rancho = o visual de sempre (tema.css). Os outros carregam /visuais/<nome>.css por cima e põem v-org + v-<nome> no body.
const VISUAIS = [
  ["rancho", "Rancho", "Creme e café, botões em relevo. O visual de sempre."],
  ["cabana", "Cabana à noite", "Madeira escura e latão, placas douradas. Descansa a vista à noite."],
  ["caderno", "Caderno de campo", "Papel pautado, máquina de escrever, carimbos e abas de fichário."],
  ["tatico", "Tático", "Verde-oliva e laranja, botões chanfrados e números de painel."],
  ["parque", "Placa de parque", "Madeira entalhada com letras amarelas e verde-floresta."],
  ["mapa", "Mapa em tela cheia", "O mapa ocupa tudo; menu e Earl flutuando por cima."],
];
const VISUAL_NOMES = VISUAIS.map(v => v[0]);

function visualAtual() {
  try { const v = localStorage.getItem("hs3_visual"); return VISUAL_NOMES.includes(v) ? v : "rancho"; } catch { return "rancho"; }
}

function aplicarVisual(nome, salvar) {
  if (!VISUAL_NOMES.includes(nome)) nome = "rancho";
  const b = document.body;
  VISUAL_NOMES.forEach(v => b.classList.remove("v-" + v));
  b.classList.toggle("v-org", nome !== "rancho");
  if (nome !== "rancho") b.classList.add("v-" + nome);
  let link = document.getElementById("visual-css");
  if (nome === "rancho") { if (link) link.remove(); }
  else {
    if (!link) { link = document.createElement("link"); link.rel = "stylesheet"; link.id = "visual-css"; document.head.appendChild(link); }
    const href = "/visuais/" + nome + ".css";
    if (link.getAttribute("href") !== href) link.setAttribute("href", href);
  }
  // modo Noite é só do Rancho
  let noite = false; try { noite = localStorage.getItem("hs3_noite") === "1"; } catch {}
  b.classList.toggle("noite", nome === "rancho" && noite);
  const bn = document.getElementById("btn-noite"); if (bn) bn.style.display = nome === "rancho" ? "" : "none";
  if (salvar) { try { localStorage.setItem("hs3_visual", nome); } catch {} }
  visualAvisar(nome);
  // o mapa muda de tamanho com o visual: o Leaflet precisa saber
  [80, 400, 1200].forEach(ms => setTimeout(() => { try { mapa.invalidateSize(); } catch {} }, ms));
}

// o painel dentro do jogo usa o visual do app do PC, com o modo Noite do Rancho (26/12): o app guarda qual é. Só conta
// o que alguém escolheu neste navegador (um navegador que nunca escolheu não troca o do painel)
let visualAvisado = null;
function visualAvisar(nome) {
  let escolhido = null, noite = null;
  try { escolhido = localStorage.getItem("hs3_visual"); noite = localStorage.getItem("hs3_noite"); } catch {}
  if ((!escolhido && noite === null) || typeof NO_PC === "undefined" || !NO_PC || NO_JOGO || typeof post !== "function") return;
  nome = nome || visualAtual();
  const chave = nome + "|" + noite;
  if (chave === visualAvisado) return;
  visualAvisado = chave;
  post("/api/config", { chave: "visual_pc", valor: nome }).catch(() => { visualAvisado = null; });
  post("/api/config", { chave: "noite_pc", valor: noite === "1" }).catch(() => { visualAvisado = null; });
}

function abrirVisuais() {
  if (typeof fecharMenuTopo === "function") try { fecharMenuTopo(); } catch {}
  const atual = visualAtual();
  moModal(`<header class="mo-jan-topo"><div><h3>Visual do app</h3><small>Troca na hora, sem fechar o app nem o jogo. Cada aparelho guarda o seu.</small></div>
      <button class="mo-x" onclick="moFecharModal()">✕</button></header>
    <div class="mo-jan-corpo"><div class="vis-grade">${VISUAIS.map(([id, nome, desc]) => `<button class="vis-card ${id === atual ? "ativo" : ""}" onclick="escolherVisual('${id}')">
        <img src="/img/visuais/${id}.jpg" alt="" loading="lazy"><b>${nome}${id === atual ? " ✔" : ""}</b><small>${desc}</small></button>`).join("")}</div>
      <p class="item-sub" style="margin-top:12px">O modo Noite é só do Rancho.</p></div>
    <footer class="mo-jan-rodape"><button class="ok" onclick="moFecharModal()">Fechar</button></footer>`);
}
function escolherVisual(id) {
  aplicarVisual(id, true);
  abrirVisuais();
  moAviso("Visual: " + VISUAIS.find(v => v[0] === id)[1], "ok");
}

aplicarVisual(visualAtual());
setTimeout(() => aplicarVisual(visualAtual()), 60);   // depois do modo Noite do app.js (que liga com setTimeout 0)
