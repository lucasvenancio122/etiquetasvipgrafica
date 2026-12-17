import subprocess, sys
from PIL import Image, ImageDraw, ImageFont
def r(t,p,dpi):
    subprocess.run(["pdftoppm","-r",str(dpi),"-png","-singlefile",f"saida/{t}/{p}.pdf",f"/tmp/v{t}{p}"],check=True)
    return Image.open(f"/tmp/v{t}{p}.png").convert("RGB")
F=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",34); f2=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",24)
for t,nome,tema in (("22","Samuel Piveta","Patrulha Canina"),("27","Heloisa Bonin","Skye e Everest")):
    dpi=110
    to=r(t,"toalhinha",dpi); ca=r(t,"caneca",dpi); ch=r(t,"chaveiro",dpi*2); ga=r(t,"garrafa",dpi*2)
    W=max(to.width,ca.width)+ch.width+120; y=130; H=y+to.height+70+ca.height+40
    S=Image.new("RGB",(W,H),(246,247,251)); d=ImageDraw.Draw(S)
    d.text((40,30),f"Kit escolar · {tema} · {nome}",fill=(16,28,63),font=F)
    d.text((40,y-34),"Toalhinha 190×55 mm",fill=(80,90,110),font=f2); S.paste(to,(40,y))
    y2=y+to.height+70; d.text((40,y2-34),"Caneca de polímero 185×85 mm (volta inteira)",fill=(80,90,110),font=f2); S.paste(ca,(40,y2))
    x=max(to.width,ca.width)+80; d.text((x,y-34),"Chaveiro 30×40 mm (frente | verso)",fill=(80,90,110),font=f2); S.paste(ch,(x,y))
    yg=y+ch.height+90; d.text((x,yg-34),"Garrafa: gravação 40 mm",fill=(80,90,110),font=f2); S.paste(ga,(x,yg))
    S.save(f"saida/Amostra-kit-{tema.replace(' ','-')}.png")
