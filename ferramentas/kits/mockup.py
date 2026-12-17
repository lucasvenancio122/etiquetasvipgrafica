# Prévias dos kits por tema (para o site): cartela + peças do kit, com "Nome / série" de exemplo.
import os, sys, glob, subprocess, colorsys
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter, ImageChops
from produtos import Tema, toalhinha, caneca, chaveiro, garrafa

REPO = "/home/claude/etiquetasvipgrafica"
S = 2                      # superamostragem
TAM = 720                  # lado da prévia final
NOME = "Nome série"

def rasteriza(pdf, dpi, trim=True):
    out = f"/tmp/mk_{os.getpid()}"
    args = ["pdftoppm", "-r", str(dpi), "-png", "-singlefile"] + (["-cropbox"] if False else []) + [pdf, out]
    subprocess.run(args, check=True)
    im = Image.open(out + ".png").convert("RGB")
    return im

def tira_sangria(im, mm_total_w, mm_sangria=2.0):
    k = im.width / mm_total_w
    s = int(round(mm_sangria * k))
    return im.crop((s, s, im.width - s, im.height - s))

def sombra(canvas, mask, dx, dy, blur, opac=0.28):
    sh = Image.new("RGBA", canvas.size, (20, 25, 45, 0))
    a = mask.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * opac))
    sh.putalpha(ImageChops.offset(a, dx, dy))
    canvas.alpha_composite(sh)

def cor_tema(img):
    a = np.asarray(img.convert("RGB").resize((200, 60))).reshape(-1, 3).astype(np.float32)
    _, lab, cen = cv2.kmeans(a, 6, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1), 3, cv2.KMEANS_PP_CENTERS)
    cont = np.bincount(lab.ravel(), minlength=6)
    melhor, cor = -1, (200, 120, 160)
    for c, n in zip(cen, cont):
        h, l, s = colorsys.rgb_to_hls(*(c / 255))
        sc = n * (s ** 1.5) * (1 - abs(l - 0.55))
        if sc > melhor:
            melhor, cor = sc, tuple(int(v) for v in c)
    return cor

def clareia(c, f):
    return tuple(int(v + (255 - v) * f) for v in c)

def escurece(c, f):
    return tuple(int(v * (1 - f)) for v in c)

# ---------------------------------------------------------------- peças em "foto"
def cartela_img(arq, larg):
    im = Image.open(arq).convert("RGB")
    g = np.asarray(im.convert("L")) < 245
    ys, xs = np.nonzero(g)
    im = im.crop((max(0, xs.min() - 14), max(0, ys.min() - 14), min(im.width, xs.max() + 14), min(im.height, ys.max() + 14)))
    k = larg / im.width
    im = im.resize((int(larg), int(im.height * k)), Image.LANCZOS)
    pad = int(larg * 0.06)
    folha = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad), (255, 255, 255, 255))
    folha.paste(im, (pad, pad))
    d = ImageDraw.Draw(folha)
    return folha

