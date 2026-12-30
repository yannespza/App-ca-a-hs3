// Ficha (card) do animal no mapa do app. (A ficha dentro do jogo é desenhada pelo ficha_png.py, com o mesmo conteúdo.)
// Carregado antes do app.js; não depende do mapa nem do resto da página.
const $ = (id) => document.getElementById(id);
const fmt = (n) => (n === null || n === undefined) ? "–" : Number(n).toLocaleString("pt-BR");
// 19/12 22h59 (usuário: "A idade também está em dias e não anos"): a idade do bicho vem em dias de vida (365 = 1 ano;
// na virada do ano dos bichos todos ganham 365). Mostra em anos e meses.
function idadeAnos(dias) {
  if (dias == null || isNaN(dias)) return "";
  if (dias < 30) return `${Math.round(dias)} ${Math.round(dias) === 1 ? "dia" : "dias"}`;
  if (dias < 365) { const m = Math.max(1, Math.round(dias / 30.4)); return m >= 12 ? "1 ano" : `${m} ${m === 1 ? "mês" : "meses"}`; }
  let a = Math.floor(dias / 365), m = Math.round((dias % 365) / 30.4);
  if (m >= 12) { a += 1; m = 0; }
  return `${a} ${a === 1 ? "ano" : "anos"}` + (m ? ` e ${m} ${m === 1 ? "mês" : "meses"}` : "");
}
const pct = (n) => (n === null || n === undefined) ? "–" : Math.round(n * 100) + "%";
const metros = (n) => (n === null || n === undefined) ? "–" : (n >= 1000 ? (n / 1000).toFixed(2).replace(".", ",") + " km" : Math.round(n) + " m");
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

// classe de idade do jogo (Filhote, Jovem, Adulto jovem, Adulto, Adulto maduro, Veterano), calculada pelo app.
// Caça pequena (coelho, aves...) não entra no censo do jogo: sem régua para comparar, mostra os dias.
// 05/12: com a classe, os dias vão junto entre parênteses ("Adulto maduro (1.707 dias)").
// 05/12: pelagem (LegendaryStatus do jogo): 0 comum, 1 albino, 2 melânico, 3 malhado
const PELAGEM = { 0: "Comum", 1: "Albino", 2: "Melânico", 3: "Malhado" };
const pelagemTexto = (v) => (v == null || v === false || v === 0) ? "Comum" : v === true ? "Rara" : (PELAGEM[v] || "Rara");
const idadeTexto = (a) => a.idade_classe ? a.idade_classe + (a.idade_dias != null ? ` (${idadeAnos(a.idade_dias)})` : "")
  : (a.idade_dias != null ? idadeAnos(a.idade_dias) : "idade ?");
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
  // 08/12: o jogo guarda o sangramento de cada tiro; o app diz se o bicho morre desse ferimento
  const pg = v.prognostico && v.estado !== "fatal" ? `<small>${esc(v.prognostico.texto)}</small>` : "";
  return `<div class="ficha-alvo ${v.estado}"><b>${txt}</b><small>${tiros}${esc(ond)}${v.estado === "incerto" ? " · longe demais para o jogo dizer se morreu" : ""}</small>${pg}</div>`;
}

// etiqueta de manejo: o pior do bando é para abater; o melhor, para proteger
function manejoHtml(m) {
  if (!m || !m.papel) return "";
  const t = { abater: "ABATER: menor genética do bando", proteger: "PROTEGER: melhor genética do bando", jovem: "ESPERAR: jovem, deixe crescer", trofeu: "TROFÉU DA RESERVA",
    procurado: "PROCURADO: o macho a abater deste bando", defeso: "DEFESO: espécie fechada",
    cota: "NÃO ABATA: cota do ano esgotada" }[m.papel] || m.papel;
  return `<div class="ficha-manejo ${m.papel}"><b>${t}</b>${m.motivo ? `<small>${esc(m.motivo)}</small>` : ""}</div>`;
}

