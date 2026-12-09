# Regras da Tocaia (antes "emboscada") — não perder

Lista do que o usuário pediu para a tocaia (02–03/12/2026). Toda mudança na tocaia precisa manter tudo isto. Testes automáticos: tools/teste_tocaia.py (regras numeradas no arquivo, rodam no CI antes de cada versão).

## Avisos sonoros (03/12, regras do usuário: "não auxilia mais nas caçadas para não perder a imersão")

Voz e som só em seis momentos. Todo o resto é só texto no app (avisar é silencioso de fábrica; voz só com falar=True):

1. Oferta da missão urgente do veterano (troféu de 85%+ e estimado acima de ouro, desde 09/12).
2. Ao aceitar a missão do veterano: resumo da zona (painel.resumo_zona_veterano): que zona, a que distância e direção fica o ponto, se o veterano está indo para lá (ou já está), de que lado esperar com o vento, viagem rápida. Aceitou sem zona ainda → "quando o jogo mostrar, eu marco a tocaia e faço o resumo"; o resumo vem por voz quando a tocaia é marcada.
3. Ao chegar no círculo da tocaia (briefing_tocaia, uma vez por plano): só a sua posição em relação ao vento (a favor / de lado / "cuidado: o vento leva o seu cheiro para a zona, fique do lado X") e se o bicho ainda está indo para a zona, já está nela, não está mais indo ou se algo o assustou (alerta ou correndo). Sem distância, lado, tempo, predador nem conselho.
4. Fim da tocaia (como já era): "Alvo abatido" (urgente: "leve para empalhar"), "X abatido. Tocaia encerrada." (tocaia comum), "o veterano morreu de velhice. A tocaia acabou."
5. Câmeras da reserva (06/12, pedido do usuário): quando o alvo da missão (ou, na tocaia comum, um bicho da espécie) entra nos ~110 m do centro da zona andando para ela, uma vez por plano: "De acordo com nossas câmeras na reserva, o alvo/o animal está se aproximando da zona, vindo pelo <lado>." NUNCA diz a distância. Não avisa bicho em alerta nem de passagem para outra zona (painel.aviso_camera_tocaia). Ajustes › "Aviso falado das câmeras da reserva" (aviso_camera_tocaia, ligado de fábrica).
6. Espreita: o bando saiu da zona (06/12 22h43, usuário: "pode ser aviso sonoro sim, com a sugestão de ir para outro bando"). Com a espreita em uso, antes de você chegar ao ponto final (> 40 m), zona sem nenhum bicho da espécie a 150 m por 45 s seguidos → uma vez: "O bando de X saiu da zona da espreita. Sugiro ir para o bando N, na zona de Y." (ou que nenhum outro bando está numa zona). Só caça grande/média (espreita.vigiar).

- Saíram de vez (código apagado em 03/12): chamariz (funcionou / ninguém respondeu), bicho chegando ou se afastando da zona, leitura do alvo durante a caçada, "o bando não veio", "o vento virou", card do alvo da missão no jogo (distância, lado e vento) e a troca sozinha da tocaia comum para onde o bando está.
- Sem aviso, o app ainda anota se o bando veio (painel.anotar_resultado_tocaia): bicho da espécie (ou o alvo) a < 60 m da zona → veio; você no ponto 10 min reais depois da hora prevista e ninguém a < 250 m → não veio. Serve para aprender as horas da zona.
- Só texto, sem som: hora de sair, licença acabou, tocaia que mudou de zona porque o alvo mudou de rumo, ponto que mudou, ofertas de tocaia comum (e "a oferta de tocaia mudou"); no app web, animal bom no binóculo, carcaça nova, foto enviada e munição baixa. Avisos de ajuda na caçada não mostram card no jogo.
- Celular em segundo plano: saiu (03/12). O app Android voltou a ser como antes de 02/12 20h42 (sem AvisosService nem /api/avisos).
- Ajustes › "Resumo falado ao chegar no círculo da tocaia" liga/desliga o item 3.

## Regras da espreita de 07/12 22h15 (usuário; valem acima de TUDO o que está abaixo sobre ofertas e teleporte)

1. **Teleporte:** "mandar pro teleporte oficial (agentes, cabanas, barracas, torres) mais próximo". Um salto só, para o
   ponto de viagem rápida descoberto mais perto da zona, na altura guardada desse ponto (espreita.ponto_oficial,
   companion.viajar_espreita). Barraca: 10 m ao lado. Só fica de fora ponto a menos de 120 m da zona (chegaria em cima
   do bicho). Se o vento leva o cheiro dali até a zona, o app avisa para dar a volta. Sem ponto oficial perto: não
   teleporta e diz por quê. Sem etapas de 300 m, sem medir candidatos, sem o salto 20 m ao lado de um ponto (era o que
   fazia cair e desmaiar). De lá o caçador vai a pé, agachado, até o ponto de espera marcado no mapa.
2. **Ofertas, "inegociável":** espreita SÓ onde há bicho da missão na zona agora, em qualquer tipo de zona (comer, beber,
   dormir) e para qualquer espécie, pela mesma leitura dos selos verdes do mapa (bichos a até 120 m do centro da zona).
   Sem filtro de tipo de zona, de zona cansada ou de quem está andando. Zonas coladas com os mesmos bichos viram uma.
   Lista da zona mais perto para a mais longe, até 8 (a do bicho da missão entra sempre). Coelho e aves: sem espreita
   (o jogo só cria esses bichos perto do caçador; o app não vê a zona) e o app diz isso.
3. **O animal da missão:** a zona que tem o animal exato da missão (censo) aparece marcada com ★ e em primeiro, para o
   caçador escolher (antes o app escondia qual era).
   07/12 22h55 (usuário: "dizia ter o veado da missão e só tinha 1 macho adulto"): todas as zonas de veado tinham algum
   jovem, então a ★ não dizia nada. Agora cada zona mostra QUANTOS bichos servem para a missão ("★ 3 servem") e quem
   está nela pelo censo (sexo e classe de idade de cada um); a lista vem pelas zonas com mais bichos que servem e
   depois pela distância. O peso o censo não sabe: o app avisa para conferir no binóculo.
   07/12 23h33 (usuário: "certifique que a espreita indicará bandos que sirvam de acordo com a missão"): com a missão
   pedindo sexo, idade, potencial ou o animal certo, SÓ entram as zonas com pelo menos um bicho que serve. Se outra
   missão ativa da mesma espécie aceita qualquer um, todas as zonas com bicho valem.
