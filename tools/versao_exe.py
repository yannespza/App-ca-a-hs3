"""Dados de autor e versão do HS3Companion.exe (Windows › Propriedades › Detalhes). Uso: versao_exe.py 0.1.5 saida.txt"""
import sys


def texto(versao):
    n = ([int(x) for x in versao.split(".")] + [0, 0, 0, 0])[:4]
    campos = {"CompanyName": "yannespza", "FileDescription": "Painel do Caçador HS3: app companheiro do Hunting Simulator 3 (projeto de fã)",
              "FileVersion": versao, "InternalName": "HS3Companion", "OriginalFilename": "HS3Companion.exe",
              "ProductName": "Painel do Caçador HS3", "ProductVersion": versao,
              "LegalCopyright": "yannespza. Não oficial, sem ligação com a Nacon.",
              "Comments": "Código: https://github.com/yannespza/App-ca-a-hs3"}
    return ("VSVersionInfo(ffi=FixedFileInfo(filevers=%r, prodvers=%r, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0,"
            " date=(0, 0)), kids=[StringFileInfo([StringTable('041604B0', [%s])]), VarFileInfo([VarStruct('Translation', [1046, 1200])])])\n"
            % (tuple(n), tuple(n), ", ".join(f"StringStruct({k!r}, {v!r})" for k, v in campos.items())))


if __name__ == "__main__":
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        f.write(texto(sys.argv[1]))
