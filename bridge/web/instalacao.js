// ---------------------------------------------------------------- Instalação e ajustes
// Primeira vez num PC: acha o jogo, instala o UE4SS e o mod, e guarda a pasta. Também: jogo novo do zero.
let inst = null, instPasta = "";

async function verificarInstalacao() {
  if (NO_JOGO) return;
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
  const prot = (ultimoEstado || {}).protecao || {};
  const mod = passo(s.mod && s.ue4ss, 2, "Mod no jogo",
    `<p>O app precisa do <b>UE4SS</b> (carregador de mods) e do mod <b>HS3Discovery</b> dentro do jogo. Os dois vêm dentro deste programa.
      ${s.ue4ss ? "UE4SS: instalado ✔" : "UE4SS: falta"} · ${s.mod ? (s.atualizado ? "mod: instalado e atualizado ✔" : "mod: instalado, mas é de outra versão") : "mod: falta"}</p>
     ${prot.ativa ? `<p class="inst-aviso">Bloqueado: o jogo tem ${esc(prot.nomes)}.</p>` : s.jogo_aberto ? `<p class="inst-aviso">Feche o jogo para instalar.</p>` : ""}
     <button class="kit-btn" ${s.jogo && !s.jogo_aberto && !prot.ativa ? "" : "disabled"} onclick="instInstalar()">${s.mod ? "Reinstalar / atualizar o mod" : "Instalar no jogo"}</button>`);
  const usar = passo(s.pronto, 3, "Pronto",
    s.pronto ? `<p>Tudo certo. Abra o jogo pela Steam e entre numa reserva: o app conecta sozinho. Na primeira vez, abra <b>Animais › Diário</b> e clique em “Ler dados do jogo”.</p>
                <p>Save do jogo: ${s.save ? `<code>${esc(s.save)}</code> (o app não mexe nele)` : "não encontrado ainda (aparece depois de jogar a primeira vez)"}</p>`
             : `<p>Depois de instalar, o app guarda a pasta e não pergunta mais.</p>`);
  const cfg = (ultimoEstado || {}).config || {}, carr = (ultimoEstado || {}).carreira;
  const cp = (ultimoEstado || {}).compat || {};
  const icone = g => g.pulado ? "–" : (g.ok ? "✓" : "✗");
  const avisosCp = [
    cp.mod_mudo ? "O jogo está aberto mas o mod não responde. Se o jogo acabou de atualizar, reinstale o mod (em Instalação, nesta mesma aba) e reabra o jogo." : "",
    cp.precisa_reler ? "O jogo mudou desde a última leitura dos dados (armas, munições, roupas, cães). Para trazer o que é novo, use o botão Ler os dados de novo, dentro de uma reserva." : "",
    (cp.censo_suspeito || []).length ? "O censo de " + cp.censo_suspeito.join(", ") + " veio num formato que o app não reconhece e foi ignorado (o jogo deve ter mudado o save)." : "",
    (cp.ruins || []).length ? "Desligado por segurança até a próxima versão do app: " + (cp.grupos || []).filter(g => cp.ruins.includes(g.grupo)).map(g => g.nome).join(", ") + "." : ""
  ].filter(Boolean);

  const geral = [ajBloco("Aparência", `<p>Visual em uso neste aparelho: <b>${esc((VISUAIS.find(v => v[0] === visualAtual()) || [, "Rancho"])[1])}</b></p>
      <button class="kit-btn" onclick="abrirVisuais()">Escolher o visual</button>
      ${ajOp(MAPA_LEVE, "trocarMapaLeve(this.checked)", "Mapa leve", "Zonas, bandos, pontos e selos são desenhados de uma vez só, e o zoom fica bem mais rápido (principalmente no celular). Se algo parecer diferente, desligue para voltar ao jeito de antes. Vale só para este aparelho (PC e celular têm cada um o seu).")}`,
      "São seis visuais: Rancho, Cabana à noite, Caderno de campo, Tático, Placa de parque e Mapa em tela cheia. A troca é na hora, sem fechar o app nem o jogo, e cada aparelho guarda o seu."),
    ajBloco("Atualizações", `<p>Versão do app: <b>${esc((ultimoEstado || {}).versao || "")}</b></p>
      ${ajCfg("versoes_teste", false, "Receber versões de teste", "Chegam na hora, antes de serem liberadas para todos; podem ter erros.")}`,
      "As versões novas chegam pelo botão “Procurar atualização”, no menu ☰ do alto da tela.")];

  const noJogo = [ajBloco("Cards e fichas", `
      ${ajOp(cfg.card_no_jogo !== false && cfg.cards_situacao !== false, "cardsDoApp(this.checked)", "Cards do app no jogo", "Ao marcar um animal no binóculo, o card \"Animal avistado\" do jogo vira a ficha do app (a mesma do mapa: peso, genética, ABATER/PROTEGER, alvejado). Os avisos de som dos animais e de indício descoberto (bebida, alimentação, descanso e circulação) também viram cards do app, com o que o som quer dizer e quantas zonas daquele tipo você já achou. Ligado de fábrica. Se notar algum problema, desligue aqui. Só no PC. Vale a partir da próxima vez que abrir o jogo.")}
      <div class="aj-filhos"><p class="item-sub">Quais cards aparecem (um tipo desligado volta a mostrar o aviso normal do jogo):</p>
      ${ajCfg("card_tipo_som", true, "Som dos animais")}${ajCfg("card_tipo_rastro", true, "Pegada e rastro")}${ajCfg("card_tipo_zona", true, "Zona (comer, beber, descansar)")}
      ${ajCfg("card_aviso_correndo", true, "Aviso “você está correndo” no card de som")}</div>
      ${ajCfg("painel_abate", true, "Ficha do app na tela de abate", "Ao recolher um animal, a ficha do app entra no lugar da lista de dados do jogo, no canto direito: tiro fatal, genética, bando e se vale empalhar. O gráfico da bala continua o do jogo. Desligado, a tela fica como o jogo fez.")}
      ${ajCfg("contrato_card_jogo", true, "Card de missão cumprida", "Quando um contrato do app termina, aparece um card no meio da tela do jogo, depois da tela de abate, com o agradecimento de quem pediu e o que você ganhou.")}
      ${ajCfg("zonas_por_animal", true, "Zonas de cada animal na ficha", "A ficha (no jogo e no mapa) mostra as zonas do bando do animal (comer, beber, dormir) com a distância e os horários, e o mapa liga o animal a elas quando você clica nele.")}
      ${ajCfg("agenda_na_ficha", true, "Agenda do dia na ficha", "Quando a espécie come e dorme, e o que faz agora.")}
      ${ajCfg("manejo_no_jogo", true, "Manejo na caixa de objetivos", "Mostra, junto dos contratos do Earl, a cota da espécie que você acabou de marcar, os defesos ativos e um aviso curto quando o jogo salva (censo).")}`),
    ajBloco("Câmeras de trilha", `
      ${ajCfg("cameras_ligadas", true, "Câmeras de trilha", "Desligado, elas somem do jogo e param de fotografar. Nada se perde: voltam ao ligar.")}
      ${ajCfg("cameras_avisos", true, "Avisar no jogo o que importa", "Só na câmera com sinal, e só para alvo de missão, animal marcado, predador que um contrato pede ou espécie nova naquela câmera.")}
      <div class="aj-filhos">${ajCfg("cameras_voz", false, "Falar esse aviso")}</div>
      <div class="volume-voz"><label for="cameras_fotos_dia"><b>Fotos por dia</b> <small>de cada câmera, no dia do jogo</small></label>
        <input type="range" id="cameras_fotos_dia" min="3" max="12" step="1" value="${cfg.cameras_fotos_dia || 6}" oninput="$('cameras_fotos_dia-n').textContent = this.value" onchange="post('/api/config', { chave: 'cameras_fotos_dia', valor: +this.value })">
        <output id="cameras_fotos_dia-n">${cfg.cameras_fotos_dia || 6}</output></div>`),
    ajBloco("Espreita", `
      ${ajCfg("emboscada_no_jogo", true, "Espreita no mapa do jogo", "Mostra no mapa do próprio jogo a rota, o ponto de espera e a zona.")}
      ${ajCfg("aviso_chegada_emboscada", true, "Resumo falado ao chegar", "Fala ao chegar no círculo da espreita: o vento e se o bicho ainda vai para lá.")}
      ${ajCfg("aviso_camera_tocaia", true, "Aviso das câmeras da reserva", "Aviso falado quando o bicho chega perto da zona da espreita. Diz de que lado ele vem, sem a distância.")}
      ${ajCfg("aviso_bandos_aprendidos", true, "Avisar quando aprender os bandos", "Avisa quando o app aprende os bandos da área onde você está. Só texto; é o que acerta a zona da espreita.")}
      ${ajCfg("relevo_jogo", true, "Medir o relevo e a visão do ponto", "Mede no jogo o relevo e a visão do ponto da espreita. Só leitura.")}`),
    ajBloco("Animais e manejo", `
      ${ajCfg("bandos_memoria", true, "Ler a simulação dos animais", "Lê a simulação dos bichos na memória do jogo (só leitura). É o que traz os bandos ao vivo, a espreita na reserva toda, o aprendizado dos bandos sem sair do lugar, os troféus acompanhados e o manejo ao vivo.")}
      ${ajCfg("descobrir_zonas_jogo", false, "Marcar as zonas dos bandos no mapa do jogo", "Marca no mapa do jogo as zonas dos bandos aprendidos. Desligado de fábrica: em 05/12 o jogo fechou no momento dessa marcação.")}
      ${ajCfg("missao_tocaia_earl", true, "Missão urgente do troféu veterano", "O Earl oferece uma missão urgente para um troféu veterano: abater e empalhar antes que ele morra de velhice.")}
      ${ajCfg("fiscal_manejo", true, "Multas do fiscal", "Usa o censo da reserva para multar abates que prejudicam a população: $300 pelo melhor macho do bando (PROTEGER) e $200 por fêmea de espécie com poucas fêmeas. Acima da cota do ano a multa é pesada: $1.000 no primeiro animal, $2.000 no segundo e $3.000 do terceiro em diante. O pior macho do bando e o animal pedido por um contrato aceito não pagam a multa da cota.")}`),
    ajBloco("Caçador, cães e barraca", `
      ${ajCfg("imersao", false, "Modo raiz (imersão)", "Para caçar “no escuro”. O mapa do app (no PC e no celular) para de mostrar os animais, as zonas com bicho, os bandos e os feridos, e a Espreita fica desligada; continuam o seu GPS, o vento, as barracas e os contratos. Contrato aceito e terminado com o modo raiz ligado paga 25% a mais (desligar no meio tira o bônus dos contratos em andamento). Cada abate feito com ele ligado conta como “modo raiz” no placar e nos desafios.")}
      ${ajCfg("pouso_seguro", true, "Pouso seguro no teleporte", "A viagem do app chega um pouco acima do chão, você fica parado no ar enquanto o terreno do lugar carrega (até 12 s) e só então é posto em pé no chão. Evita nascer dentro da terra ou cair do alto. Vale na próxima vez que abrir o jogo.")}
      ${ajCfg("barraca_fisica", true, "Barracas do app no jogo (3D)", "Cada barraca montada pelo botão “Barraca” do app aparece no jogo 10 m à sua frente, com varanda, cadeiras, lampião e fogueira. Os acessórios aparecem quando você chega a 250 m dela. Desmontar no app tira tudo do jogo. Com isso ligado, os Esconderijos portáteis saem da loja do jogo.")}
      ${barracaLonas()}
      ${ajCfg("guiar_animais", false, "Animais no lugar certo (em teste)", "Os animais que o app indicou esperam por você. Na Espreita, o bando fica na zona (ou vai para ela) até você chegar ao ponto; depois, é com ele. Nos contratos de ameaça, o predador ronda o lugar indicado no contrato, nas horas dele. Na História, os animais da missão ficam na área dela na hora certa. Eles continuam atentos: cheiro, barulho e tiro espantam. Só com animais a até uns 800 m de você; não vale para aves, coelhos e cães-da-pradaria. Não mexe no save.")}
      ${ajCfg("comedouro_ligado", false, "Comedouros (em teste)", "Liga o botão “Comedouro” no mapa e a tecla F3 no jogo, que abre a escolha do modelo na tela: clique num e em COLOCAR, e ele é montado 10 m à sua frente. São seis modelos: uapiti e veados, urso, lobos, javali e queixada, antílopes e carneiros, e felinos, coiote e raposa. Atrai animais da região (até uns 800 m de você), sem som, e eles continuam atentos a você: cheiro, barulho e tiro espantam. Custa $500, até 10 por reserva. A isca dura 3 dias do jogo e repor custa $100. Desligar tira os comedouros do jogo; eles voltam ao ligar. Não mexe no save.")}
      ${ajCfg("comedouro_longe", true, "Comedouros chamam com você longe", "Com você a mais de 850 m, o comedouro continua chamando o bando mais próximo dele. Quanto mais longe o bando, mais demora, e nem sempre dá certo. Uma câmera de trilha virada para ele mostra quem veio. No máximo 4 comedouros chamando ao mesmo tempo.")}
      ${ajCfg("comedouro_fita", true, "Fita laranja nos comedouros", "Uma estaca de 3 m com fita laranja ao lado de cada comedouro, para achar de longe com o binóculo, por cima dos arbustos. Vale na hora.")}
      ${ajCfg("cao_alcance_maior", false, "Cães com alcance maior (150 m)", "Ligado: até 150 m o cão atende o seu comando (de fábrica: 80 m), fareja e enxerga animais (de fábrica: faro 80 m, visão 55 m) e faz o acuar e o traz (de fábrica: acuar 100 m, traz 40 m). O ouvido fica nos 250 m do jogo. Vale na hora, só enquanto o jogo está aberto; desligar volta aos números do jogo. Não mexe no save.")}
      ${lunetaTeclaEscolha()}
      ${municaoTeclaEscolha()}`),
    ajBloco("Painel no jogo", `
      ${ajCfg("painel_no_jogo", true, "Painel desenhado dentro do jogo", "O painel do app (Mochila e Missões) aparece dentro do jogo, como os cards e as fichas: sem janela por cima e sem sair do jogo, e funciona também com o jogo em Tela cheia. O app precisa estar aberto e o computador precisa ter o Edge ou o Chrome (ele trabalha escondido, sem abrir janela). Na primeira vez depois de atualizar, feche e abra o jogo. Desligado, o painel abre numa janela por cima do jogo (jogo em Janela sem borda).")}
      ${mochilaTeclaEscolha()}`)];

  const carreira = [ajBloco("Carreiras e jogo novo", `<p>${carr ? `Carreira em uso: <b>${esc(carr)}</b>` : "O app descobre o save quando você entra no jogo."}</p>
      <button class="kit-btn sec" onclick="instZerar()">Começar do zero no app</button>`,
      "Cada save do jogo tem a sua carreira no app: contratos, abates, troféus, censo, barracas e patente. Ao trocar de jogo, o app troca sozinho, mesmo que seja outro jogo no mesmo slot ou uma cópia de pasta de save: cada jogo é reconhecido pela data em que foi criado (um jogo que o app não conhece começa do zero). Se quiser recomeçar a carreira do jogo atual sem trocar de jogo, use o botão: o app guarda uma cópia do histórico e recomeça limpo. O jogo, o mod e o Diário não são apagados."),
    // 17/12 (usuário, 11h18: "Botão de voltar para o save antes da história começar: OK"): só no PC e com o jogo fechado
    ajBloco("História: voltar para a cópia", `<div id="inst-hist"><p class="item-sub">Carregando…</p></div>`)];

  // a instalação vem primeiro só enquanto falta instalar
  const instalar = NO_PC ? [ajBloco("Instalação", jogo + mod + usar)] : [];
  const ajudaAba = [...(s.pronto ? [] : instalar), ajBloco("Compatibilidade com o jogo", `<p>Versão do jogo: <b>${esc(cp.versao_jogo || "desconhecida")}</b>${cp.mudou_em ? ` · mudou em ${new Date(cp.mudou_em * 1000).toLocaleDateString("pt-BR")}` : ""}
      · ${cp.atual && cp.testado_em ? `conferido em ${new Date(cp.testado_em * 1000).toLocaleString("pt-BR")}` : "ainda não conferido nesta versão"}</p>
      ${avisosCp.map(t => `<p class="compat-aviso">${esc(t)}</p>`).join("")}
      ${(cp.grupos || []).length ? `<details class="aj-det" ${(cp.grupos || []).some(g => !g.ok && !g.pulado) ? "open" : ""}><summary>O que foi conferido (${cp.grupos.filter(g => g.ok).length} de ${cp.grupos.length} certos)</summary><ul class="compat-lista">${cp.grupos.map(g => `<li class="${g.pulado ? "pul" : (g.ok ? "ok" : "ruim")}"><b>${icone(g)}</b> ${esc(g.nome)}${g.pulado ? " <small>(confere dentro da reserva)</small>" : ""}${!g.ok && !g.pulado && g.falhas.length ? ` <small>${esc(g.falhas.slice(0, 2).join(", "))}</small>` : ""}</li>`).join("")}</ul></details>` : ""}
      <button class="kit-btn sec" onclick="compatTestar()">Conferir agora</button>
      <button class="kit-btn sec" onclick="compatRelatar()">Enviar relatório</button>
      ${cp.precisa_reler ? `<button class="kit-btn" onclick="compatReler(this)">Ler os dados de novo</button>` : ""}`,
      "Quando o jogo atualiza, o app confere sozinho (ao entrar numa reserva) se o que ele usa dentro do jogo continua no lugar. O que quebrou é desligado para não fechar o jogo, e o resto continua."),
    ajBloco("Erros e sugestões", `<div class="rel-form"><select id="rel-tipo"><option value="erro">Erro</option><option value="sugestao">Sugestão</option></select>
        <textarea id="rel-texto" rows="4" maxlength="4000" placeholder="O que aconteceu? O que você esperava? (ou a sua ideia)"></textarea>
        <button class="kit-btn" onclick="relEnviar()">Enviar</button></div>
      <div id="rel-lista"><small>Carregando os seus envios…</small></div>
      ${ajCfg("relatos_auto", true, "Enviar erros para correção", "Os erros técnicos vão sozinhos, e cada envio leva junto a versão, se o jogo e o mod estavam rodando e o fim do registro do app. Nada pessoal.")}`,
      "Vai direto para quem cuida do app. A resposta aparece aqui mesmo."),
    ajBloco("Proteção contra anti-trapaça", prot.ativa
      ? `<p class="compat-aviso"><b>O jogo agora tem ${esc(prot.nomes)}.</b> ${prot.falta_desligar ? "Feche o jogo: o mod sai assim que ele fechar." : "O mod foi desligado e o app parou de ler o jogo aberto. Jogue sem ele."}</p>
        <p class="item-sub">Achado: ${prot.achados.map(a => `${esc(a.nome)} (<code>${esc(a.arquivo)}</code>)`).join(", ")}. Se for engano, avise em Erros e sugestões.</p>`
      : prot.saiu ? "<p>O anti-trapaça saiu do jogo. O mod continua desligado até você ligar de novo.</p>"
      : `<p>${prot.conferido && s.jogo ? "Nenhum anti-trapaça no jogo." + (prot.loja === false ? " A loja da Steam não respondeu (sem internet?); vale o que está na pasta do jogo." : "") : "Ainda não conferi (falta achar a pasta do jogo)."}</p>`,
      "Usar mod num jogo com anti-trapaça pode dar banimento da conta. Ao abrir, o app procura um na pasta do jogo e na página da loja da Steam, uma vez só. Se achar, desliga o mod sozinho e não deixa ligar. Depois de uma atualização do jogo, abra o app antes do jogo (se o app já estava aberto, feche e abra). Ele não enxerga checagens feitas só no servidor do jogo, então não é garantia."),
    ajBloco("Desligar o mod (emergência)", `<p>${cfg.mod_desligado
        ? "<b>O mod está desligado.</b> O jogo abre sem nada do app dentro dele (cards, barracas, espreita no mapa, comandos). O app continua lendo o save."
        : "Se uma atualização do jogo fizer ele fechar sozinho por causa do mod, desligue aqui e jogue sem mod até a próxima versão do app."}</p>
      <button class="kit-btn ${cfg.mod_desligado ? "" : "sec"}" ${prot.ativa ? "disabled" : ""} onclick="modLigar(${cfg.mod_desligado ? "true" : "false"})">${cfg.mod_desligado ? "Ligar o mod de novo" : "Desligar o mod"}</button>`), ...(s.pronto ? instalar : []),
    ...(NO_PC ? [ajBloco("Desinstalar o app", `<p>Tira o mod do jogo e o app deste computador. O save do jogo não é tocado. Antes de apagar, o app mostra o que sai.</p>
      <button class="kit-btn sec" onclick="desinstalarAbrir()">Desinstalar…</button>`)] : [])];

  // 22/12 (usuário: "criar abas nos ajustes pra não ficar uma lista enorme de coisas")
  const abas = [["geral", "Geral", geral], ["jogo", "No jogo", noJogo], ["voz", "Voz e Earl", vozAjustes()], ...(NO_PC ? [["carreira", "Carreira", carreira]] : []), ["ajuda", "Ajuda", ajudaAba]];
  if (!abas.some(a => a[0] === ajAba)) ajAba = s.pronto || !NO_PC ? "geral" : "ajuda";
  moModal(`<header class="mo-jan-topo"><div><h3>Ajustes</h3><small>HS3 Companion ${esc((ultimoEstado || {}).versao || "")}</small></div>
      <button class="mo-x" onclick="instFechar()" aria-label="Fechar">✕</button></header>
    <nav class="cac-abas aj-abas" role="tablist">${abas.map(([k, n]) => `<button role="tab" data-aj="${k}" class="${k === ajAba ? "ativo" : ""}" onclick="ajTrocar('${k}')">${n}</button>`).join("")}</nav>
    <div class="mo-jan-corpo inst">${abas.map(([k, , h]) => `<div class="aj-pag" data-aj="${k}" ${k === ajAba ? "" : "hidden"}>${ajColunas(h)}</div>`).join("")}</div>
    <footer class="mo-jan-rodape">${s.pronto || !NO_PC ? `<button class="ok" onclick="instFechar()">Fechar</button>` : `<button class="sec" onclick="instFechar()">Fazer isso depois</button>`}</footer>`);
  relCarregar();
  if (typeof hiAjustes === "function") hiAjustes();
}
let ajAba = null;
try { ajAba = localStorage.getItem("hs3_aj_aba"); } catch {}      // 30/12: Ajustes abre na aba em que você parou
function ajTrocar(k) {
  ajAba = k;
  try { localStorage.setItem("hs3_aj_aba", k); } catch {}
  document.querySelectorAll(".aj-abas button").forEach(b => b.classList.toggle("ativo", b.dataset.aj === k));
  document.querySelectorAll(".aj-pag").forEach(p => { p.hidden = p.dataset.aj !== k; });
  const c = document.querySelector(".mo-jan-corpo.inst");
  if (c) c.scrollTop = 0;
}
// uma linha curta por opção; a explicação inteira abre no "?"
const ajMais = (txt) => txt ? `<button type="button" class="ajuda aj-q" aria-expanded="false" aria-label="Explicação" onclick="ajAbrir(this)">?</button>` : "";
const ajTexto = (txt) => txt ? `<p class="aj-mais" hidden>${txt}</p>` : "";
function ajAbrir(b) {
  const p = b.parentElement.querySelector(":scope > .aj-mais");
  if (!p) return;
  p.hidden = !p.hidden;
  b.setAttribute("aria-expanded", String(!p.hidden));
}
const ajOp = (ligado, muda, nome, explica, trava) => `<div class="aj-op"><label class="opcao-hud"><input type="checkbox" ${ligado ? "checked" : ""} ${trava ? "disabled" : ""} onchange="${muda}"><span>${nome}</span></label>${ajMais(explica)}${ajTexto(explica)}</div>`;
// opção guardada na configuração do app; "fabrica" é como ela vem
const ajCfg = (chave, fabrica, nome, explica) => {
  const v = ((ultimoEstado || {}).config || {})[chave];
  return ajOp(fabrica ? v !== false : !!v, `post('/api/config', { chave: '${chave}', valor: this.checked })`, nome, explica);
};
// 30/12: a lona das barracas, uma escolha por reserva
const LONAS = { deserto: "Deserto", camuflada: "Camuflada", verde: "Verde lisa" };
function barracaLonas() {
  const c = (ultimoEstado || {}).config || {};
  if (!c.barraca_lona || c.barraca_fisica === false) return "";
  const linha = ([mapa, lona]) => `<label>${esc(mapa)}: <select onchange="post('/api/config', { chave: 'barraca_lona', valor: '${esc(mapa)}=' + this.value })">
      ${Object.entries(LONAS).map(([k, n]) => `<option value="${k}" ${k === lona ? "selected" : ""}>${n}</option>`).join("")}</select></label>`;
  return `<div class="aj-op"><span>Lona das barracas</span>${ajMais("x")}${ajTexto("A lona das barracas em cada reserva. Vale na hora, também para as que já estão montadas.")}
      <div class="aj-lonas aj-larg">${Object.entries(c.barraca_lona).map(linha).join("")}</div></div>`;
}
// uma escolha entre poucas, guardada na configuração do app

