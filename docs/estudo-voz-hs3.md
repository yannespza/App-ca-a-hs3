# Voz no jogo: comandos do cão e barulho da fala (09/12/2026)

Pedidos do usuário (09/12, 09h53–09h58):
1. "Um mod onde o jogo escutasse o que eu falo e isso possa assustar os bichos… dependendo do volume que falo."
2. "Dar comando ao cão por voz? Vai lá, Vem, Fica, som de assobio pra ele vir, CHEIRA ISSO pra rastrear."
3. Decisões: **tecla N** para falar (se estiver livre); conferir o pacote de fala; mandar **só na versão de teste dele** por enquanto.

## O que foi conferido
- **Pacote de fala pt-BR instalado** no PC do usuário: `C:\Windows\Speech_OneCore\Engines\SR\pt-BR-N` (reconhecedor
  moderno do Windows, `Windows.Media.SpeechRecognition`). O reconhecedor antigo (SAPI desktop, `C:\Windows\Speech\Engines\SR`)
  não tem português: por isso o app usa o moderno, por um PowerShell escondido.
- **Tecla N:** em 02/12 a conversa por voz com o Earl usou N e o jogo não usava essa tecla. A atualização "Advanced
  Dogs" de 9/12 pode ter mudado as teclas: conferir no menu de controles do jogo antes do primeiro teste.
- **Comandos do cão pelo mod já funcionam desde 02/12** (`cao <Comando>`, `cao_mira`, `cao_ir`, `cao_teleporte`;
  `GiveCommandToCompanions(tag)`); o app lista os comandos que o jogo tem em `cao_comandos.txt`.

## 1. Comandos do cão por voz — FEITO (versão de teste)
`bridge/voz_cao.py` (mixin `VozCao`), opção **Ajustes › "Comandos do cão por voz (tecla N)"**, desligada de fábrica (`cfg voz_cao`).

- **Tecla no app, não no mod:** `GetAsyncKeyState(N)` com a janela do jogo na frente e numa reserva. Não pede reabrir o jogo.
- **10/12: tecla escolhida pelo usuário** (`voz_cao_tecla`, padrão N; letras, números, F1–F12, teclado numérico, botões
  laterais do mouse, Insert/Home/End/PgUp/PgDn/Delete). As teclas do jogo vêm do mod: `teclas_jogo.txt`, uma linha por
  ação (`IA_Flashlight = F,Gamepad_DPad_Up`), lida pelo `EnhancedInputLocalPlayerSubsystem:QueryKeysMappedToAction(ação)`
  para cada `InputAction` (volta uma tabela do Lua, não um TArray com ForEach; já vem com as teclas que o jogador mudou).
  Lida uma vez por sessão depois do calmo e no botão "Ler as teclas do jogo de novo". As do carro só aparecem dentro dele.
  As teclas mudadas ficam no save `enhancedinputusersettings.sav` (GVAS comprimido; o app não lê esse arquivo).
- **Palavras:** PowerShell escondido (`voz_cao.ps1`, gerado na pasta `voz_cao` do app) com `SpeechRecognizer('pt-BR')`
  e uma **lista fechada de frases** (`SpeechRecognitionListConstraint`, offline). Silêncio inicial 3 s, fim da fala 0,4 s.
  Só vale confiança Alta ou Média.
- **Assobio:** o app grava o microfone (winmm, 16 kHz) enquanto N está apertada e procura um tom puro de 700–3.200 Hz
  por ~0,3 s (passagens por zero + autocorrelação no período). Assobio = "vem".
- **Bipes:** agudo ao apertar; agudo ao soltar = enviado; grave = não entendeu. Texto do resultado no aviso de tecla do app.
- **Palavras por tipo de cão (09/12, usuário: "comandos de voz para cada tipo de raça; o mod reconhece qual cão está comigo";
  "Acuar será PEGA ou variações como PEGA PEGA"):** o tipo vem da raça que o mod lê (`state.json › cao.raca`,
  `Companion.Type.<Tipo>...`); o especial do tipo ganha das palavras da base e a lista do reconhecedor é refeita ao trocar de cão.
  - Todo cão: vem / vem cá / aqui / volta → Callback · junto → Heel · fica / parado / espera → Stay ·
    vai lá / vai ali → onde você mira ("vai" e "lá" sozinhos saíram em 10/12: "vem" era ouvido como "vai") (`cao_mira`) · segue → Follow · cheira / rastreia → Trail · muito bem / bom garoto → Treat.
  - Labrador (Retriever): busca / traz / pega → Retrieve.
  - Coonhound e Foxhound (Bayer): **pega / pega pega / pega pega pega / pega ele** / acua → Baying.
  - Bávaro (BloodHound): cheira isso / rastreia / procura → Trail.
  - Braco (Pointer, inclusive o de pelo longo): procura / aponta / acha → Search.
  - Beagle (Beagler): toca / toca a caça / levanta / espanta → Beagle.
  - Sem cão ou raça desconhecida: como antes ("pega" = buscar).
- O cão do mapa no app ganhou o botão do comando especial do tipo (`cao_especial`). Mod: nome do cão relido ao trocar de
  cão; o comando usa a habilidade do cão em campo antes do objeto modelo da classe (`main.lua`, pede reabrir o jogo).
- Vale o que já vale nos botões: o jogo ignora comando com o cão a mais de ~70 m (o app chama ele para perto antes),
  e em "fica" ele ignora "vai lá".
- Testes: `tools/teste_voz.py` (frases, assobio com tom, chiado, fala grave, silêncio; script; nada abre fora do Windows), no CI.

### Falta conferir no jogo (hoje à noite)
1. Tecla N continua livre depois da atualização de 9/12.
2. O PowerShell monta o reconhecedor (Ajustes mostra "Voz do cão pronta" ou o erro). Se der erro de privacidade:
   Configurações do Windows › Privacidade › Microfone › "Permitir que aplicativos da área de trabalho acessem o microfone".
3. Cada frase com o cão perto; assobio; "vai lá" mirando num ponto.
4. Som do jogo pelo fone (com caixa de som, o microfone pode ouvir o jogo).

## 2. Fala assustando os bichos — SÓ ESTUDO
- Os bichos **não têm audição do motor** (AIPerceptionComponent só com visão, 390 m; `ReportNoiseEvent` não serve, 05/12).
- Quem decide se o bicho percebe você é o EcoSim. O caçador tem `HunterInterfaceComponent:SetNoiseEmissionFactor`
  (e de cheiro e visibilidade): é o número que roupas e postura mexem (som 0,95 lido em 07/12).
- Ideia: o app mede o volume do microfone (mesmo módulo) e sobe o fator de barulho por 1–2 s: sussurro = nada,
  fala = como andar, grito = como correr.
- **Dúvida principal:** se o fator vale com você parado ou só multiplica o barulho dos passos. Precisa de sonda:
  perto de um bicho, fator alto parado × andando; ver se foge. Desligado de fábrica e só depois da sonda (regra do usuário:
  o que mexe no jogo é repensado antes).
- Mesma tecla? Não: aqui o microfone teria que ficar aberto o tempo todo; no multiplayer (2027) conversar assustaria.
  Precisaria de chave própria em Ajustes.
