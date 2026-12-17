"""Modo história "A Linhagem": prólogo e telas de abertura e de fechamento de cada capítulo (17/12/2026).

ATENÇÃO: este arquivo conta a história. Não citar o conteúdo em conversa, commit, popup "O que mudou" ou documentação
aberta: o dono escolheu ler jogando.

Formato: cada texto é uma lista de parágrafos. Um parágrafo pode depender de uma decisão já tomada:
{"dec": n, "A": "...", "B": "..."} (o app mostra só o da escolha feita; se a decisão ainda não existe, o parágrafo some).
O fechamento começa sempre pela frase "fecho" do capítulo (historia_roteiro.CAPITULOS[n]["fecho"]); o do capítulo 12 é o
próprio final (historia.epilogo), por isso não está aqui.
"""

PROLOGO = {
    "titulo": "O inverno de 1989",
    "texto": [
        "Earl e Walter caçaram juntos no Colorado a vida inteira. Earl falava alto e atirava rápido. Walter andava devagar, "
        "chamava bem, atirava pouco e anotava tudo num caderno com um bando de uapitis desenhado na capa.",
        "No inverno de 1989, Walter saiu para o lago e não voltou. A busca durou poucos dias. O relatório diz que ele se "
        "perdeu na água. Nunca acharam nada.",
        "Earl voltou daquele inverno mancando de uma perna e nunca gostou de falar disso. O caderno ficou com ele, trancado "
        "numa gaveta. Faltam páginas: alguém as arrancou, e Earl nunca soube quem.",
        "Faz mais de trinta anos. Earl está velho, a cadeira do irmão continua vazia, e ele procura alguém para caçar com "
        "ele. Talvez alguém para quem entregar o caderno.",
        "Você acaba de chegar à Sede de caça. Earl olha você de cima a baixo, aponta a cadeira vazia do outro lado da mesa "
        "e diz que, antes de qualquer conversa, quer ver como você caça.",
    ],
}

ABERTURAS = {
    1: {"lugar": "Colorado · primeiros dias da temporada", "texto": [
        "A cadeira vazia é a de Walter. Ninguém senta nela, e Earl ainda põe duas xícaras na mesa por costume.",
        "O caderno continua na gaveta. Earl diz que só vai entregá-lo a quem caçar do jeito que o irmão caçava: com calma, "
        "olhando antes de atirar, sem deixar bicho sofrendo.",
        "Para isso você vai conhecer quem ainda lembra de Walter. O guarda-florestal, que ensina a ler o chão antes de "
        "deixar alguém atirar. O atirador do clube, que aposta em tudo e ri sozinho.",
        "O primeiro pedido é do próprio Earl, e é simples: o jantar da primeira noite.",
    ]},
    2: {"lugar": "Colorado · o açougue do vale", "texto": [
        "Entre as folhas do caderno há uma lista de compras dobrada, com o carimbo do açougue do vale.",
        "O açougueiro conheceu Walter melhor do que gosta de admitir. Vendia fiado para ele e ainda tem uma conta em aberto "
        "no nome dele. Fala muito, de tudo, menos do que interessa.",
        "Paga bem por carne bem caçada e não aceita tiro mal dado. Serviço não falta: a mesa do vale anda vazia.",
        "No caminho aparece também o adestrador, que cria cães desde antes de 1989. Ele não confia em quem não sabe tratar "
        "um cão, e quer ver isso antes de abrir a boca.",
    ]},
    3: {"lugar": "Colorado · o lago, a mina e a estrada antiga", "texto": [
        "Walter escrevia com força. O que estava nas páginas arrancadas ficou marcado na folha seguinte, e com o lápis "
        "deitado dá para ler uma palavra: margem.",
        "Margem de lago. O guarda-florestal tira da gaveta o relatório da busca de 1989 e lê de novo, devagar. Diz que só "
        "quer conferir umas datas.",
        "O atirador conta que treinava com Walter numa mina abandonada e que os dois tinham uma aposta. O adestrador "
        "aparece com um arco embrulhado num pano e não diz de onde ele veio.",
        "Earl quer chegar à margem onde viram o irmão pela última vez. Antes, quer saber se você tem paciência.",
    ]},
    4: {"lugar": "Texas · a primeira viagem", "texto": [
        "A página achada na cabana fala de um céu maior que o do Colorado, de coiotes cantando de três lados. E o rifle de "
        "Walter, o da foto guardada no caderno, foi visto no Texas.",
        {"dec": 1,
         "A": "Earl leu a página três vezes. Não disse nada, mas pagou a sua viagem e pediu que você ligasse toda noite.",
         "B": "Você devolveu a página ao guarda e não contou nada ao Earl. Mas leu antes de devolver, e não esqueceu do "
              "céu do Texas. Para Earl, é só uma temporada de caça no sul."},
        "Aqui ninguém conhece Earl. As pessoas têm os mesmos ofícios das do Colorado: um guarda, um atirador, uma "
        "adestradora, um açougueiro. Mas são outras, e desconfiam de quem chega fazendo pergunta.",
        "O jeito é caçar bem e esperar que falem.",
    ]},
    5: {"lugar": "Texas · as fazendas do vale", "texto": [
        "Alguém corta as cercas das fazendas de noite. Os fazendeiros culpam os bichos, os vizinhos, os forasteiros. "
        "Ninguém viu nada.",
        "O açougueiro daqui tem serviço de sobra com os javalis que entram pelas cercas abertas. A adestradora usa um "
        "chamador de madeira antigo, talhado à mão, e não diz quem fez.",
        "O dono da maior fazenda fala de um empregado velho, calado, que conserta cerca sem cobrar e some quando alguém "
        "aparece com uma câmera.",
        {"dec": 1,
         "A": "Earl liga toda noite. Quer saber de tudo, até do tempo.",
         "B": "O guarda do Texas já sabe que você escondeu alguma coisa do colega do Colorado. Ele observa você de longe."},
        "Caçando de noite, mais cedo ou mais tarde você vai ver quem anda pelas cercas.",
    ]},
    6: {"lugar": "Colorado · de volta para casa", "texto": [
        "O lago está parado, sem vento. Earl buscou você na estrada e falou o caminho inteiro do tempo, como faz quando "
        "não quer falar do resto.",
        {"dec": 2,
         "A": "Você guardou o segredo das cercas. No Texas, ninguém sabe que foi você quem viu.",
         "B": "Você contou ao fazendeiro quem corta as cercas. A notícia correu, e no açougue do vale já falam disso."},
        "Os que ficaram no Colorado começam a contar o que não contaram em 1989. Cada um conta um pedaço, e os pedaços "
        "não se encaixam.",
        "Entre as páginas há outra foto: Walter no lago, vestido para caçar na água. Earl diz que não lembra quem tirou.",
    ]},
    7: {"lugar": "Colorado · a mata, a cabana e o túnel", "texto": [
        "O cão do adestrador seguiu o rastro de Walter em 1989 e parou numa estrada, longe da água. O relatório não fala "
        "disso.",
        "O guarda anda diferente. Fala baixo, evita o rádio e pede para conversar no meio do mato. Os lobos voltaram a "
        "rondar a cabana velha.",
        {"dec": 2,
         "A": "Quem sabe das cercas reparou que você não contou a ninguém. Isso abre algumas portas.",
         "B": "Desde que você contou ao fazendeiro, nem todo mundo aqui confia em você. Alguns vão dificultar."},
        "Alguém ficou na mata mais tempo do que contaram. Earl quer saber quanto.",
    ]},
    8: {"lugar": "Texas · o rancho", "texto": [
        "De novo no Texas, agora com um endereço no bolso. O rancho fica longe da estrada, e lá trabalha um empregado "
        "velho que conserta tudo e não aceita foto.",
        "O guarda do Texas fala de bichos que vieram de longe e ficaram. O açougueiro tem encomendas do rancho. A "
        "adestradora quer apresentar você ao dono do primeiro cão dela.",
        "Ninguém aqui sabe de onde você vem. Por enquanto, é melhor assim.",
    ]},
    9: {"lugar": "Texas · a última temporada no sul", "texto": [
        "O rifle de Walter está pendurado na parede de um atirador do Texas. Ele não vende. Só larga numa aposta de três "
        "provas, à moda antiga.",
        {"dec": 3,
         "A": "Você disse ao Will que Earl está vivo e procura por ele. Will ficou calado um tempo e depois convidou você "
              "para um almoço. Disse que tem coisa para contar.",
         "B": "Você não disse nada ao Will. Prefere olhar de longe, e da torre de rádio dá para ver a casa dele."},
        "O guarda do Texas guarda uma ficha de visitante de 1989. Só mostra a quem caçar direito na serra.",
    ]},
    10: {"lugar": "Colorado · o paredão e o lago", "texto": [
        "O caderno voltou para casa, e o rifle também. Earl segura a arma do irmão por muito tempo, sem perguntar nada.",
        "Falta o paredão, onde Earl se feriu naquele inverno. E falta o bando do lago: a linhagem de uapitis que Walter "
        "desenhou na capa e que um dia ele poupou.",
        "Desta vez todos vêm ajudar. O guarda sobe a trilha junto. O atirador veio pedir desculpa a Earl, do jeito dele. O "
        "adestrador quer fechar de vez a porta da cabana.",
        "Os lobos apertam o bando. Sem ajuda, a linhagem não passa do inverno.",
    ]},
    11: {"lugar": "Colorado · os sete lugares", "texto": [
        "Some gado de vez em quando e ninguém vê nada. Chamam o bicho de Fantasma. Walter o desenhou na última folha que "
        "escreveu no Colorado: um puma velho, sozinho.",
        "Ninguém nunca chegou perto. Ele anda sempre pelos mesmos sete lugares e só aparece para quem sabe esperar.",
        {"dec": 4,
         "A": "O guarda ainda fala do herdeiro que você deixou ir. Diz que isso conta muito sobre uma pessoa.",
         "B": "O guarda fala pouco com você desde o lago. Esperava outra coisa."},
        "Earl acompanha pelo rádio. Quer saber o que Walter escreveu sobre fugir.",
    ]},
    12: {"lugar": "Colorado · o inverno chega outra vez", "texto": [
        "Neva no vale. O açougueiro avisa que vai dar um jantar para todo mundo que conheceu Walter. Diz que tem uma conta "
        "de 1989 para pagar.",
        {"dec": 5,
         "A": "Você contou tudo ao Earl. Ele ouviu até o fim sem interromper e foi dormir sem jantar. De manhã estava "
              "diferente: mais leve, ou mais velho.",
         "B": "Você deixou que Earl siga acreditando no lago. Ele fala do irmão no passado, como sempre. O segredo agora "
              "também é seu."},
        "Os gansos vão para o sul. O bando do lago vai enfrentar mais um inverno.",
        "Earl pede uma última caçada: a que ele e o irmão não terminaram.",
    ]},
}

