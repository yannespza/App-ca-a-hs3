# Fonte do guia em PDF (31/12/2026, v0.1.644)

Quatro arquivos Python; `python3 monta.py` gera o PDF (47 páginas). As imagens não ficam aqui:
- prints do app em `prints/` (Playwright no PC do dono, 1268x866, e 412x880 para o celular; nomes iguais aos do `img('nome', ...)`);
- `v:NNN` = imagens do guia antigo (`pdfimages -all` do PDF de 12/12 → `velho/imgs/i-NNN`), incluindo os 32 ícones da legenda (007 a 038);
- `t:` = fotos de troféu do dono (`carreiras/SAVESLOT_0/trofeus/`);
- `j:` = prints de dentro do jogo (`jogo/`: painel Y, lista T, card do F8, tela da F3, comedouros e a foto da câmera no comedouro); prints de 31/12 (`controle1`, `cam2`, `camfoto`) têm o dobro do tamanho (2536x1732);
- `f:` = pinturas da F-150 (`f150/env/`).
A chave do Gemini nunca aparece: o print de Ajustes › Voz e Earl é tirado com o campo vazio.

## base.py
```python
import os, re, html
from PIL import Image
P='/home/claude/guia/prints/'; V='/home/claude/guia/velho/imgs/i-'; T='/mnt/user-data/uploads/Documents--HS3Companion/carreiras/SAVESLOT_0/trofeus/trofeu_'; O='/mnt/user-data/outputs/'
FO='/home/claude/yannespza/app-ca-a-hs3/bridge/web/fontes/'
os.makedirs('im',exist_ok=True)
def src(n):
    if n.startswith('v:'): 
        for e in ('.jpg','.png'):
            if os.path.exists(V+n[2:]+e): return V+n[2:]+e
    if n.startswith('t:'): return T+n[2:]+'.jpg'
    if n.startswith('o:'): return O+n[2:]
    if n.startswith('j:'): return '/home/claude/guia/jogo/'+n[2:]
    if n.startswith('f:'): return '/home/claude/f150/env/'+n[2:]
    for e in ('.jpg','.png'):
        if os.path.exists(P+n+e): return P+n+e
    raise FileNotFoundError(n)
def corta(n,cx=None,mw=1300,q=75,ext='jpg'):
    a=f"im/{re.sub('[^0-9a-zA-Z]','_',n)}_{'_'.join(map(str,cx)) if cx else 't'}_{mw}.{ext}"
    im=Image.open(src(n)).convert('RGB')
    if cx: im=im.crop(cx)
    if im.width>mw: im=im.resize((mw,round(im.height*mw/im.width)),Image.LANCZOS)
    im.save(a,quality=q); return a
def img(n,cx=None,leg='',mw=1300,st=''):
    return f'<figure style="{st}"><img src="{corta(n,cx,mw)}">{f"<figcaption>{leg}</figcaption>" if leg else ""}</figure>'
def foto(n,frase='',pos='50% 50%',cx=None):
    a=corta(n,cx,1150,70); return f'<div class="foto" style="background-image:url({a});background-position:{pos}">{f"<span>{frase}</span>" if frase else ""}</div>'
def md(t): 
    t=re.sub(r'\*\*(.+?)\*\*',r'<b>\1</b>',t); t=re.sub(r'\[\[(.+?)\]\]',r'<i class="bt">\1</i>',t); return re.sub(r'\{\{(.+?)\}\}',r'<kbd>\1</kbd>',t)
def tres(a,b,c): return '<div class="tres">'+''.join(f'<div><h5>{t}</h5><p>{md(x)}</p></div>' for t,x in zip(('Pra que serve','Como ativar','Quando usar'),(a,b,c)))+'</div>'
def li(*x): return '<ul>'+''.join(f'<li>{md(i)}</li>' for i in x)+'</ul>'
def ol(*x): return '<ol>'+''.join(f'<li>{md(i)}</li>' for i in x)+'</ol>'
def h(t): return f'<h4>{t}</h4>'
def h2(t,s=''): return f'<h3>{t}{f"<small>{s}</small>" if s else ""}</h3>'
def p(t): return f'<p>{md(t)}</p>'
def nota(t,x,c='ocre'): return f'<div class="nota {c}"><h5>{t}</h5>{x if x.startswith("<") else p(x)}</div>'
def col(*x,w=None,al='start'): return f'<div class="col" style="grid-template-columns:{w or " ".join(["1fr"]*len(x))};align-items:{al}">'+''.join(f'<div>{i}</div>' for i in x)+'</div>'
def tab(cab,*lin,w=None):
    cs=''.join(f'<col style="width:{i}">' for i in w) if w else ''
    return f'<table><colgroup>{cs}</colgroup><tr>'+''.join(f'<th>{c}</th>' for c in cab)+'</tr>'+''.join('<tr>'+''.join(f'<td>{md(c)}</td>' for c in l)+'</tr>' for l in lin)+'</table>'
PAGS=[]; PARTES=[]
def parte(t): PARTES.append((t,len(PAGS)+2))
def pag(tit,sub,*corpo,ind=None):
    n=len(PAGS)+2
    PAGS.append((tit,ind or tit,f'<section class="pg" data-n="{n}"><header><div class="num">{n}</div><div><h1>{tit}</h1><h2>{sub}</h2></div></header><main>{"".join(corpo)}</main><footer><span>Painel do Caçador HS3</span><span><b>{n}</b> · {tit}</span></footer></section>',n))
def ff(n,arq,w): return f"@font-face{{font-family:'{n}';src:url('file://{FO}{arq}-normal.woff2');font-weight:{w}}}"
CSS=ff('Rye','rye-latin-400',400)+ff('Os','oswald-latin-500',500)+ff('Os','oswald-latin-700',700)+ff('RS','roboto-slab-latin-400',400)+ff('RS','roboto-slab-latin-700',700)+ff('Cav','caveat-latin-700',700)+'''
@page{size:210mm 297mm;margin:0}*{box-sizing:border-box;margin:0;padding:0}html{-webkit-print-color-adjust:exact;print-color-adjust:exact}
body{font:400 10.3pt/1.44 RS;color:#3a2115;background:#ece4cc}
.pg{width:210mm;height:297mm;padding:11mm 12.5mm 9mm;background:#ece4cc;position:relative;display:flex;flex-direction:column;page-break-after:always;overflow:hidden}
.pg:before{content:"";position:absolute;inset:5mm;border:.35mm solid #b9a77e;border-radius:3mm}
.pg>*{position:relative}
header{display:flex;gap:4.5mm;align-items:center;border-bottom:.5mm solid #3a2115;padding-bottom:3mm;margin-bottom:3.6mm}
.num{width:14mm;height:14mm;border-radius:50%;background:#3a2115;color:#ece4cc;font:700 17pt/14mm Os;text-align:center;outline:.4mm solid #3a2115;outline-offset:.8mm;flex:none}
h1{font:400 23pt/1.05 Rye}h2{font:700 9.4pt/1.3 Os;letter-spacing:.09em;text-transform:uppercase;color:#a5431b;margin-top:1mm}
main{flex:1;display:flex;flex-direction:column;gap:3.4mm;min-height:0;justify-content:space-between}
footer{display:flex;justify-content:space-between;font:700 7.4pt/1 Os;letter-spacing:.09em;text-transform:uppercase;color:#7a5f43;padding-top:3.4mm}footer b{color:#a5431b}
.tres{display:grid;grid-template-columns:repeat(3,1fr);gap:3mm}.tres>div{background:#e0d6b7;border:.35mm solid #3a2115;border-radius:1.6mm;padding:2.3mm 3mm}
h5{font:700 8.6pt/1.35 Os;letter-spacing:.09em;text-transform:uppercase;color:#a5431b;margin-bottom:.7mm}
h4{font:700 11pt/1.3 Os;letter-spacing:.07em;text-transform:uppercase;margin-bottom:1.2mm}*+h4{margin-top:2.6mm}
h3{font:400 16pt/1.1 Rye;border-bottom:.35mm solid #3a2115;padding-bottom:1.3mm}h3 small{font:700 8.4pt/1 Os;letter-spacing:.08em;text-transform:uppercase;color:#a5431b;margin-left:3mm}
p+p{margin-top:1.4mm}b{font-weight:700}
ul,ol{list-style:none}li{position:relative;padding-left:4.6mm;margin-bottom:1.15mm}li:last-child{margin-bottom:0}
ul>li:before{content:"";position:absolute;left:.6mm;top:1.95mm;width:1.7mm;height:1.7mm;background:#a5431b;transform:rotate(45deg)}
ol{counter-reset:o}ol>li{counter-increment:o;padding-left:8mm;margin-bottom:1.9mm;min-height:6mm}ol>li:before{content:counter(o);position:absolute;left:0;top:0;width:5.8mm;height:5.8mm;border-radius:50%;background:#a5431b;color:#fff;font:700 9.5pt/5.8mm Os;text-align:center}
.bt{font:700 9.8pt/1 Os;font-style:normal;border-bottom:.35mm solid #a5431b;white-space:nowrap}
kbd{font:700 8.6pt/1 Os;background:#3a2115;color:#ece4cc;border-radius:.9mm;padding:.45mm 1.7mm;white-space:nowrap}
.col{display:grid;gap:4.5mm}
.nota{border:.35mm solid #3a2115;border-radius:1.6mm;padding:2.4mm 3.2mm}.nota.ocre{background:#eed89b;border-color:#8a5a0a}.nota.ocre h5{color:#7a4a00}
.nota.verde{background:#dbe0bd;border-color:#4f7d2a}.nota.verde h5{color:#37601a}.nota.escura{background:#3a2115;color:#ece4cc}.nota.escura h5{color:#f0c14b}.nota.escura .bt{border-color:#f0c14b}.nota.escura kbd{background:#ece4cc;color:#3a2115}
table{border-collapse:collapse;width:100%;font-size:9.7pt;line-height:1.36}th{background:#3a2115;color:#ece4cc;font:700 8.3pt/1.3 Os;letter-spacing:.08em;text-transform:uppercase;text-align:left;padding:1.3mm 2.2mm}td{padding:1.25mm 2.2mm;border-bottom:.25mm solid #b9a77e;vertical-align:top}tr:nth-child(odd) td{background:#e4dabc}
figure img{display:block;width:100%;border:.45mm solid #3a2115;border-radius:1.4mm}figcaption{font-size:8.3pt;line-height:1.35;color:#5f452f;margin-top:1mm}
.foto{flex:1;min-height:20mm;background-size:cover;border:.45mm solid #3a2115;border-radius:1.6mm;position:relative}.foto span{position:absolute;left:4mm;bottom:3mm;background:#3a2115;color:#ece4cc;font:700 14pt/1 Cav;padding:1.6mm 3.4mm;border-radius:1mm}
.ics{display:grid;grid-template-columns:repeat(4,1fr);gap:2mm 3mm}.ic{display:flex;gap:2.2mm;align-items:center;font-size:8.4pt;line-height:1.25}.ic img{width:12.4mm;height:12.4mm;border-radius:1.4mm;flex:none}.ic b{display:block;font:700 9.4pt/1.2 Os}
.fr{background:#e0d6b7;border:.35mm solid #b9a77e;border-radius:1.4mm;padding:1.5mm 3mm;margin-bottom:1.4mm;font-size:9.8pt}
.capa{padding:0;background:#241409}.capa:before{display:none}
.capa .im{height:128mm;background-size:cover;background-position:50% 40%;border-bottom:1mm solid #a5431b;position:relative}
.capa .tt{padding:9mm 15mm 0;color:#ece4cc}.capa .k{font:700 10pt/1 Os;letter-spacing:.16em;color:#e0a13a;text-transform:uppercase}.capa h1{font-size:43pt;line-height:1;margin:3mm 0}.capa .tt p{font-size:11.5pt;line-height:1.4;max-width:165mm}
.sum{margin:7mm 15mm 0;padding-top:4.5mm;border-top:.4mm solid #7a5f43;columns:3;column-gap:7mm;color:#ece4cc;font-size:8.8pt;line-height:1.42}.sum h6{font:700 8.8pt/1.2 Os;letter-spacing:.09em;color:#e0a13a;text-transform:uppercase;margin:0 0 .8mm;break-after:avoid}.sum div{break-inside:avoid;margin-bottom:2.8mm}.sum a{display:flex;justify-content:space-between;gap:3mm;color:#ece4cc;text-decoration:none}.sum a b{font-family:Os}
.capa .v{position:absolute;left:15mm;right:15mm;bottom:8mm;font:500 8.4pt/1 Os;letter-spacing:.1em;color:#b9a77e;display:flex;justify-content:space-between;text-transform:uppercase}
'''
```

