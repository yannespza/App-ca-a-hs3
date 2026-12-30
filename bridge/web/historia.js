// 17/12 (usuário: modo história "A Linhagem"): aba História. Dados: GET /api/historia; ações: POST /api/historia.
// Painéis: Missão, Capítulos, Cards, Caderno, Agentes, Tabelas e Medalhas. Antes de iniciar: a capa com o botão INICIAR.
// 17/12 15h (usuário: "ao fim de cada capítulo, gerar um card que fica guardado no app com um resumo do capítulo... com a
// silhueta do animal mais em evidência"): aba Cards (hiCards) e a imagem para salvar (hiCardImagem).
// No lugar da missão podem aparecer uma decisão (fim de capítulo) ou o final da história.
// 17/12 13h08: e antes delas as telas de texto, na ordem da história: prólogo, fim de capítulo e abertura do capítulo.
// O que ainda não aconteceu na história não vem do app (capítulo fechado, página que falta, decisão futura): aqui só se desenha.
let hiLer = null;            // tela de texto aberta para reler, pela aba Capítulos ({chave, ...})
let hiAba = "missao", hiDados = null, hiAssin = "", hiConfirma = false, hiMsg = "", hiEspaco = null, hiMapa = null, hiCirculoMapa = null, hiRecomecar = false;

const hiAg = (k, nome, icone) => (k === "earl" ? `<img class="hi-earl" src="/img/npc_earl.png" alt="">` : imgTag(icone)) + ` ${esc(nome)}`;
const hiMed = (cor, texto = true) => `<span class="hi-med">${imgMedalha(cor, "", "Hunt")}${texto ? " " + cor.charAt(0).toUpperCase() + cor.slice(1) : ""}</span>`;
const hiEsp = (tag, grupo, nome, sub) => `<span class="esp">${silCel(tag, grupo)}<span><b>${esc(nome || "")}</b>${sub ? `<small>${esc(sub)}</small>` : ""}</span></span>`;
const hiM = v => v == null || v === "" ? "–" : `${Math.round(v)} m`;
const hiKg = v => !v ? "–" : `${Number(v).toFixed(1).replace(".", ",")} kg`;
const hiHora = h => typeof h !== "number" ? "" : `${Math.floor(h)}h${String(Math.floor((h % 1) * 60)).padStart(2, "0")}`;
const hiFalta = f => f == null ? "" : f === 0 ? "na hora certa" : `falta ${Math.floor(f)}h${String(Math.round((f % 1) * 60) % 60).padStart(2, "0")}`;
const hiDin = v => "$" + Number(v || 0).toLocaleString("pt-BR");

async function renderHistoria(forcar) {
  const el = $("painel-historia");
  if (!el) return;
  let t = "";
  try { t = await (await fetch("/api/historia")).text(); } catch { return; }
  let novo;
  try { novo = JSON.parse(t); } catch { return; }
  // a hora do jogo anda o tempo todo: fica fora da comparação e é trocada no lugar (redesenhar tudo refaz o mini-mapa)
  const agora = novo.missao ? { hora: novo.missao.hora, falta_h: novo.missao.falta_h } : null;
  const assin = JSON.stringify(novo, (k, v) => k === "hora" || k === "falta_h" || k === "creditos" && typeof v !== "object" ? undefined : v)
    + "|" + hiAba + hiConfirma + hiMsg + JSON.stringify(hiEspaco) + hiRecomecar + (hiLer ? hiLer.chave : "") + hiDiarioCap;
  hiDados = novo;
  hiNarra = !!novo.narracao;
  if (!forcar && assin === hiAssin && el.innerHTML) {
    const h = $("hi-agora");
    if (h && agora && typeof agora.hora === "number") h.textContent = hiHora(agora.hora) + (agora.falta_h != null ? " · " + hiFalta(agora.falta_h) : "");
    return;
  }
  hiAssin = assin;
  const d = hiDados, rolagem = el.scrollTop;
  hiMapa = null;
  if (!d.iniciada) { el.innerHTML = hiCapa(d); return; }
  const nomeTela = { prologo: "Prólogo", abertura: "Abertura", fechamento: "Fim do capítulo", descoberta: "Missão cumprida" };
  const abas = [["missao", d.tela ? nomeTela[d.tela.tipo] : d.final ? "Final" : d.decisao ? "Decisão" : "Missão"], ["capitulos", "Capítulos"], ["cards", "Cards"], ["caderno", "Caderno"], ["agentes", "Agentes"], ["tabelas", "Tabelas"], ["medalhas", "Medalhas"]];
  el.innerHTML = `<header class="pag-topo hi-top"><div><h2>${esc(d.titulo)}</h2><p>Capítulo ${d.capitulo} de ${d.capitulos_total} · ${d.feitas} de ${d.total} missões${d.pausada ? " · <b>pausada</b>" : ""}</p></div>
      <div class="hi-prog" title="${d.feitas} de ${d.total} missões"><i style="width:${Math.round(d.feitas / d.total * 100)}%"></i></div></header>
    <div class="cac-abas" role="tablist">${abas.map(([k, n]) => `<button class="${hiAba === k ? "ativo" : ""}" onclick="hiTrocar('${k}')">${n}</button>`).join("")}</div>
    ${({ missao: hiMissao, capitulos: hiCapitulos, cards: hiCards, caderno: hiCaderno, agentes: hiAgentes, tabelas: hiTabelas, medalhas: hiMedalhas })[hiAba](d)}`;
  el.scrollTop = rolagem;
  if (hiAba === "missao" && !d.tela) hiDesenharMapa(d.missao);
}
function hiTrocar(a) { hiAba = a; hiMsg = ""; hiEspaco = null; hiRecomecar = false; hiLer = null; renderHistoria(true); }

