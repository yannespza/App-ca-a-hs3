"""Censo da reserva lido do save do jogo (só leitura, fora do jogo: nada roda dentro do jogo).

O jogo guarda a população inteira de cada reserva no save (saveslot_N.sav, em %LOCALAPPDATA%\\HS3\\Saved\\SaveGames):
- o save é um pacote do Unreal comprimido em blocos zlib;
- dentro dele, EcoSimSaveSlotChunk -> PerLevelData[] -> (LevelName, EcoSimData), um bloco binário por reserva;
- no bloco: a tabela de espécies (registros 0x41) e um registro 0x43 por animal vivo:
  id, espécie, sexo, idade (dias), potencial genético, mãe, pai e o bando a que pertence;
- AnimalsCosmeticsSaveSlotChunk completa com qualidade do chifre e se é lendário (por id).

O jogo grava o save sozinho (ao dormir, trocar de dia, sair…); o app relê quando o arquivo muda.
"""
import glob
import os
import re
import struct
import time
import zlib

import tiros_save

TAG = b"\xc1\x83\x2a\x9e"

# nome da espécie no EcoSim -> tag do jogo
ESPECIES = {
    "Nilgai": "Animals.Types.Antelope.Nilgai", "ScimitarOryx": "Animals.Types.Antelope.ScimitarOryx",
    "BlackBear": "Animals.Types.Bear.Black", "Chukar": "Animals.Types.Bird.Chukar",
    "SandhillCrane": "Animals.Types.Bird.Crane.Sandhill", "MourningDove": "Animals.Types.Bird.Dove.Mourning",
    "Bufflehead": "Animals.Types.Bird.Duck.Bufflehead", "BlackDuck": "Animals.Types.Bird.Duck.Black",
    "NorthernPintail": "Animals.Types.Bird.Duck.NorthernPintail", "CanadaGoose": "Animals.Types.Bird.Goose.Canada",
    "MontezumaQuail": "Animals.Types.Bird.MontezumaQuail", "Pheasant": "Animals.Types.Bird.Pheasant",
    "Quail": "Animals.Types.Bird.Quail", "GreenWingedTeal": "Animals.Types.Bird.Teal.GreenWinged",
    "RioGrandeTurkey": "Animals.Types.Bird.Turkey.RioGrande", "GreatPlainsBison": "Animals.Types.Bison.American.Plains",
    "TexasPlainsCoyote": "Animals.Types.Canine.Coyote.Plains", "DesertMuleDeer": "Animals.Types.Deer.DesertMule",
    "MountainMuleDeer": "Animals.Types.Deer.MountainMule", "HubWhiteTailDeer": "Animals.Types.Deer.WhiteTail.Hub",
    "ColoradoWhiteTailDeer": "Animals.Types.Deer.WhiteTail.Colorado", "TexasWhiteTailDeer": "Animals.Types.Deer.WhiteTail.Texas",
    "Elk": "Animals.Types.Elk", "ColoradoBobcat": "Animals.Types.Feline.Bobcat.Colorado",
    "TexasBobcat": "Animals.Types.Feline.Bobcat.Texas", "Cougar": "Animals.Types.Feline.Cougar",
    "RedFox": "Animals.Types.Fox.Red", "MountainGoat": "Animals.Types.Goat.Mountain",
    "JackRabbit": "Animals.Types.Hare.JackRabbit", "CollaredPeccary": "Animals.Types.Peccary.Collared",
    "FeralPig": "Animals.Types.Pig.Feral", "PrairieDog": "Animals.Types.PrairieDog.BlackTail",
    "American Pronghorn": "Animals.Types.Pronghorn.American",
    "ColoradoCottonTailRabbit": "Animals.Types.Rabbit.CottonTail.Colorado",
    "TexasCottonTailRabbit": "Animals.Types.Rabbit.CottonTail.Texas", "Aoudad": "Animals.Types.Sheep.Aoudad",
    "ColoradoBighornSheep": "Animals.Types.Sheep.Bighorn.Colorado", "TexasBighornSheep": "Animals.Types.Sheep.Bighorn.Texas",
    "GrayWolf": "Animals.Types.Wolf.Gray",
}


def achar_save(slot=None):
    """O arquivo do save em uso: o do slot que o mod informou (ex.: saveslot_1); sem slot, o mais recente."""
    base = os.path.join(os.environ.get("LOCALAPPDATA") or "", "HS3", "Saved", "SaveGames")
    arqs = [a for a in glob.glob(os.path.join(base, "*", "saveslot_*.sav"))
            if re.search(r"saveslot_\d+\.sav$", a, re.I)]
    if slot:
        mesmo = [a for a in arqs if os.path.splitext(os.path.basename(a))[0].lower() == str(slot).lower()]
        if mesmo:
            return max(mesmo, key=os.path.getmtime)
    return max(arqs, key=os.path.getmtime) if arqs else None


_CRIACAO = {}


