// 09/12 (usuário, listas A, B e C): Recordes e armas, Diário da caçada, Placar com o amigo (com aceite), desafios,
// Casarão (sugestão) e a ficha de cada cão. Os dados vêm de /api/progresso (tudo local) e /api/placar, /api/desafios (nuvem).
let progDados = null;
const PROG_MED = { bronze: "🥉", prata: "🥈", ouro: "🥇", platina: "🏅" };

async function carregarProgresso() {
  try { progDados = await (await fetch("/api/progresso")).json(); } catch { progDados = null; }
  return progDados;
}
const progNum = (v, casas = 1) => v == null ? "–" : String(Math.round(v * 10 ** casas) / 10 ** casas).replace(".", ",");

// 09/12 17h09 (usuário: separar por reserva): seletor Todas · Colorado · Texas no placar e nos recordes
let recRes = "", placarRes = "", placarDados = null;
const seletorReserva = (lista, atual, fn) => lista.length < 2 ? "" : `<div class="segmentos sel-reserva">${["", ...lista].map(r =>
  `<button class="${r === atual ? "ativo" : ""}" onclick="${fn}('${esc(r)}')">${r ? esc(nomeMapa(r)) : "Todas"}</button>`).join("")}</div>`;
function recFiltro(r) { recRes = r; renderRecordesTabela(); }
function renderRecordesTabela() {
  const el = $("rec-tabela");
  if (!el || !progDados) return;
  const todos = progDados.recordes || [];
  const reservas = [...new Set(todos.map(r => r.reserva).filter(Boolean))].sort();
  const rec = todos.filter(r => !recRes || r.reserva === recRes);
  const quandoRec = (ts, save) => save ? "antes do app" : ts ? quando(ts) : "";
  el.innerHTML = seletorReserva(reservas, recRes, "recFiltro") + (rec.length ? `<div class="fichas">${rec.map(r => `<div class="ficha-l com-extra ${esc(r.medalha || "")}">
        ${silCel(r.tag, r.grupo)}
        <div class="fl-txt"><b>${esc(r.especie)}</b><small>${[!recRes && r.reserva ? nomeMapa(r.reserva) : "", `${fmt(r.abates)} abate${r.abates === 1 ? "" : "s"}`].filter(Boolean).map(esc).join(" · ")}</small></div>
        <div class="fl-num">${r.pontos != null ? `<strong>${progNum(r.pontos)} <small>pts</small></strong>${medSelo(r.medalha)}` : `<strong>–</strong>`}</div>
        <div class="fl-extra">${r.pontos != null ? `<span>Troféu: <b>${esc(quandoRec(r.pontos_ts, r.pontos_save))}</b></span>` : ""}
          ${r.peso != null ? `<span>Maior peso: <b>${progNum(r.peso)} kg</b> ${esc(quandoRec(r.peso_ts, r.peso_save))}</span>` : ""}
          ${r.platina_ts || r.platina ? `<span>1ª platina: <b>${r.platina_ts ? quando(r.platina_ts) : "antes do app"}</b></span>` : ""}</div></div>`).join("")}</div>`
        : `<p class="vazio">Os seus recordes aparecem aqui depois dos primeiros abates.</p>`);
}

