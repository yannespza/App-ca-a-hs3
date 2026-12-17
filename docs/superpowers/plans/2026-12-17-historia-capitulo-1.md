# Modo história "A Linhagem": capítulo 1

**Objetivo:** primeira parte jogável da história (capítulo 1, 5 missões), com a aba História completa, sem mexer no mod.

**Projeto aprovado:** `claude/modo-historia-projeto-hs3.md` (projeto do claude.ai). O roteiro fica em
`bridge/historia_roteiro.py` e **não deve ser citado** em conversa, popup "O que mudou" ou documentação aberta
(o dono do app pediu para não saber o que vem pela frente).

## Regras que valem para tudo

- A história é jogada no save ativo. INICIAR só guarda uma cópia de segurança; o app não troca nem devolve save.
- O círculo da missão é só uma dica: nada confere se o abate ou o caçador está dentro dele.
- Caça livre: outra espécie vai para "Pelo caminho"; espécie certa fora do pedido vai para "Quase valeu".
- Missão em andamento desliga os filtros do mapa; "Ligar ajuda" devolve e limita a medalha da missão à prata.
- Missão nova só abre ao terminar a anterior. Capítulo fechado não mostra nome; página só aparece ao fim do capítulo.
- Nada de mudança no mod neste capítulo (não precisa reabrir o jogo nem reinstalar o app do celular).

## Arquivos

| Arquivo | Papel |
|---|---|
| `bridge/historia_roteiro.py` | Dados do capítulo (missões, agentes, página do caderno). |
| `bridge/historia.py` | Regras e estado (`dados["historia"]`), sem jogo: `iniciar`, `pausar`, `ajuda`, `avaliar`, `avaliar_pegadas`, `esconde_mapa`, `linha_hud`, `pagamentos`, `painel`. |
| `bridge/historia_app.py` | Mixin `HistoriaApp`: cópia de segurança, kit da missão, pegadas do jogo, avisos, dados da aba. |
| `bridge/companion.py` | Cola: `avaliar_missoes`, `imersao()`, caixa de objetivos, pagamento, ciclo, rotas `/api/historia`, mapa de outra reserva. |
| `bridge/compat.py` | `ue4ss_falhou`: o jogo abriu sem mod (Fatal Error no `UE4SS.log`). |
| `bridge/web/historia.js`, `historia.css` | A aba, nos 6 visuais, PC e celular. |
| `tools/teste_historia.py` | Regras. Roda dentro de `tools/teste_servidor.py`, que também testa a cópia, o mapa, o pagamento e o aviso do mod. |

## Tarefas

- [x] Roteiro do capítulo 1 e regras, com testes primeiro (`tools/teste_historia.py`).
- [x] Cola no app: eventos do jogo, filtros do mapa, caixa de objetivos, pagamento, pegadas, rotas.
- [x] Cópia de segurança conferida arquivo por arquivo; sem cópia a história não começa.
- [x] Aba História (capa, Missão, Capítulos, Caderno, Agentes, Tabelas, Medalhas).
- [x] Aviso de mod não carregado em até 1 minuto.
- [x] Conferência: pyflakes, `checar_web.sh`, `teste_servidor.py`, `teste_tocaia.py`, `teste_autoandar.py`, prints dos 6 visuais.
- [ ] Teste dentro do jogo pelo dono (canal de teste) antes de liberar.

## Fica para depois

Capítulos 2 a 12; comando de roupa no mod; chamador e
luneta gravados no abate; refazer missão para melhorar a medalha; recomeçar a história.

## Continuação (17/12 à tarde): história completa

Pedido do dono às 11h18: fazer tudo, menos refazer missão ("não precisa"); botão de voltar para a cópia: OK.

- [x] Roteiro completo gerado para `bridge/historia_roteiro.py`: 74 missões + 21 variantes, 5 decisões, 12 páginas, 4 finais.
- [x] Regras: variantes por decisão, decisão no campo, exigências novas (noite, cão, torre, luneta, roupa, chamador, chamariz,
      peso, sexo e idade), epílogo, o que fica ao recomeçar, adiantamento do Earl.
- [x] Mod: `Scripts/roupa.lua` (comando `vestir`) e `Scripts/chamariz.lua` (comando `chamarizes`). `main.lua` mudou: reabrir o jogo.
- [x] Botões: roupa da missão, chamador e chamariz na mochila, recomeçar, Ajustes › História › Voltar para a cópia.
- [x] Testes: 32 jornadas completas em `tools/teste_historia.py`; cópia, volta, roupa, adiantamento e decisão em `teste_servidor.py`.
- [ ] Teste dentro do jogo.

**17/12 12h51 — a história é só texto.** O usuário: "Ajuste o projeto para não ter voz então. Fica só texto".
Saíram os botões Ouvir (missão, página do caderno e final) e a leitura pela voz do aparelho. Não propor vozes de novo.

**17/12 13h08 — telas de texto.** O usuário sentiu falta de uma tela contando a história e de uma ambientação por capítulo.
Combinado (13h08, "Blz. Combinado"): prólogo depois do Iniciar; abertura antes da 1ª missão de cada capítulo; fim de capítulo
(com a página do caderno e as medalhas) antes da decisão, quando há; reler pela aba Capítulos. Textos em
`bridge/historia_textos.py` (conta a história: não citar). Regras em `historia.tela_pendente`, `marcar_lido` e `_tela`;
ação `lido` em `historia_app`; decidir só depois de ler o fim do capítulo. O fim do capítulo 12 é o próprio final.

**17/12 13h29 — missões dentro da história.** Usuário: "cada missão deve ter uma justificativa junto a história. Nenhuma
missão deve ser atoa ou solta"; o motivo fica "dentro da história", sem bloco à parte. Feito: `historia_textos.MOTIVOS`
(95, narração que abre a missão, no lugar do motivo do roteiro; o cartão mostra a narração e depois a fala),
`DESCOBERTAS` (94: tela "Missão cumprida · O que você descobriu" depois de cada missão, guardada no Diário da história
do Caderno, por capítulo), versões sem Walter da 12.5 e 12.6, e a tela "Como funciona o modo história" na capa.
As 6 missões de motivo fraco (2.2, 8.2, 8.5, 7.2B, 1.4, 6.5) foram reescritas.

**17/12 13h31 — o dono vai ler a história toda** para ajustar: o documento completo é entregue a ele. Continua sem
spoiler em commit e popup (o amigo recebe as versões).