// ------------------------------------------------------------ telas de texto: prólogo, abertura e fim de capítulo
function hiTela(t, reler) {
  const md = t.medalhas || {};
  const placar = t.tipo === "fechamento" ? `<div class="hi-placar hi-centro">${["ouro", "prata", "bronze"].map(k => `<div>${hiMed(k, false)}<b>${md[k] || 0}</b></div>`).join("")}</div>` : "";
  const pagina = t.pagina ? `<div class="hi-folha hi-folha-tela"><span class="hi-fn">${esc(t.pagina.titulo)}</span>${t.pagina.texto.map(x => `<p>${esc(x)}</p>`).join("")}</div>
      <p class="hi-nota hi-centro-txt">A página ficou guardada no Caderno.</p>` : "";
  const botao = reler ? `<button class="btn-papel" onclick="hiLer=null;renderHistoria(true)">Voltar aos capítulos</button>`
    : `<button class="btn-papel verde hi-ini" id="hi-lido" onclick="hiLido('${t.chave}')">${esc(t.botao)}</button>`;
  const ganho = t.tipo === "descoberta" ? `<p class="hi-ganho">${t.medalha ? hiMed(t.medalha) : ""}${t.creditos ? ` <span>· ${hiDin(t.creditos)}</span>` : ""}</p>` : "";
  return `<section class="cac-bloco hi-capa hi-leitura hi-${t.tipo}"><span class="hi-etq">${esc(t.tipo === "prologo" ? "Prólogo" : (t.tipo === "abertura" ? "Capítulo " + t.cap : t.sub))}</span>
      <div class="hi-capa-t">${esc(t.titulo)}</div>${t.tipo === "abertura" ? `<p class="hi-onde">${esc(t.sub)}</p>` : ""}
      ${t.tipo === "descoberta" ? `<p class="hi-onde">O que você descobriu</p>` : ""}
      ${hiOuvirBtn(t.chave)}
      <div class="hi-texto">${t.texto.map(x => `<p>${esc(x)}</p>`).join("")}</div>
      ${pagina}${placar}${ganho}
      ${hiMsg && !reler ? `<p class="hi-erro">${esc(hiMsg)}</p>` : ""}
      <div class="hi-bot hi-centro">${botao}</div></section>`;
}
// 21/12 17h: a voz do texto (narrador e personagens, pelo Gemini). O áudio vem do PC; na primeira vez leva alguns segundos.
let hiSom = null, hiSomChave = null, hiNarra = false;
function hiOuvirBtn(chave) {
  if (!hiNarra || !chave) return "";
  return `<p class="hi-ouvir"><button class="btn-papel" data-ouvir="${esc(chave)}" onclick="hiOuvir('${esc(chave)}', this)">${hiSomChave === chave ? "■ Parar" : "▶ Ouvir"}</button></p>`;
}
function hiCalar() {
  if (hiSom) { try { hiSom.pause(); } catch (e) { /* já parou */ } }
  hiSom = null; hiSomChave = null;
  document.querySelectorAll("[data-ouvir]").forEach(b => { b.textContent = "▶ Ouvir"; b.disabled = false; });
}
async function hiOuvir(chave, btn) {
  if (hiSomChave === chave) return hiCalar();
  hiCalar();
  btn.disabled = true; btn.textContent = "Preparando a voz…";
  try {
    const r = await fetch("/api/narracao?chave=" + encodeURIComponent(chave));
    if (!r.ok) { const j = await r.json().catch(() => ({})); throw new Error(j.erro || "A voz não ficou pronta."); }
    const som = new Audio(URL.createObjectURL(await r.blob()));
    const vol = hiDados && hiDados.volume_narracao;
    if (typeof vol === "number") som.volume = (vol / 100) ** 2;     // a mesma curva do som no jogo (o iPhone ignora: lá vale o botão do aparelho)
    hiSom = som; hiSomChave = chave;
    som.onended = () => { if (hiSom === som) hiCalar(); };
    await som.play();
    document.querySelectorAll(`[data-ouvir="${chave}"]`).forEach(b => { b.textContent = "■ Parar"; b.disabled = false; });
  } catch (e) {
    hiCalar();
    moAviso(e.message || "A voz não ficou pronta.", "erro");
  }
}

async function hiLido(chave) {
  hiCalar();
  const b = $("hi-lido");
  if (b) b.disabled = true;
  const r = await hiAcao({ acao: "lido", chave });
  if (r.ok) { const el = $("painel-historia"); if (el) el.scrollTop = 0; }
}

// ------------------------------------------------------------ capa (antes de iniciar)
function hiCapa(d) {
  const vistos = d.medalhas.finais.filter(f => f.tem).length;
  return `${d.reescrita ? `<section class="cac-bloco hi-livre hi-reescrita"><b>A história foi reescrita.</b> A jornada que você tinha começado era da versão antiga e voltou para a capa. Nada mudou no save do jogo, e o que o Earl ainda devia continua a ser pago.</section>` : ""}
    <section class="cac-bloco hi-capa"><div class="hi-capa-t">${esc(d.titulo)}</div><p>${esc(d.capa)}</p>
      <p class="hi-nota">${d.capitulos_total} capítulos · ${d.total} missões · Colorado e Texas${d.jornadas ? ` · você já viu ${vistos} de ${d.medalhas.finais.length} finais` : ""}</p>
      </section>
    ${hiConfirma ? "" : `<section class="cac-bloco hi-como"><h3>Como funciona o modo história</h3>
      <div class="hi-como-g">${(d.como_funciona || []).map(c => `<div><b>${esc(c.titulo)}</b><p>${esc(c.texto)}</p></div>`).join("")}</div>
      <div class="hi-bot hi-centro"><button class="btn-papel verde hi-ini" onclick="hiConfirma=true;hiMsg='';renderHistoria(true)">${d.jornadas ? "Começar de novo" : "Iniciar história"}</button></div></section>`}
    ${hiConfirma ? `<section class="cac-bloco hi-aviso"><h3>Antes de começar</h3>
      <p>Vou guardar uma <b>cópia de segurança</b> do seu save de hoje, com todos os animais. A história continua no seu save de sempre, com tudo o que você já tem.</p>
      <p class="hi-onde-comeca"><b>A história começa no Colorado.</b> ${hiOndeEstou(d)}</p>
      <p class="hi-nota">Se um dia quiser voltar a este ponto: Ajustes › Carreira › História: voltar para a cópia, no PC e com o jogo fechado.</p>
      ${hiMsg ? `<p class="hi-erro">${esc(hiMsg)}</p>` : ""}
      <div class="hi-bot"><button class="btn-papel verde" id="hi-comecar" onclick="hiIniciar()">Guardar cópia e começar</button><button class="btn-papel" onclick="hiConfirma=false;hiMsg='';renderHistoria(true)">Agora não</button></div></section>` : ""}`;
}
// 17/12 15h35 (usuário: "veja se tem algum aviso antes de iniciar a história sobre estar no colorado"): onde o caçador
// está agora, dito antes de começar. É aviso, não trava: a cópia do save pode ser feita de qualquer lugar.
function hiOndeEstou(d) {
  const j = d.jogo || {}, co = "Colorado_BlockOut";
  if (j.em_reserva && j.nivel === co) return "Você está no Colorado agora: é só começar.";
  if (j.em_reserva && j.nivel) return `Você está em ${esc(typeof NOME_RESERVA === "function" ? NOME_RESERVA(j.nivel) : "outra reserva")} agora. Pode começar daqui, mas a primeira missão só anda no Colorado: viaje para lá antes de sair para caçar.`;
  return "O app não vê você numa reserva agora (jogo fechado ou na Sede). Pode começar assim mesmo; a primeira missão só anda quando você entrar no Colorado.";
}
async function hiIniciar() {
  const b = $("hi-comecar");
  if (b) { b.disabled = true; b.textContent = "Guardando a cópia…"; }
  let r;
  try { r = await post("/api/historia", { acao: "iniciar" }); } catch { r = { ok: false, erro: "Sem resposta do app." }; }
  if (r.ok) { hiConfirma = false; hiMsg = ""; hiAba = "missao"; if (typeof moAviso === "function") moAviso("Cópia de segurança guardada. A história começou.", "ok"); }
  else hiMsg = r.erro || "Não deu para começar agora.";
  renderHistoria(true);
}
async function hiAcao(corpo) {
  let r;
  try { r = await post("/api/historia", corpo); } catch { r = { ok: false, erro: "Sem resposta do app." }; }
  hiMsg = r.ok ? (r.msg || "") : (r.erro || "Não deu certo.");
  renderHistoria(true);
  return r;
}