FECHAMENTOS = {
    1: ["Na primeira página há uma regra, na letra miúda de Walter. Earl lê em voz alta, devagar, como quem não lia fazia "
        "muito tempo.",
        "Entre as folhas há uma lista de compras dobrada. Earl não sabia que ela estava ali."],
    2: ["Quando você pergunta da cabana velha, o açougueiro fica ocupado de repente, afiando uma faca que já estava afiada.",
        "Em casa, Earl passa o dedo pelas marcas das páginas arrancadas. Na folha seguinte, a pressão do lápis deixou uma "
        "palavra."],
    3: ["Ele não parece surpreso. Parece cansado. Diz que sabia que alguém ia achar isso um dia, e que esperava que fosse "
        "outra pessoa.",
        "O rádio chia no seu bolso. É Earl, perguntando se você achou alguma coisa."],
    4: ["Earl ligou de noite só para ouvir os coiotes pelo telefone. Ficou um tempo calado e desligou sem se despedir.",
        "Na estrada de volta, você passa por cercas cortadas. Três, em menos de um quilômetro."],
    5: ["Você viu o homem de perto: velho, de chapéu, abrindo um laço com o cuidado de quem já fez isso mil vezes. Depois "
        "ele consertou a cerca e foi embora a pé.",
        "No dia seguinte, o fazendeiro bate à sua porta. Quer um nome."],
    6: ["Earl pega a foto, olha de perto e põe de volta no caderno sem dizer nada. Naquela noite, a luz da cozinha fica "
        "acesa até tarde.",
        "De manhã cedo, o adestrador aparece na porta. Quer levar você até a estrada onde o cão dele parou naquele inverno."],
    7: ["Earl abre a mochila do irmão na mesa da cozinha e tira cada coisa com cuidado, como se ainda tivesse dono.",
        "No fundo há um endereço de rancho no Texas, escrito a lápis, e o nome de um homem que não gosta de foto."],
    8: ["Vocês caçaram o dia inteiro sem falar de nada importante. Ele anda devagar, chama bem e atira pouco.",
        "No fim da tarde, ele pergunta de onde você é."],
    9: ["Você cruza a divisa do estado com o rifle de Walter no banco de trás. É a viagem mais longa que você já fez calado.",
        "Earl espera na Sede. Ele vê o estojo antes de ver você."],
    10: [{"dec": 4,
          "A": "O herdeiro do bando foi embora andando pela margem. Earl viu tudo pelo binóculo e não disse nada pelo rádio, "
               "mas a respiração dele mudou.",
          "B": "O herdeiro do bando caiu na margem. Earl veio ver de perto, tocou no chifre e ficou um tempo sem falar."},
         "Ainda falta uma folha: a última que Walter escreveu no Colorado. Nela há o desenho de um puma."],
    11: ["O caderno está quase completo. Só falta a última página, e ela não está com nenhum de vocês.",
         "Earl chama você para jantar. À mesa, pergunta se tem alguma coisa que você queira contar."],
}