// 13/12 12h08 (ideia 3): recordes de tiro, dos tiros que o jogo guarda no save
function recordesTiroHtml(r) {
  if (!r) return "";
  const quandoR = x => x.antes_do_app ? "antes do app" : x.dia != null ? "dia " + diaR(x.dia, x.reserva) : x.ts ? quando(x.ts) : "";
  const card = (tit, x, valor, extra) => !x ? "" : `<div class="ficha-l com-extra">${silCel(x.tag, x.grupo)}
      <div class="fl-txt"><b>${tit}</b><small>${[x.especie, x.reserva ? nomeMapa(x.reserva) : ""].filter(Boolean).map(esc).join(" · ")}</small></div>
      <div class="fl-num"><strong>${valor}</strong></div>
      <div class="fl-extra">${extra ? `<span>${extra}</span>` : ""}<span>Quando: <b>${esc(quandoR(x))}</b></span></div></div>`;
  const m = v => `${fmt(Math.round(v))} <small>m</small>`;
  const html = [card("Tiro com mais energia", r.energia, `${fmt(r.energia && r.energia.valor)} <small>J</small>`, r.energia && r.energia.dist != null ? `a ${fmt(Math.round(r.energia.dist))} m` : ""),
    card("Bala que atravessou mais longe", r.atravessou, r.atravessou ? m(r.atravessou.valor) : "", r.atravessou && r.atravessou.energia ? `chegou com ${fmt(r.atravessou.energia)} J` : ""),
    card("Abate limpo mais longe", r.limpo, r.limpo ? m(r.limpo.valor) : "", "um tiro só, em órgão vital"),
    card("Bicho que mais correu depois do tiro", r.correu, r.correu ? m(r.correu.valor) : "", r.correu && r.correu.tiros > 1 ? `levou ${r.correu.tiros} tiros` : "")].join("");
  return html ? `<section class="cac-bloco largo"><h3>Recordes de tiro</h3><div class="fichas">${html}</div>
    <p class="item-sub">Dos tiros que o jogo guarda de cada abate (inclusive os de antes do app). "Correu" só vale para abates registrados pelo app.</p></section>` : "";
}

// ---- aba Recordes: recordes por espécie, estatísticas por arma e caçadas limpas
async function renderRecordesAba() {
  const el = $("cac-rec");
  if (!el) return;
  el.innerHTML = `<p class="item-sub">Carregando…</p>`;
  const d = await carregarProgresso();
  if (!d) { el.innerHTML = `<p class="vazio">O app não respondeu.</p>`; return; }
  const seq = d.etica_seq || {};
  const armas = d.armas || [];
  el.innerHTML = `
    <section class="cac-bloco largo"><h3>Recordes pessoais</h3><div id="rec-tabela"></div>
      <p class="item-sub">Quando você bate um recorde, o app avisa só em texto (sem card no jogo e sem voz). Entram também os abates de antes do app que estão no save do jogo ("antes do app": o save não guarda a data).</p></section>
    ${recordesTiroHtml(d.recordes_tiro)}
    <section class="cac-bloco largo"><h3>Estatísticas por arma</h3>
      ${armas.length ? `<div class="tabela-rola"><table class="tabela"><thead><tr><th>Arma</th><th class="nr">Abates</th><th class="nr">Distância média</th><th class="nr">Mais longo</th><th class="nr">Um tiro só</th><th class="nr">Órgão vital</th><th class="nr">Espécies</th><th class="nr" title="Balas gastas por animal abatido, desde que o app começou a contar (pela munição da mochila)">Balas por abate</th></tr></thead><tbody>
        ${armas.map(a => `<tr${a.confianca ? ` class="arma-confianca"` : ""}><td><b>${esc(a.arma)}</b>${a.confianca ? ` <span class="selo-confianca" title="Pelo menos 5 abates e a que mais acerta órgão vital">arma de confiança</span>` : ""}</td>
          <td class="nr">${fmt(a.abates)}</td><td class="nr">${a.dist_media != null ? a.dist_media + " m" : "–"}</td><td class="nr">${a.dist_max != null ? a.dist_max + " m" : "–"}</td>
          <td class="nr">${a.um_tiro_pct}%</td><td class="nr">${a.vital_pct != null ? a.vital_pct + "%" : "–"}</td><td class="nr">${fmt(a.especies)}</td><td class="nr" title="${a.disparos ? `${a.disparos} balas desde ${new Date(a.disparos_desde * 1000).toLocaleDateString("pt-BR")}` : "Ainda sem contagem"}">${a.balas_por_abate != null ? num1(a.balas_por_abate) : "–"}</td></tr>`).join("")}</tbody></table></div>`
        : `<p class="vazio">Sem abates ainda.</p>`}</section>
    <section class="cac-bloco largo"><h3>Ética da caçada</h3>
      <p>Caçadas limpas seguidas: <b>${fmt(seq.atual || 0)}</b> · melhor sequência: <b>${fmt(seq.melhor || 0)}</b></p>
      <p class="item-sub">Cada caçada com abate ganha uma nota de 0 a 100 quando a sessão termina. Descontos: tiro a mais (−5 cada, até −15), fora de órgão vital (−10), bicho que demorou mais de 30 s para morrer (−5), calibre fora do indicado (−10), sem licença (−15), multa do fiscal (−20) e animal ferido que fugiu (−15). Limpa = 90 ou mais. As notas ficam no Diário.</p></section>`;
  renderRecordesTabela();
}