## p1.py
```python
from base import *
C=(118,126,870,842)     # miolo da tela (print 1268x866)
# ---------------------------------------------------------------- Parte 1
parte('Começar')
pag('Comece em 5 minutos','Do arquivo baixado ao primeiro bicho no mapa',
 col(ol('**Baixe** o HS3Companion.zip e extraia numa pasta só do app, por exemplo Documentos\\HS3Companion. Nunca dentro da pasta do jogo.',
        '**Feche o jogo** e abra o HS3Companion.exe. Se o Windows avisar “editor desconhecido”: [[Mais informações]] › [[Executar assim mesmo]].',
        'O app procura o jogo da Steam sozinho. Clique em [[Instalar no jogo]]. Se ele não achar, use [[Procurar…]] e escolha a pasta HS3.',
        '**No jogo**, em opções de vídeo, escolha **Janela sem borda**. Em tela cheia a foto do F9 sai preta.',
        '**Entre numa reserva** (Texas ou Colorado). A bolinha no alto do app fica verde e os dados chegam em 1 a 2 minutos.',
        'Abra Animais › Diário e clique em [[Ler dados do jogo]]. São 10 a 15 minutos, aos poucos, enquanto você caça. Só na primeira vez.',
        '**Marque um animal no binóculo.** Ele aparece no mapa do app, com a ficha completa.'),
     img('aj_ajuda_2',(118,470,636,818),'Ajustes › Ajuda mostra se o mod está instalado e a pasta do jogo.',mw=518)+'<div style="height:2.5mm"></div>'+nota('Voz do Earl: chave grátis','O Earl, os moradores e a narração só falam com a **chave grátis do Gemini**. São 2 minutos: veja **Chave grátis do Gemini**, na parte Falar com o Earl.','ocre'),w='1fr 80mm'),
 h2('Sua primeira caçada','com o app do lado'),
 col(li('**Aceite um contrato** na coluna do Earl. Os sem etiqueta são os mais fáceis.','**Toque em Espreita**, na barra do mapa, e escolha um bando.'),
     li('**Monte a mochila** em Mochila › [[Montar mochila automática]].','**Confira a ficha** do animal antes de atirar: ela diz se a sua arma dá conta.')),
 nota('Em qualquer tela','Toque nos **?** para saber o que cada parte faz. Este guia segue a mesma ordem do menu do app.','verde'),
 foto('t:20261129_000443','Boa caçada!','50% 62%'))
pag('Instalar e atualizar','O que fica no seu PC e como receber as novidades',
 col(h('Versão nova')+p('O app avisa ao abrir: [[Atualizar agora]] ou [[Depois]]. A opção também fica no menu ☰. Ele baixa, troca o programa e o mod e reabre sozinho, no PC e no celular.')+
     p('A janela **O que mudou** mostra tudo o que entrou e diz se é preciso fechar e abrir o jogo ou reinstalar o app do celular.'),
     h('Seus dados')+li('Cada save do jogo tem a sua carreira no app. Trocou de save, o app troca junto.','A cada gravação do jogo o app guarda uma cópia do save na pasta copias_do_save.','O app não mexe no save. Dinheiro, mochila e licenças mudam pelo próprio jogo, com ele aberto.')),
 img('mudou',(84,244,1192,630),'A janela O que mudou, depois de uma atualização.'),
 h2('Para passar o app a um amigo'),
 nota('Mande o link, nunca a pasta','A sua pasta tem o seu histórico, o PIN do celular e a sua chave do Gemini. Pelo link, cada pessoa começa do zero, com a carreira dela.','ocre'),
 col(h('Fechar de verdade')+p('Fechar só a janela deixa o programa ligado, para o celular continuar funcionando. Para sair, use o menu ☰ › [[Fechar o app]].'),
     h('Desinstalar')+p('Ajustes › Ajuda › [[Desinstalar…]] tira o mod do jogo e os arquivos do app. O save do jogo não é tocado, e antes de apagar o app mostra o que vai sair. No fim, apague o HS3Companion.exe.')),
 foto('v:049','Cada troféu, uma história.','50% 45%'))
pag('A tela','Cinco abas, o menu e a faixa de cima',
 img('mapa',None,'O app no PC: abas na lateral, mapa no meio e o Earl à direita. No celular as abas ficam embaixo.',mw=1280),
 col(tab(('Aba','O que tem dentro'),
      ('**Mapa**','A reserva ao vivo, a Espreita, as barracas e o relógio'),
      ('**Mochila**','Mochila · Loja · Caminhonete'),
      ('**Missões**','História · Contratos do Earl'),
      ('**Animais**','Diário · Manejo · Caça pequena · Troféus vistos · Câmeras'),
      ('**Caçadas**','Resumo · Abates · Troféus · Recordes · Jornal'),
      ('**Ajustes**','Geral · No jogo · Voz e Earl · Carreira · Ajuda'),w=('22mm','auto'))+
     h('A faixa de cima')+li('**Bolinha** · verde: dentro de uma reserva. Amarela: jogo aberto, fora dela. Vermelha: jogo fechado.','**Créditos** · o dinheiro do jogo, ao vivo.','**Patente** · o seu nível no app, de Novato a Lenda.','**Reputação** e **Pontos de campo** · os da reserva em que você está.'),
     img('menu',(1026,62,1252,372),'O menu ☰, no alto à direita.')+'<div style="height:2mm"></div>'+li('**Noite** · tela escura.','**Vertical** · monitor em pé.'),w='1fr 54mm'),
 nota('Como ler os caminhos deste guia','**Caçadas › Recordes › Placar** quer dizer: toque na aba Caçadas, depois em Recordes, depois em Placar.','verde'))
pag('Celular e 2º monitor','O app como segunda tela, na mão ou ao lado',
 tres('Ver o mapa, os contratos e a mochila sem sair do jogo.','Menu ☰ › [[Abrir no celular]]. Leia o QR code com a câmera do celular e digite o PIN uma vez.','Com o PC ligado, o jogo e o app abertos, e o celular no mesmo Wi-Fi.'),
 col(img('cel_mapa',None,'Mapa'),img('cel_missoes',None,'Contratos'),img('cel_mochila',None,'Mochila'),w='1fr 1fr 1fr'),
 col(h('Android')+p('O segundo QR code instala o app do celular. Depois de aberto, ele acha o PC sozinho.')+h('iPhone')+p('No Safari: Compartilhar › Adicionar à Tela de Início. Vira um ícone que abre em tela cheia.')+h('Segundo monitor')+p('Arraste a janela do app para o outro monitor e deixe o jogo em Janela sem borda. Para monitor em pé, use ☰ › [[Vertical]].'),
     h('Não conectou?')+li('Os dois precisam estar no mesmo Wi-Fi.','Na primeira vez o Windows pergunta se o app pode usar a rede: clique em [[Permitir acesso]].','Se não perguntou, libere o HS3Companion no Firewall do Windows, em rede “Particular”.')+h('Segurança')+p('O PIN impede que outra pessoa da mesma rede mexa no seu jogo. Na mesma janela dá para gerar um PIN novo ou desligar o acesso.')),
 foto('v:006','','50% 42%'))
# ---------------------------------------------------------------- Parte 2
parte('Caçar')
pag('O mapa','Camadas, botões e pino',
 tres('Ver a reserva com você, os cães, os bichos marcados, as zonas, os bandos e as barracas.','Aba Mapa. Cada botão da barra liga ou desliga uma camada: escuro é ligado.','O tempo todo, no segundo monitor ou no celular.'),
 img('mapa2',(100,112,852,322),'A barra do mapa. Em cima, as camadas. Embaixo, os botões de ação.',mw=752,st='width:112mm;margin:0 auto'),
 col(tab(('Camada','O que mostra'),
   ('**Pontos**','Acampamentos, torres, agentes, lojas'),
   ('**Zonas dos animais**','Onde cada bando come, bebe e descansa'),
   ('**Zonas a descobrir**','As que faltam descobrir no jogo'),
   ('**Tocas**','Coelhos, patos e codornas'),
   ('**Manejo**','Por espécie: trilhas, abates e feridos'),
   ('**Estruturas a descobrir**','Torres e esconderijos que faltam achar'),
   ('**Animais · Abatidos**','Marcados e ainda não recolhidos'),
   ('**Troféus vistos**','Último lugar de cada possível troféu'),
   ('**Bandos**','Cada bando ao vivo. Toque: o melhor animal e [[Levar até o melhor]]'),
   ('**Zonas com bicho**','Selo verde: tem animal nela agora'),w=('36mm','auto')),
  tab(('Botão','O que faz'),
   ('**Eu**','O mapa segue você; arrastar solta'),
   ('**Barraca**','Monta uma barraca de viagem'),
   ('**Espreita**','Abre a lista de bandos'),
   ('**Dia · hora**','Passa o tempo do jogo'),
   ('**Clima**','O de agora e o próximo'),
   ('**Câmera · Comedouro**','Põem um dos dois à sua frente'),
   ('**Voltar ao último local**','Ao entrar, leva você para onde estava'),
   ('**Passar pela sede**','Ao entrar, faz o jogo criar o seu carro'),w=('34mm','auto'))+
   nota('Pino','Clique em qualquer ponto do mapa. O pino aparece também no mapa do jogo, com a distância e o tempo andando e correndo.','verde'),w='1.12fr 1fr'),
 h2('Zonas a descobrir','você escolhe'),
 col(img('zona_on',(120,400,700,690),'**Ligado**: as de borda tracejada você ainda não achou.'.replace('**Ligado**','<b>Ligado</b>'),mw=580),img('zona_off',(120,400,700,690),'<b>Desligado</b>: só as que você já descobriu no jogo.',mw=580)))
def icones():
    rot=[('Acampamento','viagem rápida'),('Torre','viagem rápida'),('Estrutura de caça','torre de espera ou esconderijo'),('Agente','quem dá contratos'),('Loja','compras do jogo'),('Relógio','passar o tempo'),('Garagem','trocar de veículo'),('Sede','a base da reserva'),
     ('Lugar','fazenda, mina, represa'),('A descobrir','estrutura que falta achar'),('Comer','verde'),('Beber','azul'),('Descansar','roxo'),('Circulação','aves de passagem'),('Zona grande','é a hora da espécie'),('Borda tracejada','zona a descobrir'),
     ('Selo verde','quantos bichos estão nela'),('Macho','azul'),('Fêmea','rosa'),('Posição antiga','onde foi visto por último'),('Ferido','levou tiro seu e está vivo'),('Abatido','falta recolher'),('Troféu visto','possível troféu'),('Bando','com quantos animais'),
     ('Você','a seta aponta para onde olha'),('Cão','na cor do colete dele'),('Barraca','clique para viajar'),('Pino','o seu destino'),('Contrato','lugar da missão'),('Veículo','onde está o seu carro'),('Zona cansada','muitos abates: deixe quieta'),('Bancada','arrumar o equipamento')]
    arq=['007','008','009','010','011','012','013','015','016','018','019','020','021','022','023','024','025','027','028','029','030','031','032','033','034','035','036','037','038','017','026','014']
    o=[]
    for (a,b),n in zip(rot,arq):
        o.append(f'<div class="ic"><img src="{corta("v:"+n,None,216,92)}"><div><b>{a}</b>{b}</div></div>')
    g=lambda a,b:'<div class="ics">'+''.join(o[a:b])+'</div>'
    return h('Pontos da reserva')+g(0,10)+'<div style="height:1mm"></div>'+h('Zonas dos animais')+g(10,17)+'<div style="height:1mm"></div>'+h('Animais')+g(17,24)+'<div style="height:1mm"></div>'+h('Você e os seus marcadores')+g(24,32)
pag('Ícones do mapa','A cor diz a necessidade, a silhueta diz a espécie',
 '<div>'+icones()+'</div>',
 nota('Ver mais de um ícone','Passe o mouse (ou toque) em qualquer ícone: abre um balão com o nome, os horários da zona ou a ficha do animal. Em acampamentos, torres, agentes e barracas o balão tem o botão de viajar.','verde'),
 col(h('Mapa leve')+p('Deixa o zoom mais rápido, principalmente no celular. Vem ligado em Ajustes › Geral e vale para cada aparelho.'),h('Abatidos')+p('Desligue essa camada se preferir achar o animal pelos rastros, como no jogo.')),
 foto('t:20261221_231634','A mesma espécie, pelagem diferente.','50% 42%'))
pag('Ficha do animal','Decida antes do tiro',
 tres('Saber se o animal vale a pena e se a sua arma dá conta dele.','Marque no binóculo. A ficha abre no próprio jogo e, no mapa do app, ao tocar no ícone.','Sempre que marcar um animal.'),
 col(img('ficha_nova',None,'A ficha, igual no mapa e dentro do jogo.',mw=636),
  li('**Genética** · a de agora. O risco na barra é o máximo que ele pode chegar.',
     '**Potencial** · quanto maior, melhor o troféu quando ele ficar adulto.',
     '**Pelagem e peso** · se é comum ou rara, e uma faixa em volta do peso real.',
     '**Proteger ou Abater** · o conselho do manejo para aquele animal: o melhor do bando fica, o fraco sai.',
     '**Bando e família** · quantos são, e pai, mãe, irmãos e filhos que o app já conhece.',
     '**Morre de velho em** · aparece quando falta pouco. Depois disso o troféu se perde.',
     '**Alvejado** · não, ferido ou tiro fatal. No ferido, diz se ele morre daquele ferimento ou precisa de outro tiro.',
     '**Energia** · a força da bala da arma na sua mão, na distância dele. Verde: boa. Amarela: fraca. Vermelha: não mata ou o calibre não serve.',
     '**Licença** · quantos animais da espécie ainda cabem na sua.',
     '**Zonas e agenda** · onde o bando come, bebe e dorme, com a distância, e o que ele faz em cada hora do dia.')+
  '<div style="height:3mm"></div>'+nota('Vale o tiro?','Energia verde, licença com vaga e o conselho **Abater**: pode atirar tranquilo. Com **Proteger**, espere: ele melhora a genética do bando.','verde'),w='74mm 1fr'),
 foto('t:20261207_233039','Veado-de-cauda-branca, ouro.','50% 30%'))
pag('Espreita','Um bando que está na zona agora, e como chegar nele',
 tres('Levar você até perto de um bando que está numa zona neste momento.','Botão [[Espreita]] na barra do mapa. Escolha um bando e toque em [[Teleportar]].','Com contratos ativos, ou quando quiser caçar uma espécie sem procurar.'),
 img('espreita',(110,46,1156,640),'A janela da Espreita. No alto, as espécies das suas missões; embaixo, as outras da reserva.'),
 col(h('As duas listas')+li('**Animais das missões** · só as espécies dos seus contratos e só zonas com bicho agora.','**Animais gerais** · as outras espécies, nas zonas com mais bichos.','**Plano livre** · no fim da janela, para qualquer espécie.')+
     h('Sem bicho?')+p('A janela diz o motivo. Coelhos e aves seguem o horário de comer.'),
     h('O cartão do bando')+li('**Na zona** · quantos, o sexo e a idade de cada um.','**★ servem** · quantos cumprem o que a missão pede.','**Ponto de espera** · onde ficar para atirar, com o vento a favor.','[[Ver]] mostra no mapa, [[Teleportar]] leva você e [[Montar mochila]] põe a arma certa.')),
 nota('Nenhum ponto de viagem perto?','O teleporte deixa você no ponto de viagem mais perto da zona. Longe de tudo, monte uma barraca perto da zona e tente de novo.','ocre'))
pag('Espreita em uso','Chegar, esperar e atirar',
 col(ol('**Teleporte.** Você sai no acampamento, na torre, no agente ou na barraca mais perto da zona.',
        '**Siga a rota** marcada no mapa do app e no do jogo. Ela vai contra o vento.',
        '**Agache** nos últimos 300 metros e entre devagar no círculo.',
        '**Ouça o resumo**: o app diz se o vento ajuda e se o bando continua na zona.',
        '**Espere no ponto** e escolha o animal pelo binóculo.'),
     h('No cartão da espreita')+li('Os horários em que você e o bando chegam.','Se o ponto enxerga a zona e se a sua arma dá conta.','[[Viagem rápida]] e os minutos a pé.','[[Tirar espreita]] apaga tudo do mapa.')+
     h('Missão com animal certo')+p('A espreita fica onde ele está e muda junto quando ele muda de lugar.')),
 h2('O que pode mudar no caminho'),
 tab(('Aconteceu','O que o app faz'),
   ('O bando saiu antes de você chegar','Avisa e sugere outro bando, com o botão para ir até ele'),
   ('Só ficaram bichos que não servem','Avisa e procura outra zona'),
   ('O vento virou contra você','Diz ao chegar, para você dar a volta'),
   ('Você abateu o animal da missão','Encerra a espreita. O relatório fica em Animais › Diário › Espreitas'),w=('70mm','auto')),
 col(nota('Descanso do bando','O mesmo bando só volta à lista depois de 3 dias do jogo.','ocre'),
     nota('Sem Espreita?','Ela fica desligada no modo raiz e enquanto a História está em andamento.','ocre')),
 foto('t:20261202_210951','Chegar antes do bando é metade da caçada.','50% 55%'))
pag('Andar pela reserva','Pino, andar sozinho, barracas, carro e tempo',
 col(h('Pino e rota')+p('Clique num ponto do mapa. O app traça o caminho pelas estradas e trilhas, desviando de rio e de morro impossível.')+
     h('Andar sozinho · F6')+p('Com um pino no mapa, aperte {{F6}} no jogo. O personagem segue a rota. {{Shift}} corre; {{S}}, {{W}} ou {{F6}} param. Pare antes de chegar perto dos bichos: ele não agacha.')+
     h('Carro · F8')+p('Traz o seu carro para o lado, a até 60 m de um acampamento, torre, agente ou barraca. O jogo só cria o carro perto da sede: com **Passar pela sede ao entrar** ligado, o app leva você até lá ao entrar na reserva e traz de volta.')+
     h('Viagem rápida')+p('Clique num acampamento, torre, agente ou barraca e toque em viajar.'),
     '<div style="height:.1mm"></div>'+img('mapa_perto',(120,396,868,840),'Você, os dois cães e as zonas em volta.',mw=748)),
 h2('Barracas de viagem','os seus próprios pontos'),
 tres('Criar pontos de viagem perto das zonas boas.','Botão [[Barraca]] no mapa: monta a 10 m à sua frente, por $300 do jogo.','Longe dos pontos do jogo. Até 15 por reserva.'),
 col(li('**Ir** · clique na barraca, no app ou no mapa do jogo.','**Trazer o carro para cá** · ele aparece ao lado dela.','**Desmontar** · tira do app e do jogo.','**Lona** · deserto, camuflada ou verde, uma por reserva, em Ajustes › No jogo.'),
     nota('Monte em chão plano','Logo depois de um teleporte a barraca nova leva até 1 minuto e meio para aparecer no jogo. Espere: não compre outra.','ocre')),
 h2('Passar o tempo'),
 img('tempo',(84,286,1192,586),'Clique no dia e hora da barra do mapa. O jogo mostra a tela do tempo passando, como ao dormir no acampamento.'),
 )
pag('Cães','Até três em campo, comandados pelo app',
 tres('Dar ordens ao cão sem abrir a roda do jogo.','Clique no ícone de um cão no mapa.','Na torre ou no esconderijo, e quando o cão está longe.'),
 col(img('v:073',(60,0,900,770),'Os comandos. Para mandar a um ponto, toque no mapa.',mw=840),
     li('**Vem · Junto · Fica · Traz · Rastrear · Examinar · Carinho** · os comandos do jogo.','**Comando da raça** · um botão para cada raça que está com você: Acuar, Perseguir, Procurar e apontar.','**Lá: onde você mira** · manda o cão para o lugar que você está olhando.','**Traz, de dentro da torre** · ele busca todos os bichos que você abateu, um por vez.','**Avisos** · cão machucado ou cansado. Cansado, ele pode recusar até a energia voltar.'),w='82mm 1fr'),
 col(h('Quem faz o quê')+tab(('Raça','Especialidade'),('Labrador','Busca a caça abatida'),('Coonhound · Foxhound','Acuam caça pequena, aves e caça grande'),('Bávaro','Segue o sangue; acua caça grande'),('Beagle','Persegue e acua caça pequena'),('Braco','Procura e aponta aves'),w=('38mm','auto')),
     h('Dois ou três cães')+p('Todos contam. Num contrato com cão, basta que um deles seja do tipo pedido.')+h('Alcance maior')+p('Em Ajustes › No jogo: até 150 m o cão ouve você, fareja, acua e busca. Vale na hora.')),
 h2('Ficha de cada cão','em Caçadas › Recordes › Cães'),
 img('cac_caes',(112,296,852,610),'Buscas, acuados, rastreios, abates junto e as conquistas de cada um.',mw=700,st='width:128mm;margin:0 auto'))
pag('Cães por voz','Fale com o cão, sem tirar a mão do mouse',
 tres('Mandar no cão falando.','Ajustes › Voz e Earl › **Comandos do cão por voz**. No jogo, segure a tecla, espere o bipe e fale.','Sempre que quiser. Use fone com microfone.'),
 col(tab(('Fale','O cão faz'),
   ('“vem”, “aqui”, “volta”','Vem até você'),('“junto”, “do meu lado”','Anda do seu lado'),('“fica”, “espera”, “parado”','Fica onde está'),('“vai lá”, “vai ali”','Vai para onde você mira'),('“examina”','Procura na região, mesmo sem rastro'),('“muito bem”, “bom garoto”','Recebe carinho'),
   ('“busca”, “traz” · Labrador','Traz a caça abatida'),('“pega” · Coonhound e Foxhound','Acua'),('“cheira isso”, “rastro” · Bávaro','Segue o sangue'),('“procura”, “aponta” · Braco','Procura e aponta'),('“persegue”, “toca” · Beagle','Persegue e levanta a caça'),w=('52mm','auto')),
  h('Os bipes')+li('**Agudo** · comando enviado.','**Grave** · não entendeu. O aviso do app mostra o que foi ouvido.')+
  h('A tecla')+p('Vem no {{N}}. Troque em Ajustes: o app mostra primeiro as que o seu jogo não usa, incluindo os botões laterais do mouse. [[Escolher apertando]] reconhece a tecla que você apertar.')+
  h('Assobio')+p('Assobiar também chama o cão.'),w='1.15fr 1fr'),
 col(nota('“Vai lá” pede certeza','Para não confundir com “vem”, ele só vale quando a fala sai clara.','ocre'),
     nota('Duas teclas diferentes','A tecla do cão e a de falar com o Earl precisam ser diferentes.','ocre')),
 nota('Funciona sem internet','O cão usa o reconhecimento de fala do próprio Windows, em português. Com a chave do Gemini, o app tenta de novo quando o Windows não entende.','verde'),
 foto('v:072','Uma palavra e ele já sabe o que fazer.','50% 45%'))
pag('Dentro do jogo','Os avisos do jogo, mais completos',
 tres('Ver mais informação sem tirar o olho da caçada.','Já vem ligado. Cada tipo liga e desliga em Ajustes › No jogo.','Sempre. Nada disso pausa ou cobre o jogo.'),
 col(img('v:041',None,'Som · o que quer dizer e o que fazer.',mw=900),img('v:043',None,'Zona · quantas você já achou e uma dica.',mw=900),img('v:045',None,'Bandos · o que o app acabou de aprender.',mw=900),w='1fr 1fr 1fr'),
 h2('A ficha na tela de abate'),
 col(li('**Tiro fatal** · onde a bala pegou, com distância, vento e calibre.','**Genética e potencial** do animal.','**Bando** · quantos ficaram.','**Depois do tiro** · quanto ele correu e em quanto tempo caiu.','**Vale empalhar?** · o aviso verde aparece quando o troféu merece.')+
          h('Card da pegada')+p('Ao rastrear, mostra o sexo, a faixa de idade e o peso aproximado de quem deixou a marca.')+h('Card de missão cumprida')+p('Quando um contrato termina, quem pediu agradece no meio da tela, depois da tela de abate.'),
     h('Contratos na tela')+p('Os contratos do app aparecem na caixa de objetivos do jogo, com o progresso.')+
     '<div style="height:3mm"></div>'+nota('Foto do troféu · F9','Aperte {{F9}} com o troféu na frente. A interface some, a foto sai limpa e vai para a Sala de troféus. Funciona no campo e no casarão.','escura')),
 foto('j:f8_passe_pela_sede.jpg','Os cards do app aparecem no canto da tela, sem pausar o jogo.','100% 40%'))
pag('Câmeras de trilha','Fotos de quem passa, mesmo com você longe',
 tres('Saber que animais passam num lugar, e a que horas.','Compre em Animais › Câmeras. No jogo, perto de uma zona e de costas para ela, aperte {{F5}}.','Em zonas de comer e beber de animal médio ou grande, como veado e alce.'),
 col(img('cam2',(276,608,1612,1640),'Animais › Câmeras: as fotos de cada câmera, com o dia e a hora.',mw=1000),
     h('Pôr e tirar')+li('{{F5}} põe a câmera, virada para você. A próxima página mostra o lugar certo.','**Com árvore** a até 3 m à sua frente, ela vai no tronco. **Sem árvore**, vai numa estaca.','Na câmera, {{E}} mostra as fotos e **segurar** {{E}} tira a câmera, sem custo.','O botão [[Câmera]] da barra do mapa faz o mesmo que o {{F5}}.','São até 10 por reserva.')+
     h('Os dois tipos')+li('**Simples** · guarda as fotos até você ir buscar.','**Com sinal** · manda a foto na hora, para o app.'),w='104mm 1fr'),
 h2('O que ela registra'),
 col(li('Fotografa quem passa a até **25 m** dela (**20 m** de noite). Você pode estar em qualquer ponto da mesma reserva.','Se a foto não sai, ela tenta de novo enquanto o bando estiver ali.','Quem passou sem foto aparece no **relatório** da câmera.','**Detalhes** · toque na foto: espécie, sexo, idade aproximada e zona.'),
     li('**Tentativas de foto** · quando a foto não sai, diz quem estava em volta e o que faltou: atrás da câmera, longe, tapado.','**Avisar no jogo o que importa** · um aviso quando passa um animal que vale a pena.','**Fotos por dia** · quantas cada câmera tira, no dia do jogo.','O aviso e o limite de fotos ficam em Ajustes › No jogo › Câmeras de trilha.')),
 foto('t:20261128_080832','','50% 50%'))
def desenho_camera():
    import math
    m=20; cx,cy=62,222; hx=cx+1.8*m; zx=hx+12.5*m
    def arco(r,g=26): a=math.radians(g); return cx+r*m*math.cos(a),cy-r*m*math.sin(a),cy+r*m*math.sin(a)
    x,y1,y2=arco(25); u,v1,v2=arco(20)
    t=lambda X,Y,s,extra='':f'<text x="{X}" y="{Y}" {extra}>{s}</text>'
    bichos=''.join(f'<ellipse cx="{zx+a}" cy="{cy+b}" rx="11" ry="5.5" transform="rotate({g} {zx+a} {cy+b})" fill="#6b4226"/><circle cx="{zx+a+11*math.cos(math.radians(g))}" cy="{cy+b+11*math.sin(math.radians(g))}" r="4" fill="#6b4226"/>' for a,b,g in ((-22,-26,30),(22,-8,160),(-6,26,80)))
    return f"""<svg viewBox="0 0 640 446" style="display:block;width:100%;background:#e4dabc;border:.45mm solid #3a2115;border-radius:1.4mm" font-family="Os" font-weight="700" font-size="17" fill="#3a2115">
<path d="M{cx} {cy} L{x} {y1} A{25*m} {25*m} 0 0 1 {x} {y2} Z" fill="#f0c14b" fill-opacity=".38" stroke="#a5431b" stroke-width="2"/>
<path d="M{u} {v1} A{20*m} {20*m} 0 0 1 {u} {v2}" fill="none" stroke="#a5431b" stroke-width="2" stroke-dasharray="7 6"/>
<circle cx="{zx}" cy="{cy}" r="62" fill="#9fb56f" fill-opacity=".75" stroke="#4f7d2a" stroke-width="2.5"/>{bichos}
{t(zx,cy-74,'Zona','text-anchor="middle" fill="#37601a" font-size="19"')}
<rect x="{cx-9}" y="{cy-9}" width="18" height="18" rx="2" fill="#6b4226" stroke="#3a2115" stroke-width="2"/><rect x="{cx+7}" y="{cy-6}" width="8" height="12" fill="#3a2115"/>
<circle cx="{hx}" cy="{cy}" r="10" fill="#a5431b" stroke="#fff" stroke-width="2"/><path d="M{hx-13} {cy-7} l-9 7 l9 7z" fill="#a5431b"/>
<path d="M{cx} {cy-16} V130" stroke="#3a2115" stroke-width="1.6"/>{t(14,100,'Câmera na estaca')}{t(14,121,'ou no tronco')}
<path d="M{hx} {cy+14} V{cy+44}" stroke="#3a2115" stroke-width="1.6"/>{t(14,cy+62,'Você, de costas')}{t(14,cy+83,'para a zona')}
<path d="M{hx} {cy+156} H{zx}M{hx} {cy+148} v16M{zx} {cy+148} v16" stroke="#3a2115" stroke-width="2"/>{t((hx+zx)/2,cy+182,'10 a 15 m','text-anchor="middle"')}
{t(cx+22.5*m,cy+4,'25 m','text-anchor="middle" fill="#a5431b"')}{t(cx+22.5*m,cy+24,'de dia','text-anchor="middle" fill="#a5431b" font-size="15"')}
{t(cx+17*m,cy+86,'20 m','text-anchor="middle" fill="#a5431b"')}{t(cx+17*m,cy+106,'de noite','text-anchor="middle" fill="#a5431b" font-size="15"')}
</svg>"""
pag('Onde pôr a câmera','Seis passos para ela ver o bando',
 col('<figure>'+desenho_camera()+'<figcaption>Vista de cima. A parte amarela é o que a câmera enxerga.</figcaption></figure>',
     h('A regra')+p('A câmera fica **virada para você**. Por isso você fica entre ela e a zona, de costas para a zona.')+
     '<div style="height:2.5mm"></div>'+nota('Ela não assusta','Os animais não fogem da câmera nem da estaca. De você, fogem.','verde')+
     '<div style="height:2.5mm"></div>'+nota('No app também','Os mesmos passos estão em Animais › Câmeras, no quadro **Onde e como pôr a câmera**.','ocre'),w='112mm 1fr'),
 h2('Passo a passo'),
 col(ol('**Escolha a zona.** De comer ou beber, de animal médio ou grande, como veado e alce.','**Vá quando o bando não estiver lá.** A agenda da espécie mostra os horários.','**Fique a 10 a 15 m do centro da zona**, de costas para ela.'),
     ol('**Aperte {{F5}}.** Com árvore a até 3 m à sua frente, ela vai no tronco. Sem árvore, vai na estaca.','**Confira a foto de teste** em Animais › Câmeras. A zona tem que aparecer atrás de você.','**Saiu torta?** Fique onde quer fotografar, olhe para a câmera e toque em [[Virar para mim]].').replace('<ol>','<ol style="counter-reset:o 3">')),
 h2('Nenhuma foto?'),
 tab(('O que pode ser','O que fazer'),
  ('A zona está a mais de 25 m da câmera','Segure {{E}} na câmera: ela volta para o estoque sem custo. Ponha mais perto.'),
  ('Ela só aponta para zona de ave ou bicho pequeno','O jogo só cria esses bichos perto de você: coelho a uns 300 m, pato a uns 750 m. O app avisa quando é o caso. Prefira uma zona de veado ou alce.'),
  ('Você passou o tempo do jogo','Passar o tempo não dá foto. O relatório diz quem passou nessas horas.'),
  ('O jogo ou o app estava fechado','A câmera só funciona com os dois abertos e você na mesma reserva.'),w=('38%','62%')),
 foto('t:20261129_000443','','50% 62%'))
pag('Comedouros','Os animais vêm até você',
 tres('Chamar os animais para um lugar escolhido, sem som nenhum.','Ligue em Ajustes › No jogo › **Comedouros (em teste)**; vem desligado. Na reserva, aperte {{F3}}.','Em terreno plano e aberto, com uma estrutura de caça por perto.'),
 col(img('j:f3_comedouros.jpg',None,'A tela da F3, dentro do jogo. Vem marcado o último modelo que você usou.',mw=1000),
     h('Montar')+ol('Olhe para onde quer o comedouro e aperte {{F3}}.','Clique num **modelo**. Ele fica marcado como ESCOLHIDO.','Clique em [[COLOCAR]]. Ele aparece 10 m à sua frente, em alguns segundos.')+
     '<div style="height:1.6mm"></div>'+p('Para fechar sem gastar: clique fora, {{F3}} de novo ou {{Esc}}. O botão [[Comedouro]] da barra do mapa, no app, faz o mesmo.')+
     h('Tirar')+p('No mapa do app, toque no ícone dele › [[Desmontar]]. O dinheiro não volta.'),w='106mm 1fr'),
 tab(('Modelo','O que é','Quem ele chama'),
  ('**Uapiti e veados**','Tambor de milho com funil','Uapiti, veado-mula e veado-de-cauda-branca'),
  ('**Urso**','Tambor deitado, com pão e fruta','Urso-negro'),
  ('**Lobos**','Carcaça de uapiti presa com toras','Lobo-cinzento'),
  ('**Javali e queixada**','Barril furado, com milho e frutas','Porco-feral e queixada'),
  ('**Antílopes e carneiros**','Feno, ração, blocos de sal e água','Nilgai, órix, antilocapra, carneiro-selvagem e aoudad'),
  ('**Felinos, coiote e raposa**','Caça pendurada e carcaça','Lince, puma, coiote e raposa'),w=('46mm','62mm','auto')),
 nota('Contrato que proíbe chamariz','O animal que veio pelo comedouro pode não valer. Leia as condições antes de atirar.','ocre'),
 foto('j:comedouro_felino.jpg','','50% 82%'))
def desenho_comedouro():
    cx,cy=330,214
    t=lambda X,Y,s,extra='':f'<text x="{X}" y="{Y}" {extra}>{s}</text>'
    def bicho(x,y,g): return f'<g transform="translate({x} {y}) rotate({g})" fill="#6b4226"><ellipse rx="12" ry="6"/><circle cx="13" r="4.5"/></g>'
    seta=lambda x1,y1,x2,y2:f'<path d="M{x1} {y1} L{x2} {y2}" stroke="#4f7d2a" stroke-width="2.5" stroke-dasharray="7 6" marker-end="url(#s)"/>'
    return f"""<svg viewBox="0 0 640 430" style="display:block;width:100%;background:#e4dabc;border:.45mm solid #3a2115;border-radius:1.4mm" font-family="Os" font-weight="700" font-size="17" fill="#3a2115">
<defs><marker id="s" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0 L10 5 L0 10 z" fill="#4f7d2a"/></marker></defs>
<circle cx="{cx}" cy="{cy}" r="196" fill="#9fb56f" fill-opacity=".34" stroke="#4f7d2a" stroke-width="2.5"/>
<circle cx="{cx}" cy="{cy}" r="34" fill="#f0c14b" fill-opacity=".6" stroke="#a5431b" stroke-width="2"/>
<rect x="{cx-9}" y="{cy-9}" width="18" height="18" rx="3" fill="#3a2115"/>
{t(cx-44,cy+7,'Comedouro','text-anchor="end" font-size="19"')}
{bicho(236,92,48)}{bicho(264,72,50)}{bicho(214,68,48)}{seta(262,112,302,170)}{bicho(484,150,160)}{bicho(498,184,170)}{seta(464,164,384,196)}
<path d="M{cx} {cy+42} V{cy+128}" stroke="#a5431b" stroke-width="2"/><path d="M{cx-8} {cy+42} h16M{cx-8} {cy+128} h16" stroke="#a5431b" stroke-width="2"/>{t(cx+14,cy+92,'70 a 100 m','fill="#a5431b"')}
<rect x="{cx-15}" y="{cy+136}" width="30" height="30" fill="#a5431b" stroke="#3a2115" stroke-width="2"/><circle cx="{cx}" cy="{cy+151}" r="7" fill="#fff"/>
{t(cx+26,cy+157,'Você, na estrutura')}
{t(14,30,'Os animais','fill="#37601a" font-size="19"')}{t(14,52,'vêm da região','fill="#37601a" font-size="15"')}
{t(cx+42,cy+30,'ficam em volta','fill="#a5431b" font-size="15"')}
</svg>"""
pag('Onde montar o comedouro','O lugar, a distância e o que fazer se ninguém vier',
 col('<figure>'+desenho_comedouro()+'<figcaption>Vista de cima, fora de escala.</figcaption></figure>',
     h('A ideia')+p('Monte no meio da planície e espere na estrutura de caça. Os animais vêm sozinhos e ficam em volta do comedouro, a uns 5 a 20 m.')+
     '<div style="height:2.5mm"></div>'+nota('Fique longe dele','O comedouro não esconde você. A 70 m os animais ficaram calmos em volta; de perto, eles percebem e fogem.','ocre')+
     '<div style="height:2.5mm"></div>'+nota('Chão plano','Em ladeira ele não monta: o app avisa e não cobra. Carneiros e aoudads vivem em encosta; monte na parte plana mais perto deles.','verde'),w='106mm 1fr'),
 h2('Passo a passo'),
 col(ol('**Ache o bando** no mapa do app. Quanto mais perto dele, menor a espera.','**Chegue sem espantar.** Vá a pé, com o vento no rosto.'),
     ol('**Aperte {{F3}}**, escolha o modelo do bicho e toque em [[COLOCAR]].','**Espere na estrutura**, a 70 a 100 m.').replace('<ol>','<ol style="counter-reset:o 2">')),
 h2('Não veio ninguém?'),
 tab(('O que pode ser','O que fazer'),
  ('Não há esse bicho por perto','Confira no mapa do app e monte mais perto do bando. A mais de uns 800 m do comedouro, quase nunca vêm.'),
  ('A isca acabou','O ícone no mapa do app mostra quanto resta. Reponha por $100.'),
  ('Eles se assustaram no caminho','Cheiro, barulho ou tiro. O comedouro volta a atrair em uns 3 minutos: fique parado, com o vento no rosto.'),
  ('Você acabou de viajar','Espere 1 minuto e meio para montar: o jogo ainda está carregando o chão.'),
  ('A {{F3}} não abre nada','Ligue em Ajustes › No jogo. Se acabou de atualizar o app, feche e abra o jogo.'),w=('62mm','auto')),
 foto('j:comedouro_antilope.jpg','','40% 60%'))
pag('Como o comedouro funciona','Preço, isca e quanto tempo esperar',
 h2('As regras'),
 col(li('**Alcance** · animais da região, a até uns 800 m do comedouro.','**Visita** · ficam pelo menos 15 minutos comendo, contados de quando o último do bando chega. Depois seguem a vida.','**Susto** · continuam atentos a você. Cheiro, barulho ou tiro espantam, e o comedouro fica uns 3 minutos sem atrair.','**Silêncio** · os animais atraídos não ficam gritando. O grito de alarme continua: eles perceberam você ou o cão.'),
     li('**Preço** · $500 cada. Até 10 por reserva, a 50 m ou mais um do outro.','**Isca** · dura 3 dias do jogo, contados com você na reserva. Passar o tempo também gasta.','**Repor** · $100. Chegue a menos de 30 m e toque no ícone dele no mapa do app.','**Com você longe** · ele continua chamando enquanto tiver isca. Veja a próxima página.')),
 h2('Quanto demora'),
 tab(('Trecho','O que esperar'),('Até 300 m do comedouro','A parte rápida: uns 2 a 5 minutos, conforme a distância'),('Nos últimos 300 m','Eles vêm andando, no passo de cada um: uns 4 a 5 minutos para veado e antilocapra, uns 8 para coiote e queixada'),('Com você longe','Quase o mesmo: um bando a 740 m do comedouro levou cerca de 10 minutos'),w=('52mm','auto')),
 p('São estimativas: terreno, susto e hora do dia mudam muito. Puma e raposa ainda não foram vistos chegando.'),
 nota('Animal deitado','Quem dorme ou descansa levanta primeiro e vem depois. Um ou outro pode enroscar no caminho e ficar para trás.','verde'),
 nota('O que ele não faz','É só enfeite e chamado: não mexe no save, não cria animais e não deixa você invisível. Desligar em Ajustes tira todos do jogo; eles voltam ao ligar.','escura'),
 foto('j:comedouro_porco.jpg','','50% 60%'))
pag('Comedouro e câmera juntos','Eles comem enquanto você caça em outro lugar',
 tres('Ver quem visita o comedouro sem ficar esperando ao lado dele.','Já vem ligado com os comedouros: Ajustes › No jogo › **Comedouros chamam com você longe**.','Para descobrir quem vive na região, ou deixar um lugar trabalhando enquanto você caça.'),
 img('camfoto',(230,136,2304,1470),'Foto tirada pela câmera com o caçador a 6,4 km dali, e os Detalhes embaixo dela.',mw=1300,st='width:142mm;margin:0 auto'),
 h2('Passo a passo'),
 col(ol('**Monte o comedouro** com {{F3}}, no plano e perto de um bando.','**Afaste-se 10 a 15 m** e fique de costas para ele.','**Aperte {{F5}}.** Use uma câmera **com sinal**: a foto chega na hora.'),
     ol('**Confira a foto de teste.** O comedouro tem que estar no meio dela.','**Vá caçar** a mais de 1 km dali, na mesma reserva.','**Veja as fotos** em Animais › Câmeras.').replace('<ol>','<ol style="counter-reset:o 3">')),
 col(li('**Um bando por vez.** Depois da visita, ele descansa 2 minutos e chama outro.','**Até 4 comedouros** chamam ao mesmo tempo. O jogo e o app precisam ficar abertos.'),
     li('**A isca gasta** como sempre: 3 dias do jogo. Repor custa $100.','**Voltou para perto?** A menos de uns 850 m, ele volta a funcionar do jeito normal.')),
 nota('Câmera de lado não pega','Se a foto de teste não mostra o comedouro, a câmera está virada para outro lugar. Fique onde quer fotografar, olhe para ela e toque em [[Virar para mim]].','ocre'),
 )
pag('Painel e munição no jogo','O app por cima do jogo, sem sair da caçada',
 tres('Arrumar a mochila, comprar e ver as missões sem sair do jogo.','Dentro da reserva, aperte {{Y}}. Para a munição, segure {{T}} por 1 segundo com a arma na mão.','Antes de sair do acampamento, ou no meio da caçada.'),
 img('j:y_mochila.jpg',(218,40,1238,694),'A Mochila do app, aberta com a tecla Y por cima do jogo.',st='width:136mm;margin:0 auto'),
 col(h('O painel · Y')+li('**Mochila** · Mochila, Loja e Caminhonete.','**Missões** · História e Contratos do Earl.','O mouse funciona como no app: trocar, comprar e aceitar.','{{Y}} ou {{Esc}} fecham o painel e você volta ao jogo.')+
     h('A munição · T')+li('Segure {{T}} por 1 segundo, com a arma na mão.','Cada linha é um calibre que você tem, com os animais para que ele serve.','**NA ARMA** marca a munição carregada.','Clique num calibre para trocar. Clique fora para fechar.'),
     img('j:t_municao.jpg',(498,222,958,598),'Segure T: as munições da arma que está na sua mão.',mw=460)+'<div style="height:2.5mm"></div>'+nota('Trocar as teclas','Ajustes › No jogo: **Tecla do painel no jogo** e **Tecla da munição**. [[Escolher apertando]] reconhece a tecla que você apertar.','ocre'),w='1fr 84mm'),
 nota('O resto fica no app','O mapa, os Animais, as Caçadas e os Ajustes continuam só no app, no segundo monitor ou no celular.','verde'))
```