# ---------------------------------------------------------------------------------------------------------------
# 17/12 13h29 (usuário): "cada missão deve ter uma justificativa junto a história. Nenhuma missão deve ser atoa ou
# solta"; "o motivo da missão deve estar dentro da história com a justificativa fazendo parte organicamente".
# MOTIVOS: a narração que abre a missão (o porquê, sem entregar o que vai acontecer). Chave = id da missão, com "B"
# no fim para a variante B. Substitui o "motivo" do roteiro.
# DESCOBERTAS: o que a missão revelou ou mudou, mostrado ao cumprir ("O que você descobriu") e guardado no Diário da
# história. Um parágrafo pode depender de decisão ({"dec": n, "A": ..., "B": ...}).
# *_SEM_WALTER: as duas missões do capítulo 12 que mudam nos finais em que Walter não vem (historia.resolver).
# A 12.8 não tem descoberta: depois dela vem o final.
MOTIVOS = {
    "1.1": "Antes de falar do irmão, Earl quer comer o que os dois comiam na primeira noite de toda temporada. Ele não "
           "faz esse jantar desde 1989.",
    "1.2": "Earl manda você ao guarda-florestal, que conheceu Walter melhor do que ninguém. O guarda não deixa ninguém "
           "atirar na reserva sem antes mostrar que sabe ler o chão.",
    "1.3": "Na capa do caderno de Walter há um bando de uapitis desenhado. O guarda diz que é um bando de verdade, que "
           "ainda vive na reserva, e quer que você o conheça sem assustá-lo.",
    "1.4": "No clube, o atirador soube que Earl arrumou companhia e já apostou com os outros que você erra. Diz que "
           "Walter também errava pomba no voo, e ri sozinho de alguma lembrança.",
    "1.5": "Earl conta que Walter tinha uma regra para quem caçava com ele: o primeiro veado tem que cair comendo, sem "
           "pressa e sem sofrer. Quem cumpre a regra ganha o caderno.",
    "2.1": "A lista de compras do caderno leva ao açougue do vale. O açougueiro só conversa com quem traz serviço, e "
           "lembra que ensopado de lebre era o pedido fixo de Walter. A última conta dele nunca foi paga.",
    "2.2": "O açougueiro manda você ao adestrador, que cria cães desde antes de 1989. Foi um cão dele que ajudou na "
           "busca por Walter. Ele só conta alguma coisa a quem sabe caçar junto com um cão.",
    "2.3": "O açougueiro precisa de duas codornas para uma encomenda. Não diz para quem, e anota o pedido num papel "
           "separado, longe do caderno do balcão.",
    "2.4": "O açougueiro só compra carne de tiro limpo. Diz que aprendeu o valor de cada quilo num certo inverno, e não "
           "explica qual.",
    "2.5": "O açougueiro pede um veado-mula entregue perto da cabana velha, vazia há décadas. Diz que sabe o caminho de "
           "cor. Você quer entender por quê.",
    "2.6": "Um urso anda rondando o depósito do açougue. O açougueiro não quer que ninguém o mate. Diz que fome não é "
           "crime, e fala isso como quem já perdoou alguém.",
    "3.1": "Earl mostrou ao guarda a palavra marcada no caderno: margem. O guarda pega o relatório da busca de 1989 e "
           "quer conferir um caminho citado nele. As datas não batem, e ele quer entender por quê.",
    "3.2": "Earl quer ir à margem, mas antes quer saber se você tem paciência. Walter chamava bem e atirava pouco: "
           "passava uma tarde inteira esperando um veado vir até ele.",
    "3.3": "O atirador leva você à mina abandonada onde treinava com Walter. Diz que foi ali que os dois fizeram a "
           "famosa aposta, e quer ver se você aguenta a pedra solta.",
    "3.4": "O guarda pede uma contagem de carneiros na encosta, coisa de rotina. Mas lá de cima se enxerga a estrada "
           "antiga citada no relatório, e ele quer que você olhe para ela.",
    "3.5": "O adestrador aparece com um arco embrulhado num pano. Quer que você cace com ele de perto e sem barulho, "
           "do jeito que o antigo dono gostava.",
    "3.6": "Earl finalmente leva você ao lago onde Walter foi visto pela última vez. Quer um uapiti na beira da água, "
           "na hora em que o bando vem beber, do jeito que o irmão esperava.",
    "4.1": "O atirador do Texas reconhece o rifle da foto do caderno assim que a vê. Promete dizer onde ele está, mas só "
           "para quem acertar três cães-da-pradaria de longe, com um .22.",
    "4.2": "O guarda do Texas tem um arquivo de visitantes antigos. Só abre para quem respeita a cota daqui, e a cota "
           "vale para visitante também.",
    "4.2B": "O guarda do Texas já sabe, pelo colega do Colorado, que você escondeu alguma coisa do Earl. Antes de abrir "
            "o arquivo de visitantes, quer ver se a sua palavra vale aqui.",
    "4.3": "A adestradora do Texas caça de besta porque o cão dela se assusta com tiro. O cão foi presente de um "
           "forasteiro, anos atrás, e ela trata o bicho como herança.",
    "4.4": "O açougueiro do Texas tem uma receita de queixada que, segundo ele, veio de longe. Quer saber se a carne que "
           "você traz serve para ela.",
    "4.5": "O atirador do Texas atira de longe, deitado, com paciência. Diz que aprendeu assim com um homem que não "
           "gostava de atirar de perto, e quer ver se você aprende também.",
    "4.5B": "O atirador do Texas guarda o livro de registros da torre do lago. Promete mostrar a quem acertar um "
            "veado-mula lá de cima.",
    "4.6": "Earl liga do Colorado. Walter sempre quis ver o céu do Texas e ouvir os coiotes de noite. Earl quer que você "
           "marque dois e conte se é como o irmão dizia.",
    "5.1": "As cercas das fazendas aparecem cortadas de noite, e os javalis entram e acabam com a lavoura. O açougueiro "
           "paga pelo serviço, e o fazendeiro culpa os bichos.",
    "5.1B": "Um javali macho grande anda pelas lavouras, e o fazendeiro paga melhor por ele. Alguém deixa comida para "
            "esse javali de propósito, perto do mirante.",
    "5.2": "A adestradora quer ver você chamar um peru com o chamador dela, de madeira talhada à mão. Diz que foi "
           "presente do mesmo homem que lhe deu o cão.",
    "5.3": "A adestradora quer que você repare no jeito que o cão dela acua um queixada. Ela acha que cada adestrador "
           "deixa uma marca no cão, como uma assinatura.",
    "5.4": "Um lince anda perto de uma casa vazia na beira da estrada. O guarda pede que você o abata de perto e, na "
           "volta, dê uma olhada na casa.",
    "5.4B": "O guarda manda você atrás de um lince perto das ruínas da igreja. Das ruínas se vê a casa vazia da "
            "estrada, e ele quer saber quem vai e quem volta de lá.",
    "5.5": "O dono da maior fazenda quer o veado da cota dele e exige serviço limpo. O açougueiro diz que vale a pena "
           "ouvir o que o homem conta enquanto paga.",
    "5.6": "O atirador pede um coiote perto da cerca que mais aparece cortada. Diz que quer o coiote, mas pede também "
           "que você fique de olho aberto para o resto.",
    "6.1": "De volta ao Colorado, o guarda leva você à beira do lago antes do sol. Diz que Walter vinha aqui só para "
           "olhar os gansos, e que era nessas horas que ele falava a verdade.",
    "6.2": "O adestrador está pronto para contar até onde foi o último rastro de Walter. Antes, quer caçar com você na "
           "água, como fazia com o cão daquela busca.",
    "6.3": "O açougueiro promete contar uma coisa sobre o inverno de 1989, mas só a metade. Antes, quer um veado-mula "
           "abatido na água, como os que ele comprava naquele tempo.",
    "6.3B": "O açougueiro soube do que você contou no Texas. Pede um veado-mula abatido da torre e deixa claro que, "
            "hoje, é só serviço.",
    "6.4": "O atirador quer acertar a história da aposta com Walter. Pede duas marrecas no voo, para conversar enquanto "
           "vocês esperam na água.",
    "6.5": "Earl não dorme desde que viu a foto do lago. Pede uma raposa de noite, mas o que ele quer é alguém no rádio "
           "enquanto pensa no irmão.",
    "6.5B": "Earl desconfia que você sabe mais do que diz. Pede uma raposa de noite, perto do canil, e a conversa no "
            "rádio é curta.",
    "6.6": "Na foto do caderno, Walter está neste ponto do lago, vestido para caçar na água. Earl pede um uapiti com a "
           "mesma roupa, no mesmo lugar, para entender o que o irmão via.",
    "7.1": "O guarda pede um lince chamado, longe do rádio do posto. Quer contar como o relatório de 1989 foi assinado, "
           "e não quer testemunha.",
    "7.2": "O adestrador leva você à estrada onde o cão dele parou em 1989. Pede uma raposa, de noite e de perto, no "
           "mesmo trecho.",
    "7.2B": "O adestrador não gostou de saber que você contou o segredo das cercas. Manda você atrás de uma raposa num "
            "lugar que ele escolheu e diz só: confie.",
    "7.3": "Earl quer ensinar um truque de arco que ensinou ao irmão quando os dois eram meninos. Diz que é bom lembrar "
           "das coisas boas antes de descobrir as ruins.",
    "7.4": "Lobos rondam a cabana velha. O guarda quer que você os marque e aproveite para olhar a cabana por dentro. "
           "Diz que lá tem uma coisa que você precisa ver.",
    "7.5": "O atirador empresta a carabina de alavanca dele e quer ver você atirar da torre. Diz que tem uma pista para "
           "dar, mas só depois de ver como você segura a arma.",
    "7.5B": "O atirador está irritado com você desde o Texas. Pede um veado correndo, com a alavanca, no lugar mais "
            "difícil que conhece, para ver se você desiste.",
    "7.6": "Earl quer um lobo chamado perto do túnel desmoronado, com a roupa da mata. Diz que o irmão gostava de "
           "esperar ali, e que o túnel guarda coisa que ninguém olhou.",
    "8.1": "O guarda do Texas quer mostrar os nilgais, bichos que vieram de longe e ficaram. Diz que nem tudo que vem "
           "de longe é praga, e você percebe que ele não fala só dos bichos.",
    "8.2": "O rancho do endereço achado na mochila encomendou um órix. O açougueiro deixa você fazer a entrega, que é o "
           "jeito mais fácil de entrar no rancho sem chamar atenção.",
    "8.3": "O atirador do Texas leva você a uma encosta que pouca gente conhece. Diz que quem lhe mostrou o lugar foi um "
           "homem que não aceita ser fotografado.",
    "8.4": "A adestradora quer apresentar você ao dono do primeiro cão dela. Antes, caça com você na água, para ver se "
           "dá para confiar.",
    "8.5": "Para caçar ao lado do empregado velho, o rancho exige uma prova: um nilgai macho grande, abatido sem sofrer. "
           "O açougueiro diz que foi o próprio velho quem inventou essa regra.",
    "8.6": "Chegou o dia: você caça ao lado do velho do rancho e do cão dele. A adestradora vai junto, mas fica de "
           "longe.",
    "9.1": "Will convidou você para um almoço em que promete contar tudo. Pede um antilocapra abatido de longe, como "
           "ele mesmo já não consegue fazer.",
    "9.1B": "Você decidiu só observar. Da torre de rádio se vê a casa de Will, e um antilocapra de perto é a desculpa "
            "para ficar por ali.",
    "9.2": "O atirador que tem o rifle de Walter na parede só larga a arma numa aposta de três provas. A primeira: três "
           "cães-da-pradaria, um tiro em cada.",
    "9.3": "Segunda prova: duas marrecas no voo. O atirador promete contar, depois, como o rifle saiu do Colorado.",
    "9.3B": "Segunda prova: duas marrecas no voo. O atirador não gosta de quem fica espiando um velho, e conversa pouco.",
    "9.4": "O guarda do Texas achou a ficha de visitante de 1989 que estava procurando. Entrega a quem trouxer um "
           "carneiro macho da serra, com um tiro.",
    "9.5": "Terceira prova: um javali correndo. O atirador diz que é a única que Walter nunca venceu.",
    "9.5B": "Terceira prova, dobrada: um javali correndo, de noite. O atirador não confia em quem fica espiando um "
            "velho.",
    "9.6": "O rifle é seu pela aposta. Will pede para ver você disparar a arma do irmão de Earl, de perto e sem luneta, "
           "do jeito que o dono fazia.",
    "9.6B": "O rifle de Walter é seu pela aposta. Antes de levar, você quer disparar a arma uma vez, de perto e sem "
            "luneta, como o dono fazia, e depois passar na casa de Will.",
    "10.1": "Pela primeira vez, o guarda sobe a trilha do paredão junto com você. Diz que tem uma coisa para contar e "
            "que não quer o rádio ligado.",
    "10.2": "O atirador veio pedir desculpa a Earl, do jeito dele, e quer você de testemunha. Escolheu uma perdiz com o "
            ".22, um tiro só, do jeito que Earl gosta.",
    "10.3": "O urso voltou a rondar a cabana velha. O adestrador quer fechar de vez aquela porta e pede que você cace "
            "com o cão dele em campo.",
    "10.4": "Os lobos estão apertando o bando de uapitis do lago. Sem ajuda, a linhagem desenhada na capa do caderno não "
            "passa do inverno.",
    "10.5": "Earl leva você ao paredão onde se feriu em 1989. Nunca soube de onde veio o tiro. Quer um carneiro de "
            "longe, com a roupa da altitude, do mesmo ponto.",
    "10.6": "No lago está um macho jovem, descendente do uapiti que Walter poupou naquele inverno. Earl deixa a escolha "
            "com você: abater, ou marcar e ir embora.",
    "11.1": "Some gado na região e ninguém vê nada. Chamam o bicho de Fantasma. Walter o desenhou na última folha que "
            "escreveu no Colorado, e o guarda quer saber se ele ainda existe.",
    "11.2": "O adestrador quer seguir o Fantasma com um cão. Diz que, em 1989, o cão dele parou num certo ponto deste "
            "mato e se recusou a seguir.",
    "11.2B": "Desde o herdeiro, o adestrador deixa o cão em casa. Diz que já perdeu demais naquele lugar e prefere "
             "seguir o rastro só com você.",
    "11.3": "O guarda diz que o Fantasma espera onde os uapitis bebem. Ele sabe onde esperar, porque esperou ali muitas "
            "vezes, por outro motivo.",
    "11.3B": "O guarda fala pouco desde o herdeiro. Pede que você marque três uapitis perto da água do Fantasma, e só.",
    "11.4": "Earl quer saber se o Fantasma é lenda ou bicho. Pede que você o marque no binóculo, para ter idade e peso. "
            "Lenda, ele diz, não tem peso.",
    "11.5": "O atirador diz que tem bicho que só vem se for chamado do jeito certo. Quer ver você trazer o Fantasma com "
            "o chamador.",
    "11.5B": "O atirador acha que você já forçou demais as coisas. Pede que você chegue perto do Fantasma sem chamador, "
             "sem truque nenhum.",
    "11.6": "Earl pede uma última marcação, na toca do Fantasma, com a roupa da mata. Pelo rádio, quer saber o que "
            "Walter escreveu sobre fugir.",
    "11.7": "No fim da vida, o Fantasma volta ao primeiro lugar. Earl pede que você o abata com o rifle de Walter, para "
            "que a história do bicho termine onde começou.",
    "11.7B": "Walter desenhou o Fantasma na água, ao fim do dia, sem vantagem nenhuma. Earl quer que seja assim: com o "
             "rifle do irmão, sem luneta.",
    "12.1": "O açougueiro vai dar um jantar para todo mundo que conheceu Walter. Quer um bisão grande, carne para o vale "
            "inteiro, e diz que tem uma conta de 1989 para pagar.",
    "12.2": "Os gansos vão para o sul. O adestrador quer soltar o cão novo numa caçada de verdade, e escolheu para ele "
            "um nome antigo.",
    "12.2B": "Os gansos vão para o sul. O adestrador pede dois no voo e, enquanto esperam, quer saber uma coisa: se você "
             "contou a Earl.",
    "12.3": "O guarda vai entregar o distintivo depois desta caçada. Quer ir embora limpo, e caçar uma última vez com o "
            "arco, de perto.",
    "12.3B": "O guarda continua no cargo e no segredo. Pede um veado-mula com o arco, de perto, e vocês caçam sem "
             "conversar.",
    "12.4": "O adestrador quer seguir um rastro de veado até o fim, com o cão, sem parar em estrada nenhuma. Diz que "
            "precisa disso antes do inverno acabar.",
    "12.5": "O guarda quer proteger o bando do lago mais uma noite. Diz que vem gente de longe ver os uapitis, e que o "
            "bando precisa estar lá.",
    "12.5B": "O guarda quer proteger o bando do lago mais uma noite, porque é tudo o que restou daquela história.",
    "12.6": "É o último jantar. O açougueiro pede três codornas e põe um prato a mais na mesa.",
    "12.6B": "É o último jantar. O açougueiro pede três codornas, com o cão em campo, e tira um prato da mesa.",
    "12.7": "É a caçada que os dois irmãos não terminaram em 1989: um uapiti macho no lago, com o rifle de Walter, sem "
            "luneta, a menos de oitenta metros.",
    "12.7B": "Earl não consegue voltar ao lago. Pede que a caçada que os irmãos não terminaram seja no caminho, perto "
             "da capela, com o rifle de Walter, sem luneta.",
    "12.8": "Earl pede uma última coisa: esperar o bando do lago no fim da tarde e olhar para ele pelo binóculo. Atirar "
            "ou não, ele diz, é com você.",
}

