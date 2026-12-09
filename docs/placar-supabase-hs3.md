# Placar e desafios na nuvem (09/12/2026)

Pedido do usuário: placar com o amigo (liga do mês + ranking geral, "conforme mais gente for pegando o app"), desafios
criados pelos próprios jogadores dentro das regras do jogo. 09/12 13h30: "como os dados das pessoas ficariam expostos no
Supabase, coloque uma opção de aceite para participar do ranking".

## Aceite (regra do usuário)
- Nada vai para a nuvem sem o aceite: aba Caçadas › Placar mostra o que vai e o que não vai, pede apelido (2–24) e a caixa
  "Li o que vai para o servidor e aceito participar". Guardado em `config.json` › `placar_aceite` = {ts, termo}.
- Mudar o texto do aceite: aumentar `progresso.TERMO_PLACAR` (pede o aceite de novo).
- "Sair do placar": o app apaga antes os desafios que ele lançou (`hs3_desafio_apagar`, levam o apelido) e chama
  `hs3_placar_sair`, que apaga o placar e as marcas dele. (Mudar a função para apagar os desafios também foi tentado em
  09/12, mas a confirmação de comando destrutivo do Supabase foi cancelada; ficou no app.)

## O que vai
Apelido e números: pontos (bronze 1, prata 2, ouro 4, platina 8; +1 abate limpo; −3 multa), abates, platinas, ouros,
veteranos, limpos, espécies, maior troféu (espécie + pontos), tiro mais longo, média da nota de ética, melhor sequência
de caçadas limpas, abates e pontos no **modo raiz** (09/12 13h43, usuário: cada abate guarda `raiz` = modo imersão
ligado na hora; os desafios mostram se a marca foi no modo raiz ou com as ajudas do app); por mês (`meses`, 13 meses) e geral. Marcas dos desafios. Nunca: posição, save, nome da Steam
(só se for o apelido), nada do PC.

## Supabase (projeto obqxbokptruohrgjohuy, o mesmo dos relatos)
- Tabelas `hs3_placar`, `hs3_desafios`, `hs3_desafio_entradas`: RLS ligado sem política (fechadas); tudo por funções
  SECURITY DEFINER que conferem o token da instalação (sha256 guardado, não o token).
- `hs3_placar_enviar` (1 por minuto por instalação; 30 instalações novas por hora), `hs3_placar_ler(inst, mes)` (sem id
  nem token de ninguém; `eu` = é você), `hs3_placar_sair`, `hs3_desafio_criar` (1–14 dias, métrica pontos|peso|distancia,
  espécie Animals.Types.*, até 3 abertos por jogador), `hs3_desafio_apagar` (só o criador), `hs3_desafio_entrar` (guarda a
  maior marca), `hs3_desafios_ler` (abertos e encerrados há até 7 dias).
- Testado em 09/12 com uma instalação de teste (token errado recusado, maior marca mantida, sair apaga tudo) e apagado.

## Regras dos desafios (as do jogo)
`progresso.valor_desafio`: a espécie (e reserva/sexo, se pedidos), abate depois do início, com licença (pontuação de
licença do jogo > 0), calibre indicado pelo jogo e sem multa do fiscal. Cada app manda a sua melhor marca sozinho junto
com o placar (a cada ~1–30 min; logo depois de um abate).