// ------------------------------------------------------------ decisão e final (no lugar da missão)
function hiDecisao(d) {
  const x = d.decisao;
  return `<section class="cac-bloco hi-capa hi-decisao"><span class="hi-etq">Capítulo ${x.cap} · decisão</span><div class="hi-capa-t">${esc(x.titulo)}</div>
      ${x.fecho ? `<p class="hi-fala">${esc(x.fecho)}</p>` : ""}<p>${esc(x.texto)}</p>
      ${hiMsg ? `<p class="hi-erro">${esc(hiMsg)}</p>` : ""}
      <div class="hi-bot hi-centro hi-opcoes"><button class="btn-papel verde" onclick="hiDecidir(${x.n},'A',this)">${esc(x.A)}</button><button class="btn-papel verde" onclick="hiDecidir(${x.n},'B',this)">${esc(x.B)}</button></div>
      <p class="hi-nota">Esta escolha muda a história e não tem volta nesta jornada. O capítulo seguinte só abre depois dela.</p></section>`;
}
let hiDecArmada = "";
function hiDecidir(n, op, botao) {
  // dois toques no mesmo botão: o primeiro arma, o segundo confirma (a escolha não tem volta)
  if (hiDecArmada !== n + op) {
    hiDecArmada = n + op;
    document.querySelectorAll(".hi-opcoes .btn-papel").forEach(b => { b.classList.remove("hi-armado"); if (b.dataset.txt) b.textContent = b.dataset.txt; });
    botao.dataset.txt = botao.textContent;
    botao.classList.add("hi-armado");
    botao.textContent = "Toque de novo para confirmar: " + botao.dataset.txt;
    return;
  }
  hiDecArmada = "";
  hiAcao({ acao: "decidir", n, opcao: op });
}
function hiFinal(d) {
  const f = d.final;
  return `<section class="cac-bloco hi-capa hi-final"><span class="hi-etq">Final ${f.n} de 4</span><div class="hi-capa-t">${esc(f.titulo)}</div>
      ${f.texto.map(t => `<p>${esc(t)}</p>`).join("")}
      <div class="hi-placar hi-centro"><div>${hiMed("ouro", false)}<b>${f.medalhas.ouro}</b></div><div>${hiMed("prata", false)}<b>${f.medalhas.prata}</b></div><div>${hiMed("bronze", false)}<b>${f.medalhas.bronze}</b></div></div>
      <div class="hi-bot hi-centro"><button class="btn-papel verde" onclick="hiTrocar('caderno')">Abrir o caderno</button>
        <button class="btn-papel" onclick="hiTrocar('medalhas')">Ver as medalhas</button></div>
      <p class="hi-nota">Há outros finais. Eles dependem das suas escolhas. Para viver a história de novo, use “Recomeçar a história” em Capítulos: finais vistos, troféus e especiais ficam guardados.</p></section>`;
}

