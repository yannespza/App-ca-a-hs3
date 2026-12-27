# CLAUDE.md – Painel do Caçador HS3 (HS3 Companion)

App companheiro do jogo **Hunting Simulator 3** (PC, Steam), de uso pessoal e offline. Roda ao lado do jogo
(de preferência num segundo monitor ou no celular) com mapa ao vivo, animais marcados, contratos do "Earl",
mochila, diário de campo, manejo da reserva, tocaia e estatísticas das caçadas.

Toda a documentação, os nomes de arquivos, funções e mensagens de commit do projeto são em **português**. Mantenha assim.

## Partes do projeto

| Pasta | O que é |
|---|---|
| `mod/HS3Discovery/` | Mod **UE4SS** em **Lua** que roda dentro do jogo. Lê o estado (`state.json` a cada 1 s), grava eventos (`events.jsonl`), executa comandos que o app escreve em `cmd.txt` e mostra os contratos do app na HUD (`hud.txt`). `Scripts/main.lua` carrega ao abrir o jogo; os outros scripts são recarregados a cada uso. |
| `bridge/` | O programa **HS3Companion** em **Python** (só biblioteca padrão + `certifi`; `pillow` para imagens). `companion.py` é a entrada: lê os arquivos do mod, gera e confere contratos e serve o app via `ThreadingHTTPServer`. |
| `bridge/web/` | O app em si: HTML/CSS/JS puro (sem bundler), mapa com Leaflet (`lib/`). PWA (`manifest.webmanifest`, `sw.js`). |
| `bridge/estradas/` | Dados de terreno pré-gerados por reserva (estradas, água, trilhas, mata, relevo do Texas e do Colorado). |
| `android/` | App Android (Gradle, `com.hs3.companion`) que abre o app do PC no celular. |
| `ue4ss_kit/` | UE4SS (carregador de mods, MIT) que vai embutido no `.exe` e é instalado no jogo. Não editar. |
| `tools/` | Testes, checagens e scripts que geram os dados de `bridge/estradas/` (`*_build.py`). |

O `README.md` tem a tabela de arquivos que o mod e o app trocam entre si. O `LEIA-ME.txt` é o manual do usuário
final (vai dentro do zip publicado).

## Rodar localmente

Pré-requisitos: Windows com o Hunting Simulator 3 instalado (para uso real), Python 3.12 (é o do CI).

```bash
pip install certifi pillow
python bridge/companion.py
```

- O app sobe em `http://localhost:8765` (porta em `config.json`, padrão em `CONFIG_PADRAO` de `companion.py`)
  e abre a janela sozinho. Use `--sem-navegador` para não abrir a janela.
- Com a opção `celular` ligada (padrão) escuta em `0.0.0.0` para o celular na mesma rede (com PIN).
- Rodando pelo Python, `config.json`, `dados_hs3.json`, `carreiras/` e `hs3companion.log` ficam dentro de `bridge/`.
  Só `config.json` e `dados_hs3.json` estão no `.gitignore`: não commite os outros. Sem `bridge/versao.txt` a versão aparece como `dev` e o atualizador fica desligado.
- Na primeira vez, a tela "Instalação e ajustes" do app acha a pasta do jogo e instala o UE4SS e o mod
  (`bridge/instalador.py` copia `ue4ss_kit/` e `mod/HS3Discovery/` para `HS3\HS3\Binaries\Win64`).
  Depois de mudar o mod, feche e abra o jogo (só `main.lua` exige isso; os outros scripts recarregam).
- Erros do mod aparecem em `HS3\HS3\Binaries\Win64\ue4ss\Mods\HS3Discovery\output.txt` no PC do jogo.

### Checagens e testes (os mesmos do CI)

```bash
pip install pyflakes pillow
luacheck mod/HS3Discovery/Scripts          # Lua do mod (config em .luacheckrc)
python -m pyflakes bridge tools            # Python
sh tools/checar_web.sh                     # JS da página junto, como o navegador carrega (precisa de node)
python tools/teste_servidor.py             # servidor, pagamentos e vigia de erros (não fala com o jogo)
python tools/teste_desinstalar.py          # desinstalador (bridge/desinstalador.py)
python tools/teste_tocaia.py               # regras da tocaia
python tools/teste_autoandar.py            # andar automático e modo rota
```

No Windows, use `PYTHONIOENCODING=utf-8` nos testes (o CI usa). Todos saem com código 1 se algo quebrar.

## Publicar (deploy)

Não há servidor: a publicação é um **GitHub Release** gerado pelo GitHub Actions (`.github/workflows/build.yml`).

