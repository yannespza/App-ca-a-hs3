"""Modo história "A Linhagem": os textos (versão 3, 17/12/2026). Prólogo, abertura e fim de cada capítulo, a narração
e a descoberta de cada missão, a tela "Como funciona" e o resumo dos cards de capítulo.

ATENÇÃO: este arquivo conta a história. O dono do app lê e revisa tudo, mas o amigo não: não cite o conteúdo daqui
em commit, popup "O que mudou" ou documentação do repositório.

Arquivo gerado. Formato: cada texto é uma lista de parágrafos. Um parágrafo pode depender de uma decisão já tomada:
{"dec": n, "A": "...", "B": "..."} (o app mostra só o da escolha feita; se a decisão ainda não existe, o parágrafo some).
O fechamento começa sempre pela frase "fecho" do capítulo (historia_roteiro.CAPITULOS[n]["fecho"]); o do capítulo 12 é o
próprio final (historia.epilogo), por isso não está aqui. MOTIVOS e DESCOBERTAS: chave = id da missão, com "B" no fim
para a variante. CARTOES: animal = espécie da silhueta do card; texto = resumo do capítulo.
"""

PROLOGO = {'titulo': 'O inverno de 1989',
 'texto': ['Earl e Walter caçaram juntos no Colorado a vida inteira. Earl falava alto e atirava rápido. Walter andava devagar, chamava bem, atirava '
           'pouco e anotava tudo num caderno com um bando de uapitis desenhado na capa.',
           'No inverno de 1989, Cole Penway, filho do dono da maior fazenda do vale, apareceu morto numa cabana abandonada. O capataz dos Penway '
           'jurou que viu Walter atirar, e o xerife aceitou. Walter sumiu na mesma noite. Dias depois, acharam a jaqueta dele na margem do lago, e o '
           'relatório diz que ele se afogou fugindo.',
           'Earl nunca acreditou em nenhuma das duas coisas. Procurou o irmão por dias, caiu de um paredão e voltou daquele inverno mancando. '
           'Semanas depois, o guarda-florestal entregou o caderno a ele: disse que estava junto da jaqueta. Faltavam páginas, e o guarda jurou que '
           'já tinha achado assim.',
           'Faz mais de trinta anos. Este mês, o velho Penway morreu. Earl acha que agora alguém vai ter coragem de falar. Ele quer limpar o nome do '
           'irmão, e precisa de alguém que cace do jeito que Walter caçava.',
           'Você acaba de chegar à Sede de caça. Earl olha você de cima a baixo, aponta a cadeira vazia do outro lado da mesa e diz que, antes de '
           'qualquer conversa, quer ver como você caça.']}

