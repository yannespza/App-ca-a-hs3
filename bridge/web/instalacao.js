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
  const visual = `<div class="inst-passo"><span class="inst-marca">${imgMapa("DA_Customization_MapIconData", "🎨")}</span><div><h4>Visual do app</h4>
      <p>Seis visuais (Rancho, Cabana à noite, Caderno de campo, Tático, Placa de parque e Mapa em tela cheia). Troca na hora, sem fechar o app nem o jogo; cada aparelho guarda o seu.
      Em uso aqui: <b>${esc((VISUAIS.find(v => v[0] === visualAtual()) || [, "Rancho"])[1])}</b>.</p>
      <button class="kit-btn" onclick="abrirVisuais()">Escolher o visual</button></div></div>`;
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
      Os avisos de som dos animais e de indício descoberto (bebida, alimentação, descanso e circulação) também viram cards do app, com o que o som quer dizer e quantas zonas daquele tipo você já achou.
      Ligado de fábrica. Se notar algum problema, desligue aqui. Só no PC. Vale a partir da próxima vez que abrir o jogo.</p>
      <label class="opcao-hud"><input type="checkbox" ${cardOn && (ultimoEstado || {}).config?.cards_situacao !== false ? "checked" : ""} onchange="cardsDoApp(this.checked)"><span>Cards do app no jogo</span></label>
      <p>Escolha quais cards aparecem. Um tipo desligado volta a mostrar o aviso normal do jogo.</p>
      ${[["card_tipo_som", "Card de som dos animais"], ["card_tipo_rastro", "Card de pegada e rastro"], ["card_tipo_zona", "Card de zona (comer, beber, descansar)"],
         ["card_aviso_correndo", "Aviso \"você está correndo\" no card de som"]].map(([k, t]) =>
        `<label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.[k] !== false ? "checked" : ""} onchange="post('/api/config', { chave: '${k}', valor: this.checked })"><span>${t}</span></label>`).join("")}
      <p>Mapa leve: zonas, bandos, pontos e selos são desenhados de uma vez só, e o zoom fica bem mais rápido (principalmente no celular). Se algo parecer diferente, desligue aqui para voltar ao jeito de antes. Vale só para este aparelho (PC e celular têm cada um o seu).</p>
      <label class="opcao-hud"><input type="checkbox" ${MAPA_LEVE ? "checked" : ""} onchange="trocarMapaLeve(this.checked)"><span>Mapa leve</span></label>
      <p>Zonas de cada animal: a ficha (no jogo e no mapa) mostra as zonas do bando do animal (comer, beber, dormir) com a distância e os horários, e o mapa liga o animal a elas quando você clica nele.</p>
      <label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.zonas_por_animal !== false ? "checked" : ""} onchange="post('/api/config', { chave: 'zonas_por_animal', valor: this.checked })"><span>Mostrar as zonas de cada animal</span></label>
      <label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.agenda_na_ficha !== false ? "checked" : ""} onchange="post('/api/config', { chave: 'agenda_na_ficha', valor: this.checked })"><span>Agenda do dia na ficha do animal (quando a espécie come e dorme, e o que faz agora)</span></label>
      <label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.bandos_memoria !== false ? "checked" : ""} onchange="post('/api/config', { chave: 'bandos_memoria', valor: this.checked })"><span>Ler a simulação dos bichos na memória do jogo (só leitura): bandos ao vivo, espreita na reserva toda, aprender os bandos sem sair do lugar, troféus acompanhados e manejo ao vivo</span></label>
      <label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.emboscada_no_jogo !== false ? "checked" : ""} onchange="post('/api/config', { chave: 'emboscada_no_jogo', valor: this.checked })"><span>Espreita no mapa do jogo (rota, ponto de espera e zona)</span></label>
      <label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.aviso_chegada_emboscada !== false ? "checked" : ""} onchange="post('/api/config', { chave: 'aviso_chegada_emboscada', valor: this.checked })"><span>Resumo falado ao chegar no círculo da espreita (vento e se o bicho ainda vai para lá)</span></label>
      <label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.relevo_jogo !== false ? "checked" : ""} onchange="post('/api/config', { chave: 'relevo_jogo', valor: this.checked })"><span>Medir no jogo o relevo e a visão do ponto da espreita (só leitura)</span></label>
      <label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.aviso_bandos_aprendidos !== false ? "checked" : ""} onchange="post('/api/config', { chave: 'aviso_bandos_aprendidos', valor: this.checked })"><span>Avisar quando aprender os bandos da área onde você está (só texto; é o que acerta a zona da espreita)</span></label>
      <label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.aviso_camera_tocaia !== false ? "checked" : ""} onchange="post('/api/config', { chave: 'aviso_camera_tocaia', valor: this.checked })"><span>Aviso falado das câmeras da reserva quando o bicho chega perto da zona da espreita (diz de que lado ele vem, sem a distância)</span></label>
      <label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.descobrir_zonas_jogo === true ? "checked" : ""} onchange="post('/api/config', { chave: 'descobrir_zonas_jogo', valor: this.checked })"><span>Marcar no mapa do jogo as zonas dos bandos aprendidos (desligado: em 05/12 o jogo fechou no momento dessa marcação)</span></label>
      <label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.missao_tocaia_earl !== false ? "checked" : ""} onchange="post('/api/config', { chave: 'missao_tocaia_earl', valor: this.checked })"><span>Missão urgente do Earl para troféu veterano (abater e empalhar antes que morra de velhice)</span></label>
      <p>Avisos falados: só na missão urgente do veterano (oferta e resumo da zona ao aceitar), ao chegar no círculo da espreita (vento e se o bicho ainda vai para lá ou se algo o assustou), quando as câmeras da reserva veem o bicho chegando à zona e no fim da espreita. Os outros avisos são só texto. Cada aparelho escolhe se fala (de fábrica, só o celular fala); aqui vale para este aparelho.</p>
      <label class="opcao-hud"><input type="checkbox" ${falarAqui() ? "checked" : ""} onchange="falarAquiTrocar(this.checked)"><span>Falar neste aparelho</span></label>
      <p>Barraca 3D: cada barraca montada pelo botão "Barraca" do app aparece no jogo como uma barraca de lona verde, 10 m à sua frente, com colisão.
      Desmontar no app tira ela do jogo. Com isso ligado, os Esconderijos portáteis saem da loja do jogo.</p>
      <label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.barraca_fisica !== false ? "checked" : ""} onchange="post('/api/config', { chave: 'barraca_fisica', valor: this.checked })"><span>Mostrar as barracas do app no jogo (3D)</span></label>
      <p>Modo raiz (imersão): para caçar "no escuro". O mapa do app (no PC e no celular) para de mostrar os animais, as zonas com bicho, os bandos e os feridos, e a Espreita fica desligada; continuam o seu GPS, o vento, as barracas e os contratos. Contrato aceito e terminado com o modo raiz ligado paga 25% a mais (desligar no meio tira o bônus dos contratos em andamento). Cada abate feito com ele ligado conta como "modo raiz" no placar e nos desafios.</p>
      <label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.imersao === true ? "checked" : ""} onchange="post('/api/config', { chave: 'imersao', valor: this.checked })"><span>Modo raiz (imersão)</span></label>
      <p>Pouso seguro no teleporte: a viagem do app chega um pouco acima do chão, você fica parado no ar enquanto o terreno do lugar carrega (até 12 s) e só então é posto em pé no chão. Evita nascer dentro da terra ou cair do alto. Vale na próxima vez que abrir o jogo.</p>
      <label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.pouso_seguro !== false ? "checked" : ""} onchange="post('/api/config', { chave: 'pouso_seguro', valor: this.checked })"><span>Pouso seguro no teleporte</span></label>
      <p>Comandos do cão por voz: com o jogo na frente, segure <b>${esc(((ultimoEstado || {}).config?.voz_cao_status || {}).tecla_rotulo || "N")}</b>, espere o bipe e fale: "vem", "junto", "fica", "vai lá" (onde você mira), "examina" (procura na região, mesmo sem rastro), "muito bem" valem para todo cão; o comando especial muda com a raça do cão que está com você (Labrador: "busca"; Coonhound e Foxhound: "pega", "pega pega"; Bávaro: "cheira isso"; Braco: "procura"; Beagle: "persegue"). Assobiar também chama o cão. Bipe agudo ao soltar = comando enviado; bipe grave = não entendeu. Usa o reconhecimento de fala do próprio Windows, em português, sem internet e sem baixar nada. Com a chave do Gemini (Ajustes › Pergunte ao Earl), quando o Windows não entender, o Gemini tenta. Use fone com microfone.</p>
      <label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.voz_cao === true ? "checked" : ""} onchange="post('/api/config', { chave: 'voz_cao', valor: this.checked })"><span>Comandos do cão por voz</span></label>
      ${vozCaoStatus()}
      ${lunetaTeclaEscolha()}
      ${earlBloco()}
      <label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.cao_alcance_maior ? "checked" : ""} onchange="post('/api/config', { chave: 'cao_alcance_maior', valor: this.checked })"><span>Cães com alcance maior (150 m)</span></label>
      <p><small>Ligado: até 150 m o cão atende o seu comando (de fábrica: 80 m), fareja e enxerga animais (de fábrica: faro 80 m,
      visão 55 m) e faz o acuar e o traz (de fábrica: acuar 100 m, traz 40 m). O ouvido fica nos 250 m do jogo. Vale na hora, só enquanto o jogo está aberto; desligar volta aos números do jogo. Não mexe no save.</small></p></div></div>`;
  const autoOn = (ultimoEstado || {}).config?.relatos_auto !== false;
  const relato = `<div class="inst-passo"><span class="inst-marca">✉</span><div><h4>Erros e sugestões</h4>
      <p>Mande direto para quem cuida do app. Com "Enviar erros para correção" ligado, os erros técnicos vão sozinhos e cada envio leva junto a versão, se o jogo e o mod estavam rodando e o fim do registro do app (sem nada pessoal).</p>
      <div class="rel-form"><select id="rel-tipo"><option value="erro">Erro</option><option value="sugestao">Sugestão</option></select>
        <textarea id="rel-texto" rows="4" maxlength="4000" placeholder="O que aconteceu? O que você esperava? (ou a sua ideia)"></textarea>
        <button class="kit-btn" onclick="relEnviar()">Enviar</button></div>
      <div id="rel-lista"><small>Carregando os seus envios…</small></div>
      <label class="opcao-hud"><input type="checkbox" ${autoOn ? "checked" : ""} onchange="post('/api/config', { chave: 'relatos_auto', valor: this.checked })"><span>Enviar erros para correção (sozinho, com os dados técnicos; nada pessoal)</span></label>
      <label class="opcao-hud"><input type="checkbox" ${(ultimoEstado || {}).config?.versoes_teste === true ? "checked" : ""} onchange="post('/api/config', { chave: 'versoes_teste', valor: this.checked })"><span>Receber versões de teste (chegam na hora, antes de serem liberadas para todos; podem ter erros)</span></label></div></div>`;
  const fiscOn = (ultimoEstado || {}).config?.fiscal_manejo !== false;
  const mjOn = (ultimoEstado || {}).config?.manejo_no_jogo !== false;
  const mjJogo = `<div class="inst-passo"><span class="inst-marca">☰</span><div><h4>Manejo na caixa de objetivos do jogo</h4>
      <p>Mostra, junto dos contratos do Earl, a cota da espécie que você acabou de marcar, os defesos ativos e um aviso curto quando o jogo salva (censo).</p>
      <label class="opcao-hud"><input type="checkbox" ${mjOn ? "checked" : ""} onchange="post('/api/config', { chave: 'manejo_no_jogo', valor: this.checked })"><span>Mostrar o manejo no jogo</span></label></div></div>`;
  const fisc = `<div class="inst-passo"><span class="inst-marca">${imgTag("NPC.Vendor.Ranger", "⚖")}</span><div><h4>Fiscal do manejo</h4>
      <p>Usa o censo da reserva para multar abates que prejudicam a população: $300 pelo melhor macho do bando (PROTEGER) e $200 por fêmea de espécie com poucas fêmeas. Só cobra se você tiver o dinheiro.</p>
      <label class="opcao-hud"><input type="checkbox" ${fiscOn ? "checked" : ""} onchange="post('/api/config', { chave: 'fiscal_manejo', valor: this.checked })"><span>Multas do fiscal</span></label></div></div>`;
  const cp = (ultimoEstado || {}).compat || {};
  const icone = g => g.pulado ? "–" : (g.ok ? "✓" : "✗");
  const avisosCp = [
    cp.mod_mudo ? "O jogo está aberto mas o mod não responde. Se o jogo acabou de atualizar, reinstale o mod (botão acima) e reabra o jogo." : "",
    cp.precisa_reler ? "O jogo mudou desde a última leitura dos dados (armas, munições, roupas, cães). Para trazer o que é novo, use o botão Ler os dados de novo, dentro de uma reserva." : "",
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
      ${cp.precisa_reler ? `<button class="kit-btn" onclick="compatReler(this)">Ler os dados de novo</button>` : ""}
      <p class="item-sub" style="margin-top:10px">${(ultimoEstado || {}).config?.mod_desligado
        ? "<b>O mod está desligado.</b> O jogo abre sem nada do app dentro dele (cards, barracas, espreita no mapa, comandos). O app continua lendo o save."
        : "Se uma atualização do jogo fizer ele fechar sozinho por causa do mod, desligue aqui e jogue sem mod até a próxima versão do app."}</p>
      <button class="kit-btn ${(ultimoEstado || {}).config?.mod_desligado ? "" : "sec"}" onclick="modLigar(${(ultimoEstado || {}).config?.mod_desligado ? "true" : "false"})">${(ultimoEstado || {}).config?.mod_desligado ? "Ligar o mod de novo" : "Desligar o mod (emergência)"}</button></div></div>`;
  // 17/12 (usuário, 11h18: "Botão de voltar para o save antes da história começar: OK"): só no PC e com o jogo fechado
  const histSec = `<div class="inst-passo"><span class="inst-marca">↩</span><div><h4>História: voltar para a cópia</h4><div id="inst-hist"><p class="item-sub">Carregando…</p></div></div></div>`;
  moModal(`<header class="mo-jan-topo"><div><h3>${NO_PC ? "Instalação e ajustes" : "Ajustes"}</h3><small>HS3 Companion ${esc((ultimoEstado || {}).versao || "")} · as atualizações chegam pelo botão “Procurar atualização”</small></div>
      <button class="mo-x" onclick="instFechar()">✕</button></header>
    <div class="mo-jan-corpo inst">${NO_PC ? jogo + mod + usar : ""}${visual}${compatSec}${NO_PC ? histSec : ""}${relato}${card}${fisc}${mjJogo}${NO_PC ? zero : ""}</div>
    <footer class="mo-jan-rodape">${s.pronto ? `<button class="ok" onclick="instFechar()">Fechar</button>` : `<button class="sec" onclick="instFechar()">Fazer isso depois</button>`}</footer>`);  relCarregar();
  if (typeof hiAjustes === "function") hiAjustes();
}
// 08/12: depois de uma atualização do jogo, relê fotos, cães, armas, roupas e itens (o botão do Diário só aparece na 1ª vez)
async function compatReler(botao) {
  const r = await post("/api/exportar_dados", {});
  if (r.ok) { botao.disabled = true; botao.textContent = "Lendo dados do jogo… (uns 10 a 15 minutos)"; }
  else moAviso(r.erro || "O jogo não respondeu.", "erro");
}
async function modLigar(ligar) {
  if (!ligar && !await perguntar("Desligar o mod?\n\nO jogo vai abrir sem nada do app dentro dele (cards, barracas, espreita no mapa, comandos do cão). Dá para ligar de novo aqui. Feche o jogo antes.", "Desligar")) return;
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
  const r = await post("/api/relatos", { tipo: document.getElementById("rel-tipo").value, texto, anexar: (ultimoEstado || {}).config?.relatos_auto !== false });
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

// no celular (outro aparelho): os Ajustes abrem, sem a instalação (pasta do jogo, mod e "começar do zero" são só no PC)
const NO_PC = ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname);
if (!NO_PC) document.body.classList.add("remoto");
else verificarInstalacao();

