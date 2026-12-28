# Pinturas da F-150 (28/12)

As 10 pinturas são desenhadas no carro em 3D, com as medidas do próprio jogo (cm), e daí vão para a imagem de 2048 px.
Assim um traço que passa de uma peça para outra continua no lugar certo em qualquer dobra.

Os arquivos do jogo **não** ficam no repositório. Passo a passo, numa pasta de trabalho:

1. `indice.py` e `trechos.py`: leem o índice dos pacotes do jogo e acham os trechos do modelo e das texturas.
2. `../dev-mod/f150_ler.lua`: com o jogo aberto, copia só esses trechos (10 MB, só leitura). `descompacta.py` abre.
3. `texturas.py`: cor, relevo e brilho originais em PNG. `malha.py` e `carro3d.py`: leem a malha.
4. `gcc -O3 -march=native -ffast-math -shared -fPIC rast.c -o rast.so -lm` (e o mesmo com `ruido.c`).
5. `assar.py 4096`: diz, para cada ponto da imagem, onde ele fica no carro.
6. `desenhos.py`: as pinturas. `ver.py <id>` gera a imagem e as vistas de lado, cima, frente e trás.
7. `foto.py` e `miniatura.py` (Blender, `pip install bpy`): fotos realistas e as miniaturas do app.

O que saber para desenhar:

- X = frente, Z = altura, Y = lado direito. Porta, para-lama da frente e teto são **espelhados**: a mesma imagem serve aos
  dois lados, então ali só entra figura simétrica. **Capô, lateral da caçamba e tampa** têm imagem própria: ali cabe texto.
- No capô o texto cabe entre os dois vincos (até uns 55 cm). O teto fica liso, ou o espelho forma um desenho estranho.
