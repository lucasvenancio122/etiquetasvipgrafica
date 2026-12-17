# Separa a arte de um tema em: fundo (sem personagens) e personagens (fundo transparente), em 600 dpi.
import pikepdf, json, subprocess, sys, os
from analisa import imagens
PINTA = {"f","F","f*","S","s","B","B*","b","b*","sh"}
def caixas_etiquetas(t):
    m=json.load(open(f"moldes/tema-{t}/modelo.json")); a=json.load(open(f"moldes/tema-{t}/areas.json")); M=m["pdf_de_pg"]
    out={}
    for e in a:
        x0,y0,x1,y1=e["caixa"]
        out[e["tipo"]]=[x0*M[0]+M[4], y1*M[3]+M[5], x1*M[0]+M[4], y0*M[3]+M[5]]
    return out
def areas_nome(t):
    m=json.load(open(f"moldes/tema-{t}/modelo.json")); a=json.load(open(f"moldes/tema-{t}/areas.json")); M=m["pdf_de_pg"]; out={}
    for e in a:
        ar=e["area"]; out[e["tipo"]]=[ar["x0"]*M[0]+M[4], ar["y1"]*M[3]+M[5], ar["x1"]*M[0]+M[4], ar["y0"]*M[3]+M[5]]
    return out
def sobrepoe(a,b):
    w=max(0,min(a[2],b[2])-max(a[0],b[0])); h=max(0,min(a[3],b[3])-max(a[1],b[1])); return w*h/max(1e-6,(b[2]-b[0])*(b[3]-b[1]))
SEM_PERS_MEDIA = {"14"}   # Kuromi: na média o personagem é vetor e a imagem é só o círculo
def classifica(t):
    cx=caixas_etiquetas(t); an=areas_nome(t); ims=imagens(f"moldes/tema-{t}/base.pdf"); res=[]
    rem=set(r.split()[0] for r in json.load(open(f"moldes/tema-{t}/modelo.json")).get("remover",[]))
    for im in ims:
        b=im["bbox"]; cxm=(b[0]+b[2])/2; cym=(b[1]+b[3])/2; dono=None
        for k,c in cx.items():
            if c[0]-3<=cxm<=c[2]+3 and c[1]-3<=cym<=c[3]+3: dono=k
        larg=(b[2]-b[0])/((cx[dono][2]-cx[dono][0]) if dono else 1)
        moldura = dono is not None and sobrepoe(b, an[dono]) > 0.5     # moldura/balão onde o nome vai: é fundo
        if dono is not None and (b[3]-b[1]) < 0.3*(cx[dono][3]-cx[dono][1]): moldura = True   # enfeites pequenos (bolinhas, estrelas): fundo
        if dono is not None:
            c=cx[dono]; borda_x = b[0]-c[0] < 3 or c[2]-b[2] < 3; borda_y = b[1]-c[1] < 3 or c[3]-b[3] < 3
            if borda_x and borda_y and (b[2]-b[0]) < 0.3*(c[2]-c[0]): moldura = True   # enfeite de canto: fundo
        if dono == "media" and t in SEM_PERS_MEDIA: moldura = True
        res.append(dict(im, etiqueta=dono, personagem=larg<0.75 and not moldura and im["nome"] not in rem, remover=im["nome"] in rem))
    return res, cx
def vazio(pdf, pg, mod):
    """troca os marcadores %%Bn%% pelo campo vazio (como o gerador faz sem série): recorte vazio, sem pintar"""
    cs=pg.Contents if isinstance(pg.Contents,pikepdf.Array) else [pg.Contents]
    c=b"".join(x.read_bytes() for x in cs).decode("latin1")
    for b in mod["blocos"]:
        o2=[]; ops=b["ops"]; i=0
        while i<len(ops):
            if ops[i]=="{P}":
                if i+1<len(ops) and ops[i+1]=="W n": o2+=["0 0 0 0 re","W n"]
                i+=2; continue
            o2.append(ops[i]); i+=1
        c=c.replace(f"%%B{b['id']}%%","\n".join(o2))
    pg.Contents=pdf.make_stream(c.encode("latin1"))
def render(t, dst, dpi=600):
    os.makedirs(dst,exist_ok=True)
    res,cx=classifica(t); pers={r["nome"] for r in res if r["personagem"]}
    rem_=set(r.split()[0] for r in json.load(open(f"moldes/tema-{t}/modelo.json")).get("remover",[]))
    src=f"moldes/tema-{t}/base.pdf"
    for modo in ("fundo","tudo"):
        pdf=pikepdf.open(src); pg=pdf.pages[0]
        vazio(pdf, pg, json.load(open(f"moldes/tema-{t}/modelo.json")))
        ops=pikepdf.parse_content_stream(pg); novo=[]
        for i,(opr,op) in enumerate(ops):
            o=str(op)
            if o=="Do" and str(opr[0]) in rem_: continue
            if modo=="fundo":
                if o=="Do" and str(opr[0]) in pers: continue
                novo.append((opr,op))
            else:
                novo.append((opr,op))
        pg.Contents=pdf.make_stream(pikepdf.unparse_content_stream(novo)); pdf.save(f"{dst}/{modo}.pdf")
        args=["pdftocairo","-png","-r",str(dpi),"-singlefile"]+[f"{dst}/{modo}.pdf",f"{dst}/{modo}"]
        subprocess.run(args,check=True)
    _p=pikepdf.open(src); mb=[float(x) for x in _p.pages[0].mediabox]
    json.dump({"imagens":res,"caixas":cx,"pagina":mb},open(f"{dst}/info.json","w"),default=float)
if __name__=="__main__":
    for t in sys.argv[1:]: render(t,f"camadas/{t}")