MOTIVOS_SEM_WALTER = {
    "12.5": "O guarda quer proteger o bando do lago mais uma noite. Diz que o pedido de Walter era só esse: que o bando "
            "passasse do inverno.",
    "12.6": "É o último jantar. O açougueiro pede três codornas e, por teimosia, põe um prato a mais na mesa.",
}

DESCOBERTAS = {
    "1.1": ["Earl prepara os coelhos do jeito antigo, com muito alho. Põe dois pratos na mesa, olha para a cadeira vazia "
            "e tira um. \"Ele temperava melhor\", é tudo o que diz."],
    "1.2": ["O guarda aprova o seu jeito de ler pegada com um aceno. Conta que Walter era o único caçador que ele deixava "
            "andar sozinho, porque lia rastro melhor do que ele. Fala isso e muda de assunto depressa."],
    "1.3": ["Pelo binóculo, o macho e a fêmea parecem saídos do desenho. O guarda conta que esse bando não é caçado de "
            "verdade desde 1989. Alguém pediu, e ele cumpriu. Não diz quem."],
    "1.4": ["O atirador paga a aposta resmungando. Antes de você sair, pergunta se Earl ainda guarda a foto de Walter "
            "com o rifle. Parece querer saber se ela ainda existe."],
    "1.5": ["Earl examina o veado em silêncio, passa a mão no pescoço do bicho e concorda com a cabeça. Pela primeira "
            "vez desde que você chegou, ele sorri. Depois manca até a gaveta trancada."],
    "2.1": ["O açougueiro pesa as lebres e abre um caderno de fiado de capa rasgada. A última linha no nome de Walter "
            "ainda está lá, em aberto. Ele fecha o caderno antes que você consiga ler a data."],
    "2.2": ["O adestrador gosta do jeito que você trata o cão. Conta que, na busca de 1989, o cão dele farejou Walter "
            "por dois dias seguidos. Quando você pergunta onde o rastro terminou, ele chama os cães e encerra a "
            "conversa."],
    "2.3": ["O pacote vai para o posto do guarda-florestal, levado pelo próprio açougueiro. Quando você comenta, ele diz "
            "que o guarda gosta de codorna desde moço. Os dois evitam se olhar quando se cruzam no vale."],
    "2.4": ["Enquanto corta a peça, o açougueiro fala sem parar: do preço do sal, do frio de 1989, de quanto tempo carne "
            "seca dura na mochila de um homem sozinho. Depois percebe o que disse e muda de assunto."],
    "2.5": ["Na cabana não há ninguém. Mas a trilha até a porta está limpa, e na viga há um gancho de pendurar carne "
            "mais novo que o resto da madeira."],
    "2.6": ["O urso tem uma marca antiga na pata. O açougueiro conta que, num inverno ruim, deixava sobras no depósito "
            "de propósito, \"para quem precisasse\". Depois fecha a porta devagar."],
    "3.1": ["O caminho existe, mas não leva à margem: sobe para a estrada. O guarda dobra o relatório, põe no bolso e diz "
            "que a neve daquele ano devia ter apagado tudo."],
    "3.2": ["Pelo rádio, Earl ri pela primeira vez em dias. Conta que o irmão chamava tão bem que uma vez um veado o "
            "seguiu até a caminhonete. \"Ele nunca atirou naquele\", diz."],
    "3.3": ["Entre as pedras, o atirador mostra latas velhas furadas de bala. Conta a aposta: quem errasse mais ficava "
            "com o rifle do outro. Diz que ganhou. Não diz o que fez com o rifle."],
    "3.4": ["Lá de cima, a estrada antiga passa a poucos metros da cabana velha. O guarda diz que ninguém procurou nada "
            "daquele lado em 1989. Depois pede que você esqueça que ele disse isso."],
    "3.5": ["Quando você devolve o arco, o adestrador mostra as iniciais gravadas na empunhadura: W. E. O arco era de "
            "Walter. Ele guardou desde 1989 e nunca teve coragem de entregar a Earl."],
    "3.6": ["Na margem, perto da cabana de pesca, uma tábua do chão está solta. Earl manca até a porta e não consegue "
            "entrar. Pede que você olhe por ele."],
    "4.1": ["O atirador diz que o rifle está na parede de um colega dele, no sul do estado. Chegou do Colorado há muitos "
            "anos, vendido por alguém que precisava de dinheiro."],
    "4.2": ["O guarda abre o arquivo de 1989 e passa o dedo pelas fichas. Para numa, lê, e fecha a gaveta depressa. Diz "
            "que procura direito depois, quando tiver tempo."],
    "4.2B": ["O guarda observou você trabalhar com o cão o tempo todo. No fim, diz que palavra se prova caçando, e abre o "
             "arquivo. Uma ficha de 1989 está faltando."],
    "4.3": ["O cão trabalha em silêncio, com comandos que você já ouviu no Colorado. A adestradora conta que o forasteiro "
            "chegou sem nada, só sabendo lidar com cães, e que foi ela quem lhe deu o primeiro trabalho."],
    "4.4": ["A receita é igual à do açougueiro do Colorado, até no tempero errado que ele sempre usa. O açougueiro do "
            "Texas diz que aprendeu com um homem do norte, que cozinhava calado."],
    "4.5": ["O atirador elogia o tiro e conta que quem o ensinou nunca mais atirou em nada vivo. \"Ensinava, mas não "
            "atirava\", diz, e muda de assunto."],
    "4.5B": ["No livro da torre, em 1989, há um nome riscado com força ao lado de um registro de chegada. Sobrou só a "
             "primeira letra: W."],
    "4.6": ["Você descreve o céu pelo telefone. Do outro lado, Earl fica um tempo calado. \"Ele dizia que eram três "
            "lados\", diz por fim. Os coiotes cantam de três lados."],
    "5.1": ["Perto da lavoura, a cerca foi cortada com alicate e depois amarrada de volta com cuidado. Quem corta não "
            "quer estragar. Quer abrir passagem."],
    "5.1B": ["Junto ao mirante há restos de milho e uma marmita velha. Ao lado, no chão, um laço de arame desfeito à mão. "
             "Quem alimenta o javali não quer que ele morra preso."],
    "5.2": ["No cabo do chamador há duas letras gravadas a faca: W. E. A adestradora diz que o homem nunca explicou o "
            "que elas significam."],
    "5.3": ["O cão acua girando pela esquerda, exatamente como os cães do adestrador do Colorado. Alguém treinou os dois "
            "do mesmo jeito."],
    "5.4": ["A casa não está tão vazia: há uma cama feita e um jornal do Colorado de poucos dias atrás. Ninguém da "
            "região assina jornal de lá."],
    "5.4B": ["Enquanto espera o lince, você vê a luz da casa vazia acender às nove em ponto. Ninguém entrou pela "
             "estrada."],
    "5.5": ["O fazendeiro fala de um empregado velho que conserta cerca de graça, trabalha calado e some quando alguém "
            "aparece com câmera. \"O melhor peão que já tive\", diz, \"e nunca deixou eu tirar uma foto dele.\""],
    "5.6": ["Depois do tiro, uma lanterna se acende perto da cerca. Alguém estava ali o tempo todo, agachado no escuro."],
    "6.1": ["Enquanto você marca os gansos, o guarda conta que Walter falou com ele nesta margem naquele inverno, depois "
            "do sumiço. Para no meio da frase e diz que está confundindo os anos."],
    "6.2": ["O adestrador conta que o rastro de 1989 não terminou no lago. O cão seguiu Walter até uma estrada e parou "
            "ali. \"Quem cai na água não anda até a estrada\", diz."],
    "6.3": ["O açougueiro confessa a metade prometida: naquele inverno, vendeu comida para um homem só durante três "
            "semanas, e entregava sempre no mesmo lugar. A outra metade, diz, não é dele para contar."],
    "6.3B": ["Ele paga sem conversa. Na saída, você ouve quando ele diz ao ajudante: \"quem conta segredo dos outros não "
             "ouve os meus\"."],
    "6.4": ["O atirador muda a versão: agora diz que Walter quis perder a aposta de propósito, para deixar o rifle com "
            "ele. Diz isso olhando para a água, sem a piada de sempre."],
    "6.5": ["No rádio, Earl conta que a raposa era o bicho preferido de Walter. O irmão dizia que raposa nunca foge à "
            "toa: foge quem tem toca para proteger. Depois Earl fica quieto até amanhecer."],
    "6.5B": ["Quando você volta, Earl está acordado na cozinha, com a foto do lago na mão. Diz só \"boa noite\" e apaga "
             "a luz antes de você entrar."],
    "6.6": ["Do ponto exato da foto, dá para ver o reflexo da cabana de pesca na água. A foto foi tirada de lá, de "
            "frente para Walter."],
    "7.1": ["O guarda admite: assinou o relatório da busca sem terminar a procura. Diz que teve um motivo e que ainda "
            "não pode contar qual."],
    "7.2": ["Na beira da estrada ainda está o marco de quilômetro que o cão farejou. O adestrador diz que o rastro "
            "acabava ali, como se Walter tivesse subido num carro."],
    "7.2B": ["O lugar está errado de propósito: não há estrada nenhuma por perto. Quando você volta para reclamar, o "
             "adestrador ri pela primeira vez e conta que o cão parou numa estrada, longe da água."],
    "7.3": ["Earl conta que Walter aprendeu o truque num dia e depois ensinou a ele, melhorado. \"Ele sempre fez tudo "
            "mais devagar e melhor do que eu\", diz."],
    "7.4": ["Dentro da cabana há lenha cortada e empilhada, com uma data a lápis na tábua: três semanas depois do "
            "sumiço. Alguém morou ali naquele inverno."],
    "7.5": ["Você segura a alavanca do jeito que aprendeu. O atirador fica pálido: \"Ele segurava igualzinho\". Conta que "
            "o rifle de Walter foi para o Texas em 1989, e não por causa de aposta nenhuma."],
    "7.5B": ["Você não desiste. O atirador respeita isso e solta a pista: o rifle de Walter foi para o Texas em 1989, e "
             "não por causa de aposta nenhuma."],
    "7.6": ["Dentro do túnel está a mochila de Walter, fechada com cuidado, com as alças amarradas. Earl reconhece o nó "
            "antes mesmo de abrir."],
    "8.1": ["Enquanto você marca os nilgais, o guarda comenta que um homem do Colorado chegou aqui no fim dos anos 80 e "
            "ficou. \"Ninguém pergunta o passado de quem trabalha direito\", diz."],
    "8.2": ["No rancho, quem recebe a carne é um empregado velho de chapéu, que agradece sem olhar nos seus olhos. Na "
            "parede do galpão há ferramentas de consertar cerca, todas bem cuidadas."],
    "8.3": ["Do alto da encosta se vê o rancho inteiro. O atirador aponta o galpão: \"É ali que ele mora. Fala pouco, "
            "mas sabe tudo de bicho\"."],
    "8.4": ["A adestradora diz que o homem não gosta de visita, mas gosta de quem trata bem os cães. Marca um dia para "
            "vocês caçarem juntos."],
    "8.5": ["O velho examina o nilgai, mede a entrada do tiro com dois dedos e acena com a cabeça. Diz, baixinho, uma "
            "frase que você já leu: \"se o bicho sofre, a temporada acaba ali\"."],
    "8.6": ["O velho caça devagar, com o cão sempre um passo à frente. Quando o faisão sobe, ele nem levanta a arma: "
            "deixa o tiro para você."],
    "9.1": ["No almoço, Will fala do Colorado como quem fala de um sonho antigo. Não diz o próprio nome verdadeiro, mas "
            "pergunta duas vezes se Earl ainda manca."],
    "9.1B": ["Pela janela, você vê Will escrever num caderno com a mesma capa do caderno de Earl. Ele escreve devagar, "
             "apaga e escreve de novo."],
    "9.2": ["Primeira prova vencida. O atirador tira o rifle da parede pela primeira vez em anos e limpa o pó com a "
            "manga."],
    "9.3": ["O atirador conta: o rifle foi vendido em 1989 por um atirador do Colorado, que chorou na hora de entregar. "
            "O dinheiro era para pagar a viagem de outra pessoa."],
    "9.3B": ["Ele só diz que quem vendeu o rifle chorou. Depois pendura a arma de volta e manda você voltar amanhã."],
    "9.4": ["Na ficha, o nome é Will. Mas a assinatura tem a mesma letra do caderno de Walter, e a data é de fevereiro "
            "de 1989."],
    "9.5": ["Você vence. O atirador ri e conta que Walter perdia de propósito essa prova, porque não gostava de atirar "
            "em bicho correndo."],
    "9.5B": ["Você vence a prova difícil. O atirador fica sério, entrega a chave do estojo e diz: \"Faça bom uso. E "
             "deixe o Will em paz\"."],
    "9.6": ["Will ouve o tiro de longe e chora em silêncio. Depois escreve num papel uma coisa que quer em troca do "
            "perdão que ainda não sabe se merece."],
    "9.6B": ["Quando você volta, a casa de Will está vazia. Na mesa, há uma página escrita e um pedido."],
    "10.1": ["No meio da subida, o guarda conta: em 1989 ele achou Walter vivo e, a pedido dele, assinou o relatório de "
             "afogamento. \"Prometi\", diz. \"Hoje começo a quebrar a promessa.\""],
    "10.2": ["Diante de Earl, o atirador admite que a aposta nunca existiu. Walter deu o rifle para pagar a viagem, e ele "
             "inventou a história para não ter de explicar nada."],
    "10.3": ["Com o urso fora do caminho, o adestrador prega a porta da cabana. Conta que foi o cão dele que achou Walter "
             "escondido lá dentro naquele inverno, e que ele levou o cão embora sem dizer nada a ninguém."],
    "10.4": ["Com um lobo a menos, o bando volta a beber na margem ao entardecer. O guarda conta os animais pelo "
             "binóculo, um por um, e respira aliviado."],
    "10.5": ["Do ponto de tiro, Earl olha o paredão do outro lado e fica em silêncio. Diz que, naquela tarde, daquele lado "
             "só caçava mais uma pessoa. Não termina a frase."],
    "10.6": [{"dec": 4,
              "A": "Você baixa a arma. O herdeiro levanta a cabeça, cheira o vento e vai embora sem pressa.",
              "B": "O herdeiro cai. O bando foge para o mato, e por um tempo o lago fica em silêncio."}],
    "11.1": ["As pegadas são grandes, de um puma velho que pisa leve. O guarda diz que Walter seguia esse mesmo rastro, "
             "anos antes de sumir."],
    "11.2": ["O cão para no mesmo ponto de 1989, de orelhas baixas. Mais à frente, numa pedra, há marcas de garra "
             "frescas. O Fantasma passa por ali todo dia."],
    "11.2B": ["Sem o cão, vocês demoram mais, mas acham pegadas novas e um tufo de pelo preso no arame. O Fantasma "
              "passou há pouco."],
    "11.3": ["Enquanto vocês esperam, o guarda conta que sempre soube onde Walter estava: no Texas, com outro nome. "
             "Mandava notícias de Earl para ele todo ano, sem assinar."],
    "11.3B": ["No fim, o guarda solta a frase que estava segurando: sabe onde Walter está desde 1989. Diz isso como "
              "quem entrega um peso, sem olhar para você."],
    "11.4": ["O Fantasma tem idade, peso e um território de sete lugares. É um puma velho defendendo o que é seu. Earl "
             "anota tudo no caderno, na letra dele, ao lado do desenho do irmão."],
    "11.5": ["O puma vem ao chamado e para, olhando direto para você. O atirador sussurra que Walter também era assim: "
             "só vinha se fosse chamado do jeito certo."],
    "11.5B": ["Você chega perto sem truque, e o puma deixa. O atirador diz que isso é raro, e que talvez você tenha "
              "aprendido alguma coisa no caminho."],
    "11.6": ["Na toca, o puma não foge. Pelo rádio, você lê para Earl a frase do caderno sobre fugir. Ele demora a "
             "responder e, quando responde, a voz está diferente."],
    "11.7": ["O Fantasma cai no mesmo lugar onde Walter o desenhou. Earl pede o rifle, limpa e guarda no estojo. "
             "\"Agora só falta a gente\", diz."],
    "11.7B": ["O Fantasma cai na água, do jeito que Walter desenhou. Pelo rádio, Earl fica um bom tempo em silêncio."],
    "12.1": ["Enquanto corta o bisão, o açougueiro conta que deu comida a Walter naquele inverno sem nunca cobrar. \"A "
             "conta de 1989 era minha com ele\", diz. \"Hoje eu pago com este jantar.\""],
    "12.2": ["O cão novo busca o ganso sem errar. O adestrador diz o nome dele em voz alta pela primeira vez: é o nome "
             "do cão que achou Walter em 1989."],
    "12.2B": ["Você não responde, e ele entende. \"Cada um carrega a sua página\", diz, e olha para o céu até o último "
              "ganso sumir."],
    "12.3": ["Depois do abate, o guarda tira o distintivo do peito e deixa em cima do caderno de Earl. Diz que um homem "
             "que assina mentira não devia usar aquilo."],
    "12.3B": ["No fim, ele só aperta a sua mão com força. O segredo agora é dos dois, e nenhum de vocês fala nisso."],
    "12.4": ["O cão leva vocês até o veado sem perder o rastro uma vez. O adestrador ri, coisa rara, e diz que agora "
             "pode aposentar a lembrança de 1989."],
    "12.5": ["Com o lobo fora do caminho, o bando passa a noite em paz. De madrugada, uma caminhonete velha estaciona na "
             "estrada do lago e apaga os faróis."],
    "12.5B": ["O bando passa a noite em paz. O guarda fica na margem até o sol nascer, olhando a água, como Walter "
              "fazia."],
    "12.6": ["Na hora do jantar, alguém bate à porta. Earl demora a levantar."],
    "12.6B": ["No jantar, Earl repara no prato que falta e não pergunta nada. Conta histórias do irmão até tarde, todas "
              "no passado."],
    "12.7": ["O tiro ecoa no lago. Earl solta o ar devagar, como quem segurou a respiração por mais de trinta anos."],
    "12.7B": ["Earl ouve o tiro da varanda da capela. Diz que é o bastante, e que o lago fica para quem ainda acredita "
              "nele."],
}