// 03/12: uma opção liga/desliga a ficha e os cards de som e de indício
async function cardsDoApp(on) {
  await post("/api/config", { chave: "card_no_jogo", valor: on });
  await post("/api/config", { chave: "cards_situacao", valor: on });
}

// 09/12: situação dos comandos do cão por voz (Ajustes)
function vozCaoStatus() {
  const v = (ultimoEstado || {}).config?.voz_cao_status;
  if (!v || !v.ligado) return "";
  const u = v.ultimo;
  const det = u && !u.acao ? [u.respondeu === false ? "o Windows não respondeu" : "", u.status && u.status !== "Success" ? "situação: " + u.status : "",
    u.confianca ? "certeza: " + u.confianca : "", u.msg ? "erro: " + String(u.msg).slice(0, 140) : "", u.segurou_s != null ? `segurou N ${String(u.segurou_s).replace(".", ",")} s` : ""].filter(Boolean).join(" · ") : "";
  const ult = u ? ` Último: ${u.texto ? `"${esc(u.texto)}"` : "nada reconhecido"}${u.acao ? " → enviado" : ""}.${det ? ` <small>(${esc(det)})</small>` : ""}` : "";
  const inf = v.info || {};
  const tec = inf.idioma ? ` <small>(${esc(inf.idioma)}${inf.restricoes != null && inf.restricoes >= 0 ? ` · ${inf.restricoes} lista${inf.restricoes === 1 ? "" : "s"} de palavras` : ""}${inf.jeito ? " · " + esc(inf.jeito) : ""})</small>` : "";
  if (v.erro) return `<p style="color:#b3261e">Voz do cão: ${esc(v.erro)}${ult}</p>`;
  const cao = v.cao || v.tipo ? `<p><b>${esc(v.cao || "Seu cão")}</b>${v.tipo ? ` · ${esc(v.tipo)}` : ""}</p>` : "<p>Sem cão em campo: valem as palavras de sempre.</p>";
  const pal = (v.palavras || []).map(p => `<li><b>${esc(p.acao)}:</b> ${p.frases.map(f => `"${esc(f)}"`).join(", ")}</li>`).join("");
  const rot = esc(v.tecla_rotulo || "N");
  return `<p>${v.pronto ? `Voz do cão pronta: segure ${rot} no jogo.` + tec : "Voz do cão abrindo o reconhecedor do Windows…"}${ult}</p>${vozTeclaEscolha(v)}${cao}${pal ? `<ul class="voz-palavras">${pal}</ul>` : ""}`;
}