ABERTURAS = {1: {'lugar': 'Colorado · primeiros dias da temporada',
     'texto': ['A cadeira vazia é a de Walter. Ninguém senta nela, e Earl ainda põe duas xícaras na mesa por costume. Na parede, uma coleira velha '
               'com um nome gravado: Trapper.',
               'O caderno continua trancado na gaveta. Earl diz que só vai entregá-lo a quem caçar do jeito que o irmão caçava: com calma, olhando '
               'antes de atirar, sem deixar bicho sofrendo.',
               'Para isso você vai conhecer quem ainda lembra de Walter. O guarda-florestal, que contava o bando do lago com ele todo inverno. O '
               'atirador do clube, que aposta em tudo e ri sozinho.',
               'O primeiro pedido é do próprio Earl, e é simples: o jantar da primeira noite.']},
 2: {'lugar': 'Colorado · o açougue e as fazendas',
     'texto': ['Entre as folhas do caderno há uma lista de compras dobrada, com o carimbo do açougue do vale. Na contracapa, a lista de Walter: os '
               'bichos que ele ainda queria caçar. O primeiro é um urso.',
               'O açougueiro conheceu Walter melhor do que gosta de admitir. Tem uma conta em aberto no nome dele e, desde 1989, não compra um quilo '
               'de carne dos Penway. Fala muito, de tudo, menos do que interessa.',
               'No caminho aparece também o adestrador, que cria cães desde antes de 1989. Ele não confia em quem não sabe tratar um cão, e quer ver '
               'isso antes de abrir a boca.']},
 3: {'lugar': 'Colorado · a igreja, a mina e o lago',
     'texto': ['Walter escrevia com força. O que estava nas páginas arrancadas ficou marcado na folha seguinte, e com o lápis deitado dá para ler: '
               'dia 14, na cabana.',
               'Earl fica branco. Dia 14 foi a noite em que Cole Penway morreu, e ele sempre jurou que o irmão nem estava lá. O guarda-florestal '
               'tira da gaveta o relatório da busca e lê de novo, devagar. Diz que só quer conferir umas datas.',
               'O atirador conta que treinava com Walter numa mina abandonada. O adestrador aparece com um arco embrulhado num pano e não diz de '
               'onde ele veio.',
               'Earl quer que você vá à margem onde acharam a jaqueta do irmão. Ele mesmo nunca teve coragem de voltar lá.']},
 4: {'lugar': 'Texas · a primeira viagem',
     'texto': ['Na viga da cabana dos Penway há uma bala antiga. Se ela saiu do rifle de Walter, o tiro dele acertou a madeira, e não um homem. Para '
               'saber, falta o rifle. O atirador deixou escapar que ele foi para o sul.',
               {'dec': 1,
                'A': 'Earl leu a página três vezes. Disse que o irmão escreveu o que achou que viu, e que no escuro ninguém vê nada. Dois tiros, uma '
                     'bala na viga. Pagou a sua viagem e pediu que você ligasse toda noite.',
                'B': 'Você devolveu a página ao guarda e não contou nada ao Earl. Para ele, é só uma temporada de caça no sul. Você sabe que é atrás '
                     'de um rifle.'},
               'Aqui ninguém conhece Earl. As pessoas têm os mesmos ofícios das do Colorado: um guarda, um atirador, uma adestradora, um açougueiro. '
               'Mas são outras, e desconfiam de quem chega fazendo pergunta.',
               'O jeito é caçar bem e esperar que falem.']},
 5: {'lugar': 'Texas · as fazendas do vale',
     'texto': ['Alguém corta as cercas das fazendas de noite. Os fazendeiros culpam os bichos, os vizinhos, os forasteiros. Ninguém viu nada.',
               'O açougueiro daqui tem serviço de sobra com os javalis que entram pelas cercas abertas. A adestradora usa um chamador de madeira '
               'antigo, com um bando de uapitis talhado no cabo, e não diz quem fez.',
               'O dono da maior fazenda fala de um empregado velho, calado, que conserta cerca sem cobrar e some quando alguém aparece com uma '
               'câmera.',
               {'dec': 1,
                'A': 'Earl liga toda noite. Quer saber de tudo, até do tempo.',
                'B': 'O guarda do Texas sabe que você esconde coisas de quem o mandou. Ele observa você de longe.'},
               'Caçando de noite, mais cedo ou mais tarde você vai ver quem anda pelas cercas.']},
 6: {'lugar': 'Colorado · de volta para casa',
     'texto': ['O lago está parado, sem vento. Earl buscou você na estrada e falou o caminho inteiro do tempo, como faz quando não quer falar do '
               'resto. Ele não pergunta o que você achou no Texas, e você ainda não sabe o que contar.',
               {'dec': 2,
                'A': 'Você guardou o segredo das cercas. No Texas, ninguém sabe que foi você quem viu.',
                'B': 'Você contou ao fazendeiro quem corta as cercas. O guarda do Texas ligou para o colega daqui, e o vale inteiro já sabe que você '
                     'entregou um velho que soltava bicho de laço.'},
               'Os que ficaram no Colorado começam a contar o que não contaram em 1989. Cada um sabe um pedaço, e os pedaços não se encaixam.',
               'No caderno há uma página que Earl leu cem vezes sem entender: as contagens do bando do lago no último inverno, feitas do raso perto '
               'da cidade velha.']},
 7: {'lugar': 'Colorado · a cabana, a estrada e o túnel',
     'texto': ['O cão do adestrador não quis saber do lago em 1989. Puxou para a cidade velha, e dali para uma estrada. O relatório não fala disso.',
               'O guarda anda diferente. Fala baixo, evita o rádio e pede para conversar no meio do mato. Os lobos voltaram a rondar a cabana dos '
               'Penway.',
               {'dec': 2,
                'A': 'Quem sabe das cercas reparou que você não contou a ninguém. Isso abre algumas portas.',
                'B': 'Desde que você contou ao fazendeiro, nem todo mundo aqui confia em você. Alguns vão dificultar.'},
               'Alguém ficou na mata mais tempo do que contaram. Earl quer saber quanto.']},
 8: {'lugar': 'Texas · a cachoeira e o rancho',
     'texto': ['De novo no Texas, agora com o mapa da mochila no bolso. O círculo a lápis fica perto de uma cachoeira com ponte.',
               'Perto dela há um rancho, e lá trabalha um empregado velho que conserta tudo e não aceita foto. O guarda do Texas fala de bichos que '
               'vieram de longe e ficaram. O açougueiro tem encomendas do rancho.',
               {'dec': 2,
                'A': 'O velho continua consertando as cercas dos vizinhos de graça. Ninguém desconfia dele.',
                'B': 'Depois do que você contou, o fazendeiro proibiu o velho de pisar nas terras dele. No rancho, ele continua.'},
               'A adestradora quer apresentar você ao homem que treinou o primeiro cão dela. O velho do rancho não sabe de onde você vem. Por '
               'enquanto, é melhor assim.']},
 9: {'lugar': 'Texas · a última temporada no sul',
     'texto': ['O rifle de Walter está pendurado na parede do atirador do Texas. Ele não vende. Só larga numa aposta de três provas, à moda antiga.',
               {'dec': 3,
                'A': 'Você contou ao Will que veio do Colorado, a pedido do Earl. Will ficou calado um tempo e depois convidou você para um almoço. '
                     'Disse que tem coisa para contar.',
                'B': 'Você não disse nada ao Will. Prefere olhar de longe, e da torre de rádio dá para ver a casa dele.'},
               'O guarda do Texas guarda uma ficha de visitante de 1989. Só mostra a quem caçar direito na serra.']},
 10: {'lugar': 'Colorado · a cabana, o paredão e o lago',
      'texto': ['O rifle voltou para casa. Earl segura a arma do irmão por muito tempo. Não pergunta de quem você ganhou, nem quem você conheceu por '
                'lá. Falta comparar o rifle com a bala da viga.',
                'Falta também o paredão de onde Earl caiu no terceiro dia de busca. E falta um urso para a lista: há um rondando a cabana dos '
                'Penway.',
                'Desta vez todos vêm ajudar. O guarda sobe a trilha junto. O atirador veio pedir desculpa a Earl, do jeito dele. O adestrador quer '
                'pregar a porta da cabana, onde o cão dele pegou o rastro de Walter em 1989.',
                'Os lobos apertam o bando do lago. Sem ajuda, a linhagem que Walter contou por vinte invernos não passa deste.']},
 11: {'lugar': 'Colorado · os sete lugares',
      'texto': ['Se a bala da viga é de Walter, alguém mais atirou naquela noite. Earl pergunta quem, e ninguém responde.',
                'Some gado de vez em quando e ninguém vê nada. Chamam o bicho de Fantasma. No vale sempre houve um: um puma que anda sozinho pelos '
                'mesmos sete lugares. Walter desenhou o do tempo dele e anotou na lista: só olhar.',
                {'dec': 4,
                 'A': 'O guarda ainda fala do herdeiro que você deixou ir. Diz que isso conta muito sobre uma pessoa.',
                 'B': 'O guarda fala pouco com você desde o lago. Esperava outra coisa.'},
                'O Fantasma de hoje está velho e mancando. O guarda acha que ele sofre.']},
 12: {'lugar': 'Colorado · o inverno chega outra vez',
      'texto': ['Neva no vale. O guarda entregou ao xerife novo a bala que guardava desde 1989. O capataz dos Penway, um velho que ainda mora nos '
                'fundos da fazenda, confessou antes de terminarem a pergunta: atirou no escuro num estranho e acertou o filho do patrão.',
                'O jornal do condado vai publicar que Walter Earnshaw não matou ninguém.',
                {'dec': 5,
                 'A': 'Você contou ao Earl que Walter está vivo, no Texas. Ele ouviu até o fim e ficou na varanda olhando a estrada até escurecer. '
                      'De manhã, ditou uma carta de três linhas e mandou junto o recorte do jornal.',
                 'B': 'Você disse ao Earl que a pista acabou no Texas. Ele fala do irmão no passado, agora com orgulho. O pedido de Walter ficou com '
                      'você.'},
                'O açougueiro vai dar um jantar para todo mundo que conheceu Walter. Diz que tem uma conta de 1989 para pagar.',
                'Na lista de Walter só falta um nome: o grande do lago. O de hoje é bisneto do que ele desenhou na capa.',
                {'dec': 4,
                 'A': 'O herdeiro que você poupou já anda à frente do bando. O grande está velho, e a linhagem segue sem ele.',
                 'B': 'O herdeiro caiu, e o grande é o último da linhagem. Earl diz que ele não aguenta outro inverno, e que a regra vem antes da '
                      'lista.'}]}}

FECHAMENTOS = {1: ['Earl põe o caderno na mesa e empurra na sua direção. Embaixo da lista de Walter, com a letra dele, escreveu: termine a lista dele. Diz para '
     'você andar sempre com o caderno: quem conheceu Walter reconhece a capa.',
     'Entre as folhas há uma lista de compras dobrada, com o carimbo do açougue do vale. Earl não sabia que ela estava ali.'],
 2: ['Quando você pergunta da cabana dos Penway, o açougueiro fica ocupado de repente, afiando uma faca que já estava afiada.',
     'Depois tira do cofre uma folha dobrada em quatro, com a letra de Walter. Diz que o combinado era entregar a quem caçasse como ele, depois que '
     'o velho Penway morresse. Nunca ao Earl: "O Earl ia bater na porta dos Penway com a folha na mão".'],
 3: ['O rádio chia no seu bolso. É Earl, da caminhonete, perguntando se você achou alguma coisa.',
     'O guarda está na porta da cabana de pesca, com a mão estendida.'],
 4: ['Earl ligou de noite só para ouvir os coiotes pelo telefone. Ficou um tempo calado e desligou sem se despedir.',
     'Na estrada de volta, você passa por cercas cortadas. Três, em menos de um quilômetro.'],
 5: ['Depois ele consertou a cerca e foi embora a pé. No chão, ficou uma folha dobrada que caiu do bolso dele.',
     'No dia seguinte, o fazendeiro bate à sua porta. Quer um nome.'],
 6: ['Earl lê as contagens em voz alta, com o dedo na margem. "Não era lobo", diz. "Ele sabia quem estava matando o bando, e foi esperar por eles." '
     'Naquela noite, a luz da cozinha fica acesa até tarde.',
     'De manhã cedo, o adestrador aparece na porta. Quer levar você até a estrada onde o rastro de Walter acabou naquele inverno.'],
 7: ['Earl abre a mochila do irmão na mesa da cozinha e tira cada coisa com cuidado, como se ainda tivesse dono. No fundo há um mapa do Texas, com '
     'um círculo a lápis perto de uma cachoeira.',
     'Na mesma noite, o atirador aparece na Sede com uma folha velha na mão. Diz que é a dele, e que está cansado de mentir sobre aposta.'],
 8: ['Vocês caçaram o dia inteiro sem falar de nada importante. Ele anda devagar, chama bem e atira pouco.',
     'No fim da tarde, ele pergunta de onde você é.'],
 9: ['Você cruza a divisa do estado com o rifle de Walter no banco de trás. É a viagem mais longa que você já fez calado.',
     'Earl espera na Sede. Ele vê o estojo antes de ver você.'],
 10: [{'dec': 4,
       'A': 'O herdeiro do bando foi embora andando pela margem. Earl viu tudo pelo binóculo e não disse nada, mas a respiração dele mudou.',
       'B': 'O herdeiro do bando caiu na margem. Earl veio ver de perto, tocou no chifre e ficou um tempo sem falar.'},
      'À noite, o atirador dispara o rifle de Walter num saco de areia. O guarda põe a bala ao lado da que tirou da viga: mesmo calibre, mesmas '
      'marcas. Não é laudo, mas para Earl basta.',
      {'dec': 1,
       'A': 'Earl põe a página do dia 14 ao lado das duas balas. Dois tiros, e o do irmão está ali, na madeira.',
       'B': 'O guarda tira do bolso a página que você devolveu a ele no lago e põe na mesa, ao lado das balas. Earl lê de pé: dois tiros, e o do '
            'irmão está ali, na madeira.'},
      'Earl senta devagar. O adestrador põe uma folha dobrada na mesa, diz que é a dele, e vai embora sem jantar.'],
 11: ['O caderno está quase completo. Só falta a última página, e ela não está com nenhum de vocês.',
      'Earl chama você para jantar. Ele nunca perguntou o que você achou no Texas. À mesa, pergunta.']}