// ---- aba Diário: um relato por caçada
async function renderDiarioAba() {
  const el = $("cac-diario");
  if (!el) return;
  el.innerHTML = `<p class="item-sub">Carregando…</p>`;
  const d = await carregarProgresso();
  const lst = (d && d.diario) || [];
  el.innerHTML = `<section class="cac-bloco largo"><h3>Diário da caçada</h3>
    ${lst.length ? lst.map(x => `<div class="diario-item"><div class="diario-topo"><b>${new Date((x.ts || 0) * 1000).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}</b>
        ${x.reserva ? `<span>${esc(nomeMapa(x.reserva))}</span>` : ""}
        ${x.nota != null ? `<span class="nota-etica ${x.limpa ? "limpa" : ""}" title="Nota de ética da caçada">${x.limpa ? "limpa · " : ""}${x.nota}</span>` : ""}</div>
        <p>${esc(x.texto)}</p></div>`).join("")
      : `<p class="vazio">Ao terminar cada caçada (10 minutos sem jogo ou fora da reserva), o app escreve aqui um relato curto do que aconteceu.</p>`}</section>`;
}

// ---- aba Placar: aceite, liga do mês, ranking geral e desafios
const PLACAR_TERMO = `O placar fica num servidor na internet que só este app usa. Ao entrar, vão para lá:
  <b>o apelido que você escolher</b> e <b>os números do placar</b>: pontos da liga, abates, platinas, ouros, veteranos,
  abates limpos, quantos abates foram no modo raiz, espécies, maior troféu, tiro mais longo, média da nota de ética e a sua melhor sequência de caçadas limpas,
  além das suas marcas nos desafios.<br>
  <b>Não vai:</b> o seu nome da Steam (a não ser que você o use como apelido), onde você está no mapa, o seu save, nem nada do seu PC.<br>
  Qualquer pessoa que tenha o app e tenha entrado no placar vê esses números. Você pode sair quando quiser: sair apaga os seus dados do servidor.`;