def criacao(caminho):
    """Data em que o save foi criado (NSGSaveSlot.CreationDate, ex.: 2026.10.31-09.14.49): identifica o jogo.
    Um jogo novo tem outra data; uma cópia da pasta do save guarda a data original. Lê só o começo do arquivo."""
    try:
        mt = os.path.getmtime(caminho)
    except OSError:
        return None
    if _CRIACAO.get(caminho, (None,))[0] == mt:
        return _CRIACAO[caminho][1]
    # 26/12 (aviso do jogo "Nem todos os dados foram salvos" ao entrar): não abre o arquivo enquanto o jogo grava, que
    # pode ser duas vezes seguidas; a data de criação não muda de uma gravação para a outra
    if caminho in _CRIACAO and _CRIACAO[caminho][1] and 0 <= time.time() - mt < 5:
        return _CRIACAO[caminho][1]
    data = None
    try:
        with open(caminho, "rb") as f:
            d = f.read()
        p = d.find(TAG)
        # o 1º bloco já tem o cabeçalho do save; se não achar, junta tudo (raro)
        for parte in (_primeiro_bloco(d, p), None):
            raw = parte if parte is not None else descomprimir(d)
            m = re.search(rb"CreationDate\x00.{0,48}?(\d{4}\.\d{2}\.\d{2}-\d{2}\.\d{2}\.\d{2})", raw, re.S)
            if m:
                data = m.group(1).decode("ascii")
                break
    except Exception:
        data = None
    _CRIACAO[caminho] = (mt, data)
    return data


def _primeiro_bloco(d, p):
    try:
        novo = d[p + 4:p + 8] == b"\x22\x22\x22\x22"
        q = p + 16 + (1 if novo else 0) + 16
        c, _u = struct.unpack_from("<QQ", d, q)
        # pula a tabela de tamanhos: acha o início do zlib (0x78) logo depois
        inicio = d.find(b"\x78", q + 16)
        return zlib.decompressobj().decompress(d[inicio:inicio + c])
    except Exception:
        return b""


def descomprimir(d):
    """Junta os blocos zlib do pacote (formato do Unreal: tag, tamanho do bloco, compressor, tamanhos, blocos)."""
    p = d.find(TAG)
    out = bytearray()
    while p != -1 and p + 8 <= len(d) and d[p:p + 4] == TAG:
        novo = d[p + 4:p + 8] == b"\x22\x22\x22\x22"   # UE5: tem o byte do compressor
        p += 16                       # tag (8) + tamanho do bloco (8)
        if novo:
            p += 1
        _csz, usz = struct.unpack_from("<QQ", d, p)
        p += 16
        tot, tams = 0, []
        while tot < usz:
            c, u = struct.unpack_from("<QQ", d, p)
            p += 16
            tams.append(c)
            tot += u
        for c in tams:
            out += zlib.decompress(d[p:p + c])
            p += c
    return bytes(out)


def _blocos_ecosim(raw):
    """[(reserva, bloco)] de cada EcoSimData."""
    saida = []
    for m in re.finditer(rb"EcoSimData\x00", raw):
        i = m.start()
        lv = raw.rfind(b"/Maps/", max(0, i - 300), i)
        if lv < 0:
            continue
        fim = raw.index(b"\x00", lv)
        reserva = raw[lv:fim].decode("latin1").rsplit(".", 1)[-1]
        j = raw.find(b"ByteProperty\x00", i, i + 80)
        if j < 0:
            continue
        j += 13 + 4                         # sem parâmetros de tipo
        n, = struct.unpack_from("<I", raw, j + 5)   # tamanho (4) + flags (1) + quantidade (4)
        saida.append((reserva, raw[j + 9:j + 9 + n]))
    return saida


def ano_do_bloco(b):
    """08/12 (usuário: "a espreita dizia jovem e era adulto"): a idade que o save guarda por animal é só a parte em
    "anos inteiros"; ela ganha 365 de uma vez em cada virada de ano dos bichos (um ano deles = 3 dias do jogo). O ponto
    do ano em que o jogo está fica no cabeçalho do EcoSim: início do ano (byte 28), fim (36) e o agora do jogo (60),
    em milissegundos. Idade real = idade salva + 365 × (agora − início) / (fim − início). Conferido com abates e
    marcações do usuário: diferença de menos de 1 dia (06/12: 172,4 no save + 14,2 = 186,6; o jogo mostrou 186).
    Devolve {"extra": dias a somar, "ini", "fim", "agora"} ou None se o cabeçalho não tiver esse desenho."""
    if len(b) < 68 or b[:2] != b"\x40\x0a":
        return None
    ini, fim = struct.unpack_from("<qq", b, 28)
    agora, = struct.unpack_from("<q", b, 60)
    dia = 86_400_000
    if not (0 < fim - ini <= 60 * dia) or not (ini - dia <= agora <= fim + dia) or not (10**11 < ini < 10**13):
        return None
    fr = min(1.0, max(0.0, (agora - ini) / (fim - ini)))
    return {"extra": round(365 * fr), "ini": ini, "fim": fim, "agora": agora}


