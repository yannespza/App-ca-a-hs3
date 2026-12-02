// ---------------------------------------------------------------- Instalação e ajustes
// Primeira vez num PC: acha o jogo, instala o UE4SS e o mod, e guarda a pasta. Também: jogo novo do zero.
let inst = null, instPasta = "";

async function verificarInstalacao() {
  try { inst = await (await fetch("/api/instalacao")).json(); } catch { return; }
  if (!inst.pronto && !sessionStorage.getItem("hs3_inst_pulou")) abrirInstalacao();
}

async function abrirInstalacao() {
  try { inst = await (await fetch("/api/instalacao")).json(); } catch { return moAviso("O app não respondeu.", "erro"); }
  instPasta = instPasta || inst.raiz || "";
  desenharInstalacao();
}

function desenharInstalacao() {
  const s = inst || {};
  const passo = (ok, n, titulo, corpo) => `<div class="inst-passo ${ok ? "ok" : ""}"><span class="inst-marca">${ok ? "✔" : n}</span><div><h4>${titulo}</h4>${corpo}</div></div>`;
  const jogo = passo(s.jogo, 1, "Pasta do jogo",
    `<p>${s.jogo ? (s.achado_sozinho ? "Achei o jogo sozinho:" : "Jogo encontrado em:") : "Não achei o Hunting Simulator 3. Clique em <b>Procurar…</b> e escolha a pasta <code>HS3</code> dentro de <code>steamapps\\common</code> (na Steam: botão direito no jogo › Gerenciar › Ver arquivos locais)."}</p>
     <div class="inst-caminho"><input id="inst-pasta" value="${esc(instPasta)}" placeholder="Ex.: D:\\SteamLibrary\\steamapps\\common\\HS3">
       <button class="kit-btn sec" onclick="instProcurar()">Procurar…</button><button class="kit-btn sec" onclick="instConferir()">Conferir</button></div>`);
  const mod = passo(s.mod && s.ue4ss, 2, "Mod no jogo",
    `<p>O app precisa do <b>UE4SS</b> (carregador de mods) e do mod <b>HS3Discovery</b> dentro do jogo. Os dois vêm dentro deste programa.
      ${s.ue4ss ? "UE4SS: instalado ✔" : "UE4SS: falta"} · ${s.mod ? (s.atualizado ? "mod: instalado e atualizado ✔" : "mod: instalado, mas é de outra versão") : "mod: falta"}</p>
     ${s.jogo_aberto ? `<p class="inst-aviso">Feche o jogo para instalar.</p>` : ""}
     <button class="kit-btn" ${s.jogo && !s.jogo_aberto ? "" : "disabled"} onclick="instInstalar()">${s.mod ? "Reinstalar / atualizar o mod" : "Instalar no jogo"}</button>`);
  const usar = passo(s.pronto, 3, "Pronto",
    s.pronto ? `<p>Tudo certo. Abra o jogo pela Steam e entre numa reserva: o app conecta sozinho. Na primeira vez, abra o <b>Diário</b> e clique em “Ler dados do jogo”.</p>
                <p>Save do jogo: ${s.save ? `<code>${esc(s.save)}</code> (o app não mexe nele)` : "não encontrado ainda (aparece depois de jogar a primeira vez)"}</p>`
             : `<p>Depois de instalar, o app guarda a pasta e não pergunta mais.</p>`);
  const carr = (ultimoEstado || {}).carreira;
  const zero = `<div class="inst-passo"><span class="inst-marca">↺</span><div><h4>Carreiras e jogo novo</h4>
      <p>Cada save do jogo tem a sua carreira no app: contratos, abates, troféus, censo, barracas e patente.
      Ao trocar de jogo, o app troca sozinho, mesmo que seja outro jogo no mesmo slot ou uma cópia de pasta de save: cada jogo é reconhecido pela data em que foi criado (um jogo que o app não conhece começa do zero). ${carr ? `Carreira em uso: <b>${esc(carr)}</b>.` : "O app descobre o save quando você entra no jogo."}</p>
      <p>Se quiser recomeçar a carreira do jogo atual sem trocar de jogo, use o botão abaixo: o app guarda uma cópia do histórico e recomeça limpo.
      O jogo, o mod e o Diário não são apagados.</p>
      <button class="kit-btn sec" onclick="instZerar()">Começar do zero no app</button></div></div>`;
  const cardOn = (ultimoEstado || {}).config?.card_no_jogo !== false;
  const card = `<div class="inst-passo"><span class="inst-marca">▣</span><div><h4>Ficha do app dentro do jogo</h4>
      <p>Ao marcar um animal no binóculo, o card "Animal avistado" do jogo vira a ficha do app (a mesma do mapa: peso, genética, ABATER/PROTEGER, alvejado).
      Ligado de fábrica. Se notar algum problema, desligue aqui. Só no PC. Ligar ou desligar vale a partir da próxima vez que abrir o jogo.</p>
      <label class="opcao-hud"><input type="checkbox" ${cardOn ? "checked" : ""} onchange="post('/api/config', { chave: 'card_no_jogo', valor: this.checked })"><span>Usar a ficha do app no jogo</span></label>
      <p>Os avisos de som dos animais (comunicação social, alarme leve, chamado de alarme) e de indício descoberto (áreas de bebida, alimentação, descanso e circulação)
      também viram cards do app, com o que o som quer dizer e quantas zonas daquele tipo você já achou.</p>
      <label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.cards_situacao !== false ? "checked" : ""} onchange="post('/api/config', { chave: 'cards_situacao', valor: this.checked })"><span>Usar os cards de som e de indício do app no jogo</span></label>
      <p>Escolha quais cards aparecem. Um tipo desligado volta a mostrar o aviso normal do jogo.</p>
      ${[["card_tipo_som", "Card de som dos animais"], ["card_tipo_rastro", "Card de pegada e rastro"], ["card_tipo_zona", "Card de zona (comer, beber, descansar)"],
         ["card_aviso_correndo", "Aviso \"você está correndo\" no card de som"]].map(([k, t]) =>
        `<label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.[k] !== false ? "checked" : ""} onchange="post('/api/config', { chave: '${k}', valor: this.checked })"><span>${t}</span></label>`).join("")}
      <p>Zonas de cada animal: a ficha (no jogo e no mapa) mostra as zonas do bando do animal (comer, beber, dormir) com a distância e os horários, e o mapa liga o animal a elas quando você clica nele.</p>
      <label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.zonas_por_animal !== false ? "checked" : ""} onchange="post('/api/config', { chave: 'zonas_por_animal', valor: this.checked })"><span>Mostrar as zonas de cada animal</span></label>
      <label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.emboscada_no_jogo !== false ? "checked" : ""} onchange="post('/api/config', { chave: 'emboscada_no_jogo', valor: this.checked })"><span>Tocaia no mapa do jogo (rota, ponto de espera e zona)</span></label>
      <label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.aviso_chegada_emboscada !== false ? "checked" : ""} onchange="post('/api/config', { chave: 'aviso_chegada_emboscada', valor: this.checked })"><span>Avisar quando o animal chegar à zona da tocaia</span></label>
      <label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.tocaia_troca_auto !== false ? "checked" : ""} onchange="post('/api/config', { chave: 'tocaia_troca_auto', valor: this.checked })"><span>Mudar a tocaia sozinha para a zona onde o bando está (até 750 m)</span></label>
      <label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.relevo_jogo !== false ? "checked" : ""} onchange="post('/api/config', { chave: 'relevo_jogo', valor: this.checked })"><span>Medir no jogo o relevo e a visão do ponto da tocaia (só leitura)</span></label>
      <label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.missao_tocaia_earl !== false ? "checked" : ""} onchange="post('/api/config', { chave: 'missao_tocaia_earl', valor: this.checked })"><span>Missões de tocaia do Earl (oferta sozinha quando ele vê um alvo bom a até 750 m)</span></label>
      <label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.card_alvo_missao !== false ? "checked" : ""} onchange="post('/api/config', { chave: 'card_alvo_missao', valor: this.checked })"><span>Card do alvo da missão no jogo: distância, lado e vento (em teste)</span></label>
      <p>Avisos falados: o app fala os avisos importantes (vento virou na tocaia, hora de sair, licença acabou, animal bom à vista). Cada aparelho escolhe se fala; de fábrica, só o celular fala.</p>
      <label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.avisos_falados !== false ? "checked" : ""} onchange="post('/api/config', { chave: 'avisos_falados', valor: this.checked })"><span>Avisos falados ligados</span></label>
      <label class="opcao-hud"><input type="checkbox" ${falarAqui() ? "checked" : ""} onchange="falarAquiTrocar(this.checked)"><span>Falar neste aparelho</span></label>
      ${window.HS3 && HS3.ligarFundo ? `<label class="opcao-hud"><input type="checkbox" ${HS3.fundoLigado() ? "checked" : ""} onchange="HS3.ligarFundo(this.checked)"><span>Avisar com o app fora da tela (segundo plano: voz e notificação)</span></label>` : ""}
      <p>Barraca 3D: cada barraca montada pelo botão "Barraca" do app aparece no jogo como uma barraca de lona verde, 10 m à sua frente, com colisão.
      Desmontar no app tira ela do jogo. Com isso ligado, os Esconderijos portáteis saem da loja do jogo.</p>
      <label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.barraca_fisica !== false ? "checked" : ""} onchange="post('/api/config', { chave: 'barraca_fisica', valor: this.checked })"><span>Mostrar as barracas do app no jogo (3D)</span></label></div></div>`;
  const autoOn = (ultimoEstado || {}).config?.relatos_auto !== false;
  const relato = `<div class="inst-passo"><span class="inst-marca">✉</span><div><h4>Erros e sugestões</h4>
      <p>Mande direto para quem cuida do app. Marque "anexar dados técnicos" num erro: vai junto a versão, se o jogo e o mod estavam rodando e o fim do registro do app (sem nada pessoal).</p>
      <div class="rel-form"><select id="rel-tipo"><option value="erro">Erro</option><option value="sugestao">Sugestão</option></select>
        <textarea id="rel-texto" rows="4" maxlength="4000" placeholder="O que aconteceu? O que você esperava? (ou a sua ideia)"></textarea>
        <label class="opcao-hud"><input type="checkbox" id="rel-anexar" checked><span>Anexar dados técnicos</span></label>
        <button class="kit-btn" onclick="relEnviar()">Enviar</button></div>
      <div id="rel-lista"><small>Carregando os seus envios…</small></div>
      <label class="opcao-hud"><input type="checkbox" ${autoOn ? "checked" : ""} onchange="post('/api/config', { chave: 'relatos_auto', valor: this.checked })"><span>Enviar sozinho os erros técnicos do app (ajuda a corrigir; nada pessoal)</span></label></div></div>`;
  const fiscOn = (ultimoEstado || {}).config?.fiscal_manejo !== false;
  const mjOn = (ultimoEstado || {}).config?.manejo_no_jogo !== false;
  const mjJogo = `<div class="inst-passo"><span class="inst-marca">☰</span><div><h4>Manejo na caixa de objetivos do jogo</h4>
      <p>Mostra, junto dos contratos do Earl, a cota da espécie que você acabou de marcar, os defesos ativos e um aviso curto quando o jogo salva (censo).</p>
      <label class="opcao-hud"><input type="checkbox" ${mjOn ? "checked" : ""} onchange="post('/api/config', { chave: 'manejo_no_jogo', valor: this.checked })"><span>Mostrar o manejo no jogo</span></label></div></div>`;
  const fisc = `<div class="inst-passo"><span class="inst-marca">⚖</span><div><h4>Fiscal do manejo</h4>
      <p>Usa o censo da reserva para multar abates que prejudicam a população: $300 pelo melhor macho do bando (PROTEGER) e $200 por fêmea de espécie com poucas fêmeas. Só cobra se você tiver o dinheiro.</p>
      <label class="opcao-hud"><input type="checkbox" ${fiscOn ? "checked" : ""} onchange="post('/api/config', { chave: 'fiscal_manejo', valor: this.checked })"><span>Multas do fiscal</span></label></div></div>`;
  const cp = (ultimoEstado || {}).compat || {};
  const icone = g => g.pulado ? "–" : (g.ok ? "✓" : "✗");
  const avisosCp = [
    cp.mod_mudo ? "O jogo está aberto mas o mod não responde. Se o jogo acabou de atualizar, reinstale o mod (botão acima) e reabra o jogo." : "",
    cp.precisa_reler ? "O jogo mudou desde a última leitura dos dados (armas, munições, roupas). Os nomes e preços novos podem demorar a aparecer." : "",
    (cp.censo_suspeito || []).length ? "O censo de " + cp.censo_suspeito.join(", ") + " veio num formato que o app não reconhece e foi ignorado (o jogo deve ter mudado o save)." : "",
    (cp.ruins || []).length ? "Desligado por segurança até a próxima versão do app: " + (cp.grupos || []).filter(g => cp.ruins.includes(g.grupo)).map(g => g.nome).join(", ") + "." : ""
  ].filter(Boolean);
  const compatSec = `<div class="inst-passo"><span class="inst-marca">⟳</span><div><h4>Compatibilidade com o jogo</h4>
      <p>Quando o jogo atualiza, o app confere sozinho (ao entrar numa reserva) se o que ele usa dentro do jogo continua no lugar. O que quebrou é desligado para não fechar o jogo, e o resto continua.</p>
      <p>Versão do jogo: <b>${esc(cp.versao_jogo || "desconhecida")}</b>${cp.mudou_em ? ` · mudou em ${new Date(cp.mudou_em * 1000).toLocaleDateString("pt-BR")}` : ""}
      · ${cp.atual && cp.testado_em ? `conferido em ${new Date(cp.testado_em * 1000).toLocaleString("pt-BR")}` : "ainda não conferido nesta versão"}</p>
      ${avisosCp.map(t => `<p class="compat-aviso">${esc(t)}</p>`).join("")}
      ${(cp.grupos || []).length ? `<ul class="compat-lista">${cp.grupos.map(g => `<li class="${g.pulado ? "pul" : (g.ok ? "ok" : "ruim")}"><b>${icone(g)}</b> ${esc(g.nome)}${g.pulado ? " <small>(confere dentro da reserva)</small>" : ""}${!g.ok && !g.pulado && g.falhas.length ? ` <small>${esc(g.falhas.slice(0, 2).join(", "))}</small>` : ""}</li>`).join("")}</ul>` : ""}
      <button class="kit-btn sec" onclick="compatTestar()">Conferir agora</button>
      <button class="kit-btn sec" onclick="compatRelatar()">Enviar relatório</button>
      <p class="item-sub" style="margin-top:10px">${(ultimoEstado || {}).config?.mod_desligado
        ? "<b>O mod está desligado.</b> O jogo abre sem nada do app dentro dele (cards, barracas, tocaia no mapa, comandos). O app continua lendo o save."
        : "Se uma atualização do jogo fizer ele fechar sozinho por causa do mod, desligue aqui e jogue sem mod até a próxima versão do app."}</p>
      <button class="kit-btn ${(ultimoEstado || {}).config?.mod_desligado ? "" : "sec"}" onclick="modLigar(${(ultimoEstado || {}).config?.mod_desligado ? "true" : "false"})">${(ultimoEstado || {}).config?.mod_desligado ? "Ligar o mod de novo" : "Desligar o mod (emergência)"}</button></div></div>`;
  moModal(`<header class="mo-jan-topo"><div><h3>Instalação e ajustes</h3><small>HS3 Companion ${esc((ultimoEstado || {}).versao || "")} · as atualizações chegam pelo botão “Procurar atualização”</small></div>
      <button class="mo-x" onclick="instFechar()">✕</button></header>
    <div class="mo-jan-corpo inst">${jogo}${mod}${usar}${compatSec}${relato}${card}${fisc}${mjJogo}${zero}</div>
    <footer class="mo-jan-rodape">${s.pronto ? `<button class="ok" onclick="instFechar()">Fechar</button>` : `<button class="sec" onclick="instFechar()">Fazer isso depois</button>`}</footer>`);  relCarregar();
}
async function modLigar(ligar) {
  if (!ligar && !await perguntar("Desligar o mod?\n\nO jogo vai abrir sem nada do app dentro dele (cards, barracas, tocaia no mapa, comandos do cão). Dá para ligar de novo aqui. Feche o jogo antes.", "Desligar")) return;
  const r = await post("/api/mod_ligar", { ligar });
  moAviso(r.ok ? (r.desligado ? "Mod desligado. Pode abrir o jogo." : "Mod ligado de novo. Abra o jogo.") : (r.erro || "Não deu certo."), r.ok ? "ok" : "erro");
  if (r.ok) setTimeout(abrirInstalacao, 800);
}
async function compatTestar() {
  const r = await post("/api/compat/testar", {});
  moAviso(r.msg || "Pedido enviado.");
}
async function compatRelatar() {
  const r = await post("/api/compat/relatar", {});
  moAviso(r.ok ? "Relatório enviado. Obrigado!" : (r.erro || "Não deu para enviar."), r.ok ? "ok" : "erro");
}
async function relCarregar() {
  const el = document.getElementById("rel-lista");
  if (!el) return;
  let r;
  try { r = await (await fetch("/api/relatos")).json(); } catch { r = { ok: false }; }
  if (!r.ok) { el.innerHTML = `<small>${esc(r.erro || "Sem conexão para buscar as respostas.")}</small>`; return; }
  if (!r.relatos.length) { el.innerHTML = ""; return; }
  const st = { novo: "enviado", visto: "visto", resolvido: "resolvido ✔", descartado: "arquivado" };
  el.innerHTML = `<h5>Seus envios</h5>` + r.relatos.map(x => `<div class="rel-i"><b>${x.tipo === "erro" ? "Erro" : "Sugestão"} · ${new Date(x.criado).toLocaleDateString("pt-BR")} · ${st[x.status] || x.status}</b>
      <span>${esc(x.texto)}</span>${x.resposta ? `<em>Resposta: ${esc(x.resposta)}</em>` : ""}</div>`).join("");
}
async function relEnviar() {
  const texto = document.getElementById("rel-texto").value.trim();
  if (!texto) return moAviso("Escreva o que aconteceu ou a sua ideia.", "erro");
  const r = await post("/api/relatos", { tipo: document.getElementById("rel-tipo").value, texto, anexar: document.getElementById("rel-anexar").checked });
  if (!r.ok) return moAviso(r.erro || "Não deu para enviar.", "erro");
  document.getElementById("rel-texto").value = "";
  moAviso("Enviado. Obrigado! A resposta aparece aqui mesmo.");
  relCarregar();
}
function instFechar() { if (!inst || !inst.pronto) sessionStorage.setItem("hs3_inst_pulou", "1"); moFecharModal(); }