async function renderPlacarAba() {
  const el = $("cac-placar");
  if (!el) return;
  el.innerHTML = `<p class="item-sub">Carregando…</p>`;
  let p;
  try { p = await (await fetch("/api/placar")).json(); } catch { p = { ok: false, erro: "O app não respondeu." }; }
  if (!p.ativo) {
    el.innerHTML = `<section class="cac-bloco largo placar-aceite"><h3>Placar com os amigos</h3>
      <p>Liga do mês (zera todo mês) e ranking geral (desde sempre) entre quem usa o app, mais desafios que vocês mesmos lançam.</p>
      <p class="item-sub">${PLACAR_TERMO}</p>
      <label class="placar-campo">Apelido no placar <input id="placar-apelido" maxlength="24" value="${esc(p.apelido_sugerido || "")}" placeholder="2 a 24 letras"></label>
      <label class="opcao-hud"><input type="checkbox" id="placar-aceito"><span>Li o que vai para o servidor e aceito participar do placar</span></label>
      <button class="btn-papel verde" onclick="placarAceitar()">Entrar no placar</button></section>`;
    return;
  }
  const maiorHtml = m => m ? `<span class="rel-maior">${silCel(m.tag, null)}<span>${esc(m.especie)} <small>· ${progNum(m.pontos)} pts</small></span></span>` : "–";
  const linha = (x, i, mes) => `<tr class="${x.eu ? "placar-eu" : ""} ${i < 3 ? "p" + (i + 1) : ""}"><td class="pos">${i + 1}</td><td><b>${esc(x.apelido)}</b>${x.eu ? " <small>(você)</small>" : ""}</td>
      <td class="nr"><strong>${fmt(x.pontos || 0)}</strong></td><td class="nr">${fmt(x.platinas || 0)}</td><td class="nr">${fmt(x.ouros || 0)}</td><td class="nr">${fmt(x.abates || 0)}</td>
      <td class="nr" title="Abates no modo raiz (sem as ajudas do app) · pontos feitos no modo raiz">${fmt(x.raiz || 0)} <small>· ${fmt(x.pontos_raiz || 0)} pts</small></td>
      <td>${maiorHtml(x.maior)}</td><td class="nr">${x.tiro_max ? x.tiro_max + " m" : "–"}</td>
      ${mes ? "" : `<td class="nr">${x.etica_media != null ? x.etica_media : "–"}</td>`}</tr>`;
  const tabela = (lst, mes) => lst.length ? `<div class="tabela-rola"><table class="relatorio"><thead><tr><th>#</th><th>Caçador</th><th class="nr">Pontos</th><th class="nr" title="Platinas">Platina</th><th class="nr" title="Ouros">Ouro</th><th class="nr">Abates</th><th class="nr" title="Abates feitos no modo raiz (modo imersão ligado: sem bichos no mapa e sem Espreita)">Raiz</th><th>Maior troféu</th><th class="nr">Tiro mais longo</th>${mes ? "" : `<th class="nr">Ética</th>`}</tr></thead>
      <tbody>${lst.map((x, i) => linha(x, i, mes)).join("")}</tbody></table></div>` : `<p class="vazio">Ninguém pontuou ainda.</p>`;
  const [ano, mm] = (p.mes || "").split("-");
  const nomeMes = ano ? new Date(+ano, +mm - 1, 1).toLocaleDateString("pt-BR", { month: "long", year: "numeric" }) : "";
  placarDados = { p, tabela, nomeMes };
  if (placarRes && !(p.reservas || []).includes(placarRes)) placarRes = "";
  el.innerHTML = (p.ok === false ? `<p class="vazio">${esc(p.erro || "")}</p>` : "") + `
    <div id="placar-tabelas" class="placar-tabelas"></div>
    <section class="cac-bloco largo">
      <p class="item-sub">Pontos: bronze 1, prata 2, ouro 4, platina 8 por troféu; +1 por abate limpo (um tiro em órgão vital); −3 por multa do fiscal.
      Raiz: abates feitos no modo raiz (Ajustes › No jogo › Modo raiz: sem os bichos no mapa e sem Espreita) e os pontos deles; o resto foi com as ajudas do app.
      O ranking geral conta também os abates de antes do app que estão no save de cada um (sem data, arma e distância: ficam fora da liga do mês e do tiro mais longo).
      ${fmt(p.jogadores || 0)} ${p.jogadores === 1 ? "caçador" : "caçadores"} no placar. Os números de cada um sobem sozinhos alguns minutos depois de um abate.</p></section>
    <section class="cac-bloco largo"><h3>Desafios</h3><div id="desafios-lista"><p class="item-sub">Carregando…</p></div>
      <h4>Lançar um desafio</h4><div id="desafio-form"></div></section>
    <section class="cac-bloco largo"><p>Você aparece como <b>${esc(p.apelido || "")}</b>.
      <button class="btn-papel" onclick="placarSair()">Sair do placar (apaga os meus dados do servidor)</button></p></section>`;
  renderPlacarTabelas();
  renderDesafios();
  renderDesafioForm();
}