## p2.py
```python
from base import *
parte('Missões')
pag('Contratos do Earl','Trabalhos que pagam em dinheiro do jogo',
 tres('Dar um motivo para cada saída, com dinheiro e reputação de verdade no jogo.','Missões › Contratos do Earl, ou a coluna da direita. Toque em [[Aceitar]].','Antes de sair para caçar. Até 4 na mesa, contando os aceitos.'),
 img('ofertas',(104,300,1244,790),'As ofertas do dia: quem pede, por quê, o que fazer e quanto paga.'),
 col(li('**Outro** · troca aquela oferta.','**Trocar todos** · renova a mesa inteira.','**Etiqueta** · Médio e Difícil pagam mais e podem cobrar uma taxa para começar.','**Em andamento** · o progresso de cada um, com pino no mapa e [[Abortar]].'),
     li('**Por reserva** · os do Texas só contam no Texas.','**Valor ajustado** · sobe quando a reserva precisa daquele serviço.','**Contratos do jogo** · aparecem junto, com a etiqueta JOGO.','**Setup** · ao aceitar, o app oferece trocar de arma se você tiver uma melhor salva.')),
 nota('Modo raiz paga mais','Contrato aceito e terminado com o modo raiz ligado paga 25% a mais. Veja em Ajustes, no fim do guia.','verde'),
 foto('v:091','','50% 45%'))
pag('Cumprir e receber','O app confere sozinho e o jogo paga',
 col(ol('**Aceite** e leia as condições com calma.','**Cace.** Abate, marcação no binóculo e visita contam sozinhos.','**Recolha o animal.** É aí que o abate vale.','**Receba.** O dinheiro e a reputação entram no jogo na hora.'),
     nota('Não contou?','O app avisa o que faltou: outro cão, fora da área, arma ou distância diferente. O contrato continua aberto.','ocre')+'<div style="height:2.5mm"></div>'+nota('Abortar tem custo','Metade da reputação e 10% do valor. O agente só volta a oferecer no dia seguinte do jogo.','ocre')),
 tab(('Tipo','Quem ganha reputação','O que pede'),
  ('Abate com condições','Atirador · Açougueiro','Distância, um tiro só, tipo de arma, sexo, idade, calibre, sem ser percebido…'),
  ('Abate limpo','Atirador','Um tiro só, em órgão vital'),
  ('Censo e visita','Guarda-florestal','Marcar animais no binóculo ou ir a lugares do mapa'),
  ('Descarte e plano de abate','Guarda-florestal','Tirar animais fracos ou seguir o Manejo'),
  ('Predadores','Guarda-florestal','Abater na área da ameaça'),
  ('Rodízio de área','Guarda-florestal','Caçar longe das zonas cansadas'),
  ('Encomenda do açougue','Açougueiro','Carne de uma espécie, ou várias em poucos dias'),
  ('Com o cão','O que o contrato mostrar','O cão certo junto: busca, acuado ou rastro'),
  ('Com comedouro','O que o contrato mostrar','Montar o comedouro certo e abater ou contar os animais a até 80 m dele'),
  ('Caça pequena','Açougueiro','Coelhos, lebres e aves'),w=('42mm','42mm','auto')),
 h2('Reputação','com cada agente'),
 img('reputacao',(106,366,1236,736),'Cada agente tem o seu nível. Quanto maior, melhores as ofertas e mais itens liberados na loja da reserva.'),
 )
pag('Moradores e ameaças','Quem pede, quem agradece e onde vale',
 col(h('Pedidos dos moradores')+p('Cada contrato vem de alguém da região: Nora, do armazém; Dona Marta, da pousada; Velho Sam, o marceneiro; Hank e outros. Cada um conta por que precisa de você.')+p('Com a chave do Gemini os pedidos são sempre novos. Sem ela, os contratos vêm sem a história do morador.'),
     h('Card de missão cumprida')+p('Aparece no jogo depois da tela de abate, com o agradecimento, o pagamento e a reputação. Com a chave, o morador fala, cada um com a sua voz.')+p('Liga e desliga em Ajustes › No jogo (card) e Voz e Earl (voz).')),
 h2('Área da ameaça','nos contratos de predador'),
 tres('Resolver o problema onde ele está: o lobo que ronda o rebanho, o urso perto da estrada.','Aceite o contrato e veja o **círculo no mapa**. É ali que o predador está agora.','Contratos de predador, inclusive os com cão.'),
 col(li('**Só vale dentro do círculo.** Fora dele, o app diz a que distância você ficou.','**Atirou dentro e ele correu?** Continua valendo.'),
     li('**A ameaça anda.** Se os predadores forem embora, o círculo muda de lugar e o app avisa.','**Ver no mapa** leva você até a área.')),
 nota('Com o cão','Leve o cão que o contrato pede e deixe ele acuar antes do tiro. Com dois ou três cães em campo, basta um deles ser do tipo certo.','verde'),
 foto('t:20261208_201248','','50% 42%'))
pag('Veterano e temporada','As duas ofertas que não esperam',
 h2('Missão urgente do veterano'),
 tres('Não perder um grande troféu que está prestes a morrer de velhice.','O Earl oferece quando acontece. É a única oferta falada. Toque em [[Aceitar]].','Na hora: o prazo é de 3 dias do jogo.'),
 col(ol('Aceite. O app marca onde ele está e resume a zona em voz alta.','Toque em [[Teleportar]] e em [[Montar mochila]].','Confira a ficha no binóculo: tem de ser aquele animal.','Na tela de abate, escolha **Taxidermia**. A missão fecha sozinha.'),
     li('O pagamento já inclui o preço da taxidermia.','Vale mesmo em defeso, sem multa do fiscal.','Desistir não custa nada.','Se ele morrer de velho antes, a missão acaba.')+'<div style="height:2.5mm"></div>'+nota('Quem ainda está vivo?','Em Animais › Manejo, a lista **Vão morrer de velho** mostra os machos bons no fim da vida.','verde')),
 h2('Temporada'),
 col(img('mapa',(884,350,1244,496),'A faixa da temporada, no alto das ofertas.',mw=600),
     li('Uma espécie paga **30% a mais** em todos os contratos do app.','Metade da mesa passa a ser dela, com agentes variados.','Troca na virada do ano dos animais. A faixa diz quanto falta.','A espécie da vez segue o que a reserva precisa: predadores demais, por exemplo, viram temporada de predador.'),w='74mm 1fr'),
 foto('v:083','Alguns troféus só aparecem uma vez.','50% 35%'))
pag('História: A Linhagem','12 capítulos e 74 missões, no seu save de sempre',
 tres('Viver uma campanha com começo, meio e fim, entre o Colorado e o Texas.','Missões › História › [[Iniciar história]]. Ela começa no Colorado.','Quando quiser. Dá para pausar e voltar no mesmo ponto.'),
 col(h('Como anda')+li('**Uma missão de cada vez.** A próxima abre quando você termina a atual.','**O cartão da missão** diz quem pede, por quê, a reserva, o animal, a arma e a roupa.','**Decisões** mudam o rumo e não têm volta. São quatro finais.','**Caça livre** · outras espécies podem ser abatidas à vontade.'),
     h('Kit e roupa')+li('Botões montam a mochila e vestem a roupa que a missão pede.','O que faltar é comprado na loja do jogo, com a sua confirmação.','Faltou dinheiro? O Earl adianta e desconta das próximas.')+h('Ouvir')+p('Com a chave do Gemini, o botão [[Ouvir]] lê as telas em voz alta, com uma voz para cada personagem.')),
 nota('Antes de começar','O app guarda uma cópia do save do dia. Para voltar a esse ponto: Ajustes › Carreira › **História: voltar para a cópia**, no PC e com o jogo fechado. Tudo o que veio depois se perde.','ocre'),
 foto('f:Pinturas_no_jogo.jpg','A estrada até o Colorado começa aqui.','50% 60%',(0,62,800,520)))
pag('História em uso','Medalhas, ajuda do mapa e o “Quase valeu”',
 col(tab(('Medalha','Como ganhar'),('**Bronze**','Cumprir a missão'),('**Prata**','Cumprir com um dos dois extras'),('**Ouro**','Cumprir com os dois extras'),w=('24mm','auto'))+
     h('O mapa durante a história')+p('Os filtros de animais, bandos, manejo e a Espreita ficam desligados. O círculo da missão é a dica. Ligar a ajuda é permitido, mas aquela missão vai no máximo até a prata.'),
     h('Quase valeu')+p('Acertou o animal, mas faltou algo? A lista em História › Tabelas diz o quê: a munição, a distância, a área em que ele estava, a roupa ou o cão.')+
     h('Antes de atirar, confira')+li('A **arma e a munição** do cartão.','A **área**: comendo, bebendo ou descansando são zonas diferentes.','Os **dois extras**, para o ouro.')),
 h2('Pausar, reler e recomeçar'),
 col(li('**Pausar** · os filtros do mapa voltam e a missão fica parada.','**Retomar** · volta à mesma missão.'),
     li('**Capítulos** · relê as aberturas e os finais já lidos.','**Cards** · o resumo de cada capítulo, para salvar ou mandar.','**Caderno** · as páginas achadas e as suas escolhas.')),
 nota('Trocou a munição no app?','Com a arma na mão, o app guarda e puxa a arma sozinho. Com ela guardada, a munição nova já vale ao puxar.','verde'),
 foto('t:20261202_214458','','50% 35%'))
# ---------------------------------------------------------------- Parte 4
parte('Falar com o Earl')
pag('Chave grátis do Gemini','Liga a voz do Earl, dos moradores e da História, em 2 minutos',
 tres('Fazer o Earl falar e ouvir você, dar voz aos moradores e narrar a História.','Crie a sua chave grátis no site do Google e cole em Ajustes › Voz e Earl.','Uma vez só. Sem a chave, o resto do app funciona normalmente.'),
 h2('Passo a passo','no navegador do PC e depois no app'),
 col(ol('No navegador, abra **aistudio.google.com/apikey** e entre com a sua conta Google.',
        'Clique em **Create API key** (Criar chave de API). Se pedir, dê um nome, como Earl, e escolha ou crie um projeto.',
        'Clique em **Create key** e depois no ícone de copiar, ao lado da chave.',
        'No app, abra **Ajustes › Voz e Earl**. Cole a chave no campo **Chave do Gemini** e toque em [[Salvar chave]].',
        'Toque em [[Testar a chave]]. Se estiver certa, o app avisa na hora.',
        'Ligue **Pergunte ao Earl** e escolha a tecla para falar com ele.'),
     img('aj_voz',(636,206,1164,532),'É aqui que a chave entra: Ajustes › Voz e Earl.',mw=528)+'<div style="height:2.5mm"></div>'+nota('É de graça','O plano grátis não pede cartão. Tem um limite de uso por dia, que volta por volta das 5h da manhã. Acabou? O app segue sem voz até lá.','verde'),w='1fr 84mm'),
 col(nota('Cada um com a sua','Não use a chave de outra pessoa nem passe a sua. Ela fica só no seu PC, e o limite do dia é dela.','ocre'),
     nota('O que vai para o Google','A sua pergunta e o que o app sabe do jogo. Na conta grátis o Google pode usar isso para melhorar os produtos dele.','ocre')),
 nota('Esqueceu algum passo?','Enquanto a chave não está salva, o próprio campo mostra **Como conseguir a chave grátis**, com estes mesmos passos.','verde'),
 col(h('O que a chave liga')+li('Pergunte ao Earl, por voz ou escrito.','A narração da História.','Os pedidos dos moradores e o agradecimento falado.'),
     h('&nbsp;')+li('Os avisos da espreita com a voz do Earl.','A ajuda nos comandos do cão, quando o Windows não entende.','Sem a chave, tudo isso fica mudo; o resto funciona.')))
pag('Ajustes da voz','Tudo o que a chave liga, numa tela só',
 img('aj_voz',(112,40,1160,716),'Ajustes › Voz e Earl. A chave fica à direita, no alto.'),
 col(h('Pergunte ao Earl')+li('**Tecla para perguntar** · segure no jogo, espere o bipe e fale.','**O Earl fala a resposta no PC** · desligado, a resposta vem só escrita.','**O Earl também faz o que você manda** · arruma a mochila, aceita contrato, marca no mapa.','**Ou escreva a pergunta** · para quem não tem microfone.'),
     h('Chave do Gemini')+li('[[Salvar chave]] e [[Testar a chave]].','**Conexão sempre ligada** · respostas mais rápidas.','**Uso do Gemini hoje** · quantos pedidos você já fez; zera às 5h.')),
 col(h('O que mais usa a sua chave')+li('Narração da História, no app e dentro do jogo.','Avisos falados com a voz do Earl.','Ajuda nos comandos do cão, quando o Windows não entende.','Contratos com pedido de morador e o agradecimento falado.'),
     h('Volume')+p('Um controle para cada voz do PC. Ao soltar, toca uma fala no volume novo, sem gastar a chave.')+h('Comandos do cão por voz')+p('Ficam mais abaixo, na mesma tela, com a tecla do cão. Funcionam sem a chave.')),

 )
def frases(*x): return ''.join(f'<div class="fr">“{i}”</div>' for i in x)
pag('Perguntar e mandar','Segure a tecla, espere o bipe, fale e solte',
 tres('Tirar dúvida ou arrumar o equipamento sem sair do jogo.','No jogo, segure a tecla que você escolheu, espere o bipe, fale e solte.','A qualquer hora. O Earl só fala quando você pergunta.'),
 col(h('Pergunte')+frases('Onde tem um veado macho jovem com 48 quilos ou mais?','Onde come o uapiti a esta hora?','Qual arma eu uso para lobo?','De onde vem o vento?','Esse tiro foi bom?','O que falta na minha missão?','Qual contrato paga melhor hoje?','Quanto o bisão vale empalhado?','Quem é a Nora?'),
     h('Mande')+frases('Troca a arma do espaço 1 para espingarda com munição para faisão','Põe munição de uapiti no rifle','Tira a luneta do espaço 2','Põe o chamador de pato no espaço 5','Monta a mochila para lobo','Monta a mochila da missão','Veste a roupa da missão','Aceita o contrato do lobo','Marca no mapa o carneiro mais perto','Marca esse','Desfaz')),
 h2('Como ele trabalha'),
 col(li('**Muda só o que você pedir.** O resto da mochila fica como está.','**Faltou algo?** Ele diz o preço e só compra depois do seu “sim”.','**“Desfaz”** volta a mochila para como estava antes.'),
     li('**Na História**, ele só fala do que você já descobriu.','**Sem microfone?** Escreva a pergunta em Ajustes › Voz e Earl.','**Não entendeu?** Fale o nome inteiro do animal ou da arma.')),
 nota('Conexão sempre ligada','Deixa as respostas mais rápidas e com a voz do Earl. Se a internet cair, ela volta sozinha. Fica em Ajustes › Voz e Earl.','verde'),
 foto('v:075','“O vento não mente. Quem mente é caçador apressado.”','50% 60%'))
# ---------------------------------------------------------------- Parte 5
parte('Equipamento')
pag('Mochila','Arma, munição e equipamento certos para cada caçada',
 tres('Ver e arrumar a mochila do jogo pelo app.','Mochila › Mochila, dentro de uma reserva. As trocas vão direto para o jogo.','Antes de sair e ao aceitar um contrato.'),
 img('mochila1',(130,196,848,836),'1 · O que você vai caçar: espécies e contratos.',mw=718,st='width:112mm;margin:0 auto') if False else col(img('mochila',(112,190,852,840),'Verde é o que serve para o que você escolheu.',mw=740),
  h('1 · O que você vai caçar?')+p('Procure a espécie ou marque os contratos. O app diz quanto a sua mochila já cobre e o que falta.')+
  h('2 · Sua mochila no jogo')+p('Espaços 1 e 2 são as armas; 3 a 8, os equipamentos. Cada arma mostra os calibres que você tem e onde o jogo permite usar.')+
  h('Montar mochila automática')+p('Sugere a arma, o calibre, o chamador e o chamariz. Você confirma ou descarta um a um.')+
  h('Trocar · Tirar · Acessórios')+p('Mira, silenciador, freio de boca e bipé, por arma.'),w='104mm 1fr'),
 col(h('Setups')+p('Arrumou do seu jeito? Dê um nome e toque em [[Salvar setup atual]]. Um toque põe tudo de volta. [[Setup anterior]] desfaz a última troca.'),
     h('Munição')+p('[[Recarregar munição]] enche as armas. Ao entrar com pouca, o app oferece a recarga. Trocar a munição com a arma na mão vale já no próximo tiro.')),
 nota('Luneta na tecla H','Com a arma na mão, aperte {{H}}: a luneta sai e você mira com a mira aberta. {{H}} de novo e a mesma luneta volta. Funciona até dentro de torre e esconderijo. A tecla troca em Ajustes › No jogo.','escura'),
 foto('v:092','','50% 32%'))
pag('Loja e licenças','Comprar sem ir até a loja do jogo',
 tres('Comprar roupa, arma, munição, acessório, equipamento e licença.','Mochila › Loja. Toda compra pede confirmação e usa o seu dinheiro do jogo.','Para melhorar a camuflagem ou completar a mochila.'),
 h2('Roupas e camuflagem'),
 col(img('v:055',(0,0,2120,1280),'A sua camuflagem agora e as peças que você veste.',mw=1300),
     p('Três notas mostram o quanto os bichos **veem**, **ouvem** e **cheiram** você. Quanto maior, melhor.')+'<div style="height:1.5mm"></div>'+li('Somam as seis peças: blusa, calça, calçado, luvas, cabeça e mochila.','O catálogo traz as mesmas notas em cada peça, para comparar antes de comprar.','Agachar, andar devagar e o vento contam por fora.'),w='108mm 1fr'),
 h2('Licenças'),
 col(li('Cada licença vale para um número de animais, naquela reserva.','Os quadradinhos verdes são os que ainda restam.','O jogo só vende **dentro da reserva** da espécie.','Os filtros mostram só o que precisa comprar, caça grande, predadores, caça pequena ou aves.','A ficha do animal e a Espreita também avisam quando a licença acabou.'),
     img('licencas',(140,546,840,842),'Quanto resta em cada licença.',mw=700),w='1fr 100mm'),
 nota('Preço que muda','Espécie com população grande fica com a licença mais barata. É o jogo pedindo ajuda.','verde'),
 foto('v:052','','50% 35%'))
pag('Caminhonete','Dez pinturas novas para a F-150 Raptor, mais a original',
 tres('Dar a sua cara à caminhonete.','Mochila › Caminhonete, no app ou no painel do jogo (tecla {{Y}}). Toque numa pintura.','Quando quiser. Muda no jogo em alguns segundos.'),
 img('j:y_caminhonete.jpg',(222,140,1236,744),'As onze opções, no painel dentro do jogo. A borda verde marca a que está no carro.',mw=1014,st='width:132mm;margin:0 auto'),
 img('f:Pinturas_no_jogo.jpg',(0,0,1600,1100),'Guarda-florestal, Resgate, Expedição e Lago azul, fotografadas dentro do jogo.',mw=1300,st='width:138mm;margin:0 auto'),
 col(li('Vale só para a **F-150 Raptor**.','Muda apenas a aparência: velocidade e acessórios continuam iguais.','Os desenhos seguem as dobras da lataria e os textos cabem inteiros no capô.'),li('A pintura escolhida volta sozinha quando você entra na reserva.','Para voltar ao azul de fábrica, escolha **Original**.','As outras: Safári, Deserto, Mata de outono, Neve, Tigre e Preto fosco.')))
# ---------------------------------------------------------------- Parte 6
parte('Animais')
pag('Diário','Tudo sobre cada espécie, com a sua experiência',
 tres('Estudar a espécie e preparar a caçada.','Animais › Diário. Na primeira vez, [[Ler dados do jogo]] traz fotos e textos.','Antes de sair, para saber onde e quando ela está.'),
 img('v:057',(0,0,2120,1060),'A página de uma espécie: a agenda do dia e os calibres que servem.',mw=1300,st='width:150mm;margin:0 auto'),
 col(li('**Melhor hora para caçar** · a zona e o horário em que você mais viu a espécie, com [[Levar até lá]].','**Agenda do dia** · verde é hora de comer; a marca amarela é agora.','**Calibres** · clique num deles para escolher a arma e o espaço da mochila.'),
     li('**Objetivos** · os do Diário de Campo do jogo, com quanto falta.','**Montar a caçada na Mochila** · abre a mochila com a espécie marcada.','**Medalhas** · quantos pontos valem bronze, prata, ouro e platina.')),
 col(h('Além dos animais')+p('Cães, armas, munição, roupas, itens e o guia do jogo, com busca.'),h('Agenda')+p('A rotina de todas as espécies da reserva: quem está comendo agora e quando volta.'),h('Espreitas')+p('O relatório de cada espreita e o seu acerto por espécie.'),w='1fr 1fr 1fr'),
 foto('v:072','Conhecer a rotina é chegar antes do bicho.','50% 40%'))
pag('Manejo da reserva','O que caçar, o que proteger e como a fauna está',
 tres('Cuidar da reserva: tirar os fracos e deixar os bons criarem.','Animais › Manejo. Atualiza cada vez que o jogo salva.','Antes de sair, para escolher o que vale mais a pena.'),
 col(img('manejo1',(112,236,852,840),'O que caçar hoje e o que fazer agora.',mw=700),
     h('Para começar')+li('**O que caçar hoje** · as espécies que mais precisam de você.','**O que fazer agora** · onde os bandos vão estar nas próximas horas. [[Ver]] mostra no mapa.')+
     h('Proteger ou abater')+p('Em cada bando com dois ou mais machos adultos, o melhor fica e o pior sai. A ficha do binóculo mostra **ABATER** ou **PROTEGER**.')+
     h('Saúde dos bandos')+p('A genética média de cada um: verde vai bem, amarelo merece atenção, vermelho precisa de ajuda.'),w='98mm 1fr'),
 h2('Saúde dos bandos e os veteranos'),
 col(img('saude',(112,232,852,740),'A saúde de cada bando, com Ver no mapa.',mw=740),
     p('A lista **Vão morrer de velho** mostra os machos bons no fim da vida. Quando o prazo acaba, o animal some e o troféu se perde: comece a caçada por ela.')+'<div style="height:1.5mm"></div>'+li('[[Ver]] mostra onde ele está.','Um animal acima do ouro vira **missão urgente** do Earl.')+h('Renovação')+p('Na virada do ano dos animais saem os velhos e chegam novos. O app avisa quantos, por espécie.'),w='98mm 1fr'),
 foto('t:20261128_083626','Quem cuida da reserva acha o troféu raro.','50% 48%'))
pag('Manejo ao longo do ano','Plano de abate, cotas e fiscal',
 col(img('plano',(112,232,852,720),'Plano de abate: quantos machos tirar de cada espécie.',mw=740),h('Plano de abate')+p('Em cada bando com dois ou mais machos adultos, o pior sai. O plano soma quantos machos tirar de cada espécie.')+h('Cotas do ano')+p('Cada espécie tem um limite de abates no ano de manejo. Passou da cota, vem multa. A próxima página mostra a conta de cada espécie.')+h('Nota dos últimos abates')+p('Mostra se você tem tirado os animais certos.'),w='104mm 1fr'),
 h2('O ano de manejo'),
 tab(('O que conta','Efeito'),
  ('Abater o pior do bando','Sobe a sua nota'),('Abater o melhor macho (PROTEGER)','Desce a sua nota'),('Passar da cota da espécie','Multa do fiscal e desconto no bônus'),('Recolher animal morto de velhice','Paga por carcaça'),('A genética da reserva melhorar','Bônus maior no fim do ano'),w=('80mm','auto')),
 p('Ao fim de 30 dias do jogo sai o relatório, com o bônus pago em dinheiro.'),
 col(h('Fiscal do manejo')+p('Opcional, em Ajustes › No jogo. Multa de $300 pelo melhor macho do bando, de $200 por fêmea de espécie com poucas fêmeas e de $1.000 a $3.000 por animal acima da cota.')+h('Zonas cansadas')+p('Muitos abates no mesmo lugar espantam os bichos. O mapa marca a zona e diz até quando deixar quieta.'),
     h('Defeso')+p('Espécie em queda entra em descanso: o app avisa e o Earl para de pedir.')+h('Abates × reserva')+p('Por mapa: o que você abateu, quem morreu de velho, quem chegou e a idade de cada animal vivo, com gráficos por espécie.')),
 nota('Reserva saudável, troféu maior','Deixe os machos com **PROTEGER** viverem. Os filhos deles nascem melhores, e em alguns anos do jogo a reserva inteira melhora.','verde'),
 foto('v:047','','50% 45%'))
pag('Controle populacional','Quantos há, quantos saem e quantos ficam',
 tres('Saber, por mapa e por espécie, o que abater e o que preservar.','Animais › Manejo › **Controle populacional**. Toque no nome do mapa para trocar.','Antes de escolher a caçada, e sempre que uma espécie estiver perto da cota.'),
 col(img('controle1',(272,632,1614,1684),'O Texas inteiro em cima; embaixo, espécie por espécie.',mw=1000),
     h('Os três grupos')+li('**Deve abater** · o pior macho adulto de cada bando. Com a espécie acima do normal, também os que sobram.','**Pode abater** · quantos ainda saem sem prejuízo neste ano de manejo.','**Preservar** · os melhores machos, os jovens, as pelagens raras e as fêmeas quando são poucas.')+
     h('Ver os animais')+p('Abre a lista de quem está em cada grupo.'),w='98mm 1fr'),
 h2('Como ler'),
 tab(('Na tela','O que quer dizer'),
  ('**Normal: 86**','O tamanho de sempre dessa espécie, pelas contagens que o app guardou'),
  ('População normal','Até 10% para mais ou para menos'),
  ('Acima do normal','Há bicho demais: o app diz quantos tirar'),
  ('Abaixo do normal','Nada é obrigatório. Se for caçar, só os piores machos'),w=('52mm','auto')),
 h2('Multa por passar da cota','cobrada pelo fiscal, em créditos do jogo'),
 tab(('Animal acima da cota do ano','Multa'),('1º','$1.000'),('2º','$2.000'),('3º em diante','$3.000 cada'),w=('80mm','auto')),
 col(nota('O jogo avisa antes','A ficha do binóculo mostra **NÃO ABATA: COTA DO ANO ESGOTADA**. Os animais da lista **Deve abater** e os que um contrato aceito pede não pagam essa multa.','ocre'),
     nota('Sem multa?','A multa faz parte do fiscal do manejo, que é opcional: Ajustes › No jogo.','verde')))
pag('Caça pequena e troféus vistos','Tocas, lagoas e os animais que você não quer perder',
 h2('Caça pequena'),
 tres('Achar coelhos, lebres, cães-da-pradaria e aves, que o jogo só mostra de perto.','Animais › Caça pequena. As tocas e lagoas aparecem conforme você passa por elas.','Para aves, coelhos e contratos do açougueiro.'),
 col(img('pequena',(112,236,852,700),'',mw=700),
     li('**Colônias** · cada grupo, com a hora de comer e [[Viajar para perto]].','**Lagoas** · os patos de cada uma e os horários.','**Caderno** · os seus abates, armas e recordes.','**Álbum** · as espécies de cada reserva.','**Pelagens raras** · as que existem em cada espécie.')+'<div style="height:2.5mm"></div>'+nota('Quer um serviço?','O botão [[Pedir ao Earl]] traz um contrato só de caça pequena.','verde'),w='98mm 1fr'),
 h2('Troféus vistos'),
 tres('Guardar onde estava cada animal que pode dar troféu.','Animais › Troféus vistos. Entram sozinhos ao marcar no binóculo.','Quando a licença, a arma ou a hora não eram as certas.'),
 col(li('**Troféu provável** · já dá medalha.','**Promessas** · jovens que ainda vão dar.','**No cartão** · a genética, o troféu estimado, o lugar dele entre os machos da reserva e a zona.','[[Espreita para ele]] · monta a espreita direto naquele animal.','**Viajar para…** · o ponto mais perto de onde ele foi visto.'),
     img('trofvistos',(140,376,840,800),'',mw=700),w='1fr 98mm'),
 foto('t:20261207_232822','','50% 55%'))
# ---------------------------------------------------------------- Parte 7
parte('Caçadas')
pag('Ficha do abate','Cada tiro, como o jogo registrou',
 tres('Entender o que deu certo e o que tirou pontos.','Caçadas › Abates › Histórico. Toque num abate.','Depois de cada caçada, ou para achar um abate antigo pelos filtros.'),
 col(img('ficha1',(140,350,840,768),'O resumo: quem era, como foi e quanto rendeu.',mw=700),img('ficha3',(140,384,840,822),'O tiro: órgãos, ângulo, energia, vento e postura.',mw=700)),
 h2('A nota da caçada','até 170 pontos'),
 col(img('ficha2',(140,130,840,760),'Troféu, animal e a nota, item por item.',mw=700),
  tab(('Item','Máx.','Para ganhar tudo'),('Sofrimento','30','O animal cai na hora'),('Um tiro só','30','Sem segundo tiro'),('Local do tiro','30','Coração'),('Idade do animal','25','Adulto ou mais velho'),('Licença','25','Licença da espécie em dia'),('Calibre certo','20','Verde na mochila'),('Animal parado','10','Espere ele parar'),w=('30mm','14mm','auto'))+
  '<div style="height:3mm"></div>'+nota('Onde você perde pontos','No topo do Histórico: a sua média em cada item, na carreira toda. Comece pelo que mais tira pontos.','verde')+
  h('Família')+p('Mostra pais, irmãos e filhos daquele animal.'),w='88mm 1fr'),
 p('**Diário da caçada** · ao lado do Histórico: um relato curto de cada saída, com a nota de ética e o saldo.'),
 foto('t:20261207_232954','','50% 31%'))
pag('Troféus, recordes e jornal','A sua carreira, guardada sozinha',
 col(img('cac_trofeus',(112,250,852,830),'<b>Sala de troféus</b> · as fotos do F9. [[Compartilhar]] manda a foto.'.replace('[[Compartilhar]]','<b>Compartilhar</b>'),mw=700),img('cac_recordes',(112,330,852,840),'<b>Recordes</b> · maior troféu e maior peso, por reserva.',mw=700)),
 col(h('Em Troféus')+li('**Álbum** · as fotos em sequência.','**Coleção** · todas as espécies, com as medalhas de cada uma.','**Conquistas** da carreira.','**Casarão** · quais troféus merecem um estande. Só dá para expor o que foi para a taxidermia.'),
     h('Em Recordes')+li('Maior troféu, maior peso e primeira platina de cada espécie.','Os tiros: mais longe, mais energia, bala que atravessou.','Estatísticas por arma: qual acerta mais.','Abates de antes do app também entram.')),
 col(img('cac_jornal',(112,330,852,840),'<b>Jornal</b> · a edição de cada dia do jogo.',mw=700),img('cac_dinheiro',(112,300,852,840),'<b>Dinheiro</b> · quanto cada espécie rendeu.',mw=700)),
 col(h('Jornal e linha do tempo')+p('A Gazeta conta o dia: recordes, raridades, mortes de velhice e chegadas. A linha do tempo mostra a carreira toda.'),h('Resumo e dinheiro')+p('Totais, últimos 7 dias e pontaria. Em Dinheiro, o balanço de cada sessão e o lucro por espécie, já com licenças e multas.')),
 foto('v:052','','50% 48%'))
pag('Placar com os amigos','Liga do mês, ranking e desafios',
 tres('Comparar a sua caçada com a dos amigos que usam o app.','Caçadas › Recordes › Placar. Escolha um apelido e aceite participar.','Quando quiser. Sair apaga os seus dados do servidor na hora.'),
 nota('Você decide','Sem o seu aceite, nada vai para o placar. Antes de entrar, o app mostra exatamente o que será enviado.','ocre'),
 img('cac_placar',(112,330,852,740),'A liga do mês recomeça todo mês; o ranking geral conta desde sempre.',mw=790),
 col(h('Como pontua')+tab(('O quê','Pontos'),('Troféu bronze · prata','1 · 2'),('Troféu ouro · platina','4 · 8'),('Abate limpo: um tiro em órgão vital','+1'),('Multa do fiscal','−3'),w=('62mm','auto'))+p('A coluna **Raiz** mostra os abates e os pontos feitos no modo raiz.'),
     h('Desafios')+p('Você ou um amigo lança: espécie, reserva, o que vale (pontos, peso ou distância), sexo e prazo. Até 3 abertos por pessoa.')+li('Só conta o abate feito depois do início.','Precisa de licença, do calibre certo e de não levar multa.','O app manda sozinho a sua melhor marca.')),
 foto('t:20261208_210959','Que vença o melhor caçador.','50% 45%'))
# ---------------------------------------------------------------- Segurança
parte('Segurança')
pag('Antivírus','Por que alguns avisam, e o que fazer',
 p('O app é um mod: para funcionar ele entra no jogo, e isso se parece com o que um programa mal-intencionado faz. Por isso alguns antivírus avisam. Esta página conta o que ele faz de verdade, para você decidir sabendo.'),
 tab(('O que o app faz','Por que o antivírus estranha'),
  ('Põe o arquivo **dwmapi.dll** na pasta do jogo','É por ele que o UE4SS, o carregador de mods, entra no jogo. Vírus usam o mesmo caminho.'),
  ('Lê a memória do jogo','É assim que ele sabe onde estão os bandos. Programa espião também lê a memória de outros.'),
  ('Anota teclas e cliques enquanto o jogo está aberto','Para as teclas do app (F3, F5 a F9, H, T, Y) e para o painel por cima do jogo.'),
  ('Vem num exe só, sem assinatura digital','O programa se desempacota ao abrir, e não tem o certificado pago que diz quem fez.'),
  ('Troca o próprio exe ao atualizar','É como ele se atualiza sozinho.'),
  ('Pouca gente usa','O Windows desconfia de programa que quase ninguém baixou: é o aviso de “editor desconhecido”.'),w=('74mm','auto')),
 h2('O que foi medido','no VirusTotal, em 27/12/2026'),
 col(li('**HS3Companion.exe** · marcado por 3 de 69 antivírus. O da Microsoft marcou por palpite automático, sem apontar um vírus conhecido.','**UE4SS.dll** e **dwmapi.dll** · 0 de 70.'),
     li('Cada versão é um arquivo novo: o número pode mudar.','Nenhum aviso não prova que um programa é seguro, e um aviso não prova que é vírus.')),
 h2('Se o antivírus bloquear'),
 col(ol('Baixe o app só pelo link que você recebeu de quem cuida dele.','No aviso do Windows: [[Mais informações]] › [[Executar assim mesmo]].','No antivírus, restaure o arquivo da quarentena e libere duas pastas: a do app (por exemplo Documentos\\HS3Companion) e a do jogo, HS3\\HS3\\Binaries\\Win64.','No app: Ajustes › Ajuda › [[Instalar / atualizar o mod]].'),
     nota('O que o app não faz',li('Não pede senha, e-mail nem cartão.','Não instala driver nem serviço do Windows.','Não mexe no save do jogo, a não ser quando você pede para voltar à cópia da História.'),'verde')+'<div style="height:2.5mm"></div>'+nota('Quando ele usa a internet',li('Para procurar versão nova e olhar a página do jogo na Steam.','Com a sua chave do Gemini, se você puser.','No placar, se você aceitar.','Nos relatos de erro, que dá para desligar.'),'ocre')),
 nota('Quer conferir você mesmo?','Mande o HS3Companion.exe para **virustotal.com** e veja o resultado. Para tirar tudo do PC: Ajustes › Ajuda › **Desinstalar o app**.','escura'))
pag('Risco de banimento','O que se sabe hoje, sem promessa',
 nota('Em uma frase','Hoje o risco é baixo, pelos motivos desta página. Risco zero ninguém pode prometer.','escura'),
 h2('Por que hoje é baixo'),
 li('**O jogo não tem anti-trapaça.** A pasta do jogo não tem EasyAntiCheat nem BattlEye, e a página da Steam não lista VAC.','**Não há multijogador oficial** até a data deste guia. O que o app faz fica no seu jogo: nada chega a outro jogador.','**O placar com os amigos é do app**, não do jogo, e só entra quem aceita.'),
 h2('O que o app faz para proteger você'),
 col(li('Ao abrir, olha a pasta do jogo e a página do jogo na Steam.','Se achar um anti-trapaça: desliga o mod, para de ler a memória do jogo e avisa na tela.','Enquanto o anti-trapaça estiver lá, o app não instala nem liga o mod. Não existe “ligar mesmo assim”.'),
     img('aj_ajuda',(118,424,640,506),'Ajustes › Ajuda mostra o resultado da última checagem.',mw=528)),
 h2('O que ninguém pode prometer'),
 li('O app **não é oficial** nem tem aval do estúdio do jogo. A empresa pode mudar de postura quando quiser.','Ele é um mod: muda o que o jogo mostra e paga os contratos com dinheiro do jogo.','A checagem roda quando o app abre. Se o jogo se atualizar com o app aberto, ela só roda na próxima abertura.','Uma checagem feita só nos servidores do jogo o app não enxerga.'),
 col(nota('Se sair multijogador oficial','O risco muda. Atualize o app e leia o aviso da versão nova antes de jogar online com o mod.','ocre'),
     nota('Para jogar sem o mod','Ajustes › Ajuda › **Desligar o mod**. Para tirar tudo: **Desinstalar o app**.','verde')),
 foto('t:20261128_082443','','50% 50%'))
# ---------------------------------------------------------------- Parte 8
parte('Do seu jeito')
pag('Ajustes e modo raiz','Ligue só a ajuda que você quer',
 img('aj_jogo',(112,40,1160,440),'Ajustes › No jogo. O “?” ao lado explica cada opção.'),
 nota('Modo raiz','Para caçar “no escuro”: o mapa para de mostrar animais, zonas com bicho, bandos e feridos, e a Espreita fica desligada. Continuam você, o vento, as barracas e os contratos. Contrato aceito e terminado assim paga **25% a mais**, e o abate conta como “raiz” no placar.','escura'),
 tab(('Se desligar…','O que muda'),
  ('Ler a simulação dos animais','O app só sabe dos bichos perto de você: Bandos, Espreita e Manejo encolhem'),
  ('Cards do app no jogo','Voltam os avisos normais do jogo'),
  ('Ficha do app na tela de abate','A tela fica como o jogo fez'),
  ('Missão urgente do troféu veterano','O Earl para de avisar do veterano que vai morrer'),
  ('Aviso das câmeras da reserva','O app não fala do bicho chegando na zona'),
  ('Pouso seguro no teleporte','Você chega mais rápido, com risco de cair do alto'),
  ('Cães com alcance maior','Voltam os alcances do jogo'),w=('66mm','auto')),
 col(h('Voz e Earl')+p('Chave, teclas, volumes e quem fala em voz alta.')+h('Carreira')+p('A carreira em uso, começar do zero (com cópia antes) e voltar para a cópia da História.'),
     h('Ajuda')+p('Instalação, compatibilidade com o jogo, proteção contra anti-trapaça, erros e sugestões, desligar o mod e **Desinstalar o app**.')+h('Versões de teste')+p('Em Geral. Deixe desligado: são versões que ainda estão sendo conferidas.')),
 nota('Erros técnicos','O app manda os erros sozinho, sem nada pessoal, para serem corrigidos. Dá para desligar em Ajustes › Ajuda › Erros e sugestões.','ocre'),
 )
pag('Visual do app','Seis aparências, uma para cada gosto',
 tres('Deixar o app com a sua cara ou mais fácil de ler.','Menu ☰ › [[Visual do app]], ou Ajustes › Geral.','Quando quiser. Cada aparelho guarda o seu.'),
 img('visuais',(112,46,1160,818),'A troca é na hora, sem fechar o app nem o jogo.',st='width:146mm;margin:0 auto'),
 col(img('vis085',None,'<b>Cabana à noite</b> · descansa a vista no escuro.',mw=1000),img('vis089',None,'<b>Mapa em tela cheia</b> · bom para o segundo monitor.',mw=1000)),
 col(h('Noite')+p('Menu ☰. Escurece o visual Rancho.'),h('Vertical')+p('Menu ☰. Para monitor em pé: o mapa ganha o espaço todo. Só no PC.')),
 foto('v:058','','50% 45%'))
pag('Problemas e soluções','O que fazer quando algo não sai como esperado',
 tab(('Problema','O que fazer'),
  ('Foto do F9 preta','Coloque o jogo em **Janela sem borda**.'),
  ('Painel vazio ao entrar na reserva','Espere de 1 a 2 minutos. O mesmo vale depois de viajar, dormir ou atualizar.'),
  ('“Jogo fechado” com o jogo aberto','Em Ajustes › Ajuda, veja se a pasta está certa e se o mod está instalado. Feche e abra o jogo.'),
  ('Celular não conecta','Mesmo Wi-Fi, QR code de ☰ › Abrir no celular, e HS3Companion liberado no Firewall em rede “Particular”.'),
  ('F6, F7, F8, F9 ou H não respondem','Feche e abra o jogo depois de atualizar o app.'),
  ('A Espreita não abre ou vem vazia','Confira se o modo raiz está desligado e se a História não está em andamento. Aceite um contrato ou veja os animais gerais.'),
  ('A voz do cão não entende','Fale depois do bipe, com fone. Ajustes › Voz e Earl mostra o motivo da última tentativa.'),
  ('O Earl não responde','Toque em Testar a chave. Se o limite do dia acabou, ele volta às 5h da manhã.'),
  ('O contrato não fechou','Leia o aviso: ele diz se faltou o cão, a área, a arma ou a distância. O animal foi recolhido?'),
  ('O cão não traz o bicho','Ele só busca animal abatido por você. Cansado, pode recusar.'),
  ('Andar sozinho não começa','Precisa de um pino no mapa e de você a pé.'),
  ('A barraca nova não apareceu','Leva até 1 minuto e meio. Não compre outra.'),
  ('Raça, arma ou roupa nova sem foto','Dentro de uma reserva: Ajustes › Ajuda › Ler os dados de novo.'),
  ('O antivírus apagou o dwmapi.dll ou o app','Veja a página **Antivírus**: libere as duas pastas e clique em Instalar de novo.'),
  ('O F8 diz para passar pela sede','O jogo só cria o carro perto da sede. Ligue **Passar pela sede ao entrar**, na barra do mapa, ou vá até lá uma vez.'),
  ('{{Y}} ou {{T}} não abrem nada','Só valem dentro da reserva. O {{T}} é segurado por 1 segundo, com a arma na mão.'),
  ('O jogo fecha depois de se atualizar','Ajustes › Ajuda › **Desligar o mod**, até sair a próxima versão do app.'),w=('60mm','auto')),
 col(nota('O app não faz',li('Não mexe no save nem no casarão.','Não muda a velocidade do jogo ou do personagem.','Não manda nada ao placar sem o seu aceite.'),'ocre'),
     nota('Achou um erro?','Ajustes › Ajuda › **Erros e sugestões**. Escreva o que houve e a hora. A resposta aparece ali mesmo.','verde')),
 foto('t:20261128_113706','Boa caçada!','50% 45%'))
pag('Para imprimir','Teclas e frases, numa folha só',
 h2('Teclas no jogo'),
 tab(('Tecla','O que faz'),('{{Y}}','Abre e fecha o painel do app: Mochila e Missões'),('{{T}} segurar','Lista de munição da arma na mão'),('{{F3}}','Escolhe e monta um comedouro (ligue em Ajustes)'),('{{F5}}','Põe uma câmera de trilha, virada para você'),('{{F6}}','Anda sozinho até o pino. De novo, para'),('{{F7}}','Marca no mapa do app o lugar onde você está'),('{{F8}}','Traz o seu carro para o lado, perto de um ponto de viagem'),('{{F9}}','Foto do troféu, sem a interface'),('{{H}}','Tira e põe a luneta da arma na mão'),('{{E}} segurar','No card de pegada: rastrear. Na câmera: tirar'),('Tecla do cão, segurar','Comando de voz do cão · a minha: ________'),('Tecla do Earl, segurar','Falar com o Earl · a minha: ________'),w=('52mm','auto')),
 col(h2('Para o cão')+'<div style="height:2mm"></div>'+tab(('Todos','Cada raça'),('vem · junto · fica','Labrador: **busca**'),('vai lá','Coonhound, Foxhound: **pega**'),('examina','Bávaro: **cheira isso**'),('muito bem','Braco: **procura**'),('assobio','Beagle: **persegue**')),
     h2('Para o Earl')+'<div style="height:2mm"></div>'+frases('Onde come o …?','Qual arma eu uso para …?','Monta a mochila para …','Põe munição de … no rifle','Marca no mapa o … mais perto','Desfaz')),
 h2('Antes de sair'),
 col(li('Contrato aceito e lido','Mochila em verde','Licença com vaga','Munição cheia'),li('Cão certo junto','Vento conferido','Barraca perto da zona','Jogo em Janela sem borda')),
 h2('Antes de atirar'),
 col(li('Ficha: **Abater**, não Proteger','Energia em verde'),li('Animal parado, de lado','Dentro da área, se a missão pedir')))
```