// duas colunas no PC (blocos alternados, sem vão entre eles); no celular, uma só, na ordem certa
const ajColunas = (bl) => [0, 1].map(c => `<div class="aj-col">${bl.map((b, n) => n % 2 === c ? b.replace('class="aj-bloco"', `class="aj-bloco" style="order:${n}"`) : "").join("")}</div>`).join("");
const ajBloco = (titulo, corpo, explica) => `<section class="aj-bloco"><div class="aj-tit"><h4>${titulo}</h4>${ajMais(explica)}${ajTexto(explica)}</div>${corpo}</section>`;
// 08/12: depois de uma atualização do jogo, relê fotos, cães, armas, roupas e itens (o botão do Diário só aparece na 1ª vez)
async function compatReler(botao) {
  const r = await post("/api/exportar_dados", {});
  if (r.ok) { botao.disabled = true; botao.textContent = "Lendo dados do jogo… (uns 10 a 15 minutos)"; }
  else moAviso(r.erro || "O jogo não respondeu.", "erro");
}
// 23/12: anti-trapaça achado no jogo: faixa no alto da tela até a pessoa fechar (cada achado aparece uma vez por aparelho)
let protecaoFechada = null;
function protecaoFaixa(p) {
  const velha = document.getElementById("prot-faixa");
  if (protecaoFechada === null) { try { protecaoFechada = localStorage.getItem("hs3_protecao") || ""; } catch { protecaoFechada = ""; } }
  const vista = !p || !p.ativa ? "" : `${p.desde}:${p.falta_desligar ? 1 : 0}`;
  if (!vista || vista === protecaoFechada) { if (velha) velha.remove(); return; }
  if (velha && velha.dataset.chave === vista) return;
  const el = velha || document.body.appendChild(document.createElement("div"));
  el.id = "prot-faixa"; el.className = "esp-faixa prot-faixa"; el.dataset.chave = vista; el.setAttribute("role", "alert");
  el.innerHTML = `<div><b>${p.falta_desligar ? "Feche o jogo agora" : "Mod desligado por segurança"}</b><small>O jogo agora tem ${esc(p.nomes)}. Usar mod assim pode dar banimento. ${p.falta_desligar ? "O mod sai assim que o jogo fechar." : "Se o jogo estiver aberto, feche e abra de novo: ele abre sem o mod."}</small></div>
    <button class="mo-x" title="Fechar" aria-label="Fechar" onclick="protecaoFechar('${vista}')">✕</button>`;
}
function protecaoFechar(vista) {
  protecaoFechada = vista;
  try { localStorage.setItem("hs3_protecao", vista); } catch { /* sem armazenamento: volta a aparecer ao reabrir */ }
  protecaoFaixa(null);
}
async function modLigar(ligar) {
  if (!ligar && !await perguntar("Desligar o mod?\n\nO jogo vai abrir sem nada do app dentro dele (cards, barracas, espreita no mapa, comandos do cão). Dá para ligar de novo aqui. Feche o jogo antes.", "Desligar")) return;
  const r = await post("/api/mod_ligar", { ligar });
  moAviso(r.ok ? (r.desligado ? "Mod desligado. Pode abrir o jogo." : "Mod ligado de novo. Abra o jogo.") : (r.erro || "Não deu certo."), r.ok ? "ok" : "erro");
  if (r.ok) setTimeout(abrirInstalacao, 800);
}
// 27/12: desinstalar: mostra o que sai, a pessoa confirma, e no fim falta só apagar o .exe
async function desinstalarAbrir() {
  const p = await post("/api/desinstalar", { acao: "ver" }).catch(() => ({}));
  if (!p.ok) return moAviso(p.erro || "O app não respondeu.", "erro");
  const trava = p.jogo_aberto ? "Feche o jogo primeiro." : !p.pode ? "Só o programa instalado pode ser desinstalado por aqui." : "";
  const op = (id, marcada, nome, txt) => `<label class="opcao-hud" style="margin:10px 0"><input type="checkbox" id="${id}" ${marcada ? "checked" : ""}><span><b>${nome}</b><br><small>${txt}</small></span></label>`;
  moModal(`<header class="mo-jan-topo"><div><h3>Desinstalar o app</h3><small>O save do jogo não é tocado</small></div><button class="mo-x" onclick="moFecharModal()" aria-label="Fechar">✕</button></header>
    <div class="mo-jan-corpo novidades"><h4>O que sai</h4><ul>
      ${p.mod ? "<li>O mod HS3Discovery, da pasta do jogo</li>" : ""}
      ${p.ue4ss ? "<li>O UE4SS (carregador de mods), da pasta do jogo</li>" : ""}
      <li>A configuração do app, com o PIN do celular e a chave do Gemini</li><li>As imagens e vozes guardadas para o app abrir rápido</li></ul>
      ${p.outros_mods.length ? `<p class="item-sub">O UE4SS fica, porque há outros mods na pasta dele: ${esc(p.outros_mods.slice(0, 6).join(", "))}${p.outros_mods.length > 6 ? "…" : ""}.</p>` : ""}
      ${p.progresso.length ? op("des-progresso", false, "Apagar também o meu progresso no app", "Carreiras, contratos, troféus com foto e cópias do save. Vai para a Lixeira. Sem marcar, fica na pasta do app, e volta se você instalar de novo.") : ""}
      ${p.placar ? op("des-placar", true, "Sair do placar com os amigos", "Apaga do servidor o seu apelido e os seus números.") : ""}
      <p class="item-sub">O app do celular você desinstala no próprio celular.</p>
      ${trava ? `<p class="inst-aviso">${trava}</p>` : ""}
      <div style="text-align:right;margin-top:12px"><button class="btn-papel" onclick="moFecharModal()">Cancelar</button>
        <button class="btn-papel verde" id="des-ok" ${trava ? "disabled" : ""} onclick="desinstalarJa()">Desinstalar</button></div></div>`);
}
async function desinstalarJa() {
  const marcada = id => { const e = document.getElementById(id); return e ? e.checked : undefined; };
  const progresso = marcada("des-progresso") === true, placar = marcada("des-placar") !== false;
  if (!await perguntar(progresso ? "Desinstalar o app e mandar o seu progresso para a Lixeira?" : "Desinstalar o app? O seu progresso fica guardado na pasta dele.", "Desinstalar")) return;
  const b = document.getElementById("des-ok");
  if (b) { b.disabled = true; b.textContent = "Tirando…"; }
  const r = await post("/api/desinstalar", { acao: "confirmar", progresso, placar }).catch(() => ({ erro: "O app não respondeu." }));
  if (!r.ok) { if (b) { b.disabled = false; b.textContent = "Desinstalar"; } return moAviso(r.erro || "Não deu certo.", "erro"); }
  for (let i = setTimeout(() => {}, 0); i > 0; i--) clearInterval(i);      // o app está saindo: a página para de perguntar
  document.body.innerHTML = `<div class="des-fim"><h2>Pronto, o app saiu</h2>
    <p>Falta um passo: ao fechar esta janela, a pasta do app abre. Apague nela o <b>${esc(r.exe)}</b>.</p><p><code>${esc(r.pasta)}</code></p>
    ${r.sobrou.length ? `<p>Também ficou lá, e é seu: ${esc(r.sobrou.join(", "))}.</p>` : ""}
    ${r.erros.length ? `<p><b>Não consegui apagar:</b></p><ul>${r.erros.map(e => `<li>${esc(e)}</li>`).join("")}</ul>` : ""}
    <button class="btn-papel verde" onclick="window.close()">Fechar</button></div>`;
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
  return `<p>${v.pronto ? `Voz do cão pronta: segure ${rot} no jogo.` + tec : "Voz do cão abrindo o reconhecedor do Windows…"}${ult}</p>${vozTeclaEscolha(v)}${cao}${pal ? `<details class="aj-det"><summary>Palavras que valem agora</summary><ul class="voz-palavras">${pal}</ul></details>` : ""}`;
}