function placarFiltro(r) { placarRes = r; renderPlacarTabelas(); }
function renderPlacarTabelas() {
  const el = $("placar-tabelas");
  if (!el || !placarDados) return;
  const { p, tabela, nomeMes } = placarDados;
  const fonte = placarRes ? ((p.por_reserva || {})[placarRes] || {}) : p;
  const onde = placarRes ? ` · ${esc(nomeMapa(placarRes))}` : "";
  el.innerHTML = `<div class="cac-bloco largo">${seletorReserva(p.reservas || [], placarRes, "placarFiltro")}</div>
    <section class="cac-bloco largo"><h3>Liga do mês <small class="item-sub">· ${esc(nomeMes)}${onde}</small></h3>${tabela(fonte.liga || [], true)}</section>
    <section class="cac-bloco largo"><h3>Ranking geral <small class="item-sub">· desde sempre, não zera${onde}</small></h3>${tabela(fonte.geral || [], false)}</section>`;
}

async function placarAceitar() {
  const ap = ($("placar-apelido") || {}).value || "";
  const ok = ($("placar-aceito") || {}).checked;
  if (!ok) return moAviso("Marque que leu e aceita para entrar no placar.", "erro");
  const r = await post("/api/placar_aceitar", { apelido: ap, aceito: true }).catch(() => ({ ok: false, erro: "Sem resposta do app." }));
  if (!r.ok) return moAviso(r.erro || "Não deu certo.", "erro");
  moAviso("Você entrou no placar. Os seus números chegam lá em alguns segundos.", "ok");
  setTimeout(renderPlacarAba, 4000);
  renderPlacarAba();
}
async function placarSair() {
  if (!await perguntar("Sair do placar?\n\nO seu apelido, os seus números, as suas marcas e os desafios que você lançou são apagados do servidor. Dá para entrar de novo depois.", "Sair e apagar")) return;
  const r = await post("/api/placar_sair").catch(() => ({ ok: false, erro: "Sem resposta do app." }));
  if (!r.ok) return moAviso(r.erro || "Não deu certo.", "erro");
  moAviso("Pronto: os seus dados saíram do placar.", "ok");
  renderPlacarAba();
}

async function renderDesafios() {
  const el = $("desafios-lista");
  if (!el) return;
  let r;
  try { r = await (await fetch("/api/desafios")).json(); } catch { r = { ok: false, erro: "O app não respondeu.", lista: [] }; }
  const lst = r.lista || [];
  const unidade = m => m === "pontos" ? " pts" : m === "peso" ? " kg" : " m";
  el.innerHTML = (r.ok === false ? `<p class="vazio">${esc(r.erro || "")}</p>` : "") + (lst.length ? lst.map(d => {
    const rg = d.regra || {};
    const fim = new Date(d.fim);
    const ents = d.entradas || [];
    return `<div class="desafio ${d.aberto ? "" : "encerrado"}"><div class="desafio-topo">${rg.especie ? silCel(rg.especie, null) : ""}<b>${esc(d.titulo)}</b>
        <span>${d.aberto ? `até ${fim.toLocaleDateString("pt-BR")} ${fim.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}` : "encerrado"}</span>
        <small>lançado por ${esc(d.criador_apelido || "?")}</small>
        ${d.meu && d.aberto ? `<button class="btn-papel" onclick="desafioApagar('${esc(d.id)}')">Cancelar</button>` : ""}</div>
      <small class="item-sub">Vale ${esc(d.metrica_nome || rg.metrica)}${rg.sexo ? `, só ${esc(rg.sexo)}` : ""}${rg.reserva_nome ? `, só no ${esc(rg.reserva_nome)}` : ""}; abate depois do início, com licença, calibre indicado pelo jogo e sem multa do fiscal.</small>
      ${ents.length ? `<ol class="desafio-rank">${ents.map(e => `<li class="${e.eu ? "placar-eu" : ""}"><b>${esc(e.apelido)}</b> · ${progNum(e.valor)}${unidade(rg.metrica)}${(e.detalhe || {}).medalha ? " " + imgMedalha(e.detalhe.medalha, PROG_MED[e.detalhe.medalha] || "") : ""} <small>${(e.detalhe || {}).raiz ? "modo raiz" : "com as ajudas do app"}</small></li>`).join("")}</ol>`
        : `<p class="item-sub">Ninguém marcou ainda.</p>`}
      ${d.minha ? `<small>A sua melhor marca: ${progNum(d.minha.valor)}${unidade(rg.metrica)} (${quando(d.minha.ts)}${d.minha.raiz ? ", modo raiz" : ""}).</small>` : ""}</div>`;
  }).join("") : `<p class="vazio">Nenhum desafio aberto. Lance o primeiro aqui embaixo.</p>`);
}