// 16/12: um parente da família em texto. g = "f" (mãe, avó), "m" (pai) ou nada (pelo sexo do bicho)
function famTexto(p, g) {
  if (!p) return "";
  const fem = g === "f" || p.sexo === 1, o = fem ? "a" : "o";
  if (p.estado === "vivo") return `viv${o}${p.pot != null ? `, ${pct(p.pot)}` : ""}${p.classe ? ` · ${p.classe.toLowerCase()}` : ""}`;
  if (p.estado === "abatido") return `abatid${o} por você${p.dia != null ? ` no dia ${diaR(p.dia, p.reserva)}` : p.antes_do_app ? " (antes do app)" : ""}${p.medalha ? ` · ${p.medalha}` : ""}`;
  if (p.estado === "velhice") return `morreu de velh${o}${p.dia != null ? ` no dia ${diaR(p.dia, p.reserva)}` : ""}${p.pot != null ? ` · ${pct(p.pot)}` : ""}`;
  return "não está mais na reserva";
}
const FAM_GRUPOS = [["irmaos", "Irmãos"], ["irmaos_pai", "Meio-irmãos (pai)"], ["filhos", "Filhos"], ["netos", "Netos"]];
function famContagem(c) {
  if (!c) return "";
  const t = [];
  if (c.vivo) t.push(`${c.vivo} vivo${c.vivo === 1 ? "" : "s"}`);
  if (c.abatido) t.push(`${c.abatido} abatido${c.abatido === 1 ? "" : "s"} por você`);
  if (c.velhice) t.push(`${c.velhice} morto${c.velhice === 1 ? "" : "s"} de velho`);
  if (c.sumiu) t.push(`${c.sumiu} não ${c.sumiu === 1 ? "está" : "estão"} mais na reserva`);
  return t.join(" · ");
}
function censoFichaHtml(c) {
  if (!c) return "";
  const pa = p => !p ? "" : p.vivo ? `viva${p.pot != null ? ` ${pct(p.pot)}` : ""}` : "morta";
  const lin = [];
  lin.push(`<div class="ficha-lin"><span>Bando</span><b>${c.n} · ${c.machos}♂ ${c.femeas}♀${c.melhor_macho != null ? ` · melhor ♂ ${pct(c.melhor_macho)}` : ""}</b></div>`);
  // 16/12 (lista das 13h, item 1): família lida do save (mãe real; pai = macho dominante, só quando é macho)
  const fam = c.familia;
  if (fam && fam.mae) lin.push(`<div class="ficha-lin"><span>Mãe</span><b>${esc(famTexto(fam.mae, "f"))}</b></div>`);
  else if (c.mae) lin.push(`<div class="ficha-lin"><span>Mãe</span><b>${pa(c.mae)}</b></div>`);
  if (fam && fam.avo) lin.push(`<div class="ficha-lin"><span>Avó</span><b>${esc(famTexto(fam.avo, "f"))}</b></div>`);
  // o pai só aparece quando o save aponta um macho adulto do bando (o macho dominante quando o bicho nasceu)
  if (fam && fam.pai) lin.push(`<div class="ficha-lin"><span>Pai</span><b>${esc(famTexto(fam.pai, "m"))}</b></div>`);
  if (fam) for (const [k, nome] of FAM_GRUPOS) {
    const t = famContagem(fam.contagem[k]);
    if (t) lin.push(`<div class="ficha-lin"><span>${nome}</span><b>${esc(t)}</b></div>`);
  }
  else if (c.filhos) lin.push(`<div class="ficha-lin"><span>Filhos no bando</span><b>${c.filhos}</b></div>`);
  if (c.visto) lin.push(`<div class="ficha-lin"><span>Já marcado</span><b>${c.visto.vezes}× (desde o dia ${diaR(c.visto.primeiro_dia)})</b></div>`);
  // 08/12: o save guarda a idade em que cada bicho morre de velho
  if (c.vida && c.vida.dias_jogo <= 6) lin.push(`<div class="ficha-lin"><span>Morre de velho em</span><b${c.vida.dias_jogo <= 1 ? ' class="en-fraca"' : ""}>${c.vida.dias_jogo <= 0 ? "a qualquer momento" : c.vida.dias_jogo < 1 ? `~${Math.max(1, Math.round(c.vida.dias_jogo * 24))} h do jogo` : `~${String(c.vida.dias_jogo).replace(".", ",")} dias do jogo`}</b></div>`);
  return lin.join("");
}

