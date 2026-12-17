"""17/12 (usuário: modo história "A Linhagem"): o roteiro. Por enquanto só o capítulo 1.

ATENÇÃO: este arquivo conta a história. O dono do app pediu para NÃO ver o que vem pela frente: não cite o conteúdo
daqui em conversa, popup "O que mudou" ou documentação aberta. Os capítulos entram um a um.

Lugares e círculos saíram das áreas de animais do mapa (zonas_<nivel>.json), que são as mesmas em todo save
(conferido em 17/12 em dois saves: 1.766 de 1.766 iguais no Colorado). O círculo é só uma dica: o centro do
bando da espécie mais perto do lugar, deslocado, com raio de 1,2 km (caça grande e média) ou 800 m (pequena e aves).
"""
CO = "Colorado_BlockOut"
TOTAL_MISSOES = 74
# missões por capítulo (o nome só aparece quando o capítulo abre)
TAMANHOS = [5, 6, 6, 6, 6, 6, 6, 6, 6, 6, 7, 8]
TITULO = "A Linhagem"
CAPA = "Dois irmãos. Um caderno com páginas arrancadas. Cinco pessoas que contam o mesmo inverno de jeitos diferentes."

AGENTES = {
    "earl": {"nome": "Earl", "vendedor": "NPC.Vendor.Ranger", "icone": None,
             "frases": ["Ainda mede você com os olhos.", "Já lhe passa o café sem perguntar.", "Fala de Walter sem baixar a voz."]},
    "guarda": {"nome": "Guarda-florestal", "vendedor": "NPC.Vendor.Ranger", "icone": "NPC.Vendor.Ranger",
               "frases": ["Responde o que perguntam. Só isso.", "Já mostra o mapa dele antes de você pedir.", "Deixa você andar sozinho."]},
    "acougueiro": {"nome": "Açougueiro", "vendedor": "NPC.Vendor.Butcher", "icone": "NPC.Vendor.Butcher",
                   "frases": ["Fala muito e não diz nada.", "Já separa um pedaço de carne para você.", "Fica calado perto de você. É elogio."]},
    "atirador": {"nome": "Atirador", "vendedor": "NPC.Vendor.SportsShooter", "icone": "NPC.Vendor.SportsShooter",
                 "frases": ["Acha que foi sorte.", "Parou de apostar contra você.", "Empresta o rifle dele. Não empresta a ninguém."]},
    "adestrador": {"nome": "Adestrador", "vendedor": "NPC.Vendor.DogHandler", "icone": "NPC.Vendor.DogHandler",
                   "frases": ["Olha mais para o cão do que para você.", "Deixou você segurar a guia.", "O cão já atende quando você chama."]},
}

CAPITULOS = {
    1: {"nome": "O caderno", "nivel": CO, "reserva": "Colorado",
        "abertura": "Earl caçava com o irmão, Walter. Num inverno, Walter não voltou. Sobrou um caderno, e Earl só o entrega a quem merecer.",
        "pagina": {"titulo": "Página 1",
                   "texto": ["Regra do primeiro tiro.",
                             "Quem caça comigo começa pelo veado, comendo, sem pressa. Um tiro só.",
                             "Se o bicho sofre, a temporada acaba ali e a gente volta para casa.",
                             "Earl acha exagero. Um dia ele entende por que isto está na primeira página.",
                             "W."]},
        "fecho": "Earl põe o caderno na mesa e empurra na sua direção. Faltam páginas. Dá para ver onde foram arrancadas."},
}

# extras (prata com um, ouro com os dois): chave → texto do cartão
EXTRAS = {
    "sem_alerta": "Sem ser percebido",
    "dist_30": "A 30 m ou mais",
    "sem_abate": "Sem abater nada durante a missão",
    "mesmo_dia": "No mesmo dia do jogo em que começou",
    "cao": "Com cão em campo",
    "vital": "No pulmão ou no coração",
}