// 10/12 (usuário: "tecla H que tira e põe a luneta da arma na mão, liga e desliga"): a tecla da luneta.
function lunetaTeclaEscolha() {
  const c = (ultimoEstado || {}).config || {};
  const v = c.luneta_teclas;
  if (!v) return "";
  const livres = v.livres || [];
  const ops = k => `<option value="${esc(k.k)}" ${k.k === v.tecla ? "selected" : ""}>${esc(k.rotulo)}${k.ocupada ? ` — no jogo: ${esc(k.ocupada)}` : ""}</option>`;
  const sug = v.teclas.filter(k => livres.includes(k.k) || k.k === v.tecla).sort((a, b) => livres.indexOf(a.k) - livres.indexOf(b.k));
  const resto = v.teclas.filter(k => !sug.includes(k));
  const rot = (v.teclas.find(k => k.k === v.tecla) || {}).rotulo;
  const aviso = v.ocupada ? `<p style="color:#b3261e">A tecla ${esc(rot)} também faz algo no jogo (${esc(v.ocupada)}). Escolha uma das livres.</p>` : "";
  return `<div class="voz-tecla"><p><b>Luneta na tecla:</b> com a arma na mão, aperte ${v.tecla ? `<b>${esc(rot)}</b>` : "a tecla"} para tirar a luneta (mira aberta) e de novo para pôr a mesma luneta de volta. A arma é guardada e puxada na hora; a troca fica salva na mochila do jogo. Não precisa ligar a voz.</p>
      <label>Tecla da luneta: <select onchange="post('/api/config', { chave: 'luneta_tecla', valor: this.value })">
      <option value="" ${v.tecla ? "" : "selected"}>Desligada</option>
      <optgroup label="Livres no jogo">${sug.map(ops).join("")}</optgroup><optgroup label="Outras">${resto.map(ops).join("")}</optgroup></select></label>
      ${detectarBtn("luneta_tecla")}${aviso}</div>`;
}

