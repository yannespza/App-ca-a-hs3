#!/bin/sh
# Confere os scripts da página juntos (como o navegador carrega): pega nome repetido entre arquivos (02/12: NO_PC em
# lote.js e instalacao.js derrubou o lote.js inteiro na v0.1.203).
cd "$(dirname "$0")/../bridge/web" || exit 1
for f in $(grep -o 'src="/[a-z_]*\.js"' index.html | sed 's|src="/||;s|"||'); do cat "$f"; echo ";"; done > /tmp/_todos_web.js
node --check /tmp/_todos_web.js && echo "web ok"