// 13/12 (lista dos animais, item 2): líder do bando (só bichos perto; lido da memória do jogo)
function liderFichaHtml(l) {
  if (!l) return "";
  const t = l.papel === "lider" ? `Líder${l.seguem ? ` · guia mais ${l.seguem}` : ""}`
    : l.papel === "sozinho" ? "Anda sozinho"
    : `Segue o líder${l.lider_sexo ? ` (${esc(l.lider_sexo)}${l.lider_classe ? " " + esc(l.lider_classe) : ""})` : ""}`;
  return `<div class="ficha-lin"><span>No bando</span><b${l.papel === "lider" ? ' class="en-fraca"' : ""}>${t}</b></div>`;
}

// 13/12 (lista dos animais, item 1): ficha de vida do bicho, dos encontros que o app guardou
function vidaFichaHtml(v) {
  if (!v || !v.vezes) return "";
  const h = v.primeiro_hora != null ? ` às ${String(Math.floor(v.primeiro_hora)).padStart(2, "0")}:${String(Math.round((v.primeiro_hora % 1) * 60) % 60).padStart(2, "0")}` : "";
  const lin = [`<div class="ficha-lin"><span>Primeiro encontro</span><b>${v.primeiro_dia != null ? `dia ${diaR(v.primeiro_dia, v.reserva)}${h}` : "–"}</b></div>`];
  if (v.vezes > 1) lin.push(`<div class="ficha-lin"><span>Encontros</span><b>${v.vezes}×${v.periodo ? ` · quase sempre de ${esc(v.periodo)}` : ""}</b></div>`);
  if (v.area_m != null) lin.push(`<div class="ficha-lin"><span>Anda por</span><b>${v.area_m < 60 ? "quase sempre no mesmo lugar" : `uma área de ~${metros(v.area_m)}`}</b></div>`);
  return lin.join("");
}

// 68: energia da bala no animal (verde boa, amarelo fraca, vermelho não serve)
function energiaHtml(e) {
  if (!e) return "";
  const t = e.energia != null ? `${esc(e.texto)} · ${{ boa: "boa", fraca: "fraca", ineficaz: "não mata" }[e.nivel] || ""}` : esc(e.texto);
  return `<div class="ficha-lin"><span>Energia</span><b class="en-${e.nivel}">${t}</b></div>
    <div class="ficha-peso-ant">${esc(e.arma || "")}${e.outra ? ` · melhor: ${esc(e.outra)}` : ""}</div>`;
}
// 86: licenças que restam; sem licença, botão para comprar
function licencaHtml(l) {
  if (!l || l.ilimitada) return "";
  if (!l.tem || l.restam === 0)
    return `<div class="ficha-lin"><span>Licença</span><b class="en-ineficaz">Sem licença</b></div>
      ${l.comprar_aqui ? `<button class="btn-papel verde ficha-lic" onclick="comprarLicencaFicha('${esc(l.tag)}', ${l.preco || 0})">Comprar licença · $${fmt(l.preco)}</button>` : ""}`;
  return `<div class="ficha-lin"><span>Licença</span><b class="${l.restam === 1 ? "en-fraca" : ""}">${l.restam} de ${l.max}</b></div>`;
}
// 92: zonas do bando deste animal
function zonasBandoHtml(z) {
  if (!z || !z.length) return "";
  const N = { Eating: "comer", Drinking: "beber", Sleeping: "dormir", Roaming: "circular" };
  return `<div class="ficha-lin"><span>Zonas do bando</span><b></b></div><div class="ficha-peso-ant">${z.slice(0, 4).map(x =>
    `${N[x.tipo] || "?"} ${metros(x.dist)}${x.horas && x.horas.length ? ` (${esc(x.horas[0])})` : ""}`).join("<br>")}</div>`;   // 07/12: uma zona por linha
}

