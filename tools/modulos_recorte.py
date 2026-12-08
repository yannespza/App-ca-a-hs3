"""Lista (para o PyInstaller) os módulos da biblioteca padrão do Python que o recorte automático do card de troféu usa.

O numpy, o onnxruntime e o opencv NÃO vão dentro do .exe: o app baixa à parte (card_trofeu.py). Mas eles usam partes
da biblioteca padrão que o app não usa (ast, ctypes, pickle...), e o PyInstaller só põe no .exe o que o app usa.
No CI (build.yml): instala os três, roda isto, desinstala e passa a lista ao PyInstaller.

uso: python tools/modulos_recorte.py > modulos_recorte.txt     (uma linha --hidden-import=NOME por módulo)
"""
import os
import subprocess
import sys
import sysconfig

SEMPRE = ["ast", "ctypes", "ctypes.util", "pickle", "platform", "sysconfig", "textwrap", "tokenize", "numbers", "decimal",
          "fractions", "secrets", "mmap", "inspect", "dataclasses", "contextvars", "concurrent.futures", "typing",
          "importlib.metadata", "importlib.util", "linecache", "warnings"]
if sys.platform.startswith("win"):
    SEMPRE += ["ctypes.wintypes"]

codigo = r"""
import sys
antes = set(sys.modules)
import numpy, cv2, onnxruntime
import numpy.linalg
print("\n".join(sorted(set(sys.modules) - antes)))
"""
saida = subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True, check=True).stdout.split()
padrao = os.path.normcase(os.path.realpath(sysconfig.get_paths()["stdlib"]))
nomes = set(SEMPRE)
for nome in saida:
    if nome.split(".")[0] in ("numpy", "cv2", "onnxruntime"):
        continue
    m = sys.modules.get(nome)
    try:
        __import__(nome)
        m = sys.modules[nome]
    except Exception:
        continue
    arq = getattr(m, "__file__", None)
    if arq is None:                       # embutido no próprio Python
        nomes.add(nome)
        continue
    arq = os.path.normcase(os.path.realpath(arq))
    if arq.startswith(padrao) and "site-packages" not in arq:
        nomes.add(nome)
    elif os.path.basename(os.path.dirname(arq)).lower() == "dlls":   # _ctypes.pyd etc. no Windows
        nomes.add(nome)
for n in sorted(nomes):
    print(f"--hidden-import={n}")