// ------------------------------------------------------------ missão
function hiMissao(d) {
  if (d.tela) return hiTela(d.tela, false);
  if (d.final) return hiFinal(d);
  if (d.decisao) return hiDecisao(d);
  const m = d.missao;
  if (!m) return `<section class="cac-bloco"><p class="vazio">Nenhuma missão aberta agora.</p></section>`;
  const k = m.kit || {}, tem = v => v ? "Sim" : "Não", pode = k.pronto && k.em_reserva;
  const linhaObj = o => `<tr><td>${o.tipo}</td><td><b>${esc(o.nome)}</b>${o.slot ? `<small class="hi-sub">na mochila, espaço ${o.slot}</small>` : o.tem ? `<small class="hi-sub">você tem, fora da mochila</small>`
      : o.na_lista ? `<small class="hi-sub">na loja por ${hiDin(o.preco)}</small>` : `<small class="hi-sub">compre na loja do jogo</small>`}</td>
      <td class="nr">${o.slot ? "Na mochila" : o.na_lista ? `<button class="btn-papel hi-mini" ${pode ? "" : "disabled"} onclick="hiEspaco={tipo:'objeto',id:'${o.id}'};hiMsg='';renderHistoria(true)">${o.tem ? "Pôr na mochila" : "Comprar e pôr"}</button>` : tem(o.tem)}</td></tr>`;
  const rp = k.roupa;
  const linhasRoupa = !rp ? `<tr><td>Roupa</td><td>Livre nesta missão</td><td class="nr">–</td></tr>`
    : rp.pecas.map((p, i) => `<tr><td>${i ? "" : "Roupa"}</td><td><b>${esc(p.nome)}</b><small class="hi-sub">${p.vestida ? "você está vestindo" : p.tem ? "você tem, no guarda-roupa" : "na loja por " + hiDin(p.preco)}</small></td><td class="nr">${p.vestida ? "Vestida" : tem(p.tem)}</td></tr>`).join("");
  const temKit = k.arma || (k.objetos || []).length || rp || m.arma_txt;
  const kit = !temKit ? "" : `<table class="tabela hi-kit"><thead><tr><th colspan="2">Kit da missão</th><th class="nr">Você tem</th></tr></thead><tbody>
      ${k.arma ? `<tr><td>Arma</td><td><b>${esc(k.arma.nome)}</b>${k.arma.tem ? (k.arma.slot ? `<small class="hi-sub">na mochila, espaço ${k.arma.slot}</small>` : `<small class="hi-sub">você tem, fora da mochila</small>`) : `<small class="hi-sub">na loja por ${hiDin(k.arma.preco)}</small>`}</td><td class="nr">${tem(k.arma.tem)}</td></tr>
        <tr><td>Munição</td><td><b>${esc(k.municao.nome)}</b></td><td class="nr">${tem(k.municao.tem)}</td></tr>
        ${(k.acessorios || []).map(x => `<tr><td>${esc(x.nome_encaixe)}</td><td><b>${x.id ? esc(x.nome) : "Nada"}</b><small class="hi-sub">${esc(x.motivo)}${x.id && !x.tem ? ` · na loja por ${hiDin(x.preco)}` : ""}</small></td><td class="nr">${!x.id ? "–" : x.montado ? "Montado" : tem(x.tem)}</td></tr>`).join("")}`
      : m.arma_txt ? `<tr><td>Arma</td><td><b>${esc(m.arma_txt)}</b><small class="hi-sub">${k.pronto ? "não achei essa arma na lista do jogo" : "abra o jogo para o app ler as suas armas"}</small></td><td class="nr">–</td></tr>` : ""}
      ${(k.objetos || []).map(linhaObj).join("")}${linhasRoupa}</tbody></table>`;
  const lista = hiEspaco ? (hiEspaco.tipo === "arma" ? k.espacos : k.espacos_obj) || [] : [];
  const espacos = hiEspaco && k.pronto ? `<div class="hi-espacos"><b>Em qual espaço da mochila?</b> ${lista.map(e => `<button class="btn-papel" onclick="hiPor(${e.n})">Espaço ${e.n}${e.nome ? ` <small>(hoje: ${esc(e.nome)})</small>` : ""}</button>`).join(" ")}
      <button class="btn-papel cinza" onclick="hiEspaco=null;renderHistoria(true)">Cancelar</button>
      <p class="hi-nota">Só esse espaço muda. Se faltar comprar, a compra é feita na loja do jogo. O resto da mochila fica como está.</p></div>` : "";
  const estado = d.pausada ? `<span class="hi-etq">Pausada</span>` : `<span class="hi-etq v">Em andamento</span>`;
  const botRoupa = !rp ? "" : rp.vestida ? "" : `<button class="btn-papel" ${pode || d.jogo.em_reserva ? "" : "disabled"} onclick="hiAcao({acao:'roupa'})">${imgMapa("DA_Wardrobe_MapIconData")} ${rp.falta ? `Comprar a roupa (${hiDin(rp.falta)})` : "Vestir a roupa da missão"}</button>`;
  const campo = m.campo ? `<div class="hi-espacos"><b>${m.campo.marcou ? "Você marcou o animal." : "Marque o animal no binóculo."}</b>
      <p class="hi-nota">Atirar também é uma escolha. Se preferir poupar, toque no botão depois de marcar e vá embora.</p>
      <button class="btn-papel verde" ${m.campo.marcou ? "" : "disabled"} onclick="hiAcao({acao:'campo'})">${esc(m.campo.botao)}</button></div>` : "";
  const al = m.alvo_lago, quem = al && al.qual === "grande" ? "o grande do lago" : "o herdeiro";
  const alInfo = al && al.info ? [al.info.classe ? al.info.classe.toLowerCase() : "", al.info.pontos_est ? `troféu estimado em ${al.info.pontos_est} pontos${al.info.medalha_est ? ` (${al.info.medalha_est})` : ""}` : ""].filter(Boolean).join(", ") : "";
  const alvo = !al ? "" : `<div class="hi-espacos hi-alvo-lago"><b>${al.solto ? "Qualquer macho vale" : al.escolhido ? `O app já sabe quem é ${quem}` : `Procurando ${quem} no seu save…`}</b>
      <p class="hi-nota">${al.solto ? "O save não tem outro macho nesse bando agora. Qualquer macho da espécie vale para esta missão."
        : al.escolhido ? `É um animal de verdade do seu save${alInfo ? `: macho, ${esc(alInfo)}` : ""}. A estimativa vem da genética; a medalha de verdade só sai no abate. Marque os machos do bando no binóculo: o app avisa quando for ele. O círculo mostra onde o bando dele vive.`
        : "Entre no Colorado com o jogo aberto. O app lê os animais do save e escolhe o animal em até dois minutos. Se não der para ler, o macho que você marcar passa a ser ele."}</p>
      ${al.marcado_longe ? `<p class="hi-nota"><b>Você já marcou ${quem}${al.longe != null ? `, a ${al.longe} m` : ""}.</b> Agora chegue perto dele: a missão fecha sozinha quando a distância cair para o pedido.</p>` : ""}
      ${al.trocou ? `<p class="hi-nota">O animal de antes não está mais vivo no save (morreu de velho ou foi abatido). O app escolheu o maior macho que ficou.</p>` : ""}</div>`;
  const soltoMacho = m.solto.includes("macho_adulto");
  return `<div class="hi-missao">
    <section class="cac-bloco hi-m1">
      <div class="hi-mtopo"><span class="hi-etq">Capítulo ${m.cap} · missão ${m.n} de ${m.de}</span>${estado}</div>
      <h3 class="hi-mt">${esc(m.titulo)}</h3>
      <p class="hi-narra">${esc(m.motivo)}</p>
      <p class="hi-quem">${hiAg(m.agente, m.agente_nome, m.agente_icone)}</p>
      <p class="hi-fala">“${esc(m.fala)}”</p>
      ${hiOuvirBtn("missao")}
      <div class="hi-alvo">${hiEsp(m.especie, m.grupo, m.especie_nome, "")}</div>
      <ul class="hi-obj">${m.objetivos.map(o => `<li class="${o.ok ? "ok" : ""}">${esc(o.txt)}${o.prog ? ` <b class="hi-pg">${o.prog}</b>` : ""}</li>`).join("")}</ul>
      ${soltoMacho ? `<p class="hi-nota">O censo desta reserva não tem macho adulto dessa espécie agora: qualquer animal dela vale.</p>` : ""}
      ${m.recomecos ? `<p class="hi-nota">A contagem recomeçou ${m.recomecos} vez${m.recomecos === 1 ? "" : "es"}: nesta missão é para observar, sem atirar nessa espécie.</p>` : ""}
      ${alvo}${campo}${kit}${espacos}
      <div class="hi-extra"><b>Extras</b>${m.extras.map(e => `<span>${esc(e.txt)}</span>`).join("")}<span class="hi-regra">${hiMed("prata", false)} um deles &nbsp; ${hiMed("ouro", false)} os dois</span></div>
      ${d.divida ? `<p class="hi-nota">Adiantamento do Earl a descontar das próximas missões: ${hiDin(d.divida)}.</p>` : ""}
      ${hiMsg ? `<p class="hi-erro">${esc(hiMsg)}</p>` : ""}
      <div class="hi-bot">
        ${k.arma ? `<button class="btn-papel" ${pode ? "" : "disabled"} onclick="hiEspaco={tipo:'arma'};hiMsg='';renderHistoria(true)">${imgMapa("DA_LoadoutBench_MapIconData")} Mochila da missão</button>` : ""}
        ${botRoupa}
        <button class="btn-papel" onclick="hiVerNoMapa()">${imgMapa("DA_QuickWaypoint_MapIconData")} Ver no mapa</button>
        <button class="btn-papel cinza" onclick="hiAcao({acao:'${d.pausada ? "retomar" : "pausar"}'})">${d.pausada ? "Retomar história" : "Pausar história"}</button></div>
    </section>
    <section class="cac-bloco hi-m2"><h3>Onde e quando</h3>
      ${m.mapa ? `<div class="hi-mapa" id="hi-mapa"></div>` : `<p class="hi-nota hi-semmapa">O mapa de ${esc(m.reserva)} aparece aqui depois que você entrar nessa reserva com o app aberto.</p>`}
      <div class="tele-linhas"><span>Reserva</span><b>${esc(m.reserva)}${m.aqui ? "" : d.jogo.em_reserva ? "<small>você está em outra reserva</small>" : ""}</b>
        <span>Perto de</span><b>${esc(m.lugar)}</b><span>Círculo</span><b>${al && al.escolhido && !al.solto ? "onde o bando dele vive" : "só uma dica"}</b>
        ${m.janela ? `<span>Melhor hora</span><b>${esc(m.janela)}</b>` : ""}
        ${m.aqui && typeof m.hora === "number" ? `<span>Agora no jogo</span><b id="hi-agora">${hiHora(m.hora)}${m.falta_h != null ? " · " + hiFalta(m.falta_h) : ""}</b>` : ""}
        <span>Pagamento</span><b>${hiDin(m.creditos)}</b></div>
      <p class="hi-nota">${al && al.escolhido && !al.solto ? "O círculo mostra onde vive o bando do animal desta missão." : "O círculo mostra onde essa espécie costuma andar."} ${m.tipo === "abate" ? "O abate" : "A missão"} vale em qualquer lugar do mapa.</p>
      <p class="hi-nota">${d.pausada ? "História pausada: os filtros do mapa estão de volta." : m.ajuda ? "Ajuda ligada: os filtros do mapa estão de volta. Esta missão vai até a medalha de prata."
        : "Filtros do mapa desligados: animais, bandos, manejo e Espreita."}${m.ajuda_usada && !m.ajuda ? " A ajuda já foi usada nesta missão (máximo: prata)." : ""}
        ${d.pausada ? "" : `<button class="btn-papel" onclick="hiAcao({acao:'ajuda',ligar:${!m.ajuda}})">${m.ajuda ? "Desligar ajuda" : "Ligar ajuda (máximo: prata)"}</button>`}</p></section>
    <section class="cac-bloco largo hi-livre"><b>Caça livre.</b> Você pode abater outras espécies durante a missão. Elas contam no seu histórico e em “Pelo caminho”. A missão só termina com o objetivo cumprido.</section>
  </div>`;
}
function hiDesenharMapa(m) {
  const el = $("hi-mapa");
  if (!el || !m || typeof L === "undefined") return;
  const T = 1024, mundo = m.mundo || 1224000, ll = p => [-(p.y / mundo + 0.5) * T, (p.x / mundo + 0.5) * T];
  hiMapa = L.map(el, { crs: L.CRS.Simple, minZoom: -1, maxZoom: 3, zoomControl: false, attributionControl: false, zoomSnap: 0.25 });
  L.imageOverlay(`/api/mapa.jpg?nivel=${encodeURIComponent(m.nivel)}&lado=2048`, [[-T, 0], [0, T]]).addTo(hiMapa);
  const c = m.circulo, r = c.raio_m * 100 / mundo * T, centro = ll(c);
  L.circle(centro, { radius: r, color: "#b3541e", weight: 3, fillColor: "#e0a030", fillOpacity: 0.22, dashArray: "8 6", interactive: false }).addTo(hiMapa);
  hiMapa.fitBounds([[centro[0] - r * 2.6, centro[1] - r * 2.6], [centro[0] + r * 2.6, centro[1] + r * 2.6]]);
}
// 19/12 21h53 (usuário: "o círculo sugestivo de onde ir deve aparecer no mapa do app também"): com a missão aberta, o
// círculo fica no mapa principal o tempo todo (só na reserva da missão), e some ao pausar ou ao cumprir. É só dica:
// não pega clique, para não atrapalhar os ícones de dentro.
let hiCirculoChave = "";
function hiCirculoPrincipal(c) {
  const chave = c && typeof mapa !== "undefined" && mapa && nivelAtual === c.nivel ? [c.id, c.nivel, c.x, c.y, c.raio_m, MUNDO].join("|") : "";
  if (chave === hiCirculoChave) return;
  hiCirculoChave = chave;
  try { if (hiCirculoMapa) mapa.removeLayer(hiCirculoMapa); } catch (e) { /* sem mapa */ }
  hiCirculoMapa = null;
  if (!chave) return;
  try {
    hiCirculoMapa = L.circle(toLL(c), { radius: c.raio_m * 100 / MUNDO * S, color: "#b3541e", weight: 3, fillColor: "#e0a030", fillOpacity: 0.12, dashArray: "8 6", interactive: false }).addTo(mapa);
  } catch (e) { hiCirculoChave = ""; hiCirculoMapa = null; }
}
function hiVerNoMapa() {
  const m = hiDados && hiDados.missao;
  if (!m) return;
  if (nivelAtual !== m.nivel) { hiMsg = `Esta missão é em ${m.reserva}. O mapa do app mostra a reserva onde você está no jogo.`; renderHistoria(true); return; }
  irPara("mapa");
  setTimeout(() => {
    try {
      hiCirculoPrincipal({ id: m.id, nivel: m.nivel, x: m.circulo.x, y: m.circulo.y, raio_m: m.circulo.raio_m });
      if (hiCirculoMapa) mapa.fitBounds(hiCirculoMapa.getBounds().pad(0.6));
    } catch (e) { /* mapa ainda não montado */ }
  }, 120);
}
async function hiPor(n) {
  const e = hiEspaco;
  hiEspaco = null;
  if (!e) return;
  const r = await hiAcao(e.tipo === "arma" ? { acao: "mochila", espaco: n } : { acao: "objeto", id: e.id, espaco: n });
  if (r.ok && !r.adiantamento && typeof moAviso === "function") moAviso("A caminho da mochila.", "ok");
}