async function instProcurar() {
  moAviso("Escolha a pasta na janela do Windows (pode estar atrás deste app)…");
  const r = await post("/api/instalacao", { acao: "procurar" });
  if (!r.ok) return moAviso(r.erro, "erro");
  instPasta = r.pasta; inst = r.situacao; desenharInstalacao();
}
async function instConferir() {
  instPasta = $("inst-pasta").value.trim();
  const r = await post("/api/instalacao", { acao: "usar", pasta: instPasta });
  if (r.ok) { inst = r.situacao; moAviso("Pasta salva.", "ok"); return desenharInstalacao(); }
  try { inst = await (await fetch("/api/instalacao?pasta=" + encodeURIComponent(instPasta))).json(); } catch {}
  moAviso(r.erro, "erro");
  desenharInstalacao();
}
async function instInstalar() {
  instPasta = ($("inst-pasta") || {}).value?.trim() || instPasta;
  moAviso("Instalando…");
  const r = await post("/api/instalacao", { acao: "instalar", pasta: instPasta });
  if (!r.ok) return moAviso(r.erro, "erro");
  inst = r.situacao;
  moAviso("Instalado! Abra o jogo pela Steam.", "ok");
  desenharInstalacao();
}
async function instZerar() {
  if (!await perguntar("Começar do zero no app? Contratos, abates e patente voltam ao início (uma cópia fica guardada na pasta do programa).")) return;
  const r = await post("/api/instalacao", { acao: "zerar" });
  if (!r.ok) return moAviso(r.erro || "Não deu certo.", "erro");
  moFecharModal();
  document.querySelector(".jogo-novo")?.remove();
  moAviso(`Pronto: app zerado. Cópia guardada em ${r.copia}.`, "ok");
  atualizar();
}

// no celular (outro aparelho) não tem instalação nem ajustes: isso é só no PC
const NO_PC = ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname);
if (!NO_PC) document.body.classList.add("remoto");
else verificarInstalacao();