def _ler_bloco(b):
    ini = b.find(b"\x41\x02\x28\x00Hunter\x00")
    if ini < 0:
        return None
    p, especies = ini, []
    while b[p:p + 4] == b"\x41\x02\x28\x00":
        especies.append(b[p + 4:p + 36].split(b"\0")[0].decode("latin1"))
        p += 40
    animais, bandos = [], {}
    while p + 4 <= len(b):
        t, tam = b[p], b[p + 2] | b[p + 3] << 8
        if t < 0x40 or tam < 4 or p + tam > len(b):
            break
        x = b[p + 4:p + tam]
        if t == 0x43 and len(x) >= 51:
            sp = struct.unpack_from("<I", x, 4)[0]
            nome = especies[sp] if sp < len(especies) else "?"
            # 16/12: 1º = a mãe (real: sempre fêmea do bando, mais velha); 2º = o LÍDER do bando quando o bicho nasceu,
            # que o jogo usa como "pai" sem conferir o sexo (só vale como pai se for macho: marcos._pai_valido)
            mae, pai = struct.unpack_from("<ii", x, 21)
            animais.append({
                "id": struct.unpack_from("<I", x, 0)[0], "eco": nome, "especie": ESPECIES.get(nome, nome),
                "sexo": x[8], "idade_dias": struct.unpack_from("<I", x, 9)[0],
                "potencial": round(struct.unpack_from("<f", x, 17)[0], 4),
                # 08/12: idade máxima do bicho, em dias: ao chegar nela ele morre de velho (dos 192 que sumiram entre
                # dois saves sem serem abatidos, quase todos tinham menos vida restante que os dias que passaram)
                "vida_max": round(struct.unpack_from("<f", x, 13)[0]),
                "pai": pai if pai >= 0 else None, "mae": mae if mae >= 0 else None,
                "bando": struct.unpack_from("<i", x, 29)[0],
                # 08/12 07h40: inteiro do byte 47 = número da ZONA em que o jogo pôs o bicho naquele save (-1: nenhuma).
                # É uma numeração do jogo (blocos por espécie, ~7 por bando), sem as coordenadas: o app aprende qual
                # zona é cada número (censo_app.aprender_zonas_save). Ver descobertas técnicas.
                "zona_idx": (lambda v: v if v >= 0 else None)(struct.unpack_from("<i", x, 47)[0])})
        elif t == 0x42 and len(x) >= 12:
            idx, sp = struct.unpack_from("<II", x, 4)
            bandos[idx] = especies[sp] if sp < len(especies) else "?"
        p += tam
    # Sanidade: se uma atualização do jogo mudar o formato, os campos viram lixo. Melhor não mostrar nada
    # do que mostrar censo errado.
    if animais:
        ruins = sum(1 for a in animais if a["eco"] == "?" or a["sexo"] > 1
                    or not (0 <= a["idade_dias"] < 100000) or not (0 <= a["potencial"] <= 2))
        if ruins > len(animais) * 0.2:
            return "formato"
    return animais, bandos


_CID = re.compile(rb"CreatureId\x00")


def _cosmeticos(raw):
    """{reserva: {id: {"chifre": q, "lendario": bool, "pelo": saturação da cor}}} do AnimalsCosmeticsSaveSlotChunk."""
    c0 = raw.find(b"AnimalsCosmeticsSaveSlotChunk")
    if c0 < 0:
        return {}
    # nomes dos mundos: procura o literal "\x00\x05\x00\x00\x00Data\x00" e volta até o começo do nome
    # (sem regex com retrocesso e sem copiar o arquivo: era ~1 s, agora ~0,1 s)
    mundos, marca, k = [], b"\x00\x05\x00\x00\x00Data\x00", c0
    limite = min(len(raw), c0 + 40_000_000)
    while True:
        k = raw.find(marca, k, limite)
        if k < 0:
            break
        s = k
        while s > c0 and (48 <= raw[s - 1] <= 57 or 65 <= raw[s - 1] <= 90 or 97 <= raw[s - 1] <= 122 or raw[s - 1] == 95):
            s -= 1
        nome = raw[s:k].decode("latin1")
        if nome and nome != "None":
            mundos.append((s, nome))
        k += len(marca)
    if not mundos:
        return {}
    fim_total = raw.find(b"SaveSlotChunk\x00", mundos[-1][0] + 100)
    fim_total = len(raw) if fim_total < 0 else fim_total
    saida = {}
    for k, (ini, nome) in enumerate(mundos):
        fim = mundos[k + 1][0] if k + 1 < len(mundos) else fim_total
        dd = saida.setdefault(nome, {})
        for m in _CID.finditer(raw, ini, fim):
            i = m.start()          # com pos/endpos, start() já é a posição no arquivo todo
            j = raw.find(b"IntProperty\x00", i, i + 40)
            if j < 0:
                continue
            cid, = struct.unpack_from("<i", raw, j + 12 + 9)
            seg = raw[i:i + 900]
            h = seg.find(b"HeadgearQuality\x00")
            q = None
            if h >= 0:
                f = seg.find(b"FloatProperty\x00", h)
                if f >= 0:
                    q = round(struct.unpack_from("<f", seg, f + 14 + 9)[0], 3)
            lend = seg.find(b"ELegendaryType::")
            ln = seg[lend + 16:lend + 40].split(b"\0")[0].decode("latin1") if lend >= 0 else "None"
            dd[cid] = {"chifre": q, "lendario": ln not in ("None", "")}
            # 13/12 (lista dos animais, item 8): o tom do pelo (sorteado no nascimento, não segue a genética nem a
            # idade; medido nos abates do save). "BC Saturation" ~0,75 a 1,3 = mais apagado a mais vivo.
            b = seg.find(b"BC Saturation\x00")
            if b >= 0:
                f = seg.find(b"FloatProperty\x00", b)
                if 0 <= f < b + 60:
                    dd[cid]["pelo"] = round(struct.unpack_from("<f", seg, f + 14 + 9)[0], 3)
    return saida