// ------------------------------------------------------------ capítulos
function hiReler(chave) {
  const d = hiDados;
  if (!d) return;
  hiLer = chave === "prologo" ? d.prologo : (() => { for (const c of d.capitulos) { if (c.abertura && c.abertura.chave === chave) return c.abertura; if (c.fechamento && c.fechamento.chave === chave) return c.fechamento; } return null; })();
  renderHistoria(true);
  const el = $("painel-historia");
  if (el) el.scrollTop = 0;
}
function hiCapitulos(d) {
  if (hiLer) return hiTela(hiLer, true);
  const ler = c => (c.abertura || c.fechamento) ? `<div class="hi-ler">${c.abertura ? `<button class="btn-papel hi-mini" onclick="hiReler('${c.abertura.chave}')">Abertura</button>` : ""}${c.fechamento ? `<button class="btn-papel hi-mini" onclick="hiReler('${c.fechamento.chave}')">Fim do capítulo</button>` : ""}</div>` : "";
  return `${d.prologo ? `<div class="hi-bot hi-prol"><button class="btn-papel hi-mini" onclick="hiReler('prologo')">Reler o prólogo</button></div>` : ""}<div class="hi-caps">${d.capitulos.map(c => {
    if (!c.aberto) return `<div class="hi-cap fechado"><span class="hi-cn">${c.n}</span><div><b>Capítulo fechado</b><small>${c.tamanho} missões</small></div></div>`;
    const meds = ["ouro", "prata", "bronze"].filter(k => c.medalhas[k]).map(k => hiMed(k, false) + c.medalhas[k]).join(" ");
    return `<div class="hi-cap ${c.completo ? "feito" : "atual"}"><span class="hi-cn">${c.n}</span><div><b>${esc(c.nome)}</b><small>${esc(c.reserva)} · ${c.completo ? "concluído" : "em andamento"}</small>
      <div class="hi-barra"><i style="width:${Math.round(c.feitas / c.tamanho * 100)}%"></i></div>${ler(c)}</div><div class="hi-cd"><strong>${c.feitas}/${c.tamanho}</strong><span>${meds}</span></div></div>`;
  }).join("")}</div>
  <p class="hi-nota">O nome de um capítulo só aparece quando ele abre. Uma missão nova só abre ao terminar a anterior. A abertura e o fim de cada capítulo já lidos podem ser relidos aqui.</p>
  <section class="cac-bloco hi-recomeco"><h3>Recomeçar a história</h3>
    <p class="hi-nota">Volta à capa para viver a história de novo, com outras escolhas. Finais vistos, troféus de capítulo e especiais ficam guardados. O progresso desta jornada (missões, medalhas e caderno) é apagado. O save do jogo não muda.</p>
    ${hiRecomecar ? `<div class="hi-bot"><button class="btn-papel verde" onclick="hiRecomecar=false;hiAba='missao';hiAcao({acao:'recomecar'})">Sim, recomeçar</button><button class="btn-papel" onclick="hiRecomecar=false;renderHistoria(true)">Cancelar</button></div>`
      : `<button class="btn-papel cinza" onclick="hiRecomecar=true;renderHistoria(true)">Recomeçar a história</button>`}</section>`;
}