MOTIVOS = {'1.1': 'Antes de falar do irmão, Earl quer comer o que os dois comiam na primeira noite de toda temporada. Ele não faz esse jantar desde 1989.',
 '1.2': 'Earl manda você ao guarda-florestal, que contou o bando do lago com Walter por vinte invernos. O guarda não deixa ninguém atirar na reserva '
        'sem antes mostrar que sabe ler o chão.',
 '1.3': 'Na capa do caderno de Walter há um bando de uapitis desenhado. É o bando do lago, o que ele contava todo inverno. O guarda quer que você o '
        'conheça sem assustá-lo.',
 '1.4': 'No clube, o atirador soube que Earl arrumou companhia e já apostou com os outros que você erra. Diz que Walter também errava pomba no voo, '
        'e ri sozinho de alguma lembrança.',
 '1.5': 'Earl conta que Walter tinha uma regra para quem caçava com ele: o primeiro veado tem que cair comendo, sem pressa e sem sofrer. Quem cumpre '
        'a regra ganha o caderno.',
 '2.1': 'A lista de compras do caderno leva ao açougue do vale. O açougueiro só conversa com quem traz serviço, e lembra que ensopado de lebre era o '
        'pedido fixo de Walter. A última conta dele nunca foi paga.',
 '2.2': 'O açougueiro manda você ao adestrador, que cria cães desde antes de 1989. Foi um cão dele que ajudou na busca por Walter. Ele só conta '
        'alguma coisa a quem sabe caçar junto com um cão.',
 '2.3': 'Enquanto o velho Penway viveu, ninguém caçava perto da fazenda dele. Agora o açougueiro quer codorna de lá, de propósito, e paga o dobro '
        'por isso.',
 '2.4': 'O açougueiro precisa de um veado inteiro e sem estrago. Diz que carne furada no lugar errado se perde, e que num certo inverno cada quilo '
        'fez diferença.',
 '2.5': 'Os melhores veados-mula do vale pastam em volta da cabana abandonada onde Cole Penway morreu, porque ninguém caça ali desde 1989. O '
        'açougueiro quer um. Conhece o caminho de cor, mas fica na estrada.',
 '2.6': 'O primeiro nome da lista de Walter é um urso. Ele nunca conseguiu um: dizia que urso sempre o via primeiro. Agora tem um rondando o '
        'depósito do açougue, e o açougueiro só quer que você o veja.',
 '3.1': 'O relatório da busca diz que Walter passou por este caminho, perto da igreja velha, a caminho do lago. O guarda quer conferir, e não diz o '
        'quê.',
 '3.2': 'Earl quer saber se você tem a paciência do irmão. Walter chamava de dentro do esconderijo e esperava o bicho chegar sozinho. É o teste que '
        'ele usava.',
 '3.3': 'O atirador treinava com Walter numa mina abandonada, e foi lá que os dois fizeram uma aposta antiga. Diz que explica se você acertar duas '
        'perdizes no voo na pedra solta.',
 '3.4': 'O guarda tem uma contagem de carneiros para fazer lá no alto. Na lista de Walter há um carneiro do paredão, e o guarda quer que você '
        'conheça a serra antes.',
 '3.5': 'O adestrador traz um arco embrulhado num pano e só deixa você usá-lo com a isca armada e de perto, sem barulho. Diz que o arco tem dono.',
 '3.6': 'Earl quer que você vá à margem onde acharam a jaqueta do irmão, e que chegue como Walter chegava: na hora em que o uapiti desce para beber. '
        'Ele fica na caminhonete, com o rádio ligado.',
 '4.1': 'O atirador do Texas conhece todos os rifles do sul. Diz que só mostra um Model 94 vindo do Colorado depois de ver você acertar '
        'cães-da-pradaria de longe, com o .22.',
 '4.2': 'O guarda do Texas guarda um arquivo de visitantes desde os anos 80. Só abre para quem respeita cota, e quer ver você tirar duas codornas no '
        'voo.',
 '4.2B': 'O guarda do Texas recebeu um recado do colega do Colorado: você guardou um segredo quando ele pediu. Para ele, quem esconde uma coisa de '
         'quem o mandou pode esconder outra. Quer ver você caçar com o cão, de perto.',
 '4.3': 'A adestradora tem um cão que se assusta com tiro. Ela quer coelho para o jantar dele, e só aceita besta e de perto, para o cão não se '
        'assustar.',
 '4.4': 'O açougueiro do Texas tem uma receita de queixada que ninguém faz igual, e precisa de um animal abatido com um tiro só para ela.',
 '4.5': 'O atirador quer ver você atirar de longe, deitado, como ele aprendeu. Diz que quem ensinou isso a ele foi um homem que hoje não atira mais.',
 '4.5B': 'O atirador não confia em quem esconde coisa do próprio patrão. Manda você para a torre e diz que, se acertar, mostra o livro de registros '
         'dela.',
 '4.6': 'Walter sonhava com o céu do Texas. Earl liga e pede que você vá ao observatório numa noite limpa e conte quantos coiotes cantam, e de que '
        'lados.',
 '5.1': 'As cercas aparecem cortadas e os javalis entram na lavoura. O fazendeiro culpa os bichos e quer dois a menos, de noite.',
 '5.1B': 'O fazendeiro paga melhor por um javali macho que alguém anda alimentando de propósito perto da torre.',
 '5.2': 'A adestradora quer um peru para a festa da fazenda, chamado do jeito antigo, com o chamador de madeira que ela não diz quem fez.',
 '5.3': 'A adestradora quer ver o cão dela acuar queixadas. Diz que quem treinou o cão ensinou um jeito de acuar que ninguém mais usa por aqui.',
 '5.4': 'O guarda do Texas pede um lince que ronda a casa abandonada. Diz que a casa está vazia há anos, mas a luz acende de noite.',
 '5.4B': 'O guarda do Texas vigia você desde que soube do que você escondeu. Pede um lince perto das ruínas da igreja, de onde se vê quem vai e '
         'volta da casa vazia.',
 '5.5': 'O dono da fazenda quer um macho adulto para a cota do ano, com um tiro só. Enquanto isso, fala de um velho do rancho vizinho que conserta '
        'as cercas dele de graça.',
 '5.6': 'Os coiotes atacam os bezerros da fazenda. O atirador pede que você espere um de noite, de cima da torre, com o chamariz armado perto da '
        'cerca onde mais cortam o arame. Lá de cima se vê a cerca inteira.',
 '6.1': 'O guarda pede que você observe os gansos na margem do lago, sem atirar. Diz que Walter vinha aqui só para olhar, e que era aqui que ele '
        'falava a verdade.',
 '6.2': 'O adestrador quer que você cace pato com o cão buscador na margem. Promete contar, enquanto o cão trabalha, para onde o cão dele puxou em '
        '1989.',
 '6.3': 'O açougueiro quer um veado-mula abatido na beira da água, com um tiro, e promete contar metade de uma coisa que guarda há trinta anos.',
 '6.3B': 'O açougueiro soube do que você contou no Texas. Ainda precisa do serviço, mas quer um veado-mula da torre, sem conversa.',
 '6.4': 'O atirador quer você na margem com ele, atirando em marrecas no voo. Diz que vai contar a aposta da mina direito desta vez.',
 '6.5': 'Earl não dorme desde que voltou a ler as contagens do irmão. Pede uma raposa à noite, mas o que quer é companhia no rádio.',
 '6.5B': 'Earl desconfia que você sabe mais do que conta. Pede uma raposa perto do canil, à noite, e a conversa é curta.',
 '6.6': 'Walter contava o bando de dentro da água rasa perto da cidade velha, vestido para caçar pato, onde uapiti nenhum espera gente. Earl pede um '
        'uapiti abatido dali, com a mesma roupa, para ver o que o irmão via.',
 '7.1': 'O guarda pede um lince perto da igreja velha, onde Cole Penway está enterrado. Vigia aquele túmulo de um esconderijo há anos, e quer falar '
        'ali dentro, longe do rádio.',
 '7.2': 'O adestrador leva você à estrada onde o rastro de Walter acabou em 1989. Pede uma raposa ali, à noite, enquanto conta o que nunca contou.',
 '7.2B': 'O adestrador não confia mais em você. Manda você a outra estrada, à noite, atrás de uma raposa.',
 '7.3': 'Earl quer mostrar um truque que ensinou a Walter quando os dois eram meninos. Pede um coelho com arco, de muito perto.',
 '7.4': 'O guarda leva você à cabana dos Penway, onde os lobos voltaram a rondar. Pede que você conte a matilha no binóculo, sem atirar, enquanto '
        'ele mostra de perto a bala da viga.',
 '7.5': 'O atirador empresta a alavanca dele e quer ver você atirar de uma torre. Diz que tem uma coisa guardada para Earl, se você segurar a arma '
        'do jeito certo.',
 '7.5B': 'O atirador está irritado com o que você contou no Texas. Empresta a alavanca, mas quer um veado correndo.',
 '7.6': 'O rastro de 1989 passa pelo túnel desmoronado, e os lobos estão lá dentro. Earl pede um lobo chamado com o chamador, com a roupa da mata, '
        'para poder entrar.',
 '8.1': 'O círculo do mapa da mochila fica perto da cachoeira com ponte. O guarda do Texas pede que você marque os nilgais que vivem ali, e fala de '
        'bichos que vieram de longe e ficaram.',
 '8.2': 'O açougueiro tem uma encomenda do rancho perto da cachoeira: um órix, abatido de longe. É a sua chance de chegar ao rancho.',
 '8.3': 'O atirador quer subir com você a encosta dos aoudads. Diz que quem mostrou essa encosta a ele foi um homem do rancho que não aceita foto.',
 '8.4': 'A adestradora quer apresentar você ao homem que treinou o primeiro cão dela. Antes, quer ver como você atira em marrecas no voo.',
 '8.5': 'O rancho pede um nilgai macho adulto, sem sofrimento. Quem leva a carne conhece o empregado velho.',
 '8.6': 'O empregado velho do rancho aceita caçar com você. Vocês saem juntos atrás de faisão, cada um com o seu cão.',
 '9.1': 'Will convidou você para um almoço em que promete contar tudo. A adestradora pede um antilocapra abatido de longe para o almoço, como ele '
        'mesmo já não consegue fazer.',
 '9.1B': 'Você decidiu só observar. Da torre de rádio se vê a casa de Will, e um antilocapra de perto é a desculpa para ficar por ali.',
 '9.2': 'O atirador do Texas ouviu que o rifle da parede foi ganho numa aposta, e é numa aposta que ele aceita perder. São três provas. A primeira: '
        'três cães-da-pradaria, um tiro em cada.',
 '9.3': 'Segunda prova: duas marrecas no voo. O atirador promete contar, depois, como o rifle saiu do Colorado.',
 '9.3B': 'Segunda prova: duas marrecas no voo. O atirador não gosta de quem fica espiando um velho, e conversa pouco.',
 '9.4': 'O guarda do Texas achou a ficha de visitante de 1989 que estava procurando. Entrega a quem trouxer um carneiro macho da serra, com um tiro.',
 '9.5': 'Terceira prova: um javali correndo. O atirador diz que o dono antigo do rifle vem olhar a arma todo ano e nunca quis apostar.',
 '9.5B': 'Terceira prova, dobrada: um javali correndo, de noite. O atirador não confia em quem fica espiando um velho.',
 '9.6': 'O rifle é seu pela aposta. Will pede para ver você disparar a arma uma vez, de perto e sem luneta, do jeito que o dono fazia.',
 '9.6B': 'O rifle de Walter é seu pela aposta. Antes de levar, você quer disparar a arma uma vez, de perto e sem luneta, como o dono fazia, e depois '
         'passar na casa de Will.',
 '10.1': 'Pela primeira vez, o guarda sobe a trilha de pedra junto com você. Diz que tem uma coisa para contar e que não quer o rádio ligado.',
 '10.2': 'O atirador veio pedir desculpa a Earl, do jeito dele, e quer você de testemunha. Escolheu uma perdiz com o .22, um tiro só, do jeito que '
         'Earl gosta.',
 '10.3': 'Na lista de Walter falta um urso, e há um rondando a cabana dos Penway. Foi naquela porta que o cão do adestrador pegou o rastro de Walter '
         'em 1989. Ele quer pregar a porta, e pede que você cace com o cão dele.',
 '10.4': 'Os lobos estão apertando o bando de uapitis do lago perto da igreja velha. Sem ajuda, a linhagem que Walter contou não passa do inverno.',
 '10.5': 'Earl leva você ao paredão de onde caiu em 1989, procurando o irmão. Na lista de Walter há um carneiro do paredão. Earl quer que seja de '
         'longe, com a roupa da altitude.',
 '10.6': 'No lago está um macho jovem, filho do grande do bando. Earl deixa a escolha com você: abater, ou marcar e ir embora. Ele não leu o que '
         'Walter pediu. Você leu.',
 '11.1': 'Some gado na região e ninguém vê nada. O guarda quer saber em que estado está o Fantasma de hoje. Ele anda pelos mesmos sete lugares que '
         'Walter anotou.',
 '11.2': 'O adestrador quer seguir o Fantasma com um cão. Diz que cão nenhum dele quis seguir rastro de puma, e quer ver se o de hoje segue.',
 '11.2B': 'Desde o herdeiro, o adestrador deixa o cão em casa. Diz que já perdeu demais naquele lugar e prefere seguir o rastro só com você.',
 '11.3': 'O guarda diz que o Fantasma espera onde os uapitis bebem. Enquanto vocês esperam, quer contar quem mais atirou na cabana naquela noite.',
 '11.3B': 'O guarda fala pouco desde o herdeiro. Pede que você marque três uapitis perto da água do Fantasma, e só.',
 '11.4': 'Earl quer saber se o Fantasma é lenda ou bicho, e se sofre. Pede que você o marque no binóculo, para ter idade e peso. Lenda, ele diz, não '
         'tem peso.',
 '11.5': 'O atirador diz que tem bicho que só vem se for chamado do jeito certo, e por quem está bem escondido. Quer ver você trazer o Fantasma com '
         'o chamador, de dentro de um esconderijo.',
 '11.5B': 'O atirador acha que você já forçou demais as coisas. Pede que você chegue perto do Fantasma sem chamador, sem truque nenhum.',
 '11.6': 'Earl pede uma última marcação, na toca do Fantasma, com a roupa da mata. Quer saber se ele ainda defende a toca, mancando como está.',
 '11.7': 'O Fantasma voltou ao primeiro lugar e mal anda. A lista dizia só olhar, mas a regra vem antes da lista: se o bicho sofre, a temporada '
         'acaba ali. Earl pede o rifle de Walter.',
 '11.7B': 'O Fantasma desceu para a água e não sobe mais. Earl quer que seja como no desenho de Walter: com o rifle do irmão, sem luneta, sem '
          'vantagem nenhuma.',
 '12.1': 'O açougueiro vai dar um jantar para todo mundo que conheceu Walter. A neta do velho Penway, filha de Cole, leu o jornal e mandou avisar '
         'que a fazenda está aberta. Ele quer um bisão de lá: carne para o vale inteiro.',
 '12.2': 'Os gansos vão para o sul. O adestrador quer soltar o cão novo numa caçada de verdade, e escolheu para ele um nome antigo.',
 '12.2B': 'Os gansos vão para o sul. O adestrador pede dois no voo e, enquanto esperam, quer saber uma coisa: se você achou Walter.',
 '12.3': 'O guarda vai entregar o distintivo depois desta caçada. Devia ter se aposentado há dez anos e ficou por causa do bando. Deixou um homem '
         'carregar uma morte por trinta anos. Quer caçar uma última vez, com o arco.',
 '12.3B': 'O guarda entregou a bala e vai entregar o distintivo. Só não entrega o resto: onde Walter está. Pede um veado-mula com o arco, de perto, '
          'e vocês caçam sem conversar.',
 '12.4': 'O adestrador quer seguir um rastro de veado até o fim, com o cão, sem segurar a guia em ponto nenhum. Diz que precisa disso antes do '
         'inverno acabar.',
 '12.5': 'O guarda quer proteger o bando do lago mais uma noite, de dentro da estrutura perto da igreja, de onde vigiou o bando por trinta anos. Diz '
         'que vem gente de longe ver o grande.',
 '12.5B': 'O guarda quer proteger o bando do lago mais uma noite, de dentro de uma estrutura perto da margem, porque é tudo o que restou daquela '
          'história.',
 '12.6': 'É o último jantar. O açougueiro pede três codornas das terras que eram dos Penway e põe um prato a mais na mesa.',
 '12.6B': 'É o último jantar. O açougueiro pede três codornas, com o cão em campo. Vai pôr o prato de Walter na mesa virado para baixo, como se faz '
          'para quem não volta.',
 '12.7': 'Walter contava o bando chegando a menos de oitenta metros. Earl quer que você chegue assim perto do grande do lago e o marque no binóculo, '
         'para ter certeza de que é ele.',
 '12.7B': 'Earl não vai ao lago sem o irmão. Pede que você vá sozinho, chegue perto do grande como Walter chegava e o marque no binóculo. Ele fica '
          'na Sede, com o rádio ligado.',
 '12.8': 'Na lista de Walter, o último nome é o grande do lago. Earl entrega o rifle do irmão e pede um tiro só.'}

