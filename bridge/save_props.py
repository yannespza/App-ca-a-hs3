"""Leitor genérico das propriedades do save do jogo (Unreal 5.4+, etiquetas com o nome completo do tipo).

13/12/2026: usado para ler os abates guardados no save (AnimalBaggingSaveData.PastBagsPerLevel) com tudo o que o jogo
guarda de cada tiro (energia, velocidade, órgãos, ângulo, vento, estado do bicho). Só leitura: nunca escreve no save.
Qualquer tipo que não reconhece vira ("raw", tipo, bytes) e a leitura segue pelo tamanho que a etiqueta informa.
"""
import struct


class Leitor:
    def __init__(self, b, p=0):
        self.b, self.p = b, p

    def i32(self):
        v = struct.unpack_from("<i", self.b, self.p)[0]
        self.p += 4
        return v

    def u8(self):
        v = self.b[self.p]
        self.p += 1
        return v

    def f32(self):
        v = struct.unpack_from("<f", self.b, self.p)[0]
        self.p += 4
        return v

    def f64(self):
        v = struct.unpack_from("<d", self.b, self.p)[0]
        self.p += 8
        return v

    def i64(self):
        v = struct.unpack_from("<q", self.b, self.p)[0]
        self.p += 8
        return v

    def texto(self):
        n = self.i32()
        if n == 0:
            return ""
        if n < 0:
            n = -n
            v = self.b[self.p:self.p + 2 * n].decode("utf-16le", "replace")
            self.p += 2 * n
            return v.rstrip("\0")
        if n > 4096:
            raise ValueError("texto grande demais")
        v = self.b[self.p:self.p + n].decode("latin1")
        self.p += n
        return v.rstrip("\0")


def _tipo(r):
    nome = r.texto()
    n = r.i32()
    if not 0 <= n <= 8:
        raise ValueError("tipo estranho")
    return (nome, [_tipo(r) for _ in range(n)])


_NATIVOS = {
    "Vector": lambda r: (r.f64(), r.f64(), r.f64()),
    "Vector2D": lambda r: (r.f64(), r.f64()),
    "Rotator": lambda r: (r.f64(), r.f64(), r.f64()),
    "Quat": lambda r: (r.f64(), r.f64(), r.f64(), r.f64()),
    "DateTime": lambda r: r.i64(),
    "Timespan": lambda r: r.i64(),
    "Guid": lambda r: r.b[r.p:r.p + 16].hex(),
    "Ray": lambda r: struct.unpack_from("<6d", r.b, r.p),     # origem (3) + direção (3), no espaço do corpo do bicho
}
_CRUS = ("UniqueNetIdRepl", "SoftObjectPath", "SoftClassPath", "LinearColor", "Color", "IntPoint", "Box", "Vector4")


def _struct_nome(t):
    return t[1][0][0] if t[1] else ""


def _valor(r, t, tam, marcas):
    nome, ps = t
    fim = r.p + tam
    try:
        if nome == "BoolProperty":
            return bool(marcas & 0x10)
        if nome == "IntProperty":
            return r.i32()
        if nome == "Int64Property":
            return r.i64()
        if nome == "UInt32Property":
            return struct.unpack_from("<I", r.b, r.p)[0]
        if nome == "FloatProperty":
            return r.f32()
        if nome == "DoubleProperty":
            return r.f64()
        if nome in ("NameProperty", "StrProperty", "EnumProperty", "ObjectProperty"):
            return r.texto()
        if nome == "ByteProperty":
            return r.u8() if tam == 1 else r.texto()
        if nome == "SoftObjectProperty":
            a = r.texto()
            b = r.texto()
            return a + ("#" + b if b else "")
        if nome == "StructProperty":
            st = _struct_nome(t)
            if st in _NATIVOS:
                return _NATIVOS[st](r)
            if st == "GameplayTagContainer":
                return [r.texto() for _ in range(r.i32())]
            if st in _CRUS:
                return ("raw", st, r.b[r.p:r.p + min(tam, 48)].hex())
            ini = r.p
            try:
                v = lista(r)
                if r.p > fim:
                    raise ValueError("passou do tamanho")
                return v
            except (ValueError, struct.error, IndexError):
                return ("raw", st, r.b[ini:ini + min(tam, 48)].hex())
        if nome == "ArrayProperty":
            interno = ps[0]
            n = r.i32()
            if interno[0] == "StructProperty":
                st = _struct_nome(interno)
                if st in _NATIVOS:
                    return [_NATIVOS[st](r) for _ in range(n)]
                return [lista(r) for _ in range(n)]
            if interno[0] == "BoolProperty":
                return [bool(r.u8()) for _ in range(n)]
            return [_valor(r, interno, 0, 0) for _ in range(n)]
        if nome == "MapProperty":
            kt, vt = ps[0], ps[1]
            r.i32()
            out = []
            for _ in range(r.i32()):
                k = lista(r) if kt[0] == "StructProperty" and _struct_nome(kt) not in _NATIVOS else _valor(r, kt, 0, 0)
                v = lista(r) if vt[0] == "StructProperty" and _struct_nome(vt) not in _NATIVOS else _valor(r, vt, 0, 0)
                out.append((k, v))
            return out
        return ("raw", nome, r.b[r.p:r.p + min(tam, 32)].hex())
    finally:
        if tam:
            r.p = fim


def lista(r):
    """Lê uma lista de propriedades até o 'None'. Propriedade repetida vira lista."""
    d = {}
    while True:
        nome = r.texto()
        if nome in ("None", ""):
            return d
        t = _tipo(r)
        tam = r.i32()
        marcas = r.u8()
        if marcas & 0x01:
            r.i32()
        if marcas & 0x02:
            r.p += 16
        if marcas & 0x04:
            r.u8()
        d[nome] = _valor(r, t, tam, marcas)


def ler_propriedade(raw, nome):
    """Lê a primeira propriedade com esse nome (bytes). {} se não achar ou não der para ler."""
    i = raw.find(nome.encode("latin1") + b"\x00")
    if i < 4:
        return {}
    try:
        return lista(Leitor(raw, i - 4))
    except (ValueError, struct.error, IndexError):
        return {}