- Missão urgente do veterano (07/12 23h33, usuário: "achei o lince pelo filtro de bandos; a missão não avisou"): o
  app procura o veterano também na leitura da reserva toda (antes só o que o jogo mostra perto). Achou fora das zonas:
  aviso em texto, uma vez; numa zona ou indo para uma: marca a espreita e faz o resumo por voz, como antes.
   08/12 00h50 (usuário: "tô mais preocupado com as missões de espreita; quero elas funcionando corretamente"):
   - A idade do censo era só a parte em anos inteiros guardada no save; a idade real soma o ponto do ano em que o
     jogo está (populacao.ano_do_bloco; ver descobertas técnicas). A classe de idade de "quem está na zona" e de
     "servem" passa a usar a idade real; entre duas classes já medidas nos abates, a troca é na virada de ano.
   - Missão com peso mínimo em kg ("jovem com um peso mínimo de 48 kg"): o save não guarda peso. O app usa os abates
     do caçador (peso, sexo e classe que o jogo dá no abate): bicho de espécie/sexo/classe cujo maior peso já visto,
     com folga de 10% (20% com um abate só), não chega ao mínimo NÃO conta como "serve" (fêmea jovem de
     veado-de-cauda-branca: 32 kg). Sem abate nenhum daquele tipo, o app não sabe e não tira ninguém. O texto vira
     "★ N podem servir (peso: confira no binóculo)", cada bicho que serve leva ★ em "Na zona", e o cartão da espécie
     explica o que os abates dizem (espreita.pesos_vistos, peso_alcanca, texto_peso). No abate o jogo dá o peso: a
     espreita só encerra com o peso pedido.
   - Cada bicho conta só na zona da espécie mais perto dele (até 120 m). Antes um bando a 5 m de uma zona e a
     ~115 m da vizinha aparecia nas duas, ou trocava de zona na lista (visto no jogo em 08/12).
   - 09/12 (usuário: "quando as zonas são perto uma da outra, o app lê que o mesmo bando está nas duas"; no jogo:
     197 zonas com selo, 62 pares de zonas do mesmo bando acesas juntas e 17 de bandos diferentes): **cada bando conta numa
     zona só** (`painel.bichos_por_zona`, a mesma leitura no selo verde do mapa, na espreita e em `na_zona`). Bando = o do
     censo (sem censo: bichos a até 120 m um do outro); grupo do bando longe do resto conta à parte. A zona: a do próprio
     bando quando o app sabe qual é, senão a com mais bichos dele dentro (até 120 m) e, empatando, a mais perto do meio.
     Conta quem está a até 120 m dessa zona.
   - Espreita em uso: se ela começou com bicho que serve e na zona só ficaram os que não servem, o app avisa por
     voz, uma vez, e sugere outro bando (como quando o bando sai).
   - Ponto de espera no chão: a visão estimada até a zona entra na escolha (leque de até 60° de cada lado do vento,
     nunca onde o cheiro vai para a zona).
   - Virada de ano dos bichos (a cada 3 dias do jogo todos ganham 1 ano): com a missão pedindo idade e a virada em
     até 24 h do jogo, o cartão avisa que a classe vai mudar (espreita.virada_ano_h, texto_virada).
   - Conferido no jogo (08/12 01h15): espreita do veado junto à Barraca 19; teleporte sem queda; os 4 bichos da zona
     no jogo (3 Juvenile + 1 Mature) batem com o censo corrigido (macho jovem ★, 2 fêmeas jovens, macho adulto maduro).
   - Com o caçador perto do bando (bichos carregados pelo jogo), o mod manda peso, classe, dias e sexo de cada um:
     aí "serve" é exato ("★ 1 serve para a missão (peso lido no jogo)", com o peso de cada bicho em "Na zona"), e
     zona em que o jogo mostrou que ninguém serve sai da lista. Os abates lidos do save (todos os da carreira) entram
     na régua de idade e no peso por classe. No abate vale o que o jogo deu (mesmo com o bicho no censo).
   - Testes: "Censo (08/12): idade real…", "Espreita (08/12): missão com peso mínimo…".
- Bando em pausa (espreita nos últimos 3 dias) continua na lista, só marcado.
4. **Duas listas (07/12 22h28):** "ESPREITAS ANIMAIS DAS MISSÕES" (regras 1–3) e "ESPREITAS ANIMAIS GERAIS": as
   outras espécies da reserva que o app vê, só as 3 zonas de cada espécie com mais bichos agora (espécie com 1 bicho
   por zona também tem 3 opções). Usar e teleportar funcionam igual. Teste: "Espreitas gerais (07/12 22h28)...".
- Testes: "Espreita (07/12 22h15): qualquer zona...", "Teleporte da espreita (07/12 22h15)...", "Espreita (07/12 22h15):
  mostra QUAL zona...", "Espreita de predador (07/12 22h15)...", "Espreita de coelho e ave (07/12 22h15)...".

## Missão com o animal certo segue ONDE ELE ESTÁ (08/12 06h50, usuário; vale acima das regras de "para onde ele vai")

Usuário: "Espreita: mesmo problema. Me mandou fora do horário e zona errada. Quando atualizou o bando de lobos me
sugeriu outra zona. Fui, deu desmaio, fui de novo, deu certo. Porém zona errada, o bando estava em outra. Continuo sem
entender por que é tão difícil, sendo que já monitoramos o bando em tempo real."

O que o registro mostrou: a missão urgente do veterano (lobo) guardava a zona vista na hora da OFERTA e a usava ao
aceitar, 14 min depois, com previsão para 8 h do jogo à frente; trocava de zona pelo palpite de "para onde ele vai"
(lobo vagueia: comida → descanso → comida em 10 min) e o bando estava a 288 m da zona marcada, fora de todas; e o
teleporte da missão ainda era o antigo (salto ao lado de um ponto do mapa + etapas), que derruba.

1. **Onde ele está agora** (`painel.zona_do_alvo`): dentro de uma zona dele (até 120 m) → essa zona; fora de todas → o
   próprio lugar do bicho, como zona "viva" (`"vivo": True`, tipo "Bando"; `painel.zona_ref` guarda x, y e a marca). O
   plano aceita esse ponto livre (`painel.emboscada`, `fz["vivo"]`): ponto de espera a favor do vento em volta do bicho.
   Acabou o "indo para" na missão com alvo (oferta, aceitar, vigia e botão).
2. **Ao aceitar** vale onde ele está naquela hora, não a zona da oferta. Sem a leitura dele (o app acabou de abrir:
   ~2 min), não marca zona nenhuma e diz isso; marca sozinho quando achar.