MOTIVOS_SEM_WALTER = {'12.5': 'O guarda quer proteger o bando do lago mais uma noite. Diz que o pedido de Walter era só esse: que o bando passasse do inverno.',
 '12.6': 'É o último jantar. O açougueiro pede três codornas e, por teimosia, põe um prato a mais na mesa.'}

DESCOBERTAS = {'1.1': ['Earl prepara os coelhos do jeito antigo, com muito alho. Põe dois pratos na mesa, olha para a cadeira vazia e tira um. "Ele temperava '
         'melhor", é tudo o que diz.'],
 '1.2': ['O guarda aprova o seu jeito de ler pegada com um aceno. Conta que Walter lia rastro melhor do que ele, e que os dois contaram o bando do '
         'lago juntos por vinte invernos. Depois muda de assunto depressa.'],
 '1.3': ['Pelo binóculo, o macho e a fêmea parecem saídos do desenho. O guarda diz que são bisnetos dos que Walter desenhou, e que no bando do lago '
         'sempre houve um grande. Ninguém conta o bando direito desde 1989.'],
 '1.4': ['O atirador paga a aposta resmungando. Antes de você sair, diz que o rifle de Walter valia mais que a fazenda dos Penway. Fica sério quando '
         'fala o nome.'],
 '1.5': ['Earl examina o veado em silêncio, passa a mão no pescoço do bicho e concorda com a cabeça. Pela primeira vez desde que você chegou, ele '
         'sorri. Depois manca até a gaveta trancada.'],
 '2.1': ['O açougueiro pesa as lebres e abre um caderno de fiado de capa rasgada. A última linha no nome de Walter ainda está lá, em aberto. Ele '
         'fecha o caderno antes que você consiga ler a data.'],
 '2.2': ['O adestrador gosta do jeito que você trata o cão. Conta que, na busca de 1989, o cão dele farejou Walter por dois dias seguidos. Quando '
         'você pergunta onde o rastro terminou, ele chama os cães e encerra a conversa.'],
 '2.3': ['Na porteira da fazenda ainda está a coroa de flores do enterro do velho Penway. Da varanda da casa dos fundos, um velho acompanha você com '
         'os olhos. O açougueiro diz que é o capataz, e que aquela família sempre caçou o que não era dela.'],
 '2.4': ['Enquanto corta a peça, o açougueiro fala sem parar: do preço do sal, do frio de 1989, de quanto tempo carne seca dura na mochila de um '
         'homem sozinho. Depois percebe o que disse e muda de assunto.'],
 '2.5': ['O açougueiro para o carro longe da cabana. Lá dentro há um gancho de pendurar carne na viga e, ao lado, um furo de bala antigo com a bala '
         'ainda dentro. Ninguém pendura carne em cabana abandonada. Quando você volta, ele está pálido.'],
 '2.6': ['O urso vê você primeiro, levanta o focinho e some no mato. O açougueiro ri: com Walter era igual. Conta que, num inverno ruim, deixava '
         'sobras no depósito de propósito, "para quem precisasse". Depois fecha a porta devagar.'],
 '3.1': ['O caminho não leva ao lago: sobe para a estrada. Ao lado da igreja está o túmulo de Cole Penway, com flores frescas. O guarda dobra o '
         'relatório, põe no bolso e diz que a neve daquele ano devia ter apagado tudo.'],
 '3.2': ['Pelo rádio, Earl ri pela primeira vez em dias. Conta que o irmão chamava tão bem que uma vez um veado o seguiu até a caminhonete. "Ele '
         'nunca atirou naquele", diz.'],
 '3.3': ['Entre as pedras, o atirador mostra latas velhas furadas de bala. Conta a aposta: quem errasse mais ficava com o rifle do outro. Diz que '
         'ganhou, e que o rifle foi para o sul faz muito tempo. Depois se arrepende de ter dito.'],
 '3.4': ['Lá de cima, a estrada antiga passa a poucos metros da cabana dos Penway. O guarda diz que ninguém procurou nada daquele lado em 1989. '
         'Depois pede que você esqueça que ele disse isso.'],
 '3.5': ['Quando você devolve o arco, o adestrador mostra as iniciais gravadas na empunhadura: W. E. Walter deixou o arco com ele na véspera do dia '
         '14 e levou o rifle. Disse que, para o que ia ver naquela noite, arco não bastava.'],
 '3.6': ['Na margem, perto da cabana de pesca, uma tábua do chão está solta. Pelo rádio, Earl pede que você olhe embaixo. Atrás de você, alguém '
         'chega pela trilha: o guarda.'],
 '4.1': ['O atirador abre a oficina: o Model 94 está na parede dele, com as letras W. E. no cabo. Chegou do Colorado em 1989, num caixote. Não está '
         'à venda, e ele não diz quem mandou.'],
 '4.2': ['O guarda abre o arquivo de 1989 e passa o dedo pelas fichas. Para numa, lê, e fecha a gaveta depressa. Diz que procura direito depois, '
         'quando tiver tempo.'],
 '4.2B': ['O guarda observou você trabalhar com o cão o tempo todo. No fim, diz que palavra se prova caçando, e abre o arquivo. Uma ficha de 1989 '
          'está faltando.'],
 '4.3': ['O cão trabalha em silêncio, com comandos que você já ouviu no Colorado. A adestradora conta que um forasteiro chegou em 1989 sem nada, só '
         'sabendo lidar com cães, e que foi ela quem lhe deu o primeiro trabalho.'],
 '4.4': ['A receita é igual à do açougueiro do Colorado, até no tempero errado que ele sempre usa. O açougueiro do Texas diz que aprendeu com um '
         'homem do norte, que cozinhava calado.'],
 '4.5': ['O atirador elogia o tiro e conta que quem o ensinou nunca mais atirou em nada vivo. "Ensinava, mas não atirava", diz, e muda de assunto.'],
 '4.5B': ['No livro da torre, em 1989, há um nome riscado com força ao lado de um registro de chegada. Sobrou só a primeira letra: W.'],
 '4.6': ['Você descreve o céu pelo telefone. Do outro lado, Earl fica um tempo calado. "Ele dizia que eram três lados", diz por fim. Os coiotes '
         'cantam de três lados. O vigia do observatório ouve a conversa e vai buscar o livro de visitas de 1989.'],
 '5.1': ['Perto da lavoura, a cerca foi cortada com alicate e depois amarrada de volta com cuidado. Quem corta não quer estragar. Quer abrir '
         'passagem.'],
 '5.1B': ['Junto ao mirante há restos de milho e uma marmita velha. Ao lado, no chão, um laço de arame desfeito à mão. Quem alimenta o javali não '
          'quer que ele morra preso.'],
 '5.2': ['O chamador tem um bando de uapitis talhado no cabo, igual à capa do caderno. A adestradora diz que o homem que fez nunca explicou o '
         'desenho.'],
 '5.3': ['O cão acua girando pela esquerda, exatamente como os cães do adestrador do Colorado. Alguém treinou os dois do mesmo jeito.'],
 '5.4': ['A casa não está tão vazia: há uma cama feita e um jornal do Colorado de poucos dias atrás, com o enterro do velho Penway na primeira '
         'página.'],
 '5.4B': ['Enquanto espera o lince, você vê a luz da casa vazia acender às nove em ponto. Ninguém entrou pela estrada.'],
 '5.5': ['O fazendeiro fala de um empregado velho que conserta cerca de graça, trabalha calado e some quando alguém aparece com câmera. "O melhor '
         'peão que já tive", diz, "e nunca deixou eu tirar uma foto dele."'],
 '5.6': ['Depois do tiro, uma lanterna se acende perto da cerca. Alguém estava ali o tempo todo, agachado no escuro, abrindo um laço de arame.'],
 '6.1': ['Enquanto você marca os gansos, o guarda conta que Walter falou com ele nesta margem naquele inverno, depois do dia 14. Para no meio da '
         'frase e diz que está confundindo os anos.'],
 '6.2': ['O adestrador conta que o cão dele não quis saber do lago em 1989. Puxou para a cidade velha. "Quem cai na água não anda até a cidade '
         'velha", diz. Não conta o que achou lá.'],
 '6.3': ['O açougueiro confessa a metade prometida: naquele inverno, levou comida para um homem só durante três semanas, sempre de noite, numa casa '
         'da cidade velha. A outra metade, diz, é de quem pediu, e não dele.'],
 '6.3B': ['Ele paga sem conversa. Na saída, você ouve quando ele diz ao ajudante: "quem conta segredo dos outros não ouve os meus".'],
 '6.4': ['O atirador muda a versão: diz que Walter nunca perdeu aposta nenhuma para ele, porque atirava melhor. Fala isso olhando para a água, sem a '
         'piada de sempre.'],
 '6.5': ['No rádio, Earl conta que a raposa era o bicho preferido de Walter. O irmão dizia que raposa nunca foge à toa: foge quem tem toca para '
         'proteger. Depois Earl fica quieto até amanhecer.'],
 '6.5B': ['Quando você volta, Earl está acordado na cozinha, com o caderno aberto nas contagens. Diz só "boa noite" e apaga a luz antes de você '
          'entrar.'],
 '6.6': ['Do raso, dá para ver as casas da cidade velha e a estrada que desce para o lago sem passar pelo vale. Numa das casas, na parede de dentro, '
         'há riscos a lápis, de cinco em cinco. São vinte e um.'],
 '7.1': ['O guarda admite: assinou o relatório da busca sem terminar a procura. Diz que teve um motivo e que ainda não pode contar qual.'],
 '7.2': ['Na beira da estrada ainda está o marco de quilômetro. O adestrador conta que voltou sozinho com o cão depois que a busca acabou: o rastro '
         'saía da cidade velha e morria ali. "Alguém buscou ele de carro", diz.'],
 '7.2B': ['O lugar está errado de propósito: não há estrada nenhuma por perto. Quando você volta para reclamar, o adestrador ri pela primeira vez e '
          'conta que o rastro de Walter saía da cidade velha e morria numa estrada, onde alguém o buscou de carro.'],
 '7.3': ['Earl conta que Walter aprendeu o truque num dia e depois ensinou a ele, melhorado. "Ele sempre fez tudo mais devagar e melhor do que eu", '
         'diz.'],
 '7.4': ['De perto, dá para ver o fundo da bala na viga: calibre .30-30, o do rifle de Walter. O guarda nunca deixou ninguém tirar. "Se esta é a '
         'dele, não foi ela que matou o rapaz", diz. "Falta o rifle para provar."'],
 '7.5': ['Você segura a alavanca do jeito que aprendeu. O atirador fica pálido: "Ele segurava igualzinho". Diz que guarda uma folha desde 1989, e '
         'que hoje à noite leva à Sede.'],
 '7.5B': ['Você não desiste. O atirador respeita isso e diz que guarda uma folha desde 1989. Hoje à noite leva à Sede.'],
 '7.6': ['Dentro do túnel está a mochila de Walter, fechada com cuidado, com as alças amarradas. Earl reconhece o nó antes mesmo de abrir. Ninguém '
         'fecha uma mochila assim para depois largar à toa.'],
 '8.1': ['Enquanto você marca os nilgais, o guarda comenta que um homem do Colorado chegou aqui no fim dos anos 80, a pé pela ponte, e ficou. '
         '"Ninguém pergunta o passado de quem trabalha direito", diz.'],
 '8.2': ['No rancho, quem recebe a carne é um empregado velho de chapéu, que agradece sem olhar nos seus olhos. Na parede do galpão há ferramentas '
         'de consertar cerca, todas bem cuidadas.'],
 '8.3': ['Do alto da encosta se vê o rancho inteiro. O atirador aponta o galpão: "É ali que ele mora. Fala pouco, mas sabe tudo de bicho".'],
 '8.4': ['A adestradora diz que o homem não gosta de visita, mas gosta de quem trata bem os cães. Marca um dia para vocês caçarem juntos.'],
 '8.5': ['O velho examina o nilgai, mede a entrada do tiro com dois dedos e acena com a cabeça. Diz, baixinho, uma frase que você já leu: "se o '
         'bicho sofre, a temporada acaba ali".'],
 '8.6': ['O velho caça devagar, com o cão sempre um passo à frente. Quando o faisão sobe, ele nem levanta a arma: deixa o tiro para você. Depois '
         'chama o cão pelo nome: Trapper.'],
 '9.1': ['No almoço, Will fala do Colorado como quem fala de um sonho antigo. Não diz de onde conhece o vale, mas pergunta se Earl ainda põe duas '
         'xícaras na mesa.'],
 '9.1B': ['Pela janela, você vê Will escrever num caderno com a mesma capa do caderno de Earl. Ele escreve devagar, apaga e escreve de novo.'],
 '9.2': ['Primeira prova vencida. O atirador tira o rifle da parede pela primeira vez em anos e limpa o pó com a manga.'],
 '9.3': ['O atirador conta: o rifle chegou em 1989, mandado por um atirador do Colorado que pediu o dinheiro adiantado e chorava ao telefone. O '
         'dinheiro era para a passagem de outra pessoa.'],
 '9.3B': ['Ele só diz que quem mandou o rifle chorou ao telefone. Depois pendura a arma de volta e manda você voltar amanhã.'],
 '9.4': ['Na ficha, o nome é Will. Mas a assinatura tem a mesma letra do caderno de Walter, e a data é de fevereiro de 1989, três semanas depois do '
         'dia 14.'],
 '9.5': ['Você vence. O atirador conta que o dono antigo do rifle vem olhar a arma na parede todo ano e nunca quis apostar: não atira em bicho '
         'nenhum desde que chegou.'],
 '9.5B': ['Você vence a prova difícil. O atirador fica sério, entrega a chave do estojo e diz: "Faça bom uso. E deixe o Will em paz".'],
 '9.6': ['Will ouve o tiro e chora em silêncio. Depois diz o que nunca disse a ninguém aqui: "Eu matei um homem. Foi por isso que eu vim". E escreve '
         'num papel o que pede.'],
 '9.6B': ['Quando você volta, a casa de Will está vazia. Na mesa, há uma página escrita e um pedido.'],
 '10.1': ['No meio da subida, o guarda conta: em 1989 ele encontrou Walter vivo, pôs a jaqueta dele na margem e assinou o relatório de afogamento. '
          '"Prometi não contar", diz. "Só podia deixar você achar. Hoje começo a quebrar a promessa."'],
 '10.2': ['Diante de Earl, o atirador conta o que a folha dele não diz: foi ele quem levou Walter de carro, de madrugada, da cidade velha até a '
          'rodoviária. "Ele não olhou para trás", diz. "Eu olhei por ele."'],
 '10.3': ['O urso cai. É o primeiro nome riscado da lista. O adestrador prega a porta da cabana e conta que, no segundo dia de busca, o cão dele '
          'achou Walter na cidade velha. Ele segurou a guia, olhou o homem nos olhos e foi embora sem dizer nada.'],
 '10.4': ['Com um lobo a menos, o bando volta a beber na margem ao entardecer. O guarda conta os animais pelo binóculo, um por um, como fazia com '
          'Walter.'],
 '10.5': ['O carneiro cai, e é o segundo nome riscado. Earl olha o paredão e conta que, quando caiu, alguém o carregou até a estrada assobiando. '
          'Sempre achou que foi sonho. "Assobiava igual ao meu irmão", diz.'],
 '10.6': [{'dec': 4,
           'A': 'Você baixa a arma. O herdeiro levanta a cabeça, cheira o vento e vai embora sem pressa.',
           'B': 'O herdeiro cai. O bando foge para o mato, e por um tempo o lago fica em silêncio.'}],
 '11.1': ['As pegadas são de um puma velho que arrasta uma pata. O guarda diz que Walter seguia o Fantasma do tempo dele por estes mesmos lugares e '
          'nunca quis atirar.'],
 '11.2': ['O cão segue o rastro de orelhas baixas e para numa pedra com marcas de garra e sangue velho. O Fantasma está ferido.'],
 '11.2B': ['Sem o cão, vocês demoram mais, mas acham pegadas novas e um tufo de pelo preso no arame, com sangue. O Fantasma está ferido.'],
 '11.3': ['Enquanto vocês esperam, o guarda tira do bolso uma bala embrulhada num lenço: .308, o calibre do rifle do capataz. Tirou da parede da '
          'cabana antes de o xerife chegar. "Se Walter soubesse, ficava para brigar, e os Penway matavam ele e o Earl", diz. "Deixei ele acreditar '
          'que foi ele."'],
 '11.3B': ['No fim, o guarda mostra uma bala embrulhada num lenço: .308, do rifle do capataz dos Penway. Diz que o tiro que matou Cole não foi de '
           'Walter, e que sabe disso desde 1989. Entrega a frase como quem entrega um peso, sem olhar para você.'],
 '11.4': ['O Fantasma tem idade, peso e uma pata ferida. É um puma velho que mal consegue caçar. Earl anota tudo no caderno, ao lado do desenho do '
          'irmão, e lê a regra da primeira página em voz alta.'],
 '11.5': ['O puma vem ao chamado e para, olhando direto para você. O atirador sussurra que Walter também era assim: só vinha se fosse chamado do '
          'jeito certo.'],
 '11.5B': ['Você chega perto sem truque, e o puma deixa. O atirador diz que isso é raro, e que talvez você tenha aprendido alguma coisa no caminho.'],
 '11.6': ['Na toca, o puma não foge, mesmo mancando. O guarda entrega a última folha que guardava: o desenho do Fantasma de 1989, com o que Walter '
          'escreveu antes de ir embora.'],
 '11.7': ['O Fantasma cai num dos sete lugares que Walter anotou. Earl limpa o rifle e risca o terceiro nome da lista. "Agora só falta o grande do '
          'lago", diz.'],
 '11.7B': ['O Fantasma cai na água, como no desenho de Walter. Pelo rádio, Earl fica um bom tempo em silêncio, e depois risca o terceiro nome da '
           'lista.'],
 '12.1': ['Enquanto corta o bisão, o açougueiro conta que levou comida a Walter naquele inverno sem nunca cobrar. "A conta de 1989 era minha com '
          'ele", diz. "Hoje eu pago com este jantar."'],
 '12.2': ['O cão novo busca o ganso sem errar. O adestrador diz o nome dele em voz alta pela primeira vez: é o nome do cão que achou Walter em '
          '1989.'],
 '12.2B': ['Você não responde, e ele entende. "Cada um carrega a sua página", diz, e olha para o céu até o último ganso sumir.'],
 '12.3': ['Depois do abate, o guarda tira o distintivo do peito e deixa em cima do caderno de Earl. Diz que um homem que assina mentira e esconde '
          'bala não devia usar aquilo.'],
 '12.3B': ['No fim, ele só aperta a sua mão com força. O segredo de onde Walter está agora é dos dois, e nenhum de vocês fala nisso.'],
 '12.4': ['O cão leva vocês até o veado sem perder o rastro uma vez, e ninguém segura a guia. O adestrador ri, coisa rara, e diz que agora pode '
          'aposentar a lembrança de 1989.'],
 '12.5': ['Com o lobo fora do caminho, o bando passa a noite em paz. De madrugada, uma caminhonete velha estaciona na estrada do lago e apaga os '
          'faróis.'],
 '12.5B': ['O bando passa a noite em paz. O guarda fica na margem até o sol nascer, contando os uapitis, como Walter fazia.'],
 '12.6': ['O prato a mais fica na mesa até o fim. Earl olha para a porta mais de uma vez e não diz nada.'],
 '12.6B': ['No jantar, Earl repara no prato virado e não pergunta nada. Conta histórias do irmão até tarde, todas no passado, todas com orgulho. '
           'Você olha o prato e não diz nada.'],
 '12.7': ['O grande do lago levanta a cabeça a menos de oitenta metros. Earl, ao seu lado, segura a respiração. "Walter contava este bando assim", '
          'sussurra.'],
 '12.7B': ['Você marca o grande na margem do lago, sozinho, a menos de oitenta metros. Pelo rádio, Earl pergunta o tamanho dos chifres duas vezes.']}