// ------------------------------------------------------------ cards de capítulo
// medalhas do capítulo: o ícone do jogo com o número; sem os ícones (mod antigo), o número com o nome
const hiCardMed = c => ["ouro", "prata", "bronze"].filter(k => c.medalhas[k]).map(k => imgMedalha(k, "", "Hunt") ? hiMed(k, false) + `<b>${c.medalhas[k]}</b>` : `<b>${c.medalhas[k]}</b>${k}`).join(" ");
const hiCardGrande = c => !c.grande ? "" : [c.grande.peso_kg ? hiKg(c.grande.peso_kg) : "", c.grande.pontos ? Math.round(c.grande.pontos) + " pontos" : "", c.grande.medalha ? "troféu de " + c.grande.medalha : ""].filter(Boolean).join(" · ");
function hiCards(d) {
  const cs = d.cartoes || [], tem = cs.filter(c => c.tem).length;
  return `<div class="hi-cards">${cs.map(c => !c.tem ? `<div class="hi-card fechado"><span>?</span><small>Capítulo ${c.n}</small></div>`
    : `<article class="hi-card"><span class="hi-etq">Capítulo ${c.n} · ${esc(c.reserva)}</span><h3>${esc(c.nome)}</h3>
      <div class="hi-card-sil">${silhueta(c.grupo || "outro", c.animal)}</div><small class="hi-card-esp">${esc(c.animal_nome || "")}</small>
      <div class="hi-card-txt">${c.texto.map(t => `<p>${esc(t)}</p>`).join("")}</div>
      ${c.final ? `<p class="hi-card-final">Final: <b>${esc(c.final)}</b>${hiCardGrande(c) ? `<small class="hi-sub">O grande do lago: ${esc(hiCardGrande(c))}</small>` : ""}</p>` : ""}
      <div class="hi-card-pe"><span>${hiCardMed(c) || "–"}</span><span>${c.dia != null ? "Dia " + diaR(c.dia, c.reserva) : ""}${c.de_antes ? " · jornada anterior" : ""}</span>
        <button class="btn-papel hi-mini" onclick="hiCardImagem(${c.n})">Salvar imagem</button></div></article>`).join("")}</div>
  <p class="hi-nota">${tem} de ${cs.length}. Um card aparece aqui depois de lido o fim de cada capítulo, com o resumo do que aconteceu na sua jornada. O resumo acompanha as suas escolhas.</p>`;
}
const hiImg = url => new Promise(ok => { if (!url) return ok(null); const i = new Image(); i.onload = () => ok(i); i.onerror = () => ok(null); i.src = url; });
// a imagem do card, desenhada no navegador com as fontes do app (como o card da semana) e salva na pasta Divulgacao do PC
async function hiCardImagem(n) {
  const c = ((hiDados && hiDados.cartoes) || []).find(x => x.n === n && x.tem);
  if (!c) return;
  try { await Promise.all(["64px Rye", "700 34px Oswald", "500 28px Oswald", "400 34px Slab", "38px Yellowtail"].map(f => document.fonts.load(f))); } catch (e) { /* segue com a fonte que houver */ }
  const W = 1080, H = 1350, cv = document.createElement("canvas");
  cv.width = W; cv.height = H;
  const g = cv.getContext("2d"), papel = "#ece4cc", tinta = "#3a2316", ferrugem = "#a3441c";
  g.fillStyle = tinta; g.fillRect(0, 0, W, H);
  g.fillStyle = papel; g.fillRect(40, 40, W - 80, H - 80);
  g.strokeStyle = tinta; g.lineWidth = 6; g.strokeRect(58, 58, W - 116, H - 116);
  g.lineWidth = 2; g.strokeRect(72, 72, W - 144, H - 144);
  g.textAlign = "center";
  g.font = "500 28px Oswald, sans-serif"; g.fillStyle = ferrugem;
  g.fillText(`${(hiDados.titulo || "A Linhagem").toUpperCase()} · CAPÍTULO ${c.n} DE ${hiDados.capitulos_total}`, W / 2, 128);
  let tam = 68;
  g.fillStyle = tinta;
  do { g.font = `${tam}px Rye, serif`; } while (g.measureText(c.nome).width > W - 240 && (tam -= 4) >= 40);
  g.fillText(c.nome, W / 2, 210);
  g.strokeStyle = tinta; g.lineWidth = 3; g.beginPath(); g.moveTo(140, 244); g.lineTo(W - 140, 244); g.stroke();
  // silhueta do animal em evidência: o ícone do jogo pintado na cor da tinta; sem ele, o desenho simples do grupo
  const sil = await hiImg(silUrl(c.grupo, c.animal)), bx = 250, by = 276, bw = W - 500, bh = 330;
  if (sil) {
    const t = document.createElement("canvas"), e = Math.min(bw / sil.width, bh / sil.height);
    t.width = Math.round(sil.width * e); t.height = Math.round(sil.height * e);
    const tg = t.getContext("2d");
    tg.drawImage(sil, 0, 0, t.width, t.height);
    tg.globalCompositeOperation = "source-in"; tg.fillStyle = tinta; tg.fillRect(0, 0, t.width, t.height);
    g.drawImage(t, bx + (bw - t.width) / 2, by + (bh - t.height) / 2);
  } else {
    const e = Math.min(bw / 100, bh / 70);
    g.save(); g.translate(bx + (bw - 100 * e) / 2, by + (bh - 70 * e) / 2); g.scale(e, e); g.fillStyle = tinta;
    g.fill(new Path2D(SILHUETAS[SIL_GRUPO[c.grupo] || c.grupo] || SILHUETAS.outro)); g.restore();
  }
  g.font = "500 28px Oswald, sans-serif"; g.fillStyle = ferrugem;
  g.fillText(`${(c.animal_nome || "").toUpperCase()} · ${c.reserva.toUpperCase()}`, W / 2, 652);
  // resumo, quebrado em linhas; a letra diminui até caber
  const larg = W - 280, fim = c.final ? 1010 : 1090;
  let fonte = 36, linhas = [];
  for (; fonte >= 24; fonte -= 2) {
    g.font = `400 ${fonte}px Slab, serif`;
    linhas = [];
    for (const par of c.texto) {
      let l = "";
      for (const pal of par.split(" ")) { if (l && g.measureText(l + " " + pal).width > larg) { linhas.push(l); l = pal; } else l = l ? l + " " + pal : pal; }
      linhas.push(l); linhas.push("");
    }
    linhas.pop();
    if (710 + linhas.length * fonte * 1.35 <= fim) break;
  }
  g.fillStyle = tinta; g.textAlign = "left";
  linhas.forEach((l, i) => g.fillText(l, 140, 710 + i * fonte * 1.35));
  g.textAlign = "center";
  if (c.final) {
    g.font = "700 34px Oswald, sans-serif"; g.fillStyle = ferrugem; g.fillText(`FINAL: ${c.final.toUpperCase()}`, W / 2, 1066);
    if (hiCardGrande(c)) { g.font = "500 28px Oswald, sans-serif"; g.fillStyle = tinta; g.fillText(`O grande do lago: ${hiCardGrande(c)}`, W / 2, 1108); }
  }
  // medalhas do capítulo (as do jogo) e o dia
  const meds = ["ouro", "prata", "bronze"].filter(k => c.medalhas[k]);
  const imgs = await Promise.all(meds.map(k => { const a = ICONES_JOGO.medalhas[`Hunt.${MED_TIER[k]}`]; return hiImg(a ? `/api/img/${a}?p=1` : null); }));
  const passo = 150, x0 = W / 2 - (meds.length - 1) * passo / 2;
  g.font = "700 40px Oswald, sans-serif"; g.fillStyle = tinta;
  meds.forEach((k, i) => {
    const x = x0 + i * passo;
    if (imgs[i]) { g.drawImage(imgs[i], x - 62, 1128, 60, 60); g.textAlign = "left"; g.fillText(String(c.medalhas[k]), x + 6, 1172); }
    else { g.textAlign = "center"; g.fillText(`${c.medalhas[k]} ${k}`, x, 1172); }
  });
  g.textAlign = "center"; g.font = "500 26px Oswald, sans-serif"; g.fillStyle = ferrugem;
  g.fillText([typeof nomeJogador !== "undefined" && nomeJogador ? "CAÇADOR: " + nomeJogador.toUpperCase() : "", c.dia != null ? "DIA " + diaR(c.dia, c.reserva) + " DO JOGO" : ""].filter(Boolean).join(" · "), W / 2, 1228);
  g.fillStyle = tinta; g.font = "38px Yellowtail, cursive"; g.fillText("Painel do Caçador HS3", W / 2, 1272);
  const png = cv.toDataURL("image/png"), nome = `a-linhagem-capitulo-${c.n}`;
  const r = await post("/api/salvar_card", { png, nome }).catch(() => ({ ok: false }));
  const div = document.createElement("div");
  div.className = "mo-modal";
  div.innerHTML = `<div class="mo-janela card-semana"><button class="mo-x" onclick="this.closest('.mo-modal').remove()">✕</button>
    <h3>Card do capítulo ${c.n}</h3><img src="${png}" alt="Card do capítulo ${c.n}">
    <p class="item-sub">${r.ok ? `Salvo no PC em <b>${esc(r.arquivo)}</b>.` : "Não deu para salvar no PC."}</p>
    <div class="cs-botoes"><button class="btn-papel" id="hi-card-partilhar">Compartilhar</button>
    <a class="btn-papel" href="${png}" download="${nome}.png">Baixar imagem</a></div></div>`;
  div.onclick = e => { if (e.target === div) div.remove(); };
  document.body.appendChild(div);
  div.querySelector("#hi-card-partilhar").onclick = async () => compartilharImagem(await (await fetch(png)).blob(), nome + ".png", `A Linhagem · capítulo ${c.n}`);
}