def toalha_img(faixa, cor, larg):
    alt = int(larg * 0.78)
    T = Image.new("RGBA", (larg, alt), cor + (255,))
    ruido = np.random.default_rng(1).normal(0, 1, (alt // 3 + 1, larg // 3 + 1)).astype(np.float32)
    ruido = cv2.resize(ruido, (larg, alt), interpolation=cv2.INTER_NEAREST)
    ruido = cv2.GaussianBlur(ruido, (0, 0), 1.2)
    base = np.asarray(T).astype(np.float32)
    base[..., :3] = np.clip(base[..., :3] * (1 + ruido[..., None] * 0.07), 0, 255)
    T = Image.fromarray(base.astype(np.uint8))
    # barra (faixa sublimada) no terço de baixo
    fw = int(larg * 0.94); fh = int(fw * faixa.height / faixa.width)
    f = faixa.resize((fw, fh), Image.LANCZOS).convert("RGBA")
    y = int(alt * 0.50)
    T.alpha_composite(f, ((larg - fw) // 2, y))
    # borda costurada
    d = ImageDraw.Draw(T)
    m = int(larg * 0.025)
    d.rectangle((m, m, larg - m, alt - m), outline=escurece(cor, 0.12) + (255,), width=max(2, larg // 160))
    mask = Image.new("L", T.size, 0); ImageDraw.Draw(mask).rounded_rectangle((0, 0, larg - 1, alt - 1), radius=larg // 40, fill=255)
    T.putalpha(mask)
    return T

def caneca_img(face, larg):
    """caneca de polímero: corpo com a face (curvada), borda e alça claras"""
    alt = int(larg * face.height / face.width)
    W = int(larg * 1.42); H = int(alt * 1.12)
    C = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    x0, y0 = int(larg * 0.04), int(alt * 0.08)
    # alça
    d = ImageDraw.Draw(C)
    hx0, hy0, hx1, hy1 = x0 + larg - int(larg * 0.12), y0 + int(alt * 0.16), x0 + larg + int(larg * 0.30), y0 + int(alt * 0.80)
    d.rounded_rectangle((hx0, hy0, hx1, hy1), radius=int(larg * 0.16), fill=(214, 225, 240, 255))
    d.rounded_rectangle((hx0 + int(larg * 0.075), hy0 + int(larg * 0.075), hx1 - int(larg * 0.075), hy1 - int(larg * 0.075)), radius=int(larg * 0.09), fill=(0, 0, 0, 0))
    # corpo com curvatura (pixels comprimidos nas laterais) e sombreado
    f = np.asarray(face.resize((larg, alt), Image.LANCZOS).convert("RGB")).astype(np.float32)
    xs = np.linspace(-1, 1, larg)
    src = (np.arcsin(np.clip(xs * 0.97, -1, 1)) / np.arcsin(0.97) + 1) / 2 * (larg - 1)
    mapx = np.tile(src.astype(np.float32), (alt, 1)); mapy = np.tile(np.arange(alt, dtype=np.float32)[:, None], (1, larg))
    f = cv2.remap(f, mapx, mapy, cv2.INTER_LINEAR)
    luz = 0.80 + 0.26 * np.cos(xs * np.pi / 2) ** 0.8 - 0.08 * np.clip(xs, 0, 1)
    f = f * luz[None, :, None]
    brilho = np.exp(-((xs + 0.45) / 0.10) ** 2) * 55
    f = np.clip(f + brilho[None, :, None], 0, 255).astype(np.uint8)
    corpo = Image.fromarray(f).convert("RGBA")
    m = Image.new("L", (larg, alt), 0); ImageDraw.Draw(m).rounded_rectangle((0, -40, larg - 1, alt - 1), radius=int(larg * 0.06), fill=255)
    corpo.putalpha(m)
    C.alpha_composite(corpo, (x0, y0))
    # borda de cima
    eh = int(larg * 0.10)
    d.ellipse((x0 - 2, y0 - eh // 2, x0 + larg + 2, y0 + eh // 2), fill=(224, 233, 245, 255))
    d.ellipse((x0 + int(larg * 0.04), y0 - eh // 2 + int(eh * 0.18), x0 + larg - int(larg * 0.04), y0 + eh // 2 - int(eh * 0.12)), fill=(176, 190, 212, 255))
    return C

def chaveiro_img(face, larg):
    alt = int(larg * face.height / face.width)
    b = int(larg * 0.09)
    W, H = larg + 2 * b, alt + 2 * b + int(larg * 0.75)
    C = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(C)
    top = int(larg * 0.75)
    # argola e elo
    r = int(larg * 0.33); cx = W // 2; cy = r + 4
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(150, 156, 166, 255), width=max(4, larg // 22))
    d.ellipse((cx - r + 3, cy - r + 3, cx + r - 3, cy + r - 3), outline=(220, 224, 230, 255), width=max(1, larg // 90))
    d.rounded_rectangle((cx - larg * 0.07, cy + r - 6, cx + larg * 0.07, top + 8), radius=int(larg * 0.05), outline=(150, 156, 166, 255), width=max(3, larg // 30))
    # acrílico
    d.rounded_rectangle((0, top, W - 1, H - 1), radius=int(larg * 0.16), fill=(235, 242, 250, 200), outline=(205, 214, 226, 255), width=max(2, larg // 60))
    d.ellipse((cx - larg * 0.06, top + b * 0.25, cx + larg * 0.06, top + b * 0.25 + larg * 0.12), fill=(190, 198, 210, 255))
    f = face.resize((larg, alt), Image.LANCZOS).convert("RGBA")
    m = Image.new("L", f.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, larg - 1, alt - 1), radius=int(larg * 0.08), fill=255)
    f.putalpha(m)
    C.alpha_composite(f, (b, top + b))
    brilho = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(brilho).polygon([(b * 1.2, top + b), (b * 1.2 + larg * 0.25, top + b), (b * 1.2, top + b + alt * 0.45)], fill=(255, 255, 255, 60))
    C.alpha_composite(brilho)
    return C

def garrafa_img(nome_img, cor, alt):
    larg = int(alt * 0.40)
    W, H = int(larg * 1.1), alt
    C = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(C)
    cx = W // 2
    corpo_top = int(H * 0.25)
    corpo = (128, 134, 146)   # cinza neutro: a cor da garrafa depende do estoque
    # alça da tampa
    d.rounded_rectangle((cx - larg * 0.22, 0, cx + larg * 0.22, H * 0.12), radius=int(larg * 0.12), outline=corpo + (255,), width=int(larg * 0.08))
    d.rounded_rectangle((cx - larg * 0.34, H * 0.08, cx + larg * 0.34, H * 0.20), radius=int(larg * 0.06), fill=corpo + (255,))
    d.rectangle((cx - larg * 0.40, H * 0.19, cx + larg * 0.40, H * 0.215), fill=(200, 204, 212, 255))
    d.rounded_rectangle((cx - larg / 2, corpo_top - H * 0.04, cx + larg / 2, H - 1), radius=int(larg * 0.25), fill=corpo + (255,))
    d.rounded_rectangle((cx - larg / 2, H * 0.82, cx + larg / 2, H - 1), radius=int(larg * 0.2), fill=escurece(corpo, 0.05) + (255,))
    # sombreado lateral
    arr = np.asarray(C).astype(np.float32)
    xs = np.linspace(-1, 1, W)
    luz = 0.86 + 0.2 * np.cos(xs * np.pi / 2) + 0.25 * np.exp(-((xs + 0.45) / 0.12) ** 2)
    arr[..., :3] = np.clip(arr[..., :3] * luz[None, :, None], 0, 255)
    C = Image.fromarray(arr.astype(np.uint8))
    # nome gravado (vertical, prata)
    n = nome_img.rotate(90, expand=True)
    k = min(larg * 0.62 / n.width, H * 0.50 / n.height)
    n = n.resize((int(n.width * k), int(n.height * k)), Image.LANCZOS)
    g = np.asarray(n.convert("L"))
    a = (255 - g).astype(np.uint8)
    prata = Image.new("RGBA", n.size, (236, 238, 242, 0)); prata.putalpha(Image.fromarray(a))
    esc = Image.new("RGBA", n.size, (90, 92, 100, 0)); esc.putalpha(Image.fromarray((a * 0.5).astype(np.uint8)))
    px, py = cx - n.width // 2, int(corpo_top + (H * 0.82 - corpo_top - n.height) / 2)
    C.alpha_composite(esc, (px + 2, py + 2)); C.alpha_composite(prata, (px, py))
    return C

# ---------------------------------------------------------------- montagem por kit
KITS = {
    "kit-chaveiro": ("a3-1", ["chaveiro"]),
    "kit-toalhinha-caneca": ("a3-2", ["toalhinha", "caneca"]),
    "kit-completo": ("a3-1", ["toalhinha", "caneca", "chaveiro"]),
    "kit-garrafa": ("a3-2", ["toalhinha", "garrafa", "chaveiro"]),
}

def selo(C, txt, cx, cy):
    from PIL import ImageFont
    f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", int(TAM * S * 0.034))
    d = ImageDraw.Draw(C); x0, y0, x1, y1 = d.textbbox((0, 0), txt, font=f)
    w, h = x1 - x0, y1 - y0; px, py = h * 0.9, h * 0.55
    box = (cx - w / 2 - px, cy - h / 2 - py, cx + w / 2 + px, cy + h / 2 + py)
    d.rounded_rectangle(box, radius=(h + 2 * py) / 2, fill=(16, 28, 63, 235))
    d.text((cx - w / 2 - x0, cy - h / 2 - y0), txt, font=f, fill=(255, 255, 255, 255))

def cola(canvas, obj, x, y, sh=True, blur=14, off=(8, 12)):
    x, y = int(x), int(y)
    if sh:
        m = Image.new("L", canvas.size, 0); m.paste(obj.split()[3], (x, y))
        sombra(canvas, m, off[0], off[1], blur)
    canvas.alpha_composite(obj, (x, y))

def previa(t, arq_tema, kit, pecas, fundo_cor):
    cart, itens = KITS[kit]
    N = TAM * S
    C = Image.new("RGBA", (N, N), fundo_cor + (255,))
    # leve degradê
    g = np.linspace(0, 1, N)[:, None]
    arr = np.asarray(C).astype(np.float32); arr[..., :3] = arr[..., :3] * (1 - 0.06 * g[..., None]) + 255 * 0.06 * (1 - g[..., None])
    C = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    arq_c = arq_tema if cart == "a3-1" else arq_tema.replace("/temas/", "/temas/a3-2/")
    if not os.path.exists(arq_c):
        arq_c = arq_tema
    so_chaveiro = itens == ["chaveiro"]
    folha = cartela_img(arq_c, N * (0.50 if so_chaveiro else 0.40))
    if so_chaveiro:
        fx, fy = N * 0.07, (N - folha.height) / 2
    else:
        fx, fy = N * 0.05, N * 0.06
    cola(C, folha, fx, fy, blur=18)
    if "toalhinha" in itens:
        T = toalha_img(pecas["toalhinha"], pecas["cor"], int(N * 0.50))
        cola(C, T, N * 0.47, N * 0.09, blur=16)
    if "caneca" in itens:
        M = caneca_img(pecas["caneca_face"], int(N * (0.34 if "chaveiro" in itens else 0.40)))
        cola(C, M, N * (0.30 if "chaveiro" in itens else 0.40), N * (0.53 if "chaveiro" in itens else 0.50), blur=16)
    if "garrafa" in itens:
        G = garrafa_img(pecas["garrafa"], pecas["cor"], int(N * 0.56))
        cola(C, G, N * 0.40, N * 0.40, blur=16)
        selo(C, "Cor da garrafa conforme estoque", N * 0.50, N * 0.955)
    if "chaveiro" in itens:
        larg = int(N * (0.26 if so_chaveiro else 0.15))
        K = chaveiro_img(pecas["chaveiro_face"], larg)
        if so_chaveiro:
            cola(C, K, N * 0.64, (N - K.height) / 2, blur=14)
        else:
            cola(C, K, N * 0.76, N * 0.55, blur=12)
    return C.convert("RGB").resize((TAM, TAM), Image.LANCZOS)

def pecas_do_tema(t):
    d = f"saida/prev/{t}"; os.makedirs(d, exist_ok=True)
    tema = Tema(t)
    toalhinha(tema, NOME, f"{d}/toalhinha.pdf"); caneca(tema, NOME, f"{d}/caneca.pdf")
    chaveiro(tema, NOME, f"{d}/chaveiro.pdf"); garrafa(tema, NOME, f"{d}/garrafa.pdf")
    p = {}
    p["toalhinha"] = tira_sangria(rasteriza(f"{d}/toalhinha.pdf", 200), 194)
    can = tira_sangria(rasteriza(f"{d}/caneca.pdf", 200), 189)
    fw = int(can.width * 0.47)
    p["caneca_face"] = can.crop((int(can.width * 0.25 - fw / 2), 0, int(can.width * 0.25 + fw / 2), can.height))
    ch = tira_sangria(rasteriza(f"{d}/chaveiro.pdf", 400), 64)
    p["chaveiro_face"] = ch.crop((0, 0, ch.width // 2, ch.height))
    p["garrafa"] = rasteriza(f"{d}/garrafa.pdf", 300)
    p["cor"] = cor_tema(p["toalhinha"])
    return p

if __name__ == "__main__":
    alvos = sys.argv[1:] or [f"{i:02d}" for i in range(1, 32)]
    for t in alvos:
        arq = glob.glob(f"{REPO}/temas/{t}-*.jpg")[0]
        pecas = pecas_do_tema(t)
        fundo = clareia(pecas["cor"], 0.88)
        for kit in [k for k in KITS if not os.environ.get("SO_KIT") or k == os.environ["SO_KIT"]]:
            os.makedirs(f"{REPO}/temas/{kit}", exist_ok=True)
            im = previa(t, arq, kit, pecas, fundo)
            im.save(f"{REPO}/temas/{kit}/{os.path.basename(arq)}", quality=84, progressive=True)
        print(t, "ok")
