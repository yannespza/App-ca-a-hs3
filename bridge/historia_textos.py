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
        "De manhã cedo, o adestrador aparece na porta. Diz que o rastro de 1989 não terminou onde o relatório diz."],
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