3. **Seguir** (`tocaia_earl.vigiar_rumo_alvo`, a cada 10 s): ele saiu de onde a espreita está (mais de 130 m do centro
   e a zona nova a 50 m+; fora das zonas, 150 m+) por 30 s → você longe do ponto (> 300 m): a espreita muda sozinha
   para onde ele está (no máximo uma vez a cada 3 min; andando fora das zonas o círculo só segue, sem aviso a cada
   troca); você no ponto ou perto: não mexe, avisa em texto (um por quadro de 200 m e no máximo um a cada 3 min) com
   a distância e o lado, e o botão "Mudar a espreita para onde ele está" leva para onde ele está NA HORA do clique.
4. **Teleporte de toda tocaia/espreita** (`teleporte_tocaia`): sempre a regra 1 de 07/12 22h15 (um salto só para o ponto
   oficial mais perto, na altura guardada; de lá a pé). Sem ponto oficial perto: não teleporta e diz por quê.
- Testes: "Missão com alvo (08/12 06h50)…", "Tocaia aceita (06/12): teleporte…", "Avisos sonoros (03/12)…".
- Também pesou: o app foi atualizado duas vezes com o usuário caçando (06h34 e 06h44); cada reinício deixa a leitura
  da reserva ~2 min fora. Regra: não instalar versão nova com ele em caçada sem avisar antes.

## Mudanças de 07/12 (usuário, valem acima das regras antigas abaixo)

- **Nome:** tudo que o caçador lê ou ouve diz "espreita", nunca "tocaia" (app, celular, voz, mapa do jogo, LEIA-ME).
  Os nomes internos do código (tocaia_earl, emboscada_ativa, /api/tocaia_*) ficaram como estavam.
- **Fim da espreita no abate (espreita.abate_encerra):** só termina quando o caçador abate o animal da missão: a
  espécie e, se a missão pede, o sexo, a idade, o potencial ou o animal exato (espreita.requisitos). Bicho de outra
  espécie, ou da mesma sem o que a missão pede, não encerra e o relatório de fim não sai. Sem missão pedindo nada além
  da espécie, vale qualquer um dela. Teste: "Espreita: só termina no abate do animal da missão".
- **Teleporte da espreita (companion.viajar_espreita):** deixa o caçador a ~300 m do PONTO DA ESPREITA (onde ele
  espera). 12 pontos em volta (fora da água, a 200 m ou mais da zona) + estruturas a 200–400 m do ponto. A viagem vai
  em etapas até ~500 m do ponto; aí o mod mede a visada de cada candidato até a zona e dele até ele mesmo (essa só
  confere se há chão), espera até 15 s e escolhe, nesta ordem: **chão medido** (nunca no céu), **estrutura perto**
  (≤ 60 m), **visão limpa até a zona**. O vento NÃO entra na escolha; ao chegar, a voz diz se ele está contra o vento
  (o cheiro não vai para a zona) ou a favor (vai). Teste: "Teleporte da espreita: ~300 m do ponto...".