async function renderDesafioForm() {
  const el = $("desafio-form");
  if (!el) return;
  const d = progDados || await carregarProgresso();
  const esps = (d && d.especies_desafio) || [];
  if (!esps.length) { el.innerHTML = `<p class="vazio">O app ainda não tem a lista de espécies do jogo (Ajustes › Ajuda › Ler os dados de novo, dentro de uma reserva).</p>`; return; }
  el.innerHTML = `<div class="desafio-form">
      <label>Espécie <select id="des-esp" onchange="desafioReservas()">${esps.map(e => `<option value="${esc(e.tag)}">${esc(e.nome)}</option>`).join("")}</select></label>
      <label>Reserva <select id="des-res"></select></label>
      <label>Vale <select id="des-met">${Object.entries(d.metricas || {}).map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join("")}</select></label>
      <label>Sexo <select id="des-sexo"><option value="">qualquer</option><option value="macho">macho</option><option value="fêmea">fêmea</option></select></label>
      <label>Prazo <select id="des-dias">${[1, 2, 3, 5, 7, 10, 14].map(n => `<option value="${n}"${n === 7 ? " selected" : ""}>${n} ${n === 1 ? "dia" : "dias"}</option>`).join("")}</select></label>
      <button class="btn-papel verde" onclick="desafioCriar()">Lançar desafio</button></div>
    <p class="item-sub">As regras são as do jogo: vale só o abate feito depois que o desafio começa, com a licença da espécie, o calibre indicado pelo jogo e sem multa do fiscal. Cada app manda sozinho a melhor marca do seu dono. Até 3 desafios abertos por pessoa.</p>`;
  desafioReservas();
}
function desafioReservas() {
  const esp = ($("des-esp") || {}).value;
  const e = ((progDados || {}).especies_desafio || []).find(x => x.tag === esp) || {};
  const sel = $("des-res");
  if (sel) sel.innerHTML = `<option value="">qualquer reserva</option>` + (e.reservas || []).map(r => `<option value="${esc(r)}">${esc(nomeMapa(r))}</option>`).join("");
}
async function desafioCriar() {
  const corpo = { especie: $("des-esp").value, reserva: $("des-res").value || null, metrica: $("des-met").value,
                  sexo: $("des-sexo").value || null, dias: +$("des-dias").value };
  const r = await post("/api/desafio_criar", corpo).catch(() => ({ ok: false, erro: "Sem resposta do app." }));
  if (!r.ok) return moAviso(r.erro || "Não deu certo.", "erro");
  moAviso(`Desafio lançado: ${r.titulo}.`, "ok");
  renderDesafios();
}
async function desafioApagar(id) {
  if (!await perguntar("Cancelar este desafio? As marcas de todos saem junto.", "Cancelar desafio")) return;
  const r = await post("/api/desafio_apagar", { id }).catch(() => ({ ok: false }));
  if (!r.ok) return moAviso(r.erro || "Não deu certo.", "erro");
  renderDesafios();
}