SUSPEITOS = []   # reservas cujo censo veio num formato estranho (provável atualização do jogo)

# 08/12 (sonda no save, por fora do jogo): AnimalBaggingSaveData.PastBagsPerLevel guarda TODOS os abates recolhidos da
# carreira com o que o jogo sabe de cada um: espécie, sexo, classe de idade, idade em dias, peso em gramas, genética
# e potencial. O usuário tinha 404 ali e só 117 com peso no registro do app (os de antes de o mod ler o peso).
FAIXA_SAVE = {"Yearling": 1, "EarlyAdulthood": 2, "MiddleAdulthood": 3, "LateAdulthood": 4, "Elderly": 5}
ABATES_SAVE = []   # o último save lido: [{"id", "especie", "sexo", "faixa_idade", "idade_dias", "peso_kg", "genetica", "potencial", "area"}]
EMPALHADOS_SAVE = set()
TIROS_SAVE = {}    # 13/12: {id do animal: tiros, galhada e pelo do abate} (tiros_save.ler), do último save lido
TAXIDERMIA_SAVE = {}       # 08/12 22h08: {espécie: quantos você mandou empalhar} (o botão Taxidermia na tela do abate)   # 08/12: ids dos abates que estão num estande da Sala de troféus (último save lido)


def _valor_int(seg, nome):
    h = seg.find(nome + b"\x00")
    f = seg.find(b"IntProperty\x00", h, h + 60) if h >= 0 else -1
    return struct.unpack_from("<i", seg, f + 12 + 9)[0] if f >= 0 else None


def _valor_float(seg, nome):
    h = seg.find(nome + b"\x00")
    f = seg.find(b"FloatProperty\x00", h, h + 60) if h >= 0 else -1
    return struct.unpack_from("<f", seg, f + 14 + 9)[0] if f >= 0 else None


def _valor_byte(seg, nome):
    h = seg.find(nome + b"\x00")
    f = seg.find(b"ByteProperty\x00", h, h + 60) if h >= 0 else -1
    return seg[f + 13 + 9] if f >= 0 else None


def _valor_bool(seg, nome):
    """No save do UE5 o verdadeiro/falso fica no byte de marcas da propriedade (0x10 = verdadeiro)."""
    h = seg.find(nome + b"\x00")
    f = seg.find(b"BoolProperty\x00", h, h + 60) if h >= 0 else -1
    return bool(seg[f + 13 + 8]) if f >= 0 else None


# ------------------------------------------------------------------ 08/12: ferimento (sangramento) e pontuação
# Cada tiro guarda, por órgão atingido, o dano e o SANGRAMENTO (BloodDamage, 0–255). Medido nos 404 abates do usuário
# (soma do sangramento de todos os órgãos e tiros do bicho):
#   - soma ≥ 250 (ou órgão com morte na hora): cai em até 16 s do jogo (4 s reais);
#   - 100 ≤ soma < 250: sangra até morrer em ~(262 − soma) s do jogo: de 25 s (soma 237) a 2 min e meio (soma 107);
#   - soma < 100: NÃO morre do ferimento. A menor soma que matou foi 107; a maior entre os 9 feridos vivos, 73.
SANGUE_MORRE = 100
SANGUE_CAI = 250
_RE_ORGAO = re.compile(rb"OrganLocation\x00.{4}StructProperty\x00.{0,90}?TagName\x00.{4}NameProperty\x00.{9}.{4}"
                       rb"(Animals\.Organs\.[A-Za-z.]+)\x00.{0,16}?Damage\x00", re.S)
_RE_PONTO = re.compile(rb"TagName\x00.{4}NameProperty\x00.{9}.{4}(Animals\.Scoring\.[A-Za-z.]+)\x00", re.S)
FERIDOS_SAVE = {}   # o último save lido: {nome do mapa: {id: {"tiros", "sangue", "na_hora", "orgaos": [[órgão, sangue]]}}}


def _orgaos(seg):
    """[(órgão, sangramento, morte na hora)] de um trecho do save (um bicho com todos os tiros dele)."""
    out = []
    for m in _RE_ORGAO.finditer(seg):
        o = seg[m.end():m.end() + 700]
        out.append((m.group(1).decode("latin1"), _valor_byte(o, b"BloodDamage") or 0, bool(_valor_bool(o, b"bInstantDeath"))))
    return out