// ------------------------------------------------------------ caderno
let hiPagina = 0;
function hiCaderno(d) {
  const c = d.caderno, achadas = c.paginas.filter(p => p.tem);
  const atual = achadas.find(p => p.n === hiPagina) || achadas[achadas.length - 1];
  return `<div class="cac-grade"><section class="cac-bloco hi-cad"><h3>Páginas achadas</h3>
      <div class="hi-pags">${c.paginas.map(p => p.tem ? `<button class="hi-pag ${atual && atual.n === p.n ? "atual" : ""}" onclick="hiPagina=${p.n};renderHistoria(true)">${p.n}</button>` : `<div class="hi-pag falta">${p.n}</div>`).join("")}</div>
      <p class="hi-nota">${c.achadas} de ${c.paginas.length}. Uma página ao fim de cada capítulo.</p></section>
    ${atual ? `<section class="cac-bloco hi-folha"><span class="hi-fn">${esc(atual.titulo)}</span>${atual.texto.map(t => `<p>${esc(t)}</p>`).join("")}</section>`
    : `<section class="cac-bloco"><h3>O caderno</h3><p class="vazio">Nenhuma página ainda. A primeira aparece ao terminar o capítulo 1.</p></section>`}
    <section class="cac-bloco"><h3>Suas escolhas <small class="item-sub">· ${c.escolhas.length} de ${c.escolhas_total}</small></h3>
      ${c.escolhas.length ? c.escolhas.map(e => `<p><b>${esc(e.titulo || "")}</b><small class="hi-sub">${esc(e.texto || "")} · dia ${diaR(e.dia, e.reserva)}</small></p>`).join("") : `<p class="vazio">Nenhuma ainda.</p>`}
      <p class="hi-nota">Cada escolha feita fica registrada aqui, com o dia do jogo. O app avisa que ela muda a história, mas não diz como.</p></section></div>
    ${atual && atual.fecho ? `<section class="cac-bloco hi-livre hi-fecho">${esc(atual.fecho)}</section>` : ""}
    ${hiDiario(d)}`;
}

// Diário da história: o que cada missão revelou, um capítulo por vez (no fim da jornada são 73 entradas)
let hiDiarioCap = 0;
function hiDiario(d) {
  const lista = d.caderno.diario || [];
  if (!lista.length) return `<section class="cac-bloco hi-diario"><h3>Diário da história</h3><p class="vazio">O que cada missão revelar fica guardado aqui, capítulo por capítulo.</p></section>`;
  const caps = [...new Set(lista.map(x => x.cap))];
  const cap = caps.includes(hiDiarioCap) ? hiDiarioCap : caps[caps.length - 1];
  return `<section class="cac-bloco hi-diario"><h3>Diário da história <small class="item-sub">· ${lista.length} de ${d.total} missões</small></h3>
    ${caps.length > 1 ? `<div class="hi-ler">${caps.map(n => `<button class="btn-papel hi-mini ${n === cap ? "verde" : ""}" onclick="hiDiarioCap=${n};renderHistoria(true)">Capítulo ${n}</button>`).join("")}</div>` : ""}
    ${lista.filter(x => x.cap === cap).map(x => `<div class="hi-dia"><b>${esc(x.id)} · ${esc(x.titulo)}</b><small class="hi-sub">${esc(x.agente_nome)}</small>${x.texto.map(t => `<p>${esc(t)}</p>`).join("")}</div>`).join("")}</section>`;
}

// ------------------------------------------------------------ agentes
function hiAgentes(d) {
  return `<div class="hi-ags">${d.agentes.map(a => `<section class="cac-bloco hi-ag"><h3>${hiAg(a.k, a.nome, a.icone)}</h3>
      <p class="hi-fala">${esc(a.frase || "")}</p>
      <div class="rep-ag"><div class="c"><span>Confiança</span><em>${a.confianca} de 100</em></div><div class="b"><i style="width:${a.confianca}%"></i></div></div>
      <div class="tele-linhas"><span>Missões feitas</span><b>${a.feitas}</b><span>Melhor medalha</span><b>${a.medalha ? hiMed(a.medalha) : "–"}</b></div></section>`).join("")}</div>`;
}

