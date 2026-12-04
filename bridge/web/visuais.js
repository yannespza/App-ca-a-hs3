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
  atualizarSubAbas();
  // o mapa muda de tamanho com o visual: o Leaflet precisa saber
  [80, 400, 1200].forEach(ms => setTimeout(() => { try { mapa.invalidateSize(); } catch {} }, ms));
}

// Mochila | Loja e Diário | Manejo (nos visuais novos, Loja e Manejo saem do menu e viram sub-abas)
const SUB_ABAS = { armario: ["armario", "loja"], loja: ["armario", "loja"], enciclopedia: ["enciclopedia", "manejo"], manejo: ["enciclopedia", "manejo"] };
const SUB_NOME = { armario: "Mochila", loja: "Loja", enciclopedia: "Diário", manejo: "Manejo" };
function atualizarSubAbas() {
  const el = document.getElementById("sub-abas");
  if (!el) return;
  const aba = document.body.dataset.aba || "mapa";
  const par = document.body.classList.contains("v-org") ? SUB_ABAS[aba] : null;
  document.body.classList.toggle("tem-sub", !!par);
  el.hidden = !par;
  if (!par) return;
  el.innerHTML = par.map(a => `<button class="btn-papel ${a === aba ? "verde" : ""}" onclick="irAba('${a}')">${SUB_NOME[a]}</button>`).join("");
  // no menu, o pai fica marcado (Loja → Mochila, Manejo → Diário)
  const pai = document.querySelector(`#abas button[data-aba="${par[0]}"]`);
  if (pai && aba !== par[0]) pai.classList.add("ativo");
}
function irAba(a) { const b = document.querySelector(`#abas button[data-aba="${a}"]`); if (b) b.click(); }
new MutationObserver(atualizarSubAbas).observe(document.body, { attributes: true, attributeFilter: ["data-aba"] });

function abrirVisuais() {
  if (typeof fecharMenuTopo === "function") try { fecharMenuTopo(); } catch {}
  const atual = visualAtual();
  moModal(`<header class="mo-jan-topo"><div><h3>Visual do app</h3><small>Troca na hora, sem fechar o app nem o jogo. Cada aparelho guarda o seu.</small></div>
      <button class="mo-x" onclick="moFecharModal()">✕</button></header>
    <div class="mo-jan-corpo"><div class="vis-grade">${VISUAIS.map(([id, nome, desc]) => `<button class="vis-card ${id === atual ? "ativo" : ""}" onclick="escolherVisual('${id}')">
        <img src="/img/visuais/${id}.jpg" alt="" loading="lazy"><b>${nome}${id === atual ? " ✔" : ""}</b><small>${desc}</small></button>`).join("")}</div>
      <p class="item-sub" style="margin-top:12px">Nos visuais novos, a Loja fica dentro da Mochila e o Manejo dentro do Diário (botões no alto da tela). O modo Noite é só do Rancho.</p></div>
    <footer class="mo-jan-rodape"><button class="ok" onclick="moFecharModal()">Fechar</button></footer>`);
}
function escolherVisual(id) {
  aplicarVisual(id, true);
  abrirVisuais();
  moAviso("Visual: " + VISUAIS.find(v => v[0] === id)[1], "ok");
}

aplicarVisual(visualAtual());
setTimeout(() => aplicarVisual(visualAtual()), 60);   // depois do modo Noite do app.js (que liga com setTimeout 0)