def segundos_ate_morrer(sangue, na_hora=False):
    """Segundos REAIS até o bicho morrer do ferimento (o relógio do jogo anda 4 vezes mais rápido), ou None se ele
    não morre disso. Ver SANGUE_MORRE."""
    if na_hora:
        return 0
    if sangue is None or sangue < SANGUE_MORRE:
        return None
    return 4 if sangue >= SANGUE_CAI else round(max(16, 262 - sangue) / 4)


def feridos_do_save(raw):
    """CreatureShotSaveChunk: os bichos que levaram tiro e ainda não foram recolhidos (vivos ou carcaças), por mapa."""
    a = raw.find(b"CreatureShotSaveChunk")
    if a < 0:
        return {}
    b = raw.find(b"SaveSlotChunk\x00", a + 60)
    seg = raw[a:(len(raw) if b < 0 else b)]
    mapas = [(m.start(), m.group(1).decode("latin1").rsplit("/", 1)[-1])
             for m in re.finditer(rb"PrimaryAssetName\x00.{0,30}?(/HS3DefaultMaps/[A-Za-z0-9_/]+)", seg, re.S)]
    ini = [m.start() for m in re.finditer(rb"CreatureId\x00.{4}IntProperty\x00", seg, re.S)]
    out = {}
    for k, i in enumerate(ini):
        t = seg[i:(ini[k + 1] if k + 1 < len(ini) else len(seg))]
        mapa = next((n for p, n in reversed(mapas) if p < i), None)
        og = _orgaos(t)
        id_ = _valor_int(t, b"CreatureId")
        if id_ is None or not mapa:
            continue
        por = {}
        for nome, sg, _ in og:
            por[nome] = por.get(nome, 0) + sg
        out.setdefault(mapa, {})[id_] = {"tiros": len(re.findall(rb"UniqueShotIdentifier\x00", t)),
                                         "sangue": sum(o[1] for o in og), "na_hora": any(o[2] for o in og),
                                         "orgaos": [[n, v] for n, v in por.items()]}
    return out


def _pontuacao(seg):
    """ScoreInfo de um abate: {"animal": [[item, pontos]], "caca": [[item, pontos, máximo]], "creditos", "xp"}.
    Itens do animal: Weight, Horn.Score, Antler.Score, Tusk.Score. Da caçada: Age, License, Movement, Caliber,
    TimeOfSuffering, NeededShots, ShotPlacement (bicho pequeno só tem os três primeiros que se aplicam)."""
    animal, caca = [], []
    for m in _RE_PONTO.finditer(seg):
        o = seg[m.end():m.end() + 260]
        nome = m.group(1).decode("latin1")[len("Animals.Scoring."):]
        pts, mx = _valor_float(o, b"ScoreModifier"), _valor_float(o, b"ScoreMax")
        if pts is None:
            continue
        if nome.startswith("Hunt."):
            caca.append([nome[5:], round(pts, 1), round(mx or 0, 1)])
        elif nome.startswith("Animal."):
            animal.append([nome[7:], round(pts, 1)])
    if not animal and not caca:
        return None
    return {"animal": animal, "caca": caca, "creditos": _valor_int(seg, b"Credits"), "xp": _valor_int(seg, b"XP")}


def _valor_enum(seg, prefixo):
    h = seg.find(prefixo)
    return seg[h + len(prefixo):h + len(prefixo) + 40].split(b"\0")[0].decode("latin1") if h >= 0 else None


def empalhados_do_save(raw, abates):
    """08/12 (usuário: "abati e empalhei e não finaliza a missão"): ids dos abates que estão num estande da Sala de
    troféus. O estande guarda o Identifier do abate (TaxidermyStandsSaveChunk), o mesmo que vem logo antes do AnimalId
    no registro do abate (AnimalBaggingSaveData). Conferido no save de 08/12 20h14 (carneiro 1123609)."""
    a = raw.find(b"TaxidermyStandsSaveChunk")
    if a < 0:
        return set()
    b = raw.find(b"AnimalBaggingSaveData", a)
    b = len(raw) if b < 0 else b
    ids = set()
    for m in re.finditer(rb"\x00Identifier\x00", raw[a:b]):
        v = _valor_int(raw[a + m.start() + 1:a + m.start() + 90], b"Identifier")
        if v:
            ids.add(v)
    return {x["id"] for x in abates if x.get("identificador") in ids and x.get("id")}


