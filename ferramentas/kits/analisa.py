import pikepdf, json, sys
import numpy as np
def mul(a,b):
    A=np.array([[a[0],a[1],0],[a[2],a[3],0],[a[4],a[5],1]]);B=np.array([[b[0],b[1],0],[b[2],b[3],0],[b[4],b[5],1]])
    C=A@B; return [C[0,0],C[0,1],C[1,0],C[1,1],C[2,0],C[2,1]]
def imagens(path):
    pdf=pikepdf.open(path); pg=pdf.pages[0]
    ops=pikepdf.parse_content_stream(pg)
    ctm=[1,0,0,1,0,0]; st=[]; out=[]; clip=False; clipst=[]
    for i,(opr,op) in enumerate(ops):
        o=str(op)
        if o=="q": st.append(ctm); clipst.append(clip)
        elif o=="Q": ctm=st.pop(); clip=clipst.pop()
        elif o=="cm": ctm=mul([float(x) for x in opr],ctm)
        elif o in("W","W*"): clip=True
        elif o=="Do":
            pts=[(0,0),(1,0),(0,1),(1,1)]
            xs=[x*ctm[0]+y*ctm[2]+ctm[4] for x,y in pts]; ys=[x*ctm[1]+y*ctm[3]+ctm[5] for x,y in pts]
            out.append(dict(idx=i,nome=str(opr[0]),bbox=[min(xs),min(ys),max(xs),max(ys)],clip=clip))
    return out
if __name__=="__main__":
    t=sys.argv[1]; m=json.load(open(f"moldes/tema-{t}/modelo.json")); a=json.load(open(f"moldes/tema-{t}/areas.json"))
    M=m["pdf_de_pg"]
    for e in a:
        x0,y0,x1,y1=e["caixa"]; X0,Y0=x0*M[0]+y1*M[2]+M[4], x0*M[1]+y1*M[3]+M[5]; X1,Y1=x1*M[0]+y0*M[2]+M[4], x1*M[1]+y0*M[3]+M[5]
        print(e["tipo"], [round(v,1) for v in (X0,Y0,X1,Y1)])
    for im in imagens(f"moldes/tema-{t}/base.pdf"): print(im["nome"], [round(v,1) for v in im["bbox"]], im["clip"])