// ---- Troféus › Casarão (só sugestão)
async function renderCasarao() {
  const el = $("cac-casarao");
  if (!el) return;
  const d = await carregarProgresso();
  const c = (d && d.casarao) || {};
  if (!c.save_lido) { el.innerHTML = `<p class="vazio">Abra o jogo uma vez com o app aberto para ele ler o casarão do save.</p>`; return; }
  const item = x => `<div class="ficha-l com-extra ${esc(x.medalha || "")}">${silCel(x.tag, x.grupo)}
      <div class="fl-txt"><b>${esc(x.especie)}</b><small>${[x.sexo, x.classe, x.ts ? quando(x.ts) : "antes do app", x.reserva ? nomeMapa(x.reserva) : ""].filter(Boolean).map(esc).join(" · ")}</small></div>
      <div class="fl-num">${x.pontos != null ? `<strong>${progNum(x.pontos)} <small>pts</small></strong>${medSelo(x.medalha)}` : ""}</div>
      ${(x.motivos || []).length ? `<div class="fl-extra cas-motivos">${x.motivos.map(m => `<span>${esc(m)}</span>`).join("")}</div>` : ""}</div>`;
  const grade = l => `<div class="fichas">${l.map(item).join("")}</div>`;
  el.innerHTML = `
    <h4>Merecem um lugar</h4>${(c.sugestoes || []).length ? grade(c.sugestoes) : `<p class="item-sub">Nenhum troféu de destaque fora dos estandes.</p>`}
    ${(c.trocas || []).length ? `<h4>Trocas sugeridas</h4>${c.trocas.map(t => `<div class="cas-item">No estande está um ${esc(t.especie.toLowerCase())} ${t.exposto.pontos != null ? `de ${progNum(t.exposto.pontos)} pts` : "sem pontuação registrada"}; o seu maior tem ${progNum(t.melhor.pontos)} pts (${t.melhor.ts ? quando(t.melhor.ts) : "antes do app"}).</div>`).join("")}` : ""}
    <h4>No casarão agora</h4>${(c.expostos || []).length ? grade(c.expostos) : `<p class="item-sub">Nenhum troféu nos estandes (pelo último save lido).</p>`}
    <p class="item-sub">Só sugestão: o app não mexe no casarão. Só dá para expor o que foi para a taxidermia (botão Taxidermia na tela do abate); os vendidos não aparecem aqui.</p>`;
}

// ---- Cães › ficha de cada cão
async function renderFichasCaes() {
  const el = $("cac-fichas");
  if (!el) return;
  const d = await carregarProgresso();
  const lst = (d && d.caes) || [];
  if (!lst.length) { el.innerHTML = ""; return; }
  const NOMES = { buscas: "Buscas", acuados: "Acuados", rastreios: "Rastreios", procuras: "Procuras", tocadas: "Caças tocadas", levantadas: "Caças levantadas", abates: "Abates junto" };
  el.innerHTML = `<h3>Ficha de cada cão</h3><div class="fichas-caes">${lst.map(c => `<div class="ficha-cao${c.agora ? " agora" : ""}">
      <div class="ficha-cao-topo"><b>${esc(c.nome)}</b>${c.agora ? ` <small>com você agora</small>` : ""}</div>
      <div class="ficha-cao-nums">${Object.entries(c.contadores || {}).filter(([k, v]) => v || k === "abates").map(([k, v]) => `<span><b>${fmt(v)}</b>${esc(NOMES[k] || k)}</span>`).join("")}</div>
      ${(c.especies || []).length ? `<small class="item-sub">Mais abatidos com ele: ${c.especies.map(([e, n]) => `${esc(e)} (${n})`).join(", ")}</small>` : ""}
      ${(c.conquistas || []).length ? `<div class="ficha-cao-conq">${c.conquistas.map(q => `<span class="${q.feita ? "feita" : "falta"}" title="${q.feita ? "Conquistada" : `Falta${q.falta === 1 ? "" : "m"} ${q.falta}`}">${q.feita ? "✓ " : ""}${esc(q.nome)}</span>`).join("")}</div>` : ""}
    </div>`).join("")}</div>
    <p class="item-sub">O app conta quando o cão começa cada trabalho (buscar, acuar, rastrear, procurar, tocar ou levantar a caça) desde 09/12; os abates com ele junto contam desde o começo.</p>`;
}