## monta.py
```python
from base import *; import p1,p2,subprocess
from playwright.sync_api import sync_playwright
fim=[b[1] for b in PARTES[1:]]+[10**6]
sum_=''.join(f'<div><h6>{t}</h6>'+''.join(f'<a><span>{i}</span><b>{n}</b></a>' for (_,i,_h,n) in PAGS if ini<=n<f)+'</div>' for (t,ini),f in zip(PARTES,fim))
capa=f'''<section class="pg capa"><div class="im" style="background-image:url({corta('t:20261221_231634',(0,120,3840,2160),1700,82)})"></div><div class="tt"><div class="k">Hunting Simulator 3 · guia completo</div><h1>Painel do Caçador</h1><p>Mapa ao vivo, Espreita, contratos, História, Earl por voz, mochila, comedouros, painel dentro do jogo, manejo e caçadas: o que cada parte faz, como ativar e quando usar.</p></div><div class="sum">{sum_}</div><div class="v"><span>Versão 0.1.644</span><span>Dezembro de 2026</span></div></section>'''
open('guia.html','w').write(f'<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>Painel do Caçador HS3 - guia completo</title><style>{CSS}</style><body>{capa}{"".join(x[2] for x in PAGS)}</body></html>')
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox']); g=b.new_page(viewport={'width':794,'height':1123}); g.goto('file:///home/claude/guia/guia.html'); g.wait_for_timeout(2500)
    r=g.evaluate('''()=>[...document.querySelectorAll('.pg')].map((s,i)=>{const m=s.querySelector('main');if(!m)return [1,'capa',Math.round((s.querySelector('.v').getBoundingClientRect().top-s.querySelector('.sum').getBoundingClientRect().bottom)/3.78)];const f=m.querySelector(':scope>.foto');const b=m.getBoundingClientRect().bottom;const u=m.lastElementChild.getBoundingClientRect().bottom;const larg=[...m.querySelectorAll('*')].filter(e=>e.scrollWidth>e.clientWidth+2&&e.clientWidth>0&&getComputedStyle(e).display!=='inline').length;return [i+1,s.querySelector('h1').textContent,Math.round((b-u)/3.78),f?Math.round(f.getBoundingClientRect().height/3.78):null,larg]})''')
    for x in r: print(x)
    g.pdf(path='guia.pdf',width='210mm',height='297mm',print_background=True,prefer_css_page_size=True); b.close()
```