// 21/12 (usuário: "só perguntas ao Earl por enquanto ... Coloque a opção de escolher a tecla em ajustes e podendo clicar
// na tecla pra reconhecer no app. Ou botão do mouse."): Pergunte ao Earl, com a chave grátis do Gemini do próprio usuário.
// 21/12 19h37 (usuário: "Coloque um medidor de volume nos ajustes pra poder nivelar o som da voz. Tá muito alto")
function volumeVoz(chave, qual, nome, dica, v) {
  return `<div class="volume-voz"><label for="${chave}"><b>${nome}</b> <small>${dica}</small></label>
      <input type="range" id="${chave}" min="0" max="100" step="5" value="${v}" oninput="$('${chave}-n').textContent = this.value + '%'" onchange="volumeMudou('${chave}', '${qual}', +this.value)">
      <output id="${chave}-n">${v}%</output>
      <button class="kit-btn sec" onclick="post('/api/earl_teste', { volume: '${qual}' })">Ouvir</button></div>`;
}
async function volumeMudou(chave, qual, valor) {
  const r = await post("/api/config", { chave, valor });
  if (!r || !r.ok) return moAviso("Não consegui guardar o volume.", "erro");
  post("/api/earl_teste", { volume: qual });
}
function earlBloco() {
  const e = ((ultimoEstado || {}).config || {}).earl;
  if (!e) return "";
  const livres = e.livres || [];
  const ops = k => `<option value="${esc(k.k)}" ${k.k === e.tecla ? "selected" : ""}>${esc(k.rotulo)}${k.ocupada ? ` — no jogo: ${esc(k.ocupada)}` : ""}</option>`;
  const sug = e.teclas.filter(k => livres.includes(k.k) || k.k === e.tecla).sort((a, b) => livres.indexOf(a.k) - livres.indexOf(b.k));
  const resto = e.teclas.filter(k => !sug.includes(k));
  const aviso = e.ocupada ? `<p style="color:#b3261e">A tecla ${esc(e.rotulo)} também faz algo no jogo (${esc(e.ocupada)}). Escolha uma das livres.</p>` : "";
  const conv = (e.conversa || []).map(c => `<li><small>${new Date(c.ts * 1000).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}</small>
      ${c.pergunta ? `<b>Você:</b> ${esc(c.pergunta)}<br>` : ""}<b>Earl:</b> ${esc(c.resposta)}</li>`).join("");
  return `<div class="voz-tecla earl-bloco"><h4>Pergunte ao Earl</h4>
      <p>No jogo, segure <b>${e.tecla ? esc(e.rotulo) : "a tecla escolhida"}</b>, espere o bipe, pergunte e solte. O Earl responde falando${e.voz_pc ? "" : " (ligue a voz no PC abaixo)"}.
      Vale qualquer coisa que o app lê: onde está um animal, qual arma usar, se o tiro foi bom, a missão e a história (só até onde você chegou).
      Ele só fala quando você pergunta. Usa a IA Gemini com a sua chave grátis (crie em aistudio.google.com › Get API key). Vai junto só o que o app sabe do jogo; na conta grátis o Google pode usar o que recebe para melhorar os produtos dele.</p>
      <label class="opcao-hud"><input type="checkbox" ${e.ligado ? "checked" : ""} onchange="post('/api/config', { chave: 'earl_ia', valor: this.checked }).then(atualizar)"><span>Pergunte ao Earl</span></label>
      ${earlAoVivo(e)}
      <details class="earl-tutorial"><summary>Como conseguir a chave grátis do Gemini (2 minutos)</summary><ol>
        <li>No navegador, abra <b>aistudio.google.com/apikey</b> e entre com a sua conta Google.</li>
        <li>Clique em <b>Create API key</b> (Criar chave de API). Se pedir, dê um nome (ex.: Earl) e escolha ou crie um projeto.</li>
        <li>Clique em <b>Create key</b> e depois no ícone de copiar ao lado da chave.</li>
        <li>Volte aqui, cole no campo abaixo e toque em <b>Salvar chave</b>. Depois, <b>Testar a chave</b>.</li></ol>
        <p><small>É de graça e não pede cartão: o plano grátis tem um limite de perguntas por dia, que volta às 5h (horário de Brasília). Não passe a sua chave para ninguém. Se já usa uma chave do Gemini em outro app, pode usar a mesma; ela só divide o limite do dia.</small></p></details>
      <div class="rel-form"><input id="earl-chave" type="password" autocomplete="off" placeholder="${e.chave ? `Chave salva (termina em ${esc(e.chave_fim)})` : "Cole aqui a chave do Gemini"}">
        <button class="kit-btn sec" onclick="earlChave()">Salvar chave</button>
        <button class="kit-btn sec" ${e.chave ? "" : "disabled"} onclick="earlTeste(this)">Testar a chave</button></div>
      <label>Tecla para perguntar: <select onchange="post('/api/config', { chave: 'earl_tecla', valor: this.value }).then(atualizar)">
      <option value="" ${e.tecla ? "" : "selected"}>Nenhuma (só por escrito)</option>
      <optgroup label="Livres no jogo">${sug.map(ops).join("")}</optgroup><optgroup label="Outras">${resto.map(ops).join("")}</optgroup></select></label>
      ${detectarBtn("earl_tecla")}${aviso}
      <label class="opcao-hud"><input type="checkbox" ${e.voz_pc ? "checked" : ""} onchange="post('/api/config', { chave: 'earl_voz_pc', valor: this.checked })"><span>O Earl fala a resposta no PC (voz do Windows, em português)</span></label>
      <label class="opcao-hud"><input type="checkbox" ${e.acoes ? "checked" : ""} onchange="post('/api/config', { chave: 'earl_acoes', valor: this.checked }).then(atualizar)"><span>O Earl também faz o que você manda</span></label>
      <details class="earl-tutorial"><summary>O que dá para mandar</summary><ul>
        <li>"Troca a arma do espaço 1 para espingarda com munição para faisão"</li>
        <li>"Põe munição de uapiti no rifle" · "Tira a luneta do espaço 2" · "Põe um silenciador"</li>
        <li>"Põe o chamador de pato no espaço 5" · "Tira o telêmetro"</li>
        <li>"Monta a mochila da missão" · "Veste a roupa da missão" · "Monta a mochila para lobo"</li>
        <li>"Aceita o contrato do lobo" · "Marca no mapa o carneiro mais perto"</li>
        <li>"Desfaz" volta a mochila para como estava</li></ul>
        <p><small>Ele muda só o que você pedir. Para comprar algo que falta, pergunta antes e espera o seu sim.</small></p></details>
      <h5>Volume da voz (no PC)</h5>
      ${volumeVoz("volume_earl", "earl", "Voz do Earl", "respostas e avisos", e.volume)}
      ${volumeVoz("volume_narracao", "narracao", "Narração da história", "cards no jogo e botão Ouvir", e.volume_narracao)}
      <p><small>Ao soltar o controle, o PC toca alguns segundos de uma fala no volume novo. Não gasta a chave.</small></p>
      <h5>O que mais usa a sua chave</h5>
      <p><small>Sem chave, sem internet ou quando a cota do dia acaba, tudo isto volta sozinho a funcionar como antes.</small></p>
      <label class="opcao-hud"><input type="checkbox" ${e.avisos_voz ? "checked" : ""} onchange="post('/api/config', { chave: 'earl_avisos_voz', valor: this.checked })"><span>Avisos falados na voz do Earl (no PC): espreita, missão urgente e alvo abatido, com as palavras dele. Precisa da conexão sempre ligada; sem ela, o aviso sai como antes</span></label>
      <label class="opcao-hud"><input type="checkbox" ${e.voz_cao_gemini ? "checked" : ""} onchange="post('/api/config', { chave: 'gemini_voz_cao', valor: this.checked })"><span>Comandos do cão por voz: quando o Windows não entender (ex.: "pega pega"), o Gemini tenta entender. Leva 1 a 5 segundos; "vai lá" continua só pelo Windows</span></label>
      <label class="opcao-hud"><input type="checkbox" ${e.narracao ? "checked" : ""} onchange="post('/api/config', { chave: 'narracao_historia', valor: this.checked }).then(atualizar)"><span>Narração da história: as telas e as missões de A Linhagem lidas em voz alta, com uma voz para o narrador e outra para cada personagem (botão Ouvir na aba História). Cada texto usa a chave uma vez só: o áudio fica guardado no PC</span></label>
      <label class="opcao-hud"><input type="checkbox" ${e.narracao_no_jogo ? "checked" : ""} ${e.narracao ? "" : "disabled"} onchange="post('/api/config', { chave: 'narracao_no_jogo', valor: this.checked })"><span>Ler também dentro do jogo, junto com os cards da história (o card fica na tela enquanto a voz lê)</span></label>
      <label class="opcao-hud"><input type="checkbox" ${e.contratos_gemini ? "checked" : ""} onchange="post('/api/config', { chave: 'gemini_contratos', valor: this.checked })"><span>Contratos com pedido de morador: cada contrato novo ganha quem da região pediu e por quê (texto do Gemini). A regra e o pagamento continuam sendo os do app. Um pedido serve para todas as ofertas novas</span></label>
      <div class="rel-form"><input id="earl-pergunta" maxlength="500" placeholder="Ou escreva a pergunta aqui" onkeydown="if(event.key==='Enter')earlPerguntar(this)">
        <button class="kit-btn" ${e.ligado && e.chave ? "" : "disabled"} onclick="earlPerguntar(document.getElementById('earl-pergunta'))">Perguntar</button></div>
      ${conv ? `<ul class="earl-conversa">${conv}</ul>` : ""}
      ${e.chave ? earlUso(e.uso) : ""}</div>`;
}
// 21/12: quanto deste app já foi para o Gemini hoje (o Google não informa pela API quanto falta)
function earlUso(u) {
  if (!u) return "";
  const zera = new Date(u.zera_em * 1000).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  const usos = (u.usos || []).map(x => `<tr><td>${esc(x.nome)}</td><td>${x.pedidos}</td></tr>`).join("");
  const mods = (u.modelos || []).map(m => `<tr><td>${esc(m.modelo)}</td><td>${m.pedidos}</td><td>${m.cota_dia ? `<b style="color:#b3261e">acabou a cota de hoje</b>` : m.cota_minuto ? `${m.cota_minuto}× “espere um minuto”` : "ok"}</td></tr>`).join("");
  const av = u.ao_vivo || {};
  const sem = (u.semana || []).map(d => `${esc(d.dia.slice(8, 10) + "/" + d.dia.slice(5, 7))}: ${d.pedidos}${d.falas_ao_vivo ? ` + ${d.falas_ao_vivo} ao vivo` : ""}`).join(" · ");
  return `<details class="earl-uso" open><summary><b>Uso do Gemini hoje</b> (deste app): ${u.total} pedido${u.total === 1 ? "" : "s"}${av.falas ? ` + ${av.falas} fala${av.falas === 1 ? "" : "s"} ao vivo` : ""}. Zera às ${zera}.</summary>
      ${u.esgotados && u.esgotados.length ? `<p style="color:#b3261e">Cota de hoje acabou em: ${u.esgotados.map(esc).join(", ")}. O app passa sozinho para os outros modelos.</p>` : ""}
      ${usos ? `<table class="earl-uso-tab"><tr><th>Uso</th><th>Pedidos</th></tr>${usos}</table>` : `<p><small>Nenhum pedido hoje.</small></p>`}
      ${mods ? `<table class="earl-uso-tab"><tr><th>Modelo</th><th>Pedidos</th><th>Cota</th></tr>${mods}</table>` : ""}
      <p><small>Conexão ao vivo hoje: ${av.conexoes || 0} conexão(ões), ${av.falas || 0} fala(s)${av.quedas_cota ? `, <b style="color:#b3261e">${av.quedas_cota} queda(s) por cota</b>` : ""}. Ela tem limites próprios do Google, à parte dos pedidos.</small></p>
      ${sem ? `<p><small>Últimos dias: ${sem}</small></p>` : ""}
      <p><small>O Google não informa pela API quanto falta. O limite de cada modelo e o total (inclusive o que outro app gasta com a mesma chave, como o engenheiro do AMS2) estão em <b>aistudio.google.com/rate-limit</b>. A cota é por modelo e zera à meia-noite do horário do Pacífico.</small></p></details>`;
}
function earlAoVivo(e) {
  const v = e.ao_vivo;
  const st = !e.ligado || !e.chave ? "" : !e.ao_vivo_ligado ? "desligada (cada pergunta abre uma conexão nova, mais lenta)"
    : !v ? "liga sozinha quando o jogo abre (ou depois de uma pergunta escrita)" : v.pronto ? `<b style="color:#2e7d32">conectada</b> (${esc(v.modelo || "")})` : v && v.erro ? `religando… <small>(${esc(String(v.erro).slice(0, 160))})</small>` : "ligando…";
  return `<label class="opcao-hud"><input type="checkbox" ${e.ao_vivo_ligado ? "checked" : ""} onchange="post('/api/config', { chave: 'earl_ao_vivo', valor: this.checked }).then(atualizar)"><span>Conexão sempre ligada (como o engenheiro do AMS2): respostas mais rápidas, com a voz do Earl; se cair, liga de novo sozinha</span></label>
      ${st ? `<p><small>Conexão ao vivo: ${st}</small></p>` : ""}`;
}
async function earlChave() {
  const i = document.getElementById("earl-chave");
  const v = (i.value || "").trim();
  if (!v) return moAviso("Cole a chave primeiro.", "erro");
  const r = await post("/api/config", { chave: "gemini_chave", valor: v });
  i.value = "";
  moAviso(r && r.ok ? "Chave salva." : "Não deu para salvar a chave.", r && r.ok ? "" : "erro");
  atualizar();
}
async function earlTeste(btn) {
  btn.disabled = true;
  moAviso("Testando a chave do Gemini…");
  const r = await post("/api/earl_teste", {});
  btn.disabled = false;
  if (r && r.ok) moAviso(`Chave funcionando (${r.modelo}, ${String(r.segundos).replace(".", ",")} s).`);
  else moAviso((r && r.erro) || "O teste não respondeu.", "erro");
}
async function earlPerguntar(campo) {
  const t = (campo.value || "").trim();
  if (!t) return;
  moAviso("O Earl está pensando…");
  const r = await post("/api/earl", { texto: t });
  if (r && r.ok) { campo.value = ""; moAviso("Earl: " + r.resposta); }
  else moAviso((r && r.erro) || "O Earl não respondeu.", "erro");
  atualizar();
}

