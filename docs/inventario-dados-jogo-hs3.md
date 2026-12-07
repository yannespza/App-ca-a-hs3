# Inventário: o que dá para tirar do HS3 e pôr no app (07/12/2026)

Lista para filtrar depois. Tudo lido no jogo aberto (sondas `dev\sonda_inventario1.lua` e `2`, só leitura).

## Já usado pelo app

Dinheiro, reputação e pontos de campo por reserva · posição e nome do jogador · animal marcado no binóculo (espécie,
sexo, idade, genética, pelagem, potencial) · mapa, névoa, pontos de interesse, zonas e bandos · descobertas · hora do
jogo e vento atual · licenças · contratos do jogo · mochila, arma na mão, munição e acessórios · loja (973 itens) ·
diário de campo (espécies, cães, itens) · abates · chamados (com o sexo de quem chamou, v0.1.319).

## Novo, lido agora (com os valores do seu save)

1. **Previsão do tempo (5 h) e do vento (4 h)**, com horário de cada mudança. Agora: céu limpo → poucas nuvens → céu
   limpo; vento 251° → 267° → 283° → 300° → 319°. Também a data do jogo (1º/11/2023) e a latitude/longitude da reserva.
   Ideia: a espreita avisar "o vento vira para tal lado às 14h"; aba de previsão.
2. **Como os bichos te percebem** (efeito das roupas e da postura): visão 0,90 · som 0,95 · cheiro 0,98; batimento 60;
   velocidade andando/correndo; luneta zoom 4–8× e zeragem 150 m. Ideia: mostrar o efeito real da roupa e da luneta.
3. **Estatísticas da carreira, por reserva**: distância a pé (Colorado ~300 km, Texas ~89 km, se a unidade for metro);
   pegadas achadas por espécie (Colorado: veado-de-cauda-branca 86, uapiti 69…); abatidos / vendidos / empalhados por
   espécie (Colorado: 51 veados, 47 vendidos, 4 empalhados…); abates por tipo de arma (Colorado: ferrolho 169,
   espingarda semiautomática 37, rifle semiautomático 15, dois canos 12, pump 5; Texas: ferrolho 61, semiautomático 43…).
4. **Reputação por dentro**: sequência de cada vendedor (Texas, atirador esportivo: 25 = no máximo; Colorado, guarda: 5);
   níveis a cada 200 até 1000; contrato diário dá 10 (fácil), 25 (médio) ou 50 (difícil).
5. **Contratos de história já feitos**: 13 em cada reserva, com o nome de cada um (ex.: Colorado, guarda, 06 "Lobos").
6. **Objetivos do diário de campo**: cumpridos por reserva (Colorado 40, Texas 32) e a lista dos objetivos com o texto em
   português (59 de caça por espécie, 11 de pegadas, 54 por tipo de arma, 6 de caminhada, 4 "conclua todos").
   Ideia: aba de objetivos do diário com o que falta.
7. **Cães**: nome e raça (Dick, Bob, Ollie, Bob, London). O XP deles está 0.
8. **Bichos carregados perto de você**: estado de comportamento, em alerta ou não, ansioso, curioso, chamando (tipo de
   chamado), e idade/sexo pelo nome (ex.: uapiti fêmea adulta, carneiro jovem, carneiro maduro).
   Ideia: marcar no mapa quem está em alerta.

## Não serve

- XP e nível do jogador: o HS3 não usa (o jogo responde -1). A progressão é só a reputação.
- Atributos da arma (estabilidade, recuo, barulho): vêm todos 0.
- Nome do estado de comportamento: o jogo só tem número, sem nome (dá para descobrir olhando o bicho).
- "Tiros" por espécie: sempre 0. O contador de pulos (196 030 no Colorado) parece estranho: conferir.

## Falta ler (próximas sondas)

- Tabela de pontos e multas por espécie e sexo (ScoringDefinitionAsset, visto no raio-X).
- Vida do carro (precisa estar perto do carro), itens colocados no mundo (pôr um chamariz e ler), recordes da caçada
  rápida (vazio: nunca jogada) e a lista de bônus de reputação (vazia agora).