DESCOBERTAS_SEM_WALTER = {'12.5': ['O bando passa a noite em paz. Ninguém aparece na estrada do lago. O guarda diz que o pedido era só esse, e que já basta.'],
 '12.6': ['O prato a mais fica vazio a noite inteira. Ninguém tira ele da mesa.']}

COMO_FUNCIONA = [('A história',
  'Doze capítulos, entre o Colorado e o Texas. Cada capítulo abre com uma tela que conta onde você está e o que está em jogo, e fecha com o que '
  'aconteceu e uma página do caderno.'),
 ('As missões',
  'Uma de cada vez: a próxima só abre quando você termina a atual. Cada missão é pedida por alguém da história e tem um motivo. Ao cumprir, você '
  'descobre alguma coisa nova.'),
 ('Onde jogar',
  'A história começa e termina no Colorado e vai ao Texas várias vezes. O cartão de cada missão diz a reserva dela, e a missão só anda com você '
  'nessa reserva. Trocar de reserva é pelo jogo, como sempre.'),
 ('Medalhas', 'Cumprir dá bronze. Cada missão tem dois extras: um deles dá prata, os dois dão ouro.'),
 ('Caça livre',
  'Durante a missão você pode caçar outras espécies à vontade. Elas contam no seu histórico, mas a missão só termina com o objetivo dela.'),
 ('Decisões', 'Em alguns momentos você escolhe. A escolha muda missões, conversas e o final. Não tem volta naquela jornada. São quatro finais.'),
 ('O mapa',
  'Com a história em andamento, os filtros do mapa (animais, bandos, manejo e Espreita) ficam desligados. O círculo da missão é só uma dica. Ligar a '
  'ajuda é permitido, mas a medalha daquela missão vai no máximo até a prata.'),
 ('Kit e roupa',
  'O cartão da missão diz a arma, a munição, o chamador ou a roupa que ela pede. Os botões montam a mochila e vestem a roupa; o que faltar é '
  'comprado na loja do jogo. Se faltar dinheiro, o Earl adianta e desconta das próximas missões.'),
 ('Seu save',
  'A história é jogada no seu save de sempre, com tudo o que você já tem. O progresso dela (missão, medalhas, decisões e páginas) fica guardado no '
  'app, não no jogo. Ao começar, o app guarda uma cópia de segurança do save.'),
 ('Pausar e retomar',
  'Pausar é um botão no app: não precisa fechar o jogo nem trocar o save. A missão fica parada, os filtros do mapa voltam e o que você caçar nesse '
  'tempo conta só no histórico normal. Retomar volta para a mesma missão.'),
 ('Desistir e voltar',
  'Só o botão Voltar para a cópia troca o save: ele devolve o save de antes da história, e tudo o que você fez no jogo depois de começar se perde. É '
  'feito no PC, com o jogo fechado (Ajustes › Carreira). Recomeçar a história guarda os finais vistos, os troféus e os especiais.')]

