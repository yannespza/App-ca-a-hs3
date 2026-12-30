"""A janela do app do PC abre como foi fechada (30/12, dono: "sempre abrir do mesmo jeito que foi fechado").

- A página da janela (aberta com ?janela=1) conta ao app onde está: x, y, largura, altura e se está maximizada
  (/api/janela, só deste PC). Fica em config.json, na chave janela_pc.
- Ao abrir, o app passa isso ao Edge/Chrome: --window-size, --window-position e --start-maximized.
- O lugar só vale se ainda existe monitor ali (o segundo monitor pode ter sido desligado): sem monitor, abre no
  principal com o mesmo tamanho.
- Janela escondida ou minimizada não conta (o Windows a põe em -32000, e a página vê -21333 com a escala de 150%).
"""
import sys

PADRAO = ["--window-size=1400,900"]
MARCA = "janela=1"


def limpar(j):
    """O que a página mandou, conferido: {"x","y","w","h","max"} ou None."""
    if not isinstance(j, dict):
        return None
    try:
        x, y, w, h = (int(round(float(j[k]))) for k in ("x", "y", "w", "h"))
    except (KeyError, TypeError, ValueError, OverflowError):
        return None
    if not (400 <= w <= 10000 and 300 <= h <= 10000 and -10000 <= x <= 30000 and -10000 <= y <= 30000):
        return None
    return {"x": x, "y": y, "w": w, "h": h, "max": bool(j.get("max"))}


def monitor_em(x, y):
    """Há monitor neste ponto da área de trabalho? Fora do Windows (testes), sim."""
    if sys.platform != "win32":
        return True
    try:
        import ctypes
        from ctypes import wintypes
        f = ctypes.windll.user32.MonitorFromPoint
        f.argtypes, f.restype = [wintypes.POINT, wintypes.DWORD], wintypes.HANDLE
        return bool(f(wintypes.POINT(int(x), int(y)), 0))      # 0 = MONITOR_DEFAULTTONULL
    except Exception:
        return True


def args(j, tem_monitor=monitor_em):
    """As opções de janela para o Edge/Chrome, a partir do que ficou guardado."""
    j = limpar(j)
    if not j:
        return list(PADRAO)
    a = [f"--window-size={j['w']},{j['h']}"]
    if tem_monitor(j["x"] + j["w"] // 2, j["y"] + j["h"] // 2):
        a.append(f"--window-position={j['x']},{j['y']}")
    if j["max"]:
        a.append("--start-maximized")
    return a


def com_marca(url):
    """O endereço da janela do app, com a marca que a faz contar onde está."""
    return url if MARCA in url else url + ("&" if "?" in url else "/?" if url.count("/") < 3 else "?") + MARCA