// Escolha de uma tecla do app nos Ajustes: a da luneta (10/12) e a da lista de munição na tela do jogo (26/12).
function teclaEscolha(chave, v, rotulo, explica) {
  if (!v) return "";
  const livres = v.livres || [];
  const ops = k => `<option value="${esc(k.k)}" ${k.k === v.tecla ? "selected" : ""}>${esc(k.rotulo)}${k.ocupada ? ` — no jogo: ${esc(k.ocupada)}` : ""}</option>`;
  const sug = v.teclas.filter(k => livres.includes(k.k) || k.k === v.tecla).sort((a, b) => livres.indexOf(a.k) - livres.indexOf(b.k));
  const resto = v.teclas.filter(k => !sug.includes(k));
  const rot = (v.teclas.find(k => k.k === v.tecla) || {}).rotulo;
  const aviso = v.ocupada ? `<p style="color:#b3261e">A tecla ${esc(rot)} também faz algo no jogo (${esc(v.ocupada)}). Escolha uma das livres.</p>` : "";
  return `<div class="aj-op"><label>${rotulo}: <select onchange="post('/api/config', { chave: '${chave}', valor: this.value })">
      <option value="" ${v.tecla ? "" : "selected"}>Desligada</option>
      <optgroup label="Livres no jogo">${sug.map(ops).join("")}</optgroup><optgroup label="Outras">${resto.map(ops).join("")}</optgroup></select></label>
      ${ajMais("x")}${ajTexto(explica(v.tecla ? `<b>${esc(rot)}</b>` : "a tecla"))}
      <div class="aj-botoes aj-larg">${detectarBtn(chave)}</div>${aviso}</div>`;
}
const lunetaTeclaEscolha = () => teclaEscolha("luneta_tecla", ((ultimoEstado || {}).config || {}).luneta_teclas, "Tecla da luneta",
  t => `Com a arma na mão, aperte ${t} para tirar a luneta (mira aberta) e de novo para pôr a mesma luneta de volta. A arma é guardada e puxada na hora; a troca fica salva na mochila do jogo. Não precisa ligar a voz.`);