// ------------------------------------------------------------ tabelas
function hiTabelas(d) {
  const t = d.tabelas, vazio = (n, txt) => `<tr><td colspan="${n}" class="vazio">${txt}</td></tr>`;
  const livro = t.livro.map(l => `<tr><td class="pos">${l.id}</td><td><b>${esc(l.titulo)}</b><small class="hi-sub">${hiAg(l.agente, l.agente_nome, l.agente_icone)}</small></td>
      <td>${hiEsp(l.especie, l.grupo, l.especie_nome, l.detalhe)}</td><td>${esc(l.arma || "–")}</td><td class="nr">${hiM(l.distancia_m)}</td><td class="nr">${l.tiros || "–"}</td>
      <td>${hiMed(l.medalha)}${l.ajuda ? `<small class="hi-sub">com ajuda</small>` : ""}</td><td class="nr">${diaR(l.dia, l.reserva || l.nivel) ?? "–"}</td></tr>`).join("");
  const esps = t.especies.map(e => `<tr><td>${hiEsp(e.especie, e.grupo, e.nome)}</td><td class="nr">${e.missoes}</td><td class="nr">${e.abates || "–"}</td><td class="nr">${e.abates ? hiM(e.longe) : "–"}</td>
      <td class="nr">${hiKg(e.pesado)}</td><td>${e.medalha ? hiMed(e.medalha) : "–"}</td></tr>`).join("");
  const armas = t.arsenal.map(a => `<tr><td><b>${esc(a.arma)}</b></td><td class="nr">${a.missoes}</td><td class="nr">${a.abates}</td><td class="nr">${hiM(a.longe)}</td><td class="nr">${a.acerto == null ? "–" : a.acerto + "%"}</td></tr>`).join("");
  const quase = t.quase.map(q => `<tr><td>${hiEsp(q.especie, null, q.nome, "missão " + q.missao)}</td><td>${esc(q.faltou)}</td></tr>`).join("");
  const cam = t.caminho.map(c => `<tr><td>${hiEsp(c.especie, null, c.nome, "durante " + c.missao)}</td><td class="nr">${hiM(c.distancia_m)}</td><td class="nr">${c.dia_jogo != null ? "Dia " + diaR(c.dia_jogo, c.reserva) : "–"}</td></tr>`).join("");
  return `<div class="cac-grade"><section class="cac-bloco largo"><h3>Livro de missões</h3><div class="tabela-rola"><table class="relatorio"><thead><tr><th>Nº</th><th>Missão</th><th>Animal</th><th>Arma</th><th class="nr">Distância</th><th class="nr">Tiros</th><th>Medalha</th><th class="nr">Dia</th></tr></thead>
      <tbody>${livro || vazio(8, "Nenhuma missão cumprida ainda.")}</tbody></table></div></section>
    <section class="cac-bloco largo"><h3>Espécies da história <small class="item-sub">· ${t.especies.length} de ${t.especies_total}</small></h3><div class="tabela-rola"><table class="tabela"><thead><tr><th>Espécie</th><th class="nr">Missões</th><th class="nr">Abates</th><th class="nr">Mais longe</th><th class="nr">Mais pesado</th><th>Melhor medalha</th></tr></thead>
      <tbody>${esps || vazio(6, "As espécies aparecem aqui conforme as missões são cumpridas.")}</tbody></table></div></section></div>
  <div class="hi-tres"><section class="cac-bloco"><h3>Arsenal da história</h3><div class="tabela-rola"><table class="tabela"><thead><tr><th>Arma</th><th class="nr">Missões</th><th class="nr">Abates</th><th class="nr">Mais longe</th><th class="nr">Acerto</th></tr></thead><tbody>${armas || vazio(5, "Nenhuma arma usada ainda.")}</tbody></table></div></section>
    <section class="cac-bloco"><h3>Quase valeu</h3><table class="tabela"><thead><tr><th>Animal</th><th>O que faltou</th></tr></thead><tbody>${quase || vazio(2, "Nada aqui. Abate da espécie certa que não cumpre o pedido aparece nesta lista.")}</tbody></table></section>
    <section class="cac-bloco"><h3>Pelo caminho</h3><table class="tabela"><thead><tr><th>Animal</th><th class="nr">Distância</th><th class="nr">Quando</th></tr></thead><tbody>${cam || vazio(3, "Outras espécies abatidas durante uma missão aparecem aqui.")}</tbody></table></section></div>`;
}

// ------------------------------------------------------------ medalhas
function hiMedalhas(d) {
  const m = d.medalhas;
  return `<div class="cac-grade"><section class="cac-bloco largo hi-placar"><div>${hiMed("ouro", false)}<b>${m.contagem.ouro}</b><small>ouro</small></div><div>${hiMed("prata", false)}<b>${m.contagem.prata}</b><small>prata</small></div>
      <div>${hiMed("bronze", false)}<b>${m.contagem.bronze}</b><small>bronze</small></div><div><b>${d.feitas}/${d.total}</b><small>missões</small></div></section>
    <section class="cac-bloco largo"><h3>Troféus de capítulo <small class="item-sub">· ${m.trofeus.filter(t => t.tem).length} de ${m.trofeus.length}</small></h3>
      <div class="hi-tro">${m.trofeus.map(t => `<div class="hi-t ${t.tem ? "tem" : ""}">${t.tem ? hiMed("platina", false) : "<span>?</span>"}<b>${t.tem ? esc(t.nome) : "?"}</b><small>Capítulo ${t.n}</small></div>`).join("")}</div></section>
    <section class="cac-bloco"><h3>Finais vistos <small class="item-sub">· ${m.finais.filter(f => f.tem).length} de ${m.finais.length}</small></h3>
      <div class="hi-tro q">${m.finais.map(f => `<div class="hi-t ${f.tem ? "tem" : ""}">${f.tem ? hiMed("ouro", false) : "<span>?</span>"}<b>${f.tem ? esc(f.titulo) : "Final"}</b></div>`).join("")}</div></section>
    <section class="cac-bloco hi-esp2"><h3>Especiais <small class="item-sub">· ${m.especiais.filter(e => e.tem).length} de ${m.especiais.length}</small></h3>
      <div class="hi-tro s">${m.especiais.map(e => `<div class="hi-t ${e.tem ? "tem" : ""}" ${e.tem ? `title="${esc(e.como)}"` : ""}>${e.tem ? hiMed("prata", false) : "<span>?</span>"}<b>${e.tem ? esc(e.nome) : "Secreto"}</b></div>`).join("")}</div></section></div>`;
}

// ------------------------------------------------------------ Ajustes › História: voltar para a cópia (só no PC, jogo fechado)
let hiVoltarArmado = "";
async function hiAjustes() {
  const el = $("inst-hist");
  if (!el) return;
  let r;
  try { r = await (await fetch("/api/historia_copias")).json(); } catch { el.innerHTML = `<p class="item-sub">O app não respondeu.</p>`; return; }
  if (!r.copias.length) { el.innerHTML = `<p>Nenhuma cópia ainda. O botão <b>Iniciar história</b> guarda uma cópia do save antes de começar, e ela aparece aqui.</p>`; return; }
  el.innerHTML = `<p>Devolve o <b>save do jogo</b> e os <b>dados do app</b> ao ponto em que a cópia foi feita. Tudo o que veio depois (dinheiro, abates, missões, compras) deixa de existir. Antes de trocar, o app guarda o save que está em uso.</p>
    ${r.jogo_aberto ? `<p class="inst-aviso">Feche o jogo para usar este botão.</p>` : ""}
    ${r.copias.map(c => `<div class="hi-copia"><span>Cópia de <b>${esc(c.quando)}</b> · ${c.arquivos} arquivo${c.arquivos === 1 ? "" : "s"}</span>
      ${hiVoltarArmado === c.id ? `<button class="kit-btn" onclick="hiVoltar('${c.id}')">Sim, voltar para esta cópia</button><button class="kit-btn sec" onclick="hiVoltarArmado='';hiAjustes()">Cancelar</button>`
        : `<button class="kit-btn sec" ${r.jogo_aberto ? "disabled" : ""} onclick="hiVoltarArmado='${c.id}';hiAjustes()">Voltar para esta cópia</button>`}</div>`).join("")}
    <p class="item-sub">Se a Steam perguntar qual save manter ao abrir o jogo, escolha o deste computador.</p><p class="item-sub" id="hi-voltar-msg"></p>`;
}
async function hiVoltar(id) {
  hiVoltarArmado = "";
  const m = $("hi-voltar-msg");
  if (m) m.textContent = "Trocando os arquivos…";
  let r;
  try { r = await post("/api/historia_voltar", { id }); } catch { r = { ok: false, erro: "Sem resposta do app." }; }
  await hiAjustes();
  const m2 = $("hi-voltar-msg");
  if (m2) m2.textContent = r.ok ? `Pronto: ${r.arquivos} arquivos devolvidos. O save que estava em uso ficou guardado em ${r.guardado}. Pode abrir o jogo.` : (r.erro || "Não deu certo.");
  if (r.ok) { hiAssin = ""; if (typeof moAviso === "function") moAviso("Save e dados do app devolvidos ao ponto da cópia.", "ok"); }
}

// a aba se atualiza sozinha enquanto está aberta (progresso da missão, hora do jogo)
setInterval(() => { if (!document.hidden && typeof abaAtual !== "undefined" && abaAtual === "historia" && !hiEspaco && !hiDecArmada) renderHistoria(false); }, 5000);