MISSOES = [
    {"id": "1.1", "cap": 1, "n": 1, "agente": "earl", "titulo": "A cadeira vazia", "tipo": "abate", "meta": 2,
     "especie": "Animals.Types.Rabbit.CottonTail.Colorado", "grupo": "coelho", "nivel": CO,
     "lugar": "Sede de caça", "circulo": {"x": -236600, "y": -269700, "raio_m": 800},
     "fala": "Dois coelhos. Um tiro em cada. Era o jantar da primeira noite.",
     "motivo": "Era o jantar que os irmãos faziam na primeira noite de toda temporada. Earl não fez mais desde que Walter sumiu.",
     "objetivo": "Abata 2 coelhos-de-cauda-de-algodão com rifle .22, um tiro em cada",
     "cond": {"um_tiro": True}, "calibre": "Inventory.Ammo.Bullet.22.LR", "arma_txt": "Rifle .22",
     "extras": ["sem_alerta", "dist_30"], "creditos": 600},
    {"id": "1.2", "cap": 1, "n": 2, "agente": "guarda", "titulo": "Ler o chão", "tipo": "rastro", "meta": 5,
     "especie": "Animals.Types.Deer.WhiteTail.Colorado", "grupo": "cervo", "nivel": CO,
     "lugar": "Sede de caça", "circulo": {"x": -239100, "y": -296700, "raio_m": 1200},
     "fala": "Antes de atirar, aprenda a ler. Cinco pegadas de veado-de-cauda-branca. A arma fica no ombro.",
     "motivo": "O guarda não confia em quem atira antes de olhar. Walter era o único que ele deixava andar sozinho.",
     "objetivo": "Examine 5 pegadas de veado-de-cauda-branca, sem atirar nele",
     "cond": {}, "calibre": None, "arma_txt": None,
     "extras": ["sem_abate", "mesmo_dia"], "creditos": 450},
    {"id": "1.3", "cap": 1, "n": 3, "agente": "guarda", "titulo": "Só olhar", "tipo": "marcar", "meta": 2,
     "especie": "Animals.Types.Elk", "grupo": "alce", "nivel": CO,
     "lugar": "Guarda-florestal", "circulo": {"x": -74500, "y": -37000, "raio_m": 1200},
     "fala": "Um macho e uma fêmea de uapiti, no binóculo. Só olhar. O bando não precisa saber que você existe.",
     "motivo": "É o bando que aparece desenhado na capa do caderno.",
     "objetivo": "Marque no binóculo 1 macho e 1 fêmea de uapiti, sem atirar neles",
     "cond": {"casal": True}, "calibre": None, "arma_txt": None,
     "extras": ["sem_abate", "mesmo_dia"], "creditos": 500},
    {"id": "1.4", "cap": 1, "n": 4, "agente": "atirador", "titulo": "Mão firme", "tipo": "abate", "meta": 2,
     "especie": "Animals.Types.Bird.Dove.Mourning", "grupo": "pomba", "nivel": CO,
     "lugar": "Guarda-florestal", "circulo": {"x": -16400, "y": -135100, "raio_m": 800},
     "fala": "Duas pombas, no voo. Parada, até o Earl acerta.",
     "motivo": "O atirador aposta que o novato erra. Diz que Walter também errava, e ri sozinho.",
     "objetivo": "Abata 2 pombas-choronas em voo, com espingarda calibre 20",
     "cond": {"em_movimento": True}, "calibre": "Inventory.Ammo.Shell.20G", "arma_txt": "Espingarda calibre 20",
     "extras": ["cao", "mesmo_dia"], "creditos": 900},
    {"id": "1.5", "cap": 1, "n": 5, "agente": "earl", "titulo": "O que sobrou dele", "tipo": "abate", "meta": 1,
     "especie": "Animals.Types.Deer.WhiteTail.Colorado", "grupo": "cervo", "nivel": CO,
     "lugar": "Atirador Esportivo", "circulo": {"x": -208300, "y": -362900, "raio_m": 1200},
     "fala": "Um veado-de-cauda-branca, comendo, com um tiro só. Traga isso e eu lhe entrego o caderno.",
     "motivo": "Earl só entrega o caderno a quem traz o primeiro veado sem sofrimento. É a regra que Walter escreveu na página 1.",
     "objetivo": "Abata 1 veado-de-cauda-branca numa área de alimentação, com .243 e um tiro só",
     "cond": {"um_tiro": True, "zona_tipo": "Eating"}, "calibre": "Inventory.Ammo.Bullet.243.Win", "arma_txt": "Rifle de ferrolho .243",
     "extras": ["sem_alerta", "vital"], "creditos": 1200},
]
