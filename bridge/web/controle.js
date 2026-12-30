// 30/12 (dono): Manejo › "Controle populacional": por mapa e por espécie, quantos há, o que deve ser abatido, o que pode e o que preservar
let ctrlReserva = null, ctrlAberta = null, ctrlAssin = "";
const CTRL_SIT = { acima: ["amb", "acima do normal"], abaixo: ["verm", "abaixo do normal"], fechada: ["verm", "espécie fechada"], normal: ["verde", "população normal"] };
const ctrlN = (n, um, varios) => `${fmt(n)} ${n === 1 ? um : varios}`;

// as contagens por dia; a escala nunca é menor que 25% para cima e para baixo do normal, para uma variação pequena não parecer queda
function ctrlLinha(e) {
  const v = e.serie.map(p => p[1]);
  if (v.length < 2 || !e.normal) return "";
  const w = 120, h = 24, mn = Math.min(e.normal * .75, ...v), mx = Math.max(e.normal * 1.25, ...v), y = n => (h - 2 - (n - mn) / (mx - mn) * (h - 4)).toFixed(1);
  return `<svg class="ct-linha" viewBox="0 0 ${w} ${h}" role="img" aria-label="contagens por dia: de ${v[0]} para ${v[v.length - 1]}"><line x1="0" x2="${w}" y1="${y(e.normal)}" y2="${y(e.normal)}"/><polyline points="${v.map((n, i) => `${(i / (v.length - 1) * w).toFixed(1)},${y(n)}`).join(" ")}"/></svg>`;
}
function ctrlFrase(e) {
  const usada = `A cota do ano já foi usada (${e.feitos} de ${e.cota}).`, multa = e.multa ? ` Abater outro dá multa de $${fmt(e.multa)}.` : "";
  if (e.situacao === "fechada") return "Não abata nenhum: a espécie está fechada e dá multa.";
  if (e.situacao === "abaixo") return e.pode.length ? `Faltam ${fmt(e.normal - e.total)} para o normal. Se for caçar, só os piores machos.` : `Faltam ${fmt(e.normal - e.total)} para o normal. Deixe descansar.`;
  if (!e.deve.length && !e.pode.length) return e.cota ? `${usada}${multa || " Deixe descansar."}` : "Poucos animais: preserve todos.";
  if (e.situacao === "acima") return `Há ${fmt(e.total - e.normal)} a mais que o normal: tire os da lista.`;
  return e.pode.length ? "" : `${usada} Só os que devem sair.${multa}`;
}
function ctrlLista(tit, classe, l, nota) {
  if (!l.length) return "";
  return `<div class="ct-lista ${classe}"><h4>${tit} (${l.length})</h4><p class="item-sub">${nota}</p><ul>${l.map(f => `<li><b>${f.sexo === 0 ? "♂" : "♀"} ${esc(f.classe || "")}</b> · potencial ${Math.round(f.pot * 100)}%${f.raro ? " " + SELO_RARA : ""}
      <small>nº ${esc(f.id)} · ${esc(f.motivo)}</small>${f.x != null ? ` <button class="btn-papel mini" onclick="event.stopPropagation();verNoMapa({x:${f.x},y:${f.y},txt:'nº ${esc(f.id)}'})">ver no mapa</button>` : ""}</li>`).join("")}</ul></div>`;
}
function ctrlEspecie(e, aqui) {
  const sit = CTRL_SIT[e.situacao] || CTRL_SIT.normal, aberta = ctrlAberta === e.tag, frase = ctrlFrase(e);
  const cx = (c, n, t) => `<div class="ct-n ${c}${n ? "" : " zero"}"><b>${fmt(n)}</b><span>${t}</span></div>`;
  const det = !aberta ? "" : `<div class="ct-det">
      ${ctrlLista("Devem ser abatidos", "deve", e.deve, e.situacao === "acima" ? "Os piores machos aparecem como ABATER na ficha; os outros são os que sobram." : "A ficha do animal marca estes como ABATER.")}
      ${ctrlLista("Podem ser abatidos", "pode", e.pode, e.situacao === "abaixo" ? "Só estes, e sem obrigação." : `Cota do ano: ${e.cota}. Já usados: ${e.feitos}. Os melhores para tirar vêm primeiro.`)}
      <div class="ct-lista preservar"><h4>Preservar (${e.preservar})</h4><ul>${e.motivos.map(m => `<li><b>${fmt(m.n)}</b> ${esc(m.texto)}</li>`).join("")}</ul>
      ${e.melhores.length ? `<p class="item-sub">Não atire nestes:</p><ul>${e.melhores.map(f => `<li><b>${f.sexo === 0 ? "♂" : "♀"} ${esc(f.classe || "")}</b> · potencial ${Math.round(f.pot * 100)}%${f.raro ? " " + SELO_RARA : ""} <small>nº ${esc(f.id)}</small></li>`).join("")}</ul>` : ""}</div>
      ${aqui ? "" : `<p class="item-sub ct-larga">A posição no mapa aparece quando você está nesta reserva.</p>`}</div>`;
  return `<section class="ct-esp${aberta ? " aberta" : ""}" onclick="if (!event.target.closest('.ct-det')) { ctrlAberta = ${aberta ? "null" : `'${esc(e.tag)}'`}; ctrlAssin = ''; renderControle(); }">
    <div class="ct-cab"><span class="ct-sil">${silhueta(e.grupo, e.tag)}</span>
      <div class="ct-nome"><b>${esc(e.nome)}</b><small>♂ ${e.machos} · ♀ ${e.femeas} · ${ctrlN(e.bandos, "bando", "bandos")}</small></div>
      <div class="ct-tot"><b>${fmt(e.total)}</b><small>${e.normal ? `normal: ${fmt(e.normal)}` : "contando"}</small></div>
      <div class="ct-sit"><span class="ct-chip ${sit[0]}">${sit[1]}</span>${ctrlLinha(e)}</div></div>
    <div class="ct-tres">${cx("deve", e.deve.length, "deve abater")}${cx("pode", e.pode.length, "pode abater")}${cx("preservar", e.preservar, "preservar")}</div>
    ${frase ? `<p class="ct-frase">${esc(frase)}</p>` : ""}${det}<span class="ct-mais">${aberta ? "fechar" : "ver os animais"}</span></section>`;
}
async function renderControle() {
  const p = $("painel-manejo");
  let d;
  try { d = await (await fetch("/api/controle" + (ctrlReserva ? "?reserva=" + encodeURIComponent(ctrlReserva) : ""))).json(); } catch { return; }
  if (manejoVista !== "controle") return;
  const assin = JSON.stringify([d, ctrlAberta]);
  if (assin === ctrlAssin && p.innerHTML) return;
  ctrlAssin = assin; ctrlReserva = d.reserva;
  const rolagem = p.scrollTop;
  const mapas = (d.reservas || []).map(r => `<button class="${r.id === d.reserva ? "ativo" : ""}" onclick="ctrlReserva='${esc(r.id)}';ctrlAberta=null;ctrlAssin='';renderControle()">${esc(r.nome)} (${fmt(r.total)})</button>`).join("");
  const cab = `<h2>Manejo</h2>${manejoVistasHtml()}<div class="cac-abas cz-mapas">${mapas}</div>`;
  if (!d.ok) { p.innerHTML = `${cab}<p class="vazio">${esc(d.erro || "Sem dados.")}</p>`; return; }
  const t = d.totais, fim = d.ano.fim != null ? diaR(d.ano.fim, d.reserva) : null;
  p.innerHTML = `${cab}
    <div class="ct-topo"><div class="ct-n"><b>${fmt(t.vivos)}</b><span>animais vivos</span></div><div class="ct-n deve"><b>${fmt(t.deve)}</b><span>devem ser abatidos</span></div>
      <div class="ct-n pode"><b>${fmt(t.pode)}</b><span>podem ser abatidos</span></div><div class="ct-n preservar"><b>${fmt(t.preservar)}</b><span>preservar</span></div></div>
    <p class="item-sub">Você abateu ${ctrlN(t.abatidos_ano, "animal", "animais")} destas espécies no ano de manejo ${d.ano.numero}${fim != null ? `, que vai até o dia ${fim}` : ""}. Contagem do último save do jogo.</p>
    <div class="ct-grade">${d.especies.map(e => ctrlEspecie(e, d.aqui)).join("")}</div>
    ${d.miudos.length ? `<h3>Caça pequena</h3><p class="item-sub">O jogo não guarda quantos há. A conta usa os que você viu no binóculo neste ano.</p><div class="ct-miudos">${d.miudos.map(m => `<div><span class="ct-sil">${silhueta(m.grupo, m.tag)}</span><b>${esc(m.nome)}</b><small>vistos ${m.contados} · pode abater ${Math.max(0, m.cota - m.feitos)} · abatidos ${m.feitos}</small></div>`).join("")}</div>` : ""}
    <details class="ct-regras"><summary>Como o app decide</summary><ul>
      <li><b>Normal</b> é o meio das contagens de cada espécie desde que o app acompanha o mapa. Até 10% para mais ou para menos está normal.</li>
      <li><b>Deve</b>: o pior macho adulto de cada bando e, com a espécie acima do normal, os que sobram.</li>
      <li><b>Pode</b>: 15% dos machos adultos e 5% das fêmeas adultas por ano de manejo, menos o que você já abateu.</li>
      <li><b>Preservar</b>: os melhores machos, os jovens, as pelagens raras e as fêmeas quando são poucas.</li>
      <li><b>Multas</b> do fiscal: $300 pelo melhor macho do bando. Acima da cota do ano, $1.000, depois $2.000 e $3.000 do terceiro animal em diante. O animal que um contrato aceito pede não paga a multa da cota.</li>
      <li> O jogo repõe animais na virada do ano dos bichos, e a conta se refaz a cada save.</li></ul></details>`;
  p.scrollTop = rolagem;
}