DESCOBERTAS_SEM_WALTER = {
    "12.5": ["O bando passa a noite em paz. Ninguém aparece na estrada do lago. O guarda diz que o pedido era só esse, e "
             "que já basta."],
    "12.6": ["O prato a mais fica vazio a noite inteira. Ninguém tira ele da mesa."],
}

# Tela "Como funciona" (capa, antes do botão Iniciar história). Sem nada da história.
COMO_FUNCIONA = [
    ("A história", "Doze capítulos, entre o Colorado e o Texas. Cada capítulo abre com uma tela que conta onde você está "
                   "e o que está em jogo, e fecha com o que aconteceu e uma página do caderno."),
    ("As missões", "Uma de cada vez: a próxima só abre quando você termina a atual. Cada missão é pedida por alguém da "
                   "história e tem um motivo. Ao cumprir, você descobre alguma coisa nova."),
    ("Medalhas", "Cumprir dá bronze. Cada missão tem dois extras: um deles dá prata, os dois dão ouro."),
    ("Caça livre", "Durante a missão você pode caçar outras espécies à vontade. Elas contam no seu histórico, mas a "
                   "missão só termina com o objetivo dela."),
    ("Decisões", "Em alguns momentos você escolhe. A escolha muda missões, conversas e o final. Não tem volta naquela "
                 "jornada. São quatro finais."),
    ("O mapa", "Com a história em andamento, os filtros do mapa (animais, bandos, manejo e Espreita) ficam desligados. "
               "O círculo da missão é só uma dica. Ligar a ajuda é permitido, mas a medalha daquela missão vai no "
               "máximo até a prata."),
    ("Kit e roupa", "O cartão da missão diz a arma, a munição, o chamador ou a roupa que ela pede. Os botões montam a "
                    "mochila e vestem a roupa; o que faltar é comprado na loja do jogo. Se faltar dinheiro, o Earl "
                    "adianta e desconta das próximas missões."),
    ("Seu save", "A história é jogada no seu save de sempre, com tudo o que você já tem. Ao começar, o app guarda uma "
                 "cópia de segurança. Para voltar a ela: Ajustes › História, no PC e com o jogo fechado."),
    ("Pausar e recomeçar", "Dá para pausar a qualquer hora (os filtros do mapa voltam) e retomar depois. Recomeçar "
                           "guarda os finais vistos, os troféus e os especiais."),
]
