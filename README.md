# Painel do Caçador HS3 – app companheiro do Hunting Simulator 3

Uso pessoal e offline (PC, Steam). Três partes:

| Pasta | O que é |
|---|---|
| `mod/HS3Discovery/` | Mod UE4SS (Lua) que roda dentro do jogo: lê o estado, registra marcações e abates, paga recompensas e executa comandos do app. |
| `bridge/` | `HS3Companion.exe` (Python, só biblioteca padrão + certifi): lê os arquivos do mod, gera e confere os contratos e serve o app em `http://localhost:8765`. |
| `bridge/web/` | O app (HTML/CSS/JS, Leaflet para o mapa). |

O executável é gerado pelo GitHub Actions a cada push na `main` e publicado em **Releases** (`HS3Companion.zip`).
O botão "Procurar atualização" do app baixa a versão nova, troca o `.exe` e copia o mod para a pasta do jogo.

## Arquivos do mod (pasta `HS3Discovery`)
| Arquivo | Quem escreve | Conteúdo |
|---|---|---|
| `Scripts\main.lua` | — | carregado ao abrir o jogo (estado a cada 1 s, eventos, comandos) |
| `Scripts\mochila.lua`, `contratos.lua`, `hud.lua`, `exportar.lua`, `nitido.lua`, `licencas.lua`, `municao.lua`, `mortos.lua`, `trofeus.lua` | — | recarregados a cada uso (dá para corrigir com o jogo aberto) |
| `state.json` | mod, 1 s | créditos, reputação, mapa, posição, pino |
| `pos.txt` | mod, 0,2 s (só quando muda) | posição e direção do caçador, para a seta do mapa |
| `tempos.json` | mod, 1 min | quanto cada parte do mod gastou da linha do jogo (o app mostra em `/api/lentidao`) |
| `events.jsonl` | mod | `marcado`, `peso_marcado`, `abate`, `recompensa`, `compra`, `mochila`, `empalhado`, `foto_trofeu`, `tecla` |
| `alvejados.json`, `mortos.json` | mod | animais com tiro seu (feridos/mortos) e mortos que o jogo marca no mapa |
| `tocas_<mapa>.json` | mod | tocas, áreas de comer e pontos das aves da caça pequena carregados perto do caçador (`Scripts/tocas.lua`, a cada 60 s); o app junta tudo em `carreiras/<save>/tocas_<mapa>.json` |
| `horarios_<mapa>.json` | mod | horários de comer e dormir de cada espécie lidos do EcoSim (o app usa no horário das zonas e da tocaia) |
| `carreira.json` | mod | carreira guardada pelo jogo: abates por espécie e por tipo de arma, distância a pé, objetivos do diário (meta e cumpridos), contratos de história feitos (a cada 60 s) |
| `animais.json`, `equipamento.json`, `mochila.json`, `armas.json`, `contratos_jogo.json` | mod | animais vivos, inventário/roupa, mochila, munição e acessórios das armas da mochila, contratos do jogo |
| `mapa_*.png/json`, `pois_*.json`, `nevoa_*.bin`, `calibres.json`, `catalogo_v2.json`, `jogo_dados.json`, `img\` | mod | mapa, pontos, névoa, tabela de calibres, loja, diário de campo e imagens |
| `cmd.txt` | app | comandos (`add_credits`, `add_rep`, `pin`, `teleport`, `comprar`, `mochila …`, `exportar_dados`, `nitido`) |
| `cards\munt_cmd.txt` / `cards\munt_estado.txt` | app / mod | lista de munição na tela do jogo: pedidos (`abrir`, `clique`, `fechar`, `mao`) e a resposta do mod |
| `cards\ptela_cmd.txt` / `cards\ptela_estado.txt` | app / mod | painel do app dentro do jogo: pedidos (`abrir`, `vivo`, `fechar`) e a resposta do mod (`aberta`, `recusada`, `fechada`) |
| `cards\ptela_quadro.txt`, `cards\ptela_N.jpg` | app | a foto mais nova do painel (a página é montada por um navegador sem janela) e o tamanho dela na tela do jogo |
| `cards\ptela_mini.txt`, `cards\pmini_N.jpg` | app | o mini-mapa: foto, canto, lado e um contador que mostra que o app continua aberto (`0` = esconder) |
| `cards\ptela_mod.txt` | mod | regravado a cada 10 s: é assim que o app sabe que o jogo aberto já roda `Scripts\painel_tela.lua` |
| `carro_pintura.txt`, `pintura\` | app | pintura da F-150 escolhida em Mochila › Caminhonete e as imagens dela (`Scripts\pintura.lua` aplica e responde em `carro_pintura_ok.txt`) |
| `hud.txt` | app | contratos do app para a caixa de objetivos do jogo |
| `roupa_vestida.json` | mod | resultado do comando `vestir` (roupa da missão da história) |
| `chamarizes.json` | mod | chamarizes postos no chão (comando `chamarizes`, só leitura) |

Descobertas técnicas e o que já fechou o jogo: [`docs/descobertas-tecnicas-hs3.md`](docs/descobertas-tecnicas-hs3.md).