def taxidermia_do_save(raw):
    """08/12 22h08 (usuário: "a missão deve acabar quando clicar no botão de taxidermizar em vez de vender"): quantos de
    cada espécie você mandou empalhar (HS3AnimalBaggedEventDataSaveSlotChunk: Amount, Sold, Taxidermized). Conferido
    nos saves de 07/12 23h55 e 08/12 20h14: carneiro-selvagem do Colorado foi de 2 para 3 com a taxidermia do veterano."""
    a = raw.find(b"HS3AnimalBaggedEventDataSaveSlotChunk")
    if a < 0:
        return {}
    b = raw.find(b"SaveSlotChunk\x00", a + 60)
    b = len(raw) if b < 0 else b
    seg = raw[a:b]
    out = {}
    for m in re.finditer(rb"(Animals\.Types\.[A-Za-z.]+)\x00", seg):
        sub = seg[m.end():m.end() + 400]
        h = sub.find(b"Taxidermized\x00\x0c\x00\x00\x00IntProperty\x00")
        prox = sub.find(b"Animals.Types.")
        if h < 0 or (0 <= prox < h):
            continue
        v = struct.unpack_from("<i", sub, h + len(b"Taxidermized\x00\x0c\x00\x00\x00IntProperty\x00") + 9)[0]
        tag = m.group(1).decode("latin1")
        out[tag] = out.get(tag, 0) + v
    return out


def abates_do_save(raw):
    """Os abates recolhidos guardados no save (ver ABATES_SAVE). Lista vazia se o bloco não existir."""
    a = raw.find(b"AnimalBaggingSaveData")
    if a < 0:
        return []
    b = raw.find(b"SaveSlotChunk\x00", a + 100)
    b = len(raw) if b < 0 else b
    ini = [a + m.start() for m in re.finditer(rb"\x00AnimalId\x00", raw[a:b])]
    out = []
    for k, i in enumerate(ini):
        seg = raw[i:(ini[k + 1] if k + 1 < len(ini) else b)]
        c0 = seg.find(b"AnimalCosmeticInfo\x00")
        if c0 < 0:
            continue
        cos = seg[c0:c0 + 1500]
        tag = re.search(rb"Animals\.Types\.[A-Za-z.]+", cos)
        sexo = {"Masculine": 0, "Feminine": 1}.get(_valor_enum(cos, b"ETextGender::"))
        peso, dias = _valor_int(cos, b"WeightG"), _valor_int(cos, b"AgeDays")
        if not tag or sexo is None or not peso or peso <= 0 or not dias or not (0 < dias < 100000):
            continue
        area = re.search(rb"(DA_[A-Za-z0-9_]+LevelDefinition)", seg[:900])
        gen, pot = _valor_float(seg[:c0], b"GeneticScore"), _valor_float(seg[:c0], b"MaxGeneticPotential")
        antes = raw[max(0, i - 400):i + 1]
        h = antes.rfind(b"Identifier\x00")
        out.append({"id": _valor_int(seg, b"AnimalId"), "identificador": _valor_int(antes[h:], b"Identifier") if h >= 0 else None,
                    "especie": tag.group(0).decode("latin1"), "sexo": sexo,
                    "faixa_idade": FAIXA_SAVE.get(_valor_enum(cos, b"EAgeGroupDetailed::")), "idade_dias": dias,
                    "peso_kg": round(peso / 1000, 3), "genetica": round(gen, 4) if gen is not None else None,
                    "potencial": round(pot, 4) if pot is not None else None,
                    "area": area.group(1).decode("latin1") if area else None,
                    "pontuacao": _pontuacao(seg[:c0])})
    return out


# 14/12 (estudo da caça pequena): o jogo não guarda caça pequena no save. Às vezes um ou outro bicho que estava perto
# do caçador entra num save e sai no seguinte: isso virava "nascimento" e "morte natural" falsos no censo (Colorado 607,
# Texas 62) e contagem errada. A população do save passa a ignorar esses bichos (o app conta eles pelos avistamentos).
PEQUENOS_FORA_DO_SAVE = ("Bird", "Rabbit", "Hare", "PrairieDog", "Squirrel")


def pequeno_fora_do_save(especie):
    return any(k in str(especie or "") for k in PEQUENOS_FORA_DO_SAVE)


def ler(caminho=None):
    """{reserva: {"animais": {id: {...}}, "bandos": {idx: eco}, "mtime": t}} ou {} se não deu."""
    caminho = caminho or achar_save()
    if not caminho or not os.path.exists(caminho):
        return {}
    mt = os.path.getmtime(caminho)
    with open(caminho, "rb") as f:
        raw = descomprimir(f.read())
    cos = _cosmeticos(raw)
    try:
        ABATES_SAVE[:] = abates_do_save(raw)
        EMPALHADOS_SAVE.clear()
        EMPALHADOS_SAVE.update(empalhados_do_save(raw, ABATES_SAVE))
        TAXIDERMIA_SAVE.clear()
        TAXIDERMIA_SAVE.update(taxidermia_do_save(raw))
    except Exception as e:
        print("abates do save:", repr(e))
    try:
        novo_t = tiros_save.ler(raw)
        if novo_t:
            TIROS_SAVE.clear()
            TIROS_SAVE.update(novo_t)
    except Exception as e:
        print("tiros do save:", repr(e))
    try:
        novo = feridos_do_save(raw)
        FERIDOS_SAVE.clear()
        FERIDOS_SAVE.update(novo)
    except Exception as e:
        print("feridos do save:", repr(e))
    saida = {}
    del SUSPEITOS[:]
    for reserva, bloco in _blocos_ecosim(raw):
        r = _ler_bloco(bloco)
        if r == "formato":
            SUSPEITOS.append(reserva)
            continue
        if not r:
            continue
        animais, bandos = r
        cm = cos.get(reserva) or {}
        ano = ano_do_bloco(bloco)
        dic = {}
        for a in animais:
            if pequeno_fora_do_save(a.get("especie")):
                continue
            extra = cm.get(a["id"])
            if extra:
                a.update(extra)
            if ano:                                  # idade real = a salva + o ponto do ano em que o jogo está
                a["idade_salva"] = a["idade_dias"]
                a["idade_dias"] += ano["extra"]
            dic[a["id"]] = a
        saida[reserva] = {"animais": dic, "bandos": bandos, "mtime": mt, "arquivo": caminho, "ano": ano}
    return saida