CARTOES = {1: {'animal': 'Animals.Types.Deer.WhiteTail.Colorado',
     'texto': ['Earl testou o seu jeito de caçar antes de falar do irmão. Você cumpriu a regra do primeiro tiro e ganhou o caderno de Walter, com '
               'páginas arrancadas e uma lista por terminar.']},
 2: {'animal': 'Animals.Types.Bear.Black',
     'texto': ['O açougueiro entregou a primeira folha: compras para um homem só, por três semanas, depois da noite em que Cole Penway morreu. '
               'Walter não se afogou fugindo. Na cabana dos Penway há uma bala na viga.']},
 3: {'animal': 'Animals.Types.Elk',
     'texto': ['Debaixo de uma tábua, na margem onde acharam a jaqueta, havia uma página: dois tiros no escuro, e Walter achando que matou um homem.',
               {'dec': 1, 'A': 'Você entregou a página ao Earl.', 'B': 'Você devolveu a página ao guarda e não contou ao Earl.'}]},
 4: {'animal': 'Animals.Types.Canine.Coyote.Plains',
     'texto': ['No Texas, o rifle de Walter está na parede de um atirador que não vende. No observatório, uma folha com a letra dele fala de um céu '
               'maior e de coiotes cantando de três lados.']},
 5: {'animal': 'Animals.Types.Pig.Feral',
     'texto': ['Alguém corta as cercas de noite para soltar bicho preso em laço. Você viu o homem: velho, de chapéu, com uma folha de Walter no '
               'bolso.',
               {'dec': 2, 'A': 'Você guardou o segredo dele.', 'B': 'Você contou ao fazendeiro.'}]},
 6: {'animal': 'Animals.Types.Fox.Red',
     'texto': ['Os do Colorado começaram a falar: o cão puxou para a cidade velha, e o açougueiro levou comida para lá por três semanas. As '
               'contagens de Walter mostram que não era lobo que matava o bando do lago.']},
 7: {'animal': 'Animals.Types.Wolf.Gray',
     'texto': ['A bala da viga é do calibre do rifle de Walter. No túnel estava a mochila dele, com um mapa do Texas. O atirador entregou a folha '
               'que guardava: o rifle pagou uma passagem.']},
 8: {'animal': 'Animals.Types.Antelope.Nilgai',
     'texto': ['O círculo do mapa levou a um rancho e a um velho que não aceita foto. Ele se chama Will, e o cão dele se chama Trapper.',
               {'dec': 3, 'A': 'Você contou de onde vem.', 'B': 'Você só observou.'}]},
 9: {'animal': 'Animals.Types.Pronghorn.American',
     'texto': ['Três provas, e o rifle de Walter é seu.',
               {'dec': 3,
                'A': 'Will disse o que carrega há trinta anos e escreveu um pedido: que o filho do grande do lago viva.',
                'B': 'Will sumiu. Na mesa ficou um pedido: que o filho do grande do lago viva.'}]},
 10: {'animal': 'Animals.Types.Sheep.Bighorn.Colorado',
      'texto': ['O guarda confessou a jaqueta e o relatório. A bala da viga saiu do rifle de Walter: o tiro dele errou. Um urso e um carneiro foram '
                'riscados da lista.',
                {'dec': 4, 'A': 'Você poupou o herdeiro.', 'B': 'Você abateu o herdeiro.'}]},
 11: {'animal': 'Animals.Types.Feline.Cougar',
      'texto': ['O guarda mostrou a bala que matou Cole Penway: saiu do rifle do capataz. O Fantasma sofria, e a regra veio antes da lista.',
                {'dec': 5, 'A': 'Você contou ao Earl que Walter está vivo.', 'B': 'Você guardou o pedido de Walter.'}]},
 12: {'animal': 'Animals.Types.Elk', 'texto': ['O nome de Walter está limpo, e o último nome da lista foi riscado com o rifle dele.']}}