1. Faça push na `main` (ou rode o workflow à mão, `workflow_dispatch`). Push que muda só arquivos `*.md` não gera versão.
2. O job `checagem` (Ubuntu) roda luacheck, pyflakes, `checar_web.sh` e `teste_servidor.py`. Se falhar, nenhuma versão sai.
3. O job `android` gera `HS3Companion.apk` (Gradle 8.9, Java 17). Pode falhar sem bloquear: a versão leva o APK da versão anterior e avisa no texto do release.
4. O job `build` (Windows) roda `teste_tocaia.py`, `teste_autoandar.py` e `teste_servidor.py`, grava
   `bridge/versao.txt` = `0.1.<run_number>`, monta o popup "O que mudou" e gera o `.exe` com PyInstaller
   (`--onefile`, embute `web/`, `estradas/`, o mod e o `ue4ss_kit/`).
5. Publica o release `v0.1.<run_number>` com `HS3Companion.zip` (exe + mod + `LEIA-ME.txt`) e `HS3Companion.apk`.

Os apps já instalados acham a versão nova no release mais recente de `yannespza/App-ca-a-hs3`
(menu ☰ › "Atualizar para…"), trocam o `.exe` e copiam o mod para o jogo.

**Canais (desde 07/12):** toda versão sai como **pré-lançamento**. Só o app com "Receber versões de teste" ligado
(`versoes_teste` no `config.json`; o PC do dono do app) recebe na hora. Os outros (amigos) só veem o lançamento normal.
Quando o dono disser "libera", promova a versão testada:
`gh release edit v0.1.N --repo yannespza/App-ca-a-hs3 --prerelease=false --latest`.
O popup "O que mudou" de quem atualizar mostra tudo o que entrou desde a versão que ele tinha.

### Popup "O que mudou"

`tools/novidades_auto.py` monta a entrada de `bridge/web/novidades.json` a partir da mensagem do commit,
se o commit não trouxe uma: **1ª linha = título**, linhas que começam com `- ` = itens (até 8). Ele também diz
ao usuário se precisa reabrir o jogo (mudou `mod/` ou `ue4ss_kit/`) ou reinstalar o app do celular (mudou `android/`).
Então escreva as mensagens de commit em português, pensando no usuário final.

## Cuidados

- Nunca commitar `config.json` nem `dados_hs3.json` (têm PIN, token e o histórico do jogador).
- O app não mexe no save do jogo (`%LOCALAPPDATA%\HS3`); tudo no jogo é feito pelo mod com o jogo aberto.
  Única exceção, aprovada pelo dono em 17/12: o botão Ajustes › História › "Voltar para a cópia" (`historia_app.historia_voltar`),
  que só roda no PC, com o jogo fechado, guarda antes o save em uso e troca os arquivos inteiros pela cópia.
- Modo história ("A Linhagem"): `bridge/historia_roteiro.py` e `bridge/historia_textos.py` (prólogo, abertura e fim de cada capítulo) contam a história inteira. Desde 17/12 13h31 o dono lê e revisa a história toda
  (pediu o texto completo), mas o amigo não: não cite o conteúdo em commit, popup "O que mudou" ou documentação do repositório.
  Os dois arquivos são gerados fora do repositório (roteiro + conteúdo + áreas do jogo); mudança de texto ou de missão é feita na fonte e gerada de novo.
  Regras em `bridge/historia.py` (sem jogo; testes em `tools/teste_historia.py`) e a parte que fala com o jogo em `bridge/historia_app.py`.
  Versão 3 do roteiro (17/12): `historia.VERSAO`; jornada de versão anterior volta para a capa. Duas missões pedem um animal certo do save
  (`historia_app.historia_lago` escolhe no censo e troca sozinho se ele morrer): nunca deixe uma missão sem saída (sem censo, vale qualquer macho).
- Anti-trapaça no jogo desliga o mod e a leitura da memória (`bridge/protecao.py`). Código novo que instale o mod, ligue o UE4SS ou abra o processo do jogo tem que respeitar essa trava.
- `bridge/caminhos.py` resolve as pastas tanto no `.exe` (PyInstaller, `sys._MEIPASS`) quanto rodando pelo Python.
  Módulo novo importado só dentro de função pode precisar de `--hidden-import` no `build.yml`.
- Função local em Lua usada antes de declarada vira global `nil` (já causou bugs); o luacheck pega isso.
- Descobertas técnicas sobre o jogo (o que funciona, o que fecha o jogo, o que deixa lento): `docs/descobertas-tecnicas-hs3.md`. Leia antes de mexer no mod ou criar sonda, e acrescente ali cada descoberta nova.
- Regras da tocaia pedidas pelo usuário: `docs/regras-tocaia-hs3.md`. Toda mudança na tocaia (ofertas do Earl, avisos, ponto de espera, rota) precisa manter essas regras; os testes ficam em `tools/teste_tocaia.py`.