# ------------------------------------------------------------------ resumo para o painel e as missões
def faixa(idade_dias, maior=None):
    """Faixa relativa à espécie (cada espécie envelhece num ritmo): jovem < 35% da idade de referência, velho > 85%."""
    if not maior:
        return "adulto"
    r = (idade_dias or 0) / maior
    return "jovem" if r < 0.35 else ("velho" if r > 0.85 else "adulto")


# Classes de idade do jogo (EAgeGroupDetailed). O jogo só entrega a classe no abate (AgeGroup);
# para os vivos o app estima pelos dias de idade, usando os seus abates da mesma espécie como régua.
CLASSES = ["Filhote", "Jovem", "Adulto jovem", "Adulto", "Adulto maduro", "Veterano"]
_LIMITES = (0.10, 0.35, 0.72, 0.78, 1.15)      # proporção da idade de referência da espécie (medida nos abates: o jogo deu a classe)
_REGUA = {}                                    # espécie -> {classe: [dias...]} dos abates


def calibrar(abates):
    """Monta a régua de idade por espécie com os abates (o jogo informou classe e dias de cada um)."""
    regua = {}
    for a in abates or []:
        k, d, e = a.get("faixa_idade"), a.get("idade_dias"), a.get("especie")
        if e and isinstance(k, int) and 0 <= k < len(CLASSES) and isinstance(d, (int, float)) and d > 0:
            regua.setdefault(e, {}).setdefault(k, []).append(d)
    _REGUA.clear()
    _REGUA.update(regua)


