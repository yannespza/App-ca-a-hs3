// Ficha (card) do animal: a mesma no mapa do app e na imagem que vai para dentro do jogo (/cartao).
// Carregado antes do app.js; não depende do mapa nem do resto da página.
const $ = (id) => document.getElementById(id);
const fmt = (n) => (n === null || n === undefined) ? "–" : Number(n).toLocaleString("pt-BR");
const pct = (n) => (n === null || n === undefined) ? "–" : Math.round(n * 100) + "%";
const metros = (n) => (n === null || n === undefined) ? "–" : (n >= 1000 ? (n / 1000).toFixed(2).replace(".", ",") + " km" : Math.round(n) + " m");
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

function idadeTexto(dias) {
  if (!dias && dias !== 0) return "–";
  const anos = dias / 365;
  return anos >= 1 ? `${anos.toFixed(1).replace(".", ",")} anos (${fmt(dias)} dias)` : `${fmt(dias)} dias`;
}
function direcaoTexto(g) {
  if (g === null || g === undefined) return "–";
  const a = Math.abs(g), lr = g > 0 ? "direita" : "esquerda";
  return a < 15 ? "à frente" : a > 165 ? "atrás" : a > 110 ? `atrás, à ${lr}` : a < 60 ? `à frente, à ${lr}` : `à ${lr}`;
}

const faixaKg = f => f.map(x => String(x).replace(".", ",")).join("–") + " kg";
function alvejadoHtml(v) {
  if (!v) return `<div class="ficha-lin"><span>Alvejado</span><b>Não</b></div>`;
  const tiros = v.tiros === 1 ? "1 tiro" : `${v.tiros} tiros`;
  const ond = v.orgaos && v.orgaos.length ? ": " + v.orgaos.join(", ") : "";
  const txt = v.estado === "fatal" ? "Tiro fatal" : v.estado === "ferido" ? "Ferido, ainda vivo" : (v.vital ? "Atingido em órgão vital" : "Atingido");
  return `<div class="ficha-alvo ${v.estado}"><b>${txt}</b><small>${tiros}${esc(ond)}${v.estado === "incerto" ? " · longe demais para o jogo dizer se morreu" : ""}</small></div>`;
}

// etiqueta de manejo: o pior do bando é para abater; o melhor, para proteger
function manejoHtml(m) {
  if (!m || !m.papel) return "";
  const t = { abater: "ABATER: menor genética do bando", proteger: "PROTEGER: melhor genética do bando", jovem: "ESPERAR: jovem, deixe crescer", trofeu: "TROFÉU DA RESERVA",
    procurado: "PROCURADO: o macho a abater deste bando", defeso: "DEFESO: espécie fechada" }[m.papel] || m.papel;
  return `<div class="ficha-manejo ${m.papel}"><b>${t}</b>${m.motivo ? `<small>${esc(m.motivo)}</small>` : ""}</div>`;
}

function censoFichaHtml(c) {
  if (!c) return "";
  const pa = p => !p ? "" : p.vivo ? `viva${p.pot != null ? ` ${pct(p.pot)}` : ""}` : "morta";
  const pp = p => !p ? "" : p.vivo ? `vivo${p.pot != null ? ` ${pct(p.pot)}` : ""}` : "morto";
  const lin = [];
  lin.push(`<div class="ficha-lin"><span>Bando</span><b>${c.n} · ${c.machos}♂ ${c.femeas}♀${c.melhor_macho != null ? ` · melhor ♂ ${pct(c.melhor_macho)}` : ""}</b></div>`);
  if (c.mae || c.pai) lin.push(`<div class="ficha-lin"><span>Mãe · pai</span><b>${pa(c.mae) || "–"} · ${pp(c.pai) || "–"}</b></div>`);
  if (c.filhos) lin.push(`<div class="ficha-lin"><span>Filhos no bando</span><b>${c.filhos}</b></div>`);
  if (c.visto) lin.push(`<div class="ficha-lin"><span>Já marcado</span><b>${c.visto.vezes}× (desde o dia ${c.visto.primeiro_dia})</b></div>`);
  return lin.join("");
}

function fichaAnimal(a) {
  const pot = a.potencial ?? a.genetica;
  return `<div class="ficha">${a.morto ? `<div class="ficha-morto">✕ Abatido — falta recolher</div>` : ""}
    <div class="ficha-cab"><div class="ficha-sil">${silhueta(a.grupo, a.especie)}</div>
      <div><div class="ficha-grupo">${esc(a.grupo_nome)}${a.lendario ? " · 👑 Lendário" : ""}</div>
      <div class="ficha-nome">${esc(a.especie_nome || a.grupo_nome)}</div>
      <div>${esc(a.sexo_nome)} · ${idadeTexto(a.idade_dias)}</div></div></div>
    <div class="ficha-lin"><span>Genética</span><b>${pct(a.genetica)}</b></div>
    <div class="ficha-barra"><i style="width:${(a.genetica || 0) * 100}%"></i><em style="left:${(pot || 0) * 100}%"></em></div>
    <div class="ficha-lin"><span>Potencial genético</span><b>${pct(pot)}</b></div>
    ${a.peso_faixa ? `<div class="ficha-lin"><span>Peso estimado</span><b>${faixaKg(a.peso_faixa)}</b></div>` : ""}
    ${(a.peso_hist || []).length ? (() => { const h = a.peso_hist[a.peso_hist.length - 1]; const dif = a.peso_faixa[0] - h.faixa[0];
      return `<div class="ficha-peso-ant">${dif >= 0 ? "Cresceu" : "Perdeu peso"}: antes ${faixaKg(h.faixa)}${h.dia != null ? ` (dia ${h.dia})` : ""}</div>`; })() : ""}
    ${a.crescimento && a.crescimento.antes != null ? `<div class="ficha-lin"><span>Genética antes</span><b>${pct(a.crescimento.antes)}${a.crescimento.dia != null ? ` (dia ${a.crescimento.dia})` : ""} → ${pct(a.crescimento.agora)}</b></div>` : ""}
    ${a.crescimento && a.crescimento.auge ? `<div class="ficha-peso-ant">No auge: a genética já chegou ao potencial</div>` : ""}
    ${censoFichaHtml(a.censo)}
    ${manejoHtml(a.manejo)}
    ${alvejadoHtml(a.alvejado)}
    <div class="ficha-lin"><span>Distância</span><b>${metros(a.distancia_m)}</b></div>
    <div class="ficha-lin"><span>Direção</span><b>${direcaoTexto(a.direcao)}</b></div>
    <div class="ficha-lin"><span>Posição</span><b>${a.ao_vivo ? "🟢 ao vivo" : "⚪ última conhecida"}</b></div>
    <div class="ficha-lin"><span>Marcado há</span><b>${a.minutos} min</b></div>
    <div class="ficha-rod">Nº ${esc(a.id)}</div>
  </div>`;
}


// moldura que aparece no jogo enquanto a ficha do animal é desenhada
function fichaCarregando() {
  return `<div class="ficha ficha-carregando"><div class="ficha-grupo">Painel do Caçador</div>
    <div class="ficha-nome">Lendo o animal…</div><div>a ficha aparece em um instante</div></div>`;
}