// 19/12 21h40 (usuário: "Fazer o app reconhecer o botão ao clicar"): escolher a tecla apertando-a (teclado ou botão
// do meio/laterais do mouse). Só no PC: quem lê a tecla é o app no Windows.
function detectarBtn(chave) {
  if (!NO_PC) return "";
  return `<button class="kit-btn sec" onclick="detectarTecla('${chave}', this)">Escolher apertando</button>`;
}
async function detectarTecla(chave, btn) {
  const txt = btn.textContent;
  btn.disabled = true;
  btn.textContent = "Aperte a tecla ou o botão do mouse… (Esc cancela)";
  try {
    const r = await post("/api/detectar_tecla", { chave });
    if (r && r.ok) moAviso(`Tecla escolhida: ${r.rotulo}.`);
    else if (!(r && r.cancelado)) moAviso((r && r.erro) || "Não deu para ler a tecla.", "erro");
  } catch { moAviso("Não deu para ler a tecla.", "erro"); }
  btn.disabled = false;
  btn.textContent = txt;
  if (typeof atualizar === "function") atualizar();
}

// 10/12 (usuário: "escolher teclas já sugerindo teclas livres do jogo"): a tecla da voz. As livres vêm primeiro; as que o
// jogo usa aparecem com o que fazem lá (a lista vem do mod, já com o que você mudou nos controles do jogo).
function vozTeclaEscolha(v) {
  if (!v.teclas) return "";
  const livres = v.teclas_livres || [];
  const ops = k => `<option value="${esc(k.k)}" ${k.k === v.tecla ? "selected" : ""}>${esc(k.rotulo)}${k.ocupada ? ` — no jogo: ${esc(k.ocupada)}` : ""}</option>`;
  const sug = v.teclas.filter(k => livres.includes(k.k)).sort((a, b) => livres.indexOf(a.k) - livres.indexOf(b.k));
  const resto = v.teclas.filter(k => !livres.includes(k.k));
  const aviso = v.tecla_ocupada ? `<p style="color:#b3261e">A tecla ${esc(v.tecla_rotulo)} também faz algo no jogo (${esc(v.tecla_ocupada)}): ao segurar para falar, o jogo faz isso junto. Escolha uma das livres.</p>` : "";
  const sugTxt = livres.length ? `Livres no seu jogo: ${sug.map(k => `<b>${esc(k.rotulo)}</b>`).join(", ")}.` : "";
  const fonte = v.teclas_lidas_do_jogo ? "lidas do seu jogo" : "do jogo de fábrica (o app lê as suas ao entrar numa reserva)";
  return `<div class="voz-tecla"><label>Tecla para falar: <select onchange="post('/api/config', { chave: 'voz_cao_tecla', valor: this.value })">
      <optgroup label="Livres no jogo">${sug.map(ops).join("")}</optgroup><optgroup label="Outras">${resto.map(ops).join("")}</optgroup></select></label>
      ${detectarBtn("voz_cao_tecla")}
      <button class="kit-btn sec" onclick="post('/api/teclas_jogo', {}).then(r => moAviso(r && r.ok ? 'Lendo as teclas do jogo…' : 'Entre numa reserva com o jogo aberto.', r && r.ok ? '' : 'erro'))">Ler as teclas do jogo de novo</button>
      <p><small>${sugTxt} Teclas ${fonte}; as do carro não entram. Mudou os controles no jogo? Clique em "Ler as teclas do jogo de novo".</small></p>${aviso}</div>`;
}

// 12/12: liga/desliga o mapa leve (mapaleve.js); recarrega a página para o mapa ser montado do jeito escolhido
function trocarMapaLeve(ligar) {
  try { localStorage.setItem("hs3_mapa_leve", ligar ? "1" : "0"); } catch {}
  location.reload();
}