def classe_idx(idade_dias, especie=None, maior=None, faixa_jogo=None):
    """Índice da classe de idade (0 a 5). Usa a do jogo quando há; senão estima."""
    if isinstance(faixa_jogo, int) and 0 <= faixa_jogo < len(CLASSES):
        return faixa_jogo
    if idade_dias is None:
        return None
    d = idade_dias
    r = _REGUA.get(especie) or {}
    if r:
        dentro = [k for k, v in r.items() if min(v) <= d <= max(v)]
        if len(dentro) == 1:
            return dentro[0]
        if dentro:          # faixas que se sobrepõem: a de mediana mais perto
            return min(dentro, key=lambda k: abs(sorted(r[k])[len(r[k]) // 2] - d))
        abaixo = [k for k, v in r.items() if max(v) < d]
        acima = [k for k, v in r.items() if min(v) > d]
        # 08/12: entre duas classes vizinhas já medidas, a troca de classe é na virada de ano do bicho (múltiplo de
        # 365 dias) que fica entre elas. Veado-de-cauda-branca: jovem até 730, adulto jovem até 1095, adulto até 1460…
        if abaixo and acima and min(acima) == max(abaixo) + 1:
            a_, b_ = max(r[max(abaixo)]), min(r[min(acima)])
            viradas = [m for m in range(365, int(b_) + 1, 365) if a_ < m <= b_]
            if len(viradas) == 1:
                return max(abaixo) if d < viradas[0] else min(acima)
        est = None
        if maior:
            est = sum(1 for lim in _LIMITES if d / maior >= lim)
        lo = max(abaixo) if abaixo else 0
        hi = min(acima) if acima else len(CLASSES) - 1
        if est is None:
            return lo if abaixo else hi
        return max(lo, min(hi, est))
    if not maior:
        return None
    return sum(1 for lim in _LIMITES if d / maior >= lim)


def classe(idade_dias, especie=None, maior=None, faixa_jogo=None):
    """Nome da classe de idade (Filhote, Jovem, Adulto jovem, Adulto, Adulto maduro, Veterano) ou None."""
    i = classe_idx(idade_dias, especie, maior, faixa_jogo)
    return None if i is None else CLASSES[i]


_FAIXAS = {}                                   # (espécie, referência, tamanho da régua) -> faixas já contadas


def faixas(especie, maior=None):
    """28/12: onde começa e termina cada faixa de idade da espécie, em dias, do mesmo jeito que classe_idx decide:
    [(índice, de, até)], a última com até = None. Vazia sem abate, animal visto nem censo da espécie."""
    r = _REGUA.get(especie) or {}
    if not r and not maior:
        return []
    chave = (especie, maior, sum(len(v) + sum(v) for v in r.values()))
    if chave in _FAIXAS:
        return _FAIXAS[chave]
    teto = int(max([(maior or 0) * 1.3] + [max(v) + 365 for v in r.values()]))
    out, atual = [], None
    for d in range(teto + 1):
        k = classe_idx(d, especie, maior)
        if k is not None and (atual is None or k > atual):
            if out:
                out[-1][2] = d
            out.append([k, d, None])
            atual = k
    if len(_FAIXAS) > 400:
        _FAIXAS.clear()
    _FAIXAS[chave] = [tuple(x) for x in out]
    return _FAIXAS[chave]


def _maiores(pop):
    """Idade de referência por espécie: o 95º percentil (um ancião isolado não puxa todo mundo para "jovem")."""
    if pop.get("_maior"):
        return pop["_maior"]
    por = {}
    for a in pop["animais"].values():
        por.setdefault(a["especie"], []).append(a["idade_dias"] or 0)
    pop["_maior"] = {e: sorted(v)[int(0.95 * (len(v) - 1))] or 1 for e, v in por.items()}
    return pop["_maior"]


def resumo(pop, nome_especie=None, grupo_de=None):
    """Por espécie: total, machos, fêmeas, faixas de idade, potencial, bandos, lendários e os melhores."""
    if not pop:
        return None
    por, maior = {}, _maiores(pop)
    for a in pop["animais"].values():
        e = por.setdefault(a["especie"], {"especie": a["especie"], "total": 0, "machos": 0, "femeas": 0,
                                          "jovem": 0, "adulto": 0, "velho": 0, "classes": [0] * len(CLASSES), "pot": [], "bandos": set(),
                                          "lendarios": 0, "top": []})
        e["total"] += 1
        e["machos" if a["sexo"] == 0 else "femeas"] += 1
        e[faixa(a["idade_dias"], maior.get(a["especie"]))] += 1
        ci = classe_idx(a["idade_dias"], a["especie"], maior.get(a["especie"]))
        if ci is not None:
            e["classes"][ci] += 1
        e["pot"].append(a["potencial"])
        e["bandos"].add(a["bando"])
        e["lendarios"] += 1 if a.get("lendario") else 0
        if a["sexo"] == 0:
            e["top"].append(a)
    linhas = []
    for e in por.values():
        pot = e.pop("pot")
        e["bandos"] = len(e["bandos"])
        e["pot_medio"] = round(sum(pot) / len(pot), 3) if pot else None
        e["pot_max"] = round(max(pot), 3) if pot else None
        e["bons"] = sum(1 for v in pot if v >= 0.6)
        top = sorted(e.pop("top"), key=lambda a: -a["potencial"])[:3]
        e["melhores"] = [{"id": a["id"], "potencial": a["potencial"], "idade_anos": round(a["idade_dias"] / 365, 1),
                          "classe": classe(a["idade_dias"], a["especie"], maior.get(a["especie"])),
                          "chifre": a.get("chifre")} for a in top]
        e["razao_sexo"] = round(e["machos"] / e["femeas"], 2) if e["femeas"] else None
        if nome_especie:
            e["especie_nome"] = nome_especie(e["especie"])
        if grupo_de:
            e["grupo"] = grupo_de(e["especie"])
        linhas.append(e)
    linhas.sort(key=lambda e: -e["total"])
    return {"total": len(pop["animais"]), "bandos": sum(e["bandos"] for e in linhas), "especies": linhas, "lido_em": pop["mtime"]}


def bando_de(pop, id_, especie=None):
    """Os animais do mesmo bando de `id_` (lista) ou None. `especie` confere que é o mesmo bicho."""
    if not pop:
        return None
    a = pop["animais"].get(int(id_)) if str(id_).isdigit() else None
    if not a or (especie and a["especie"] != especie):
        return None
    if "_bandos" not in pop:
        idx = {}
        for b in pop["animais"].values():
            idx.setdefault((b["especie"], b["bando"]), []).append(b)
        pop["_bandos"] = idx
    return pop["_bandos"].get((a["especie"], a["bando"]))


def etiqueta(pop, id_, potencial=None, especie=None):
    """abater/proteger pelo bando de verdade (do save): o macho de menor potencial sai, o de maior fica."""
    membros = bando_de(pop, id_, especie)
    if not membros:
        return None
    eu = pop["animais"][int(id_)]
    if eu["sexo"] != 0:
        return None
    maior = _maiores(pop).get(eu["especie"])
    machos = [b for b in membros if b["sexo"] == 0 and faixa(b["idade_dias"], maior) != "jovem"]
    if len(machos) < 2:
        return None
    pot = potencial if isinstance(potencial, (int, float)) else eu["potencial"]
    outros = [b["potencial"] for b in machos if b["id"] != eu["id"]]
    if not outros:
        return None
    if pot <= min(outros) and max(outros) - pot >= 0.05:
        return {"papel": "abater", "motivo": f"o pior de {len(machos)} machos do bando (censo)", "fonte": "censo"}
    if pot >= max(outros) and pot - min(outros) >= 0.05:
        return {"papel": "proteger", "motivo": f"o melhor de {len(machos)} machos do bando (censo)", "fonte": "censo"}
    return None