const municaoTeclaEscolha = () => teclaEscolha("municao_tecla", ((ultimoEstado || {}).config || {}).municao_teclas, "Tecla da munição",
  t => `Com a arma na mão, segure ${t} por 1 segundo: aparece no jogo a lista das munições que você tem para ela, e o mouse fica livre para clicar na que quiser. A arma é guardada e puxada já com a munição nova. Para fechar sem trocar, clique fora da lista ou aperte ${t} de novo.`);
const mochilaTeclaEscolha = () => teclaEscolha("mochila_tecla", ((ultimoEstado || {}).config || {}).mochila_teclas, "Tecla do painel no jogo",
  t => `Dentro da reserva, aperte ${t}: o painel do app abre dentro do jogo, com o mouse livre: Mochila (com Loja e Caminhonete) e Missões (História e contratos do Earl). O resto fica no app. Ele abre na aba em que você parou. Aperte ${t} de novo, Esc ou clique no jogo para voltar. O jogo não pausa. A primeira vez demora um pouco mais.`);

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
  if (!e) return [];
  const livres = e.livres || [];
  const ops = k => `<option value="${esc(k.k)}" ${k.k === e.tecla ? "selected" : ""}>${esc(k.rotulo)}${k.ocupada ? ` — no jogo: ${esc(k.ocupada)}` : ""}</option>`;
  const sug = e.teclas.filter(k => livres.includes(k.k) || k.k === e.tecla).sort((a, b) => livres.indexOf(a.k) - livres.indexOf(b.k));
  const resto = e.teclas.filter(k => !sug.includes(k));
  const aviso = e.ocupada ? `<p style="color:#b3261e">A tecla ${esc(e.rotulo)} também faz algo no jogo (${esc(e.ocupada)}). Escolha uma das livres.</p>` : "";
  const conv = (e.conversa || []).map(c => `<li><small>${new Date(c.ts * 1000).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}</small>
      ${c.pergunta ? `<b>Você:</b> ${esc(c.pergunta)}<br>` : ""}<b>Earl:</b> ${esc(c.resposta)}</li>`).join("");
  const mudar = (chave, dep) => `post('/api/config', { chave: '${chave}', valor: this.checked })${dep ? ".then(atualizar)" : ""}`;
  return [ajBloco("Pergunte ao Earl", `
      ${ajOp(e.ligado, mudar("earl_ia", 1), "Pergunte ao Earl", `No jogo, segure <b>${e.tecla ? esc(e.rotulo) : "a tecla escolhida"}</b>, espere o bipe, pergunte e solte. O Earl responde falando${e.voz_pc ? "" : " (ligue a voz no PC abaixo)"}. Vale qualquer coisa que o app lê: onde está um animal (diga a espécie, o sexo, a idade, o peso ou a genética: “onde acho um veado macho jovem com 48 quilos ou mais?”), qual arma usar, se o tiro foi bom, a missão e a história (só até onde você chegou). Ele só fala quando você pergunta. Usa a IA Gemini com a sua chave grátis. Vai junto só o que o app sabe do jogo; na conta grátis o Google pode usar o que recebe para melhorar os produtos dele.`)}
      <div class="voz-tecla"><label>Tecla para perguntar: <select onchange="post('/api/config', { chave: 'earl_tecla', valor: this.value }).then(atualizar)">
      <option value="" ${e.tecla ? "" : "selected"}>Nenhuma (só por escrito)</option>
      <optgroup label="Livres no jogo">${sug.map(ops).join("")}</optgroup><optgroup label="Outras">${resto.map(ops).join("")}</optgroup></select></label>
      ${detectarBtn("earl_tecla")}${aviso}</div>
      ${ajOp(e.voz_pc, mudar("earl_voz_pc"), "O Earl fala a resposta no PC", "Sem a conexão ao vivo, usa a voz do Windows, em português.")}
      ${ajOp(e.acoes, mudar("earl_acoes", 1), "O Earl também faz o que você manda", `O que dá para mandar:<br>
        · “Troca a arma do espaço 1 para espingarda com munição para faisão”<br>
        · “Põe munição de uapiti no rifle” · “Tira a luneta do espaço 2” · “Põe um silenciador”<br>
        · “Põe o chamador de pato no espaço 5” · “Tira o telêmetro”<br>
        · “Monta a mochila da missão” · “Veste a roupa da missão” · “Monta a mochila para lobo”<br>
        · “Aceita o contrato do lobo” · “Marca no mapa o carneiro mais perto” · “Marca esse” (o animal que ele acabou de citar)<br>
        · “Desfaz” volta a mochila para como estava<br>
        Ele muda só o que você pedir. Para comprar algo que falta, pergunta antes e espera o seu sim.`)}
      <div class="rel-form"><input id="earl-pergunta" maxlength="500" placeholder="Ou escreva a pergunta aqui" onkeydown="if(event.key==='Enter')earlPerguntar(this)">
        <button class="kit-btn" ${e.ligado && e.chave ? "" : "disabled"} onclick="earlPerguntar(document.getElementById('earl-pergunta'))">Perguntar</button></div>
      ${conv ? `<details class="aj-det"><summary>Últimas conversas</summary><ul class="earl-conversa">${conv}</ul></details>` : ""}`),
    ajBloco("Chave do Gemini", `<div class="rel-form"><input id="earl-chave" type="password" autocomplete="off" placeholder="${e.chave ? `Chave salva (termina em ${esc(e.chave_fim)})` : "Cole aqui a chave do Gemini"}">
        <div class="aj-botoes"><button class="kit-btn sec" onclick="earlChave()">Salvar chave</button>
        <button class="kit-btn sec" ${e.chave ? "" : "disabled"} onclick="earlTeste(this)">Testar a chave</button></div></div>
      <details class="aj-det earl-tutorial" ${e.chave ? "" : "open"}><summary>Como conseguir a chave grátis (2 minutos)</summary><ol>
        <li>No navegador, abra <b>aistudio.google.com/apikey</b> e entre com a sua conta Google.</li>
        <li>Clique em <b>Create API key</b> (Criar chave de API). Se pedir, dê um nome (ex.: Earl) e escolha ou crie um projeto.</li>
        <li>Clique em <b>Create key</b> e depois no ícone de copiar ao lado da chave.</li>
        <li>Volte aqui, cole no campo acima e toque em <b>Salvar chave</b>. Depois, <b>Testar a chave</b>.</li></ol>
        <p><small>É de graça e não pede cartão: o plano grátis tem um limite de perguntas por dia, que volta às 5h (horário de Brasília). Não passe a sua chave para ninguém. Se já usa uma chave do Gemini em outro app, pode usar a mesma; ela só divide o limite do dia.</small></p></details>
      ${earlAoVivo(e)}
      ${e.chave ? earlUso(e.uso) : ""}`),
    ajBloco("Volume da voz (no PC)", `
      ${volumeVoz("volume_earl", "earl", "Voz do Earl", "respostas e avisos", e.volume)}
      ${volumeVoz("volume_narracao", "narracao", "Narração da história", "cards no jogo e botão Ouvir", e.volume_narracao)}`,
      "Ao soltar o controle, o PC toca alguns segundos de uma fala no volume novo. Não gasta a chave."),
    ajBloco("O que mais usa a sua chave", `
      ${ajOp(e.narracao, mudar("narracao_historia", 1), "Narração da história", "As telas e as missões de A Linhagem lidas em voz alta, com uma voz para o narrador e outra para cada personagem (botão Ouvir em Missões › História). Cada texto usa a chave uma vez só: o áudio fica guardado no PC.")}
      ${ajOp(e.narracao_no_jogo, mudar("narracao_no_jogo"), "Ler também dentro do jogo", "Junto com os cards da história; o card fica na tela enquanto a voz lê.", !e.narracao)}
      ${ajOp(e.avisos_voz, mudar("earl_avisos_voz"), "Avisos falados na voz do Earl", "No PC: espreita, missão urgente e alvo abatido, com as palavras dele. Precisa da conexão sempre ligada; sem ela, o aviso sai como antes.")}
      ${ajOp(e.voz_cao_gemini, mudar("gemini_voz_cao"), "Ajuda nos comandos do cão", "Quando o Windows não entender o comando do cão por voz (ex.: “pega pega”), o Gemini tenta entender. Leva 1 a 5 segundos; “vai lá” continua só pelo Windows.")}
      ${ajOp(e.contratos_gemini, mudar("gemini_contratos"), "Contratos com pedido de morador", "Cada contrato novo ganha quem da região pediu e por quê (texto do Gemini). A regra e o pagamento continuam sendo os do app. Um pedido serve para todas as ofertas novas.")}
      ${ajOp(e.contrato_voz, mudar("contrato_voz"), "Agradecimento falado", "No card de missão cumprida, quem pediu agradece em voz alta, cada morador com a sua voz. Usa a chave uma vez por contrato aceito. O card continua aparecendo sem a voz.")}`,
      "Sem chave, sem internet ou quando a cota do dia acaba, tudo isto volta sozinho a funcionar como antes.")];
}
// 22/12: a aba "Voz e Earl" dos Ajustes
function vozAjustes() {
  const v = ((ultimoEstado || {}).config || {}).voz_cao_status || {};
  return [...earlBloco(), ajBloco("Comandos do cão por voz", `
      ${ajCfg("voz_cao", false, "Comandos do cão por voz", `Com o jogo na frente, segure <b>${esc(v.tecla_rotulo || "N")}</b>, espere o bipe e fale: “vem”, “junto”, “fica”, “vai lá” (onde você mira), “examina” (procura na região, mesmo sem rastro), “muito bem” valem para todo cão; o comando especial muda com a raça do cão que está com você (Labrador: “busca”; Coonhound e Foxhound: “pega”, “pega pega”; Bávaro: “cheira isso”; Braco: “procura”; Beagle: “persegue”). Assobiar também chama o cão. Bipe agudo ao soltar = comando enviado; bipe grave = não entendeu. Usa o reconhecimento de fala do próprio Windows, em português, sem internet e sem baixar nada. Com a chave do Gemini, quando o Windows não entender, o Gemini tenta. Use fone com microfone.`)}
      ${vozCaoStatus()}`),
    ajBloco("Avisos falados do app", ajOp(falarAqui(), "falarAquiTrocar(this.checked)", "Falar neste aparelho", "Os avisos falados são só estes: na missão urgente do veterano (oferta e resumo da zona ao aceitar), ao chegar no círculo da espreita (vento e se o bicho ainda vai para lá ou se algo o assustou), quando as câmeras da reserva veem o bicho chegando à zona e no fim da espreita. Os outros avisos são só texto. Cada aparelho escolhe se fala (de fábrica, só o celular fala); aqui vale para este aparelho."))];
}
// 21/12: quanto deste app já foi para o Gemini hoje (o Google não informa pela API quanto falta)
function earlUso(u) {
  if (!u) return "";
  const zera = new Date(u.zera_em * 1000).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  const usos = (u.usos || []).map(x => `<tr><td>${esc(x.nome)}</td><td>${x.pedidos}</td></tr>`).join("");
  const mods = (u.modelos || []).map(m => `<tr><td>${esc(m.modelo)}</td><td>${m.pedidos}</td><td>${m.cota_dia ? `<b style="color:#b3261e">acabou a cota de hoje</b>` : m.cota_minuto ? `${m.cota_minuto}× “espere um minuto”` : "ok"}</td></tr>`).join("");
  const av = u.ao_vivo || {};
  const sem = (u.semana || []).map(d => `${esc(d.dia.slice(8, 10) + "/" + d.dia.slice(5, 7))}: ${d.pedidos}${d.falas_ao_vivo ? ` + ${d.falas_ao_vivo} ao vivo` : ""}`).join(" · ");
  return `<details class="aj-det earl-uso"><summary><b>Uso do Gemini hoje</b> (deste app): ${u.total} pedido${u.total === 1 ? "" : "s"}${av.falas ? ` + ${av.falas} fala${av.falas === 1 ? "" : "s"} ao vivo` : ""}. Zera às ${zera}.</summary>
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
  return `${ajOp(e.ao_vivo_ligado, "post('/api/config', { chave: 'earl_ao_vivo', valor: this.checked }).then(atualizar)", "Conexão sempre ligada", "Como no engenheiro do AMS2: respostas mais rápidas, com a voz do Earl; se cair, liga de novo sozinha.")}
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