- **07/12 08h (usuário, corrige o de cima):** estrutura de caça vale no PONTO DA ESPREITA (ao alcance do tiro, com
  qualquer vento; o vento só desempata). A chegada do teleporte é qualquer lugar a ~300 m do ponto, nunca mais perto
  da zona do que o ponto (+50 m), sem preferir estrutura: chão medido e depois o mais longe da zona. As etapas vão para
  ~350 m atrás do ponto e nenhuma para a menos de 400 m da zona. Bando fora do horário da espécie e da zona (de
  passagem) não vira oferta. **07/12 11h54 (usuário: "havia marcações verdes nas zonas de comer de veado, com animais,
  e não havia espreita… tira esse horário de sair, cálculos de tempo"):** caça grande e predador viram oferta SÓ por
  ter bicho na zona agora (comer/beber para caça grande, descanso para predador), sem horário de sair, sem "resta",
  sem "costuma ficar até" e sem o filtro de 20 min. Quem anda para fora da zona continua de fora (_na_zona).
  Coelhos e aves continuam pelo horário (o jogo não mostra esses bichos de longe). Testes: "Espreita fora do horário",
  "bando na zona é oferecido mesmo com o horário de comer acabando", "caça grande sem 'resta'".
  **07/12 12h07:** bando em pausa (espreita sua nos últimos 3 dias) não some mais: vai para o fim da lista, marcado
  "você já fez espreita neste bando nos últimos 3 dias". Teste: "bando que já teve espreita vai para o FIM da lista".
  **07/12 12h12:** bicho pastando (passo < 40 m entre dois pontos da simulação, para qualquer lado) conta na zona; só
  fica de fora quem atravessa (passo > 40 m para fora). Antes, qualquer movimento no último minuto sem ir para o
  centro tirava o bicho (carneiros pastando sumiam das ofertas). Teste: "bicho PASTANDO na zona". Nunca teleportar para o centro de estrutura/barraca/torre/agente: 20 m antes e o mod
  procura chão livre (nada a menos de 3 m acima).
  **07/12 17h28** (usuário: "um teleporte clicado na espreita falhou"): Teleportar com você já no ponto de chegada
  escolhido não pode acabar calado: o app diz "Você já está no ponto de chegada". Cada teleporte pedido e o motivo do
  fim de cada viagem em etapas vão para o registro do app. Teste: "Teleporte da espreita com você já no ponto".
- **Mochila:** não monta nem volta sozinha. "Montar mochila" (missão, espreita, Mochila, Diário) abre a Mochila
  automática: sugestões (as suas e as de comprar) com Confirmar, Descartar e o espaço (1–2 armas, 3–8 itens). Arma e
  calibre mais fortes; nunca troca binóculo por telêmetro nem o contrário; só o que afeta a espécie
  (extras.sugestoes_mochila, companion.aplicar_sugestao).
- **Rota com várias paradas:** saiu do app (sem patrulha não fazia sentido). Fica a rota até o pino.

## Tocaia aceita: teleporte, mochila e espera (06/12, pedidos do usuário)

- Ao aceitar uma tocaia, antes de fechar, a janela "Tocaia aceita" mostra a missão (alvo, se ele já está indo e quando chega) com "Teleportar para o ponto" e "Montar mochila". As missões ativas de tocaia têm os botões Teleportar e Mochila.
- Teleporte (painel.ponto_teleporte_tocaia): 10 m atrás do ponto de espera, do lado de fora da zona. Se o vento de agora leva o cheiro daí para a zona, chega do lado para onde o vento sopra, à mesma distância (contra o vento).
- Depois do teleporte, se o jogo não mostra o alvo indo e a hora prevista está a mais de 30 min de jogo: "Esperar até ele chegar" passa o tempo até ~15 min antes (/api/tocaia_esperar). Com o alvo já indo: só esperar no ponto.
- Ofertas do Earl mais perto do horário: só se a hora de sair (pela zona) é agora ou em até 1 h de jogo (TOC_JANELA_H). Nada de oferta que manda dormir horas.
- Licença antes de aceitar: a oferta avisa quando a licença da espécie acabou ou não existe nesta reserva, com o botão de comprar.
- 06/12 20h37 (usuário: "a tocaia do urso não me teleportou pro ponto"; ele tinha usado a viagem rápida do plano, que leva a uma torre a 1,7 km): o plano em uso tem "Teleportar para o ponto" (com ou sem missão, /api/tocaia_teleporte com tocaia_em_uso) e a viagem rápida se chama "Viagem rápida até X", avisando que NÃO é o ponto.
- 06/12 20h38 (usuário: "só espingarda é sem mira"): ao montar a mochila, rifle (tudo que não é espingarda) sem mira recebe a melhor mira que você tem (maior aumento); espingarda com mira perde a mira. A mira sai primeiro da espingarda e depois vai para o rifle.
- Mochila pelas regras (só pelo botão, extras.sugestao_regras): arma e calibre mais fortes que o caçador tem para a espécie; grande (cervídeos, carneiros, antílopes, uapiti, alce, bisão) no espaço 2; pequeno e médio no espaço 1; predador (lobo, coiote, raposa, felinos, ursos): espingarda própria no espaço 1 e rifle no espaço 2. Troca só arma, calibre e chamador da espécie (cheiro, chamariz e isca ficam). Montada pela missão: quando ela acaba (paga, concluída, desistida, vencida) a mochila volta sozinha para como estava (vigiar_mochila_missao).

## Relatório da tocaia e agenda dos bichos (06/12, sugestões 2 e 3 escolhidas pelo usuário)

- Relatório: toda tocaia que acaba (abate, parada, missão abandonada, prazo da missão, 3 h reais, outra tocaia no lugar) passa por painel.encerrar_tocaia / relatorio_tocaia e gera UM relatório, guardado em dados["tocaias_relatorios"] (até 200). Nada de pular o relatório limpando emboscada_ativa à mão.
- O que entra (painel.acompanhar_tocaia anota durante a tocaia, sem aviso nenhum): previsão no começo (hora de chegada e lado de onde vem), quando você chegou ao ponto (≤ 25 m), o lado por onde o bicho entrou nos ~110 m da zona, a hora em que chegou nela (< 60 m), quanto você esperou no ponto e se abateu. Bicho que já estava na zona quando a tocaia começou não conta como chegada. "No horário" = até 30 min de jogo antes ou depois da previsão.
- Aviso do relatório: SÓ TEXTO (não é um dos momentos de voz) e sai ≥ 8 s depois do fim e de qualquer outro aviso, para não cobrir a voz do abate.
- Diário › Tocaias: acerto por espécie (abates/tocaias, bicho veio, na hora prevista, espera média) e as últimas tocaias. Diário › Agenda: quando cada espécie come e dorme, com os horários lidos do jogo (horarios_<mapa>.json; as outras reservas pelas cópias da carreira), espécies com a mesma rotina juntas e, na reserva onde você está, quem está comendo agora e quando volta.
- Agenda na ficha (06/12, sugestão 4): a ficha do animal (binóculo no jogo e mapa do app) e a página da espécie no Diário mostram a agenda do dia da espécie (painel.agenda_especie): barra de 24 h (comendo / dormindo / andando) com a hora de agora, as faixas de comer e "comendo agora, até X" ou "volta a comer às X". Só texto, sem aviso.

## Para onde o bicho vai (02/12 20h, pedido do usuário: "o jogo tem que ter um código dizendo para onde ele vai")

- O mod lê de cada bicho médio/grande a até 800 m (em animais.json, a cada 2 s): comp (nome do comportamento: Eating, Walking, EatWalking, Sniffing, Ruminating, Sitting, Cleaning, Idling, InBurrow…), alerta e o destino do trecho que ele anda (dx, dy = AIController:GetPathFollowingComponent():GetPathDestination(), só com PathFollowingStatus == 3).
- O bando anda em trechos de 25–150 m que apontam para a zona; o último termina dentro dela (sonda 19h50: veados da cama para a comida, 221 → 143 m, último trecho a 7 m do centro). Passos curtos (~15 m, farejando) não dizem destino; o rumo do bando ajuda.
- Zona certa pelo bando (03/12, usuário: "o app não consegue direcionar para uma zona certa e no tempo certo"): cada bando tem 7 zonas fixas no mapa (comida, bebida, descanso; bando_jogo das zonas = chave do ícone do bando) e o bicho só anda entre as do bando dele. O jogo não diz o bando de um bicho ao vivo (sondas 03/12: o alvo do EcoSim é C++ sem reflexão; WalkToEcoSimTargetBehaviour não expõe o destino). O censo do save diz o bando de cada animal (o índice é contado dentro da espécie: chave = espécie|índice; Colorado tem 164 bandos = 164 grupos de 7 zonas); painel.aprender_bando_zonas liga bando do censo → bando do mapa quando o bicho está parado e calmo a ≤ 100 m de zonas de um único bando (1 voto por bicho a cada 60 s, guardado em dados["bando_zonas"][reserva]; vale com ≥ 2 votos e ≥ 70%). Conferido com o jogo aberto: bandos de veado, censo ↔ mapa 1 para 1.
- Aviso de bandos aprendidos (03/12, pedido do usuário): painel.avisar_bandos_da_area. Cada bando novo aprendido entre os que estão à sua volta (até 800 m) = aviso só de texto no app ("3 de 5 à sua volta", quais faltam, quantos da reserva); quando todos os bandos à sua volta estão aprendidos = card no jogo também. Nunca som. Uma vez por bando (dados["bando_zonas_avisados"]). Ajustes › "Avisar quando aprender os bandos da área" (aviso_bandos_aprendidos).
- Com o bando conhecido, _zona_do_trecho só olha as zonas dele (até 2,5 km); sem ele, as da espécie a até 1 km.
- indo_para aceita com 1 trecho quando só uma zona do bando está na frente (ou o trecho termina nela, ou a melhor está a ≤ 14° e a segunda a > 25°), ou quando outro bicho do mesmo bando anda para a mesma zona; senão, 2 trechos seguidos.
- painel._zona_do_trecho: zona para onde o trecho aponta (rumo ≤ ~35° e aproximando ≥ 60% do trecho) ou onde o trecho termina (≤ 60 m). indo_para: último trecho termina na zona, ou 2 leituras seguidas (≥ 20 s) apontando para ela (mais as regras do bando acima). Bicho em alerta não conta. Com leitura do jogo, o rumo da trilha NÃO é usado (parado = não está indo).
- Isso manda em a_caminho (fonte "jogo"); sem leitura (mod antigo) cai no rumo da trilha. Velocidade do bicho: a medida na trilha, senão ~0,6 m/s.
- O mod lista também o bicho morto (a carcaça continua sendo animal do jogo). O app ignora quem você já abateu (painel._sem_abatidos).

## Simulação dos bichos (06/12, usuário: "quero tudo")

- O app lê na memória do jogo o rastro de cada bicho médio/grande da reserva (memoria.Rastro → simulacao.py; detalhes em descobertas-tecnicas). A cada ~5 s guarda onde cada um está e se está andando (o ponto mais novo mudou há < 2 min).
- Bicho da simulação que o jogo não está mostrando entra nas mesmas trilhas dos bichos à vista (painel._rastrear_simulacao): comportamento Walking/Idling, nunca em alerta, e a cada ponto novo o trecho para onde o rastro aponta (80 m à frente) vira uma "perna" para _zona_do_trecho. Assim indo_para, a_caminho, previsao_viva, zona_do_alvo e as ofertas valem na reserva toda. Velocidade dele: 1,1 m/s reais (medida).
- 06/12 20h33 (usuário: "a tocaia do lince falhou, ao chegar disse que o animal não estava mais vindo"): pela simulação, "indo para a zona" só com 2 pontos novos seguidos para a MESMA zona e chegando mais perto (≥ 20 m); predador (lobo, coiote, raposa, felinos, urso) precisa de 3. Nada de aceitar com 1 ponto. Pulo de mais de 250 m (a simulação refaz rastros quando o jogo salva) zera o bicho. Bicho que você abateu continua na simulação: fica de fora.
- 06/12 20h34 (usuário: "teleportei, o app me mandou pro meio do lago. Desmaiei"): ponto de espera na água pesa 500 (só se não houver nada seco); plano fixo com o ponto na água é refeito; o teleporte vai para o ponto seco mais perto (de preferência sem levar o cheiro para a zona).
- Usado só na tocaia, nas zonas e no manejo (_vivos_tocaia). Voz, cards e avisos de "bicho perto" continuam só com o que o jogo mostra (animais.json).
- Aprende bandos: bicho parado há ≥ 150 s dentro de zonas de um bando só = 1 voto (mesma regra de aprender_bando_zonas, sem o aviso "à sua volta"). Aviso só de texto, no máximo a cada 10 min: "Aprendi N bandos pela simulação do jogo". A patrulha de bandos saiu (06/12, usuário: "se perder sentido, pode tirar").
- Troféus: o mapa continua com a última posição do binóculo. O app sabe se está vivo/sumiu e oferece "Tocaia para ele" na zona para onde vai (zona_do_alvo), sem mostrar a posição.
- Manejo ao vivo: bicho do censo fora da simulação por 4 min (não abatido por você) = "sumiu (provável morte)", com o predador mais perto anotado (dados["sim_mortes"]); predadores a até 250 m de um bando que eles caçam.
- Ajustes › "Ler a simulação dos bichos" (bandos_memoria) desliga tudo isso.

## Zona e aba Tocaia

- Quem decide a tocaia é o que o JOGO mostra o bicho fazendo (02/12 22h, usuário: "Peguei uma missão de tocaia na aba tocaia, lá dizia que não esperaria quase nada. Cheguei e ele avisa que não tem nenhum carneiro na zona, que está a mais de 400 m dela. As missões geradas ali nos cards tbm tem que ser nas regras.").
- "Dá para fazer agora" só aparece com bicho da espécie na zona ou indo para ela (leitura do jogo), com o caçador chegando e esperando até ~10 min reais.
- "Mais tarde": também com o jogo mostrando o bicho, com a hora de sair.
- Zona que só bate pelo horário (nenhum bicho à vista na zona ou indo para ela) vai para a lista separada "Só pelo horário (sem confirmação do jogo)". O plano dela diz "sem previsão do jogo" e nunca promete "quase nenhuma" espera.
- Bicho de passagem não conta: chegar mais perto da zona a caminho de OUTRA zona não entra nos cartões, no plano nem no resumo (previsao_viva só conta quem o jogo diz que vai para ESTA zona).
- O horário da zona vale na hora em que o caçador CHEGA (02/12 19h28: 223 min de espera). "Sair agora" só quando a hora de sair já chegou.
- Ordem de preferência (02/12 16h33): 1º bando a ≥ 200 m da zona e indo até ela, com o caçador chegando antes; 2º bando a caminho mas chegando antes do caçador; 3º bando já na zona; 4º só pelo horário (plano B, lista separada).
- Preferir zonas a até 750 m do caçador (o jogo só mostra animais nessa distância).
- A tocaia comum não muda mais de zona sozinha (saiu em 03/12: era ajuda na caçada).
- Zonas cansadas (abates recentes) ficam fora.

## Abate durante a tocaia

- Missão com alvo (02/12 21h11): "Alvo abatido" por voz (na urgente: "leve para empalhar"), a tocaia acaba e o app para de acompanhar ele.
- Tocaia comum, sem missão (02/12 22h26, usuário: "Eu abati e ele continuou me atualizando sobre a posição da raposa"): abateu um bicho da espécie da tocaia → "X abatido. Tocaia encerrada." por voz e a tocaia acaba.

## Tocaia de missão com alvo (02/12 20h32, usuário: "o app devia ter previsto isso antes de marcar a tocaia aqui")

- A zona da tocaia de um alvo = a zona para onde o jogo mostra ele indo; parado dentro de uma zona dele, essa (painel.zona_do_alvo). Vale para a missão urgente e a tocaia comum do Earl. Sem isso não marca tocaia em zona qualquer.
- Alvo de missão ativa muda de rumo para outra zona (vigiar_rumo_alvo, a cada 10 s): caçador a > 300 m do ponto → a tocaia vai sozinha (no máximo a cada 3 min); caçador a ≤ 300 m → não mexe e deixa o botão "Mudar a tocaia para onde ele vai" (/api/tocaia_mudar). Os dois avisos são só texto.
- 05/12 (alarme falso no troféu de 05/12: "mudou de rumo" com ele já na zona; ficou e foi abatido lá): alvo a ≤ 130 m do centro da zona da tocaia não "mudou de rumo" (um trecho apontando para fora é ele andando dentro da zona). A virada para outra zona tem de se repetir por 30 s antes de avisar ou mudar (RUMO_NA_ZONA_M, RUMO_CONFIRMA_S em tocaia_earl.py).
- Alvo que saiu da zona depois de sair e entrar no jogo: a missão não é cancelada sozinha (decisão do usuário, 02/12).

## Ponto de espera

- O ponto é SUGESTÃO, não obrigação (02/12 16h10).
- Círculo da tocaia: 100 m (02/12 20h27; missoes.RAIO_TOCAIA_M).
- O ponto não muda sozinho com o caçador a menos de 300 m dele.
- Ótima visibilidade é obrigatória (visão medida no jogo manda; < 40% descartado). Candidatos em passos de 5° do vento; com ponto fixo, só a visão dele é pedida.
- Vento a favor; o cheiro não pode chegar à zona. Longe de zonas de outros animais (< 120 m pesa muito). Fora do caminho de qualquer bicho até a zona (< 100 m pesa muito). Estrutura de caça perto, com vento a favor → esperar nela. De lado para o caminho do bando. Chão firme.
- Do seu lado do caminho do bando (02/12 22h23): ponto do outro lado obriga a rota a cortar o caminho dele (+20 na escolha).

## Rota

- 06/12 (usuário: "só desviar do bando da tocaia, outros animais, paciência"): a rota desvia SÓ do bando da tocaia, com o peso forte de sempre (custo até 150 m; < 80 m → cruza, o cartão avisa e o Earl não oferece a missão):
  - cada bicho do bando (à vista ou pela simulação do jogo), com o caminho dele até a zona (painel._bando_da_tocaia: bando aprendido; sem ele, os da espécie a até 1 km da zona);
  - o caminho por onde o próprio plano espera o bando chegar (vem → zona; com o bando acompanhado, vem = onde o bando está agora);
  - trajetos de outros bichos indo para zonas e zonas de outros bandos não entram mais no desvio da rota.
- (02/12 22h23, regra antiga, substituída em 06/12: desviava de qualquer bicho vivo e do caminho dele.)
- Pelas trilhas e contra o vento, desviando de água, rocha e encosta. Os últimos metros seguem o terreno.
- A trajetória do bando não aparece para o caçador.
- Marcas da rota no mapa do jogo: contadas do ponto de espera para trás, paradas enquanto ele anda; longe (> 400 m) regravadas a cada 45 s.

## Tempo

- CORRENDO até ~200 m do ponto, agachado só no fim (corrida medida nos passos dele; padrão 4,5 m/s; medida 5,2 m/s).
- Chegar ao ponto e não esperar mais que ~10 min reais.
- 05/12 (usuário: "fica mais real e menos artificial"): o horário das zonas vem do jogo. O mod lê do EcoSim os horários de comer e dormir de cada espécie (Scripts\horarios.lua → horarios_<mapa>.json; cópia na pasta da carreira). Zona de comer = horário de comer; de dormir = horário de dormir; de beber/andar = horas da tabela padrão em que a espécie está acordada (noturno: todas as horas acordadas). O que o app aprendeu olhando a zona e o binóculo continua mandando; a tabela padrão só vale sem o horário do jogo. Ex.: veado-de-cauda-branca no Colorado come 4h23–9h41 e 14h17–19h35 (a tabela padrão só tinha 17h–19h à tarde).
- 06/12 (usuário: "trace o plano com tempo exato de chegada minha e do bando"): o plano traz `horarios`: a hora (relógio do jogo) e os minutos reais em que VOCÊ chega ao ponto (a pé ou com a viagem rápida, o que for mais rápido) e em que o BANDO chega à zona (painel.chegada_bando: indo para ela = distância ÷ velocidade, 1,1 m/s na simulação; já na zona = agora; parado longe = sai quando a zona abre e anda até lá), e a folga em minutos. O botão de viagem rápida continua.
- "Hora de sair": uma vez por plano, no app do PC, só texto; não aparece com você já no círculo.
- Viagem rápida até o ponto mais perto (agente, acampamento, torre, barraca; fora de zonas e sem levar o cheiro). Marcas da tocaia não são pontos de viagem rápida.
- De carro perto da zona espanta os bichos. Ideia pendente: sugerir onde largar o carro.

## Janela

- Cartão de missão (opção A) com a arma na mão, linha "🐾 a N m da zona de X e indo para ela agora · ele chega em ~A min, você em ~B min" e o prazo ("vale 45 min depois de aceitar · desistir não tem multa"; aceita: "faltam N min"), aviso de rota que cruza. O botão da missão de tocaia aceita é "Desistir" (sem multa).
- Ver a tocaia antes de aceitar ("Ver tocaia" nas ofertas), com Tirar do mapa, Recusar missão e Aceitar missão (02/12 21h55). Fechar a janela tira a prévia.
- No topo: missões do Earl com Aceitar / Ver tocaia / "Mudar a tocaia para onde ele vai". Replanejar sozinho não pisca.

## Espreita (06/12 noite, usuário: "só oferecer tocaia quando o bicho já estiver na zona"; nome escolhido por ele)

Substitui as ofertas automáticas de tocaia do Earl (desde 20h45 elas tinham 20 ofertas, todas retiradas em ~1,3 min,
0 abates: o destino vinha só do rumo da trilha e a folga de tempo era curta). Código: bridge/espreita.py; janela
"🎯 Espreita" (lote.js); /api/espreita_opcoes e /api/espreita_usar.

- Só espécies de missões ATIVAS: contratos do Earl (especie, especies, cond.especie, tocaia.especie ou o grupo) e
  contratos dos agentes no jogo (espécies citadas ou o grupo). Aves e coelhos entram. Sem missão, nenhuma espreita.
- Caça grande e média: só com o bicho JÁ na zona (à vista ou parado na simulação, a até 120 m do centro; andando
  há menos de 60 s é passagem e não conta). Só zonas de comer e de beber; descanso nunca.
- Aves e coelhos/lebres (o jogo cria na hora, perto de você): pelo horário de comer da espécie no jogo (aberta agora
  ou abrindo em até 1,5 h). O chamariz traz as aves; o coelho sai da toca, que fica sempre no mesmo lugar da zona.
- Pelo menos 3 bandos diferentes da mesma espécie por missão (até 5), para trocar se o primeiro não tiver o bicho
  certo. Menos que 3: avisa "Só N bandos com bicho agora".
- Ponto de chegada a ~300 m da zona (mais, se o ponto final já fica longe) e ponto final, os DOIS contra o vento
  (do lado para onde o vento sopra, até 60° de desvio), secos e fora de outras zonas. O app mostra quantos metros
  avançar agachado da chegada até o ponto final.
- Ponto final: estrutura de caça SEMPRE primeiro (contra o vento até 70°, a 35–150% da distância de tiro, o cheiro não
  chega à zona, longe de zona de outro bando); entre bandos com o mesmo número de bichos, os que têm estrutura vêm
  antes. Sem estrutura: no chão, à distância de tiro (grande 150 m, média 100 m, pequena 40 m, ave 30 m).
- 07/12 (usuário: "Não tá funcionando teleporte pra essa espreita"): a chegada fica no mato, sem altura conhecida, e longe o mod cancelava ("sem altura do chão no destino"). Teleporte sem altura vai em etapas (companion.viajar): primeiro ao ponto do mapa ou barraca mais perto do destino (10 m antes, com a altura dele) e de lá em saltos de até 500 m sem altura (o terreno já carregou e o mod mede o chão); se um salto não acontece em 15 s, tenta com metade do salto (até 4 vezes) e desiste com aviso. Regra testada.
- Teleporte direto ao ponto de chegada, refeito com o vento de AGORA (virou: muda de lado). A opção de viagem rápida
  continua: ponto do mapa (acampamento, torre, agente, barraca) a ≥ 300 m da zona, sem levar o cheiro até ela, e o
  app diz os minutos a pé até a chegada.
- Em uso, vira o plano da tocaia de sempre (rota, mapa do jogo, relatório), com o ponto final fixo (não se move sozinho).
- Ofertas automáticas de tocaia do Earl: desligadas (config ofertas_tocaia_auto, padrão falso; as da mesa saem). A
  missão urgente do veterano continua (chave missao_tocaia_earl).
- 06/12 22h43 (usuário: "Faça todas"):
  - Animal exato: o censo (sexo, classe de idade, potencial, o animal certo) confere os bichos parados nas zonas contra o
    que as missões pedem (Earl: cond.alvo_id/sexo/idade/genetica; contratos do jogo: macho/fêmea, jovem, adulto jovem,
    adulto, adulto maduro, veterano no texto). Se algum bando tem, o cartão diz SÓ "Um dos bandos tem o animal exato que
    a missão precisa." — NUNCA qual (nenhum campo por bando; se o bando estava fora dos 5, entra e a lista é reordenada
    pela mesma regra). Peso não está no censo: com peso na missão, "(o peso, o censo não diz)". Aves e coelhos: sem censo.
  - Bando saiu: aviso falado com outro bando (item 6 dos avisos sonoros) e o botão "Ir para o bando N" na janela e no
    plano em uso (teleporte para a chegada dele).
  - Aves e coelhos fechados: "Esperar até HhMM" (passa o tempo até a janela de comer abrir).
  - Mochila: botão por espécie. Chamador E chamariz da espécie quando ela usa e você tem (o de outra espécie sai antes de
    usar espaço livre). Na montagem, o caçador escolhe no rifle: mira, ponta do cano (nada / silenciador / freio de boca)
    e bipé (guardado no aparelho). Arma mais forte e calibre continuam do app; espingarda sem mira; só acessório que você
    tem. Licença acabada ou inexistente: aviso com o botão de comprar.
  - Estrutura SEMPRE primeiro na ordem dos bandos (antes do número de bichos). O cartão e o plano em uso dizem
    "Em estrutura de caça" ou "No chão".
  - Aprende: cada espreita guarda (dados["espreitas_hist"], até 300) se o bicho estava lá quando você chegou ao ponto
    (≤ 25 m), a hora em que o bando saiu e se abateu. Com 2+ saídas, "costuma ficar até" vem delas ("pelas suas
    espreitas"); zonas com mais chegadas com bicho sobem (depois da estrutura e do número de bichos); o cartão mostra
    "Suas espreitas aqui: A de B com o bicho na chegada".
- 06/12 22h55 (usuário: "nunca sugerir o mesmo bando seguidamente; dar um espaço de tempo"): bando (bando_jogo; sem
  ele, a zona) em que você usou uma espreita fica fora da lista e da sugestão de outro bando, e o da espreita em uso
  também. 06/12 23h00 (usuário: "pode colocar 3 dias do jogo de intervalo"): 3 dias do jogo (PAUSA_BANDO_H = 72 h,
  pelo relógio do app: dia_jogo × 24 + hora, então passar o tempo e dormir contam), contados de quando você usou; sem
  o relógio do jogo, 18 h reais. Guardado em dados["espreitas_recentes"].
- 06/12 23h32 (usuário: "cheguei numa espreita e não tinha bicho nenhum lá. O aviso diz sempre que não tem nenhum
  animal indo até a zona"; "o aviso sugeriu ir pra outra zona, mas não apareceu botão"). A 4ª espreita da noite foi às
  7h25 numa zona de comer "até 8h": o bando saiu às 7h36, antes de ele chegar.
  - Caça grande: zona cuja janela (ou a saída aprendida nas suas espreitas) acaba em menos de 45 min de jogo (~11 min
    reais) fica de fora (FICA_MIN_H). Aves e coelhos: janela acabando em menos de ~22 min de jogo também.
  - Resumo ao chegar (item 3 dos avisos sonoros) na espreita: "O bando ainda está na zona." / "O bando saiu da zona."
    / "Algo assustou o bando." (nunca "indo para a zona").
  - Relatório da espreita: "Espreita de X: …", se o bando ainda estava na zona quando você chegou ao ponto e a hora em
    que saiu (não "o bando não chegou à zona").
  - A sugestão de outro bando fica numa faixa na tela principal (app do PC e celular) com "Ir para o bando N" e ✕,
    até você usar, fechar ou a espreita acabar.
  - O plano da espreita parte do ponto de chegada (painel.emboscada(origem=…)) e não é refeito enquanto você está a
    mais de 400 m dela: partindo de onde você estava (km), a rota pedia ao jogo o relevo de uma área enorme (o mod mediu
    9.048 pontos às 23h14) e o mod ficava lento (barraca 3D, bichos no mapa).
  - Lentidão: cada parte do ciclo do app é medida; passo ≥ 0,5 s vai para o registro ("lento: …", 1 vez por minuto
    por passo) e /api/lentidao mostra a média e o máximo de cada um.
- 06/12 23h44 (usuário: "11 min é muito curto, vc tinha dito uns 20"; "ofereça tbm quando o bando acabou de chegar";
  "ordem pelo tempo que ainda resta, do maior pro menor"; "analise pelo jogo aberto") — medido no jogo (descobertas):
  - Margem: ~20 min reais (FICA_MIN_H = 1,35 h do jogo) até o fim do horário de comer DA ESPÉCIE (horarios_<mapa>),
    que é quando os bandos começam a sair; sem esse horário, as horas da zona; aprendido nas suas espreitas manda.
  - Acabou de chegar: bicho da simulação andando cujo ponto mais novo está na zona e mais perto do centro que o
    anterior conta ("N acabando de chegar na zona"). Andando para fora continua não contando.
  - Ordem dos bandos: 1º na zona agora (aves/coelhos que ainda vão sair depois), 2º o tempo que resta (maior primeiro;
    sem horário, depois), 3º estrutura de caça, 4º mais bichos, 5º as suas espreitas, 6º distância. O cartão mostra
    "resta ~N min" (reais). (A estrutura deixou de vir antes do tempo que resta.)
  - (substituído logo abaixo) Predador: aviso "circula muito".
- 07/12 00h08 (usuário: "acho que os predadores ficam mais nas zonas de descanso; confira direto no jogo; se for o caso,
  a regra para predadores será apenas zonas de descanso") — conferido no jogo das 10h20 às 10h35 (descanso deles):
  lobo 64–66 bichos em zonas de descanso, 0 de 12 zonas esvaziaram; urso 10–11, 0 de 10; raposa 13, 1 de 13. Nas de
  comer/beber, no horário de comer, lobo e urso esvaziam em minutos. Regra: predador (lobo, urso, felinos, raposa,
  coiote) = espreita SÓ em zona de descanso; a margem de ~20 min vale até o fim do horário de DORMIR da espécie
  (crepusculares 9h41–14h18 e 19h36–4h23; puma, diurno, 16h36–7h23; raposa, noturna, 4h23–19h36). O cartão diz
  "Predador: só nas zonas de descanso". Gato-do-mato quase não fica em zona (6–7 de 9 fora de todas).

## Missões de tocaia do Earl

- 06/12 noite: DESLIGADAS por padrão (ver Espreita). As regras abaixo ficam para quando forem religadas.
- Ofertas só em texto. Só com o bicho INDO para uma zona (lido do jogo), a 150–900 m dela.
- 06/12: com a simulação do jogo (memória), o candidato pode estar a até 2,5 km de você (à vista: 750 m). Dos candidatos, valem os 4 melhores ENTRE os que estão indo para uma zona. O plano continua exigindo você chegar antes dele.
- A oferta segue o bicho (03/12, usuário: "os contratos de tocaia deveriam ser gerados após o animal ser detectado indo pra uma zona… se ele sair da zona e o contrato não foi pego, ele sai da lista e entra outro, ou a próxima zona que ele vai"): TocaiaEarl._toc_seguir_oferta confere cada oferta a cada 15 s. Mudou de zona → a oferta vai para a zona nova (texto "A oferta de tocaia mudou"); parou de ir por > 1 min, se assustou, sumiu da leitura por > 90 s ou foi abatido → status retirada (não aparece, não conta como abandono) e entra outra. Até 3 ofertas ao mesmo tempo (bichos diferentes); nova no mínimo 60 s depois da anterior; bicho retirado/recusado não volta por 5 min.
- Tempo certo: só oferece se você chega ≥ 2 min antes dele (ele: distância até a zona ÷ velocidade medida na trilha, senão 0,6 m/s; você: minutos a pé do plano, ou viagem rápida + a pé).
- Prazo: 45 min reais depois de aceitar (prazo_min); desistir não tem multa nem perde reputação (03/12). A missão urgente do veterano mantém o prazo em dias e também não tem multa ao desistir.
- Tipos: troféu (macho veterano, potencial ≥ 70%), descarte, predador. Nunca o melhor macho do bando, fêmea de espécie com poucas fêmeas, defeso, sem licença comprável, nem animal de missão urgente em aberto.
- Só oferece com visão ≥ 0,55 e rota que não cruza o caminho de um bicho. Vale só aquele animal, abatido de qualquer lugar.
- Campanha do Earl e Confiança do Earl: saíram em 03/12 (limpeza aprovada pelo usuário; a campanha nunca chegou a acontecer). Sem bônus de confiança no pagamento.

## Missão URGENTE do veterano ("importantíssimo")

- Só potencial de 85% para cima (02/12 21h48, usuário; 03/12 ele chamou de "genética": é o potencial do censo, o mesmo número). missoes.VETERANO_MIN. Missões antigas abaixo disso são retiradas sem multa.
- **Só troféu ACIMA de ouro** (09/12, usuário: "muitos veteranos estão dando OURO; melhor surgirem só quando for ACIMA de ouro; assim ficam missões especiais e vale a pena colocar no casarão"): troféu estimado (potencial × pontos máximos da espécie) ≥ a medalha acima de ouro (Platinum/Diamond) do jogo (`censo.e_lendario`, `TocaiaEarl._acima_de_ouro`). Entre vários, o mais acima do ouro primeiro. A fala diz os pontos estimados. Oferta antiga que é só ouro some sem multa; missão já aceita continua. Fica rara: em 09/12 o Colorado inteiro tinha 1 bicho acima de ouro (bisão de 99%, adulto jovem).
- Já Veterano no censo → abater + taxidermia, em qualquer lugar do mapa. A oferta é a única com voz.
- Tocaia só na zona para onde ele vai (ou onde está parado).
- Uma por vez por reserva; prazo 3 dias do jogo; some do censo = morreu de velhice. Paga a taxidermia. Sai mesmo em defeso, sem multa. Primeira cumprida e paga em 02/12 (veado de 81%, com chamariz).

## Código (03/12)

- Missões de tocaia do Earl e do veterano: bridge/tocaia_earl.py (classe TocaiaEarl, herdada pela Companion). Censo/manejo em censo_app.py, cards do jogo em cards_jogo.py, nomes e geometria em especies.py, pastas em caminhos.py.

## Voz com o Earl

- A conversa por voz com o Earl saiu em 02/12. Fica a caixa de dicas por texto.

## Decisões da lista de melhorias (02/12)

- Não fazer: previsão de vento (10), zona assustada (9). O app já mostra para onde o animal foi (12).
