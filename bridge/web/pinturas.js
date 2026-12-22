// 22/12 (usuário: "opções de skin pra escolher no app"): pinturas da F-150, na aba Mochila › Caminhonete.
// Um toque troca; o mod pinta o carro no jogo em poucos segundos (nada no save).
let pinDados = null, pinTexto = "", pinOcupado = false;
async function renderPinturas(forcar) {
  let texto;
  try { texto = await (await fetch("/api/pinturas")).text(); } catch { return; }
  if (pinOcupado || (!forcar && texto === pinTexto)) return;
  pinTexto = texto;
  try { pinDados = JSON.parse(texto); } catch { return; }
  desenharPinturas();
}
function pinStatus(d) {
  const nome = (d.lista.find(p => p.id === d.atual) || {}).nome || "";
  if (!d.mod) return ["", "Falta achar a pasta do jogo em Ajustes."];
  if (!d.em_reserva) return ["", `${nome}: aparece no carro quando você entrar numa reserva.`];
  if (d.no_jogo === d.atual || (d.atual === "original" && !d.no_jogo)) return ["ok", `${nome}: é a pintura que está no jogo agora.`];
  return ["indo", `${nome}: vai para o carro em alguns segundos, com a F-150 na reserva.`];
}
function desenharPinturas() {
  const d = pinDados, el = $("painel-pinturas");
  if (!d || !el) return;
  const [cls, txt] = pinStatus(d);
  el.innerHTML = `<div class="pin-topo"><h2>Pinturas da F-150</h2><p class="pin-status ${cls}" role="status">${esc(txt)}</p></div>
    <div class="pin-grade">${d.lista.map(p => `<button class="pin-item${p.id === d.atual ? " ativo" : ""}" aria-pressed="${p.id === d.atual}" onclick="escolherPintura('${p.id}')">
      <img src="/pinturas/${p.id}.png" alt="" loading="lazy" decoding="async" width="585" height="365">
      <b>${esc(p.nome)}</b><span>${esc(p.descricao || "")}</span></button>`).join("")}</div>
    <p class="pin-nota">Vale só para a F-150 Raptor. Muda apenas a aparência: velocidade, acessórios e o seu save continuam iguais.</p>`;
}
async function escolherPintura(id) {
  if (!pinDados || pinOcupado || id === pinDados.atual) return;
  pinOcupado = true;
  const antes = pinDados.atual;
  pinDados.atual = id; desenharPinturas();
  let r = null;
  try { r = await post("/api/pintura", { id }); if (r && typeof r.json === "function") r = await r.json(); } catch { r = null; }
  pinOcupado = false;
  if (r && r.ok) { pinDados = r; desenharPinturas(); return; }
  pinDados.atual = antes; desenharPinturas();
  const s = document.querySelector("#painel-pinturas .pin-status");
  if (s) { s.className = "pin-status erro"; s.textContent = "Não deu para trocar: " + ((r && r.erro) || "o app do PC não respondeu") + "."; }
}
setInterval(() => { if (!document.hidden && abaAtual === "pinturas") renderPinturas(); }, 4000);