// 06/12 (usuário, sugestão 4): agenda do dia da espécie (horário do jogo), igual à ficha do jogo
function agendaFichaHtml(ag) {
  if (!ag || !(ag.comer || []).length && !(ag.dormir || []).length) return "";
  return `<div class="ficha-lin"><span>Agenda do dia</span><b></b></div>
    <div class="ficha-agenda">${barraAgenda(ag, ag.hora)}
      <div class="ficha-peso-ant">${ag.comer_txt.length ? `come ${esc(ag.comer_txt.join(" e "))}` : ""}</div>
      ${ag.agora_txt ? `<div class="ficha-peso-ant ${ag.agora === "comendo" ? "ag-ok" : ""}">${esc(ag.agora_txt)}</div>` : ""}</div>`;
}

// 05/12 (usuário): o alvo da tocaia/contrato em destaque, logo abaixo do nome (igual à ficha do jogo)
function alvoMissaoHtml(m) {
  if (!m) return "";
  const det = [m.creditos ? `paga $${fmt(m.creditos)}` : "",
    m.dist_zona != null ? (m.dist_zona <= 130 ? "já na zona da espreita" : `a ${metros(m.dist_zona)} da zona da espreita`) : ""].filter(Boolean).join(" · ");
  return `<div class="ficha-alvo"><b>${m.tocaia ? "Alvo da sua espreita" : "Alvo do seu contrato"}</b>
    <small>“${esc(m.titulo)}”${m.agente ? ` · ${esc(m.agente)}` : ""}</small>${det ? `<small>${det}</small>` : ""}</div>`;
}

