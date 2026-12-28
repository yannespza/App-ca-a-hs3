import json,ooz
U='/mnt/user-data/uploads/HS3Discovery/dev/f150_'
for x in json.load(open('trechos.json')):
    d=open(U+x['nome'].replace('.','_')+'.bin','rb').read(); out=b''
    for off,c,u,m in x['blocos']:
        b=d[off:off+c]; out+= b[:u] if m==0 else ooz.decompress(b,u)
    out=out[x['off']:x['off']+x['len']] if x['len']<=len(out) else out
    open('cru/'+x['nome'],'wb').write(out); print(x['nome'],len(out),x['len'])