// 14/12 (caça pequena, item 3): o mesmo coelho/pato/cão-da-pradaria que volta com número novo (impressão digital)
function jaVistoHtml(v) {
  if (!v) return "";
  if ((v.visitas || 1) < 2) return `<div class="ficha-lin"><span>Este bicho</span><b>primeira vez que você vê${v.primeiro_dia != null ? ` (dia ${diaR(v.primeiro_dia, v.reserva)})` : ""}</b></div>`;
  return `<div class="ficha-lin"><span>Este bicho</span><b>já visto ${v.visitas} vezes${v.primeiro_dia != null ? ` · desde o dia ${diaR(v.primeiro_dia, v.reserva)}` : ""}</b></div>
    <div class="ficha-peso-ant">O jogo muda o número dele a cada vez; o app reconhece pela espécie, sexo, genética e idade.</div>`;
}
// 14/12 (caça pequena, item 4): o que o próprio jogo diz de cada espécie pequena (EcoSim: sai da toca/moita com o cão;
// nenhuma deixa rastro nem é acuada)
const PEQ_FORA_SAVE = ["Bird", "Rabbit", "Hare", "PrairieDog", "Squirrel"];
const ehPequeno = t => PEQ_FORA_SAVE.some(k => String(t || "").includes(k));
function dicasPequeno(t) {
  if (!ehPequeno(t)) return [];
  const d = [];
  if (/Rabbit|PrairieDog/.test(t)) d.push("Vive em tocas: o cão faz ele sair da toca, e ele anda por baixo da terra (entra numa toca e sai em outra).");
  if (/Quail/.test(t)) d.push("Fica na moita: o cão faz ela sair voando.");
  d.push("Não deixa rastro e o cão não acua: procure pelas tocas e pela área de comer no mapa (camada Tocas).");
  return d;
}
const dicasPequenoHtml = t => { const d = dicasPequeno(t); return d.length ? `<div class="ficha-dicas-peq">${d.map(x => `<p>${esc(x)}</p>`).join("")}</div>` : ""; };
function fichaAnimal(a) {
  const pot = a.potencial ?? a.genetica;
  return `<div class="ficha">${a.morto ? `<div class="ficha-morto">✕ Abatido — falta recolher</div>` : ""}
    <div class="ficha-cab"><div class="ficha-sil">${silhueta(a.grupo, a.especie)}</div>
      <div><div class="ficha-grupo">${esc(a.grupo_nome)}${a.lendario ? ` · ${esc(pelagemTexto(a.lendario))}` : ""}</div>
      <div class="ficha-nome">${esc(a.especie_nome || a.grupo_nome)}</div>
      <div>${esc(a.sexo_nome)} · ${esc(idadeTexto(a))}</div></div></div>
    ${alvoMissaoHtml(a.alvo_missao)}
    <div class="ficha-lin"><span>Genética</span><b>${pct(a.genetica)}</b></div>
    <div class="ficha-barra"><i style="width:${(a.genetica || 0) * 100}%"></i><em style="left:${(pot || 0) * 100}%"></em></div>
    <div class="ficha-lin"><span>Potencial genético</span><b>${pct(pot)}</b></div>
    <div class="ficha-lin"><span>Pelagem</span><b${a.lendario ? ' class="en-fraca"' : ""}>${esc(pelagemTexto(a.lendario))}${a.pelo_tom && a.pelo_tom !== "comum" ? ` · tom ${esc(a.pelo_tom)}` : ""}</b></div>
    ${a.peso_faixa ? `<div class="ficha-lin"><span>Peso estimado</span><b>${faixaKg(a.peso_faixa)}</b></div>` : ""}
    ${(a.peso_hist || []).length ? (() => { const h = a.peso_hist[a.peso_hist.length - 1]; const dif = a.peso_faixa[0] - h.faixa[0];
      return `<div class="ficha-peso-ant">${dif >= 0 ? "Cresceu" : "Perdeu peso"}: antes ${faixaKg(h.faixa)}${h.dia != null ? ` (dia ${diaR(h.dia, h.reserva)})` : ""}</div>`; })() : ""}
    ${a.crescimento && a.crescimento.antes != null ? `<div class="ficha-lin"><span>Genética antes</span><b>${pct(a.crescimento.antes)}${a.crescimento.dia != null ? ` (dia ${diaR(a.crescimento.dia)})` : ""} → ${pct(a.crescimento.agora)}</b></div>` : ""}
    ${a.crescimento && a.crescimento.auge ? `<div class="ficha-peso-ant">No auge: a genética já chegou ao potencial</div>` : ""}
    ${censoFichaHtml(a.censo)}
    ${liderFichaHtml(a.lider)}
    ${vidaFichaHtml(a.vida)}
    ${jaVistoHtml(a.ja_visto)}
    ${dicasPequenoHtml(a.especie)}
    ${manejoHtml(a.manejo)}
    ${alvejadoHtml(a.alvejado)}
    <div class="ficha-lin"><span>Distância</span><b>${metros(a.distancia_m)}</b></div>
    ${energiaHtml(a.energia)}
    ${licencaHtml(a.licenca)}
    ${zonasBandoHtml(a.zonas_bando)}
    ${agendaFichaHtml(a.agenda)}
    <div class="ficha-lin"><span>Direção</span><b>${direcaoTexto(a.direcao)}</b></div>
    <div class="ficha-lin"><span>Posição</span><b>${a.ao_vivo ? '<i class="ponto-vivo"></i> ao vivo' : '<i class="ponto-vivo off"></i> última conhecida'}</b></div>
    <div class="ficha-lin"><span>Marcado há</span><b>${a.minutos} min</b></div>
    <div class="ficha-rod">Nº ${esc(a.id)}</div>
  </div>`;
}
