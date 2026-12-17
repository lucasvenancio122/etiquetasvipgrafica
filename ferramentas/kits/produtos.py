# Peças dos kits escolares (toalhinha, caneca, chaveiro, garrafa) montadas a partir da arte da cartela de cada tema.
# Fundo = fundo da etiqueta grande, estendido sem emenda (repete o padrão); personagens recortados da própria arte;
# nome em curvas, na fonte e nas cores do tema (contorno + preenchimento, como na etiqueta).
import json, os, sys, unicodedata, re, io
import numpy as np, cv2
from PIL import Image
from scipy import ndimage
import pikepdf

DPI = 600                     # resolução das camadas renderizadas
SAIDA_PPI = 300               # resolução do fundo nas peças
MM = 72 / 25.4
SANGRIA = 2.0                 # mm

# ---------------------------------------------------------------- camadas do tema
class Tema:
    def __init__(self, t):
        self.t = t
        d = f"camadas/{t}"
        self.info = json.load(open(f"{d}/info.json"))
        self.mod = json.load(open(f"moldes/tema-{t}/modelo.json"))
        self.fundo = np.asarray(Image.open(f"{d}/fundo.png").convert("RGB"))
        tudo = np.asarray(Image.open(f"{d}/tudo.png").convert("RGB"))
        self.pers = np.dstack([tudo, np.full(tudo.shape[:2], 255, np.uint8)])   # arte completa; o recorte vem da diferença com o fundo
        self.fonte = json.load(open(f"moldes/fontes/{self.mod['fonte']}.json"))
        self.estilos = estilos(t, self.mod)

    def px(self, bbox_pdf):
        """caixa em pt (PDF, y para cima) -> fatia de pixels na renderização"""
        mb = self.info["pagina"]; k = DPI / 72
        x0, y0, x1, y1 = bbox_pdf
        return (int(round((mb[3] - y1) * k)), int(round((mb[3] - y0) * k)), int(round((x0 - mb[0]) * k)), int(round((x1 - mb[0]) * k)))

    def etiqueta(self, tipo):
        """fundo da etiqueta (sem personagens) e personagens recortados, nas coordenadas do recorte"""
        cx = self.info["caixas"][tipo]
        Y0, Y1, X0, X1 = self.px(cx)
        fundo = self.fundo[Y0:Y1, X0:X1].copy()
        pers = []
        for im in self.info["imagens"]:
            if im["etiqueta"] != tipo or not im["personagem"]:
                continue
            y0, y1, x0, x1 = self.px(im["bbox"])
            y0, y1, x0, x1 = max(y0, Y0), min(y1, Y1), max(x0, X0), min(x1, X1)
            if y1 - y0 < 40 or x1 - x0 < 40:      # enfeites pequenos (estrelinhas etc.) ficam no fundo
                continue
            a = self.pers[y0:y1, x0:x1].astype(np.int16)
            b = self.fundo[y0:y1, x0:x1].astype(np.int16)
            alfa = recorta(a, b)
            if alfa is None:
                continue
            rgba = np.dstack([self.pers[y0:y1, x0:x1, :3], alfa])
            ys, xs = np.nonzero(alfa > 8)
            if len(ys) == 0:
                continue
            rgba = rgba[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
            pers.append(dict(img=rgba, x=x0 - X0 + xs.min(), y=y0 - Y0 + ys.min()))
        return fundo, pers


def recorta(a, b):
    """alfa do personagem: o que difere do fundo vetorial (a imagem do personagem tem o mesmo fundo por baixo)"""
    vis = a[..., 3] > 250
    d = np.abs(a[..., :3] - b).max(-1)
    m = (d > 38) & vis
    m = ndimage.binary_opening(m, iterations=3)
    m = ndimage.binary_closing(m, iterations=4)
    m = ndimage.binary_fill_holes(m)
    lab, n = ndimage.label(m)
    if n == 0:
        return None
    tam = ndimage.sum(m, lab, range(1, n + 1))
    keep = np.isin(lab, [i + 1 for i, s in enumerate(tam) if s > 0.02 * m.size])
    if keep.sum() < 0.03 * m.size:
        return None
    keep = ndimage.binary_erosion(keep, iterations=2)
    alfa = cv2.GaussianBlur(keep.astype(np.float32), (0, 0), 1.6)
    return (np.clip(alfa, 0, 1) * 255).astype(np.uint8)


# ---------------------------------------------------------------- fundo sem emenda
def periodo(img, eixo, faixa=None):
    """período do padrão ao longo do eixo (0 = vertical, 1 = horizontal), em px; None se não for repetitivo"""
    g = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY).astype(np.float32)
    if faixa is not None:
        g = g[faixa[0]:faixa[1], :] if eixo == 1 else g[:, faixa[0]:faixa[1]]
    perfil = g if eixo == 1 else g.T          # cada linha percorre o eixo
    n = perfil.shape[1]
    if perfil.std() < 2:
        return 1                               # cor lisa: qualquer coisa serve
    melhor, lag_b = -1, None
    lo, hi = int(1.5 * DPI / 25.4), min(n // 2, int(45 * DPI / 25.4))
    a = perfil - perfil.mean()
    for lag in range(lo, hi):
        x, y = a[:, :-lag], a[:, lag:]
        c = (x * y).sum() / (np.sqrt((x * x).sum() * (y * y).sum()) + 1e-6)
        if c > melhor + 1e-4:
            melhor, lag_b = c, lag
        if melhor > 0.97 and lag > lag_b + 5:
            break
    return lag_b if melhor > 0.9 else None


def estende(img, eixo, alvo, corte, info=None):
    """estende a imagem até 'alvo' px no eixo, repetindo um período inteiro a partir de 'corte' (sem emenda)"""
    n = img.shape[1 - eixo] if False else img.shape[eixo ^ 1] if False else (img.shape[1] if eixo == 1 else img.shape[0])
    if n >= alvo:
        return img
    tira = img if eixo == 1 else img.transpose(1, 0, 2)
    p = periodo(img, eixo, None)
    if p is None:                              # não repetitivo: estica só a parte do meio
        falta = alvo - n
        meio = tira[:, corte - n // 6: corte + n // 6]
        meio = cv2.resize(meio, (meio.shape[1] + falta, meio.shape[0]), interpolation=cv2.INTER_CUBIC)
        out = np.concatenate([tira[:, :corte - n // 6], meio, tira[:, corte + n // 6:]], 1)
        if info is not None: info.update(repetitivo=False, a=corte - n // 6, b=corte + n // 6, extra=falta)
    else:
        if p == 1:
            p = 8
        reps = int(np.ceil((alvo - n) / p))
        bloco = tira[:, corte - p:corte]
        out = np.concatenate([tira[:, :corte]] + [bloco] * reps + [tira[:, corte:]], 1)
        if info is not None: info.update(repetitivo=True, a=corte, b=corte, extra=reps * p)
    return out if eixo == 1 else out.transpose(1, 0, 2)


# ---------------------------------------------------------------- estilo do nome (como na etiqueta grande)
def estilos(t, mod):
    pdf = pikepdf.open(f"moldes/tema-{t}/base.pdf")
    pg = pdf.pages[0]
    cs = pg.Contents if isinstance(pg.Contents, pikepdf.Array) else [pg.Contents]
    c = b"".join(s.read_bytes() for s in cs).decode("latin1")
    out = {}
    for campo in ("nome", "serie"):
        cont, preench = None, None
        for b in mod["blocos"]:
            if b["etiqueta"] != 2 or b["campo"] != campo:
                continue
            ops = [o for o in b["ops"] if o not in ("{P}",)]
            if ops == ["S"]:
                k = c.find(f"%%B{b['id']}%%")
                antes = c[max(0, k - 400):k]
                w = re.findall(r"([\d.]+) w", antes)
                K = re.findall(r"([\d.]+ [\d.]+ [\d.]+ [\d.]+) K", antes)
                RG = re.findall(r"([\d.]+ [\d.]+ [\d.]+) RG", antes)
                cor = (K[-1] + " K") if K else ((RG[-1] + " RG") if RG else "0 0 0 1 K")
                cont = dict(w=float(w[-1]) if w else 0, cor=cor)
            else:
                cores = [o for o in b["ops"] if re.search(r" (k|rg|g)$", o)]
                if not cores:
                    k = c.find(f"%%B{b['id']}%%"); antes = c[max(0, k - 600):k]
                    cores = [x + " k" for x in re.findall(r"([\d.]+ [\d.]+ [\d.]+ [\d.]+) k", antes)] or [x + " rg" for x in re.findall(r"([\d.]+ [\d.]+ [\d.]+) rg", antes)]
                preench = cores[-1] if cores else "0 0 0 1 k"
        tam = mod["etiquetas"][2][campo]["size"]
        out[campo] = dict(contorno=cont, preench=preench or "0 0 0 1 k", w_rel=(cont["w"] / tam) if cont else 0,
                          caixa_alta=campo == "nome" and mod["etiquetas"][2]["nome"]["texto"].isupper(),
                          cores_letras=mod.get("cores_letras") if campo == "nome" else None)
    return out


# ---------------------------------------------------------------- texto em curvas
def limpar(t):
    t = re.sub(r"(\d)\s*[⁰•·]", r"\1º", str(t or ""))
    return re.sub(r"\s+", " ", t).strip()


def glifo(f, ch):
    g = f["g"]
    if ch in g:
        return g[ch]
    base = unicodedata.normalize("NFD", ch)[0]
    if base in g:
        return g[base]
    return g.get(ch.upper())


def largura(f, t, s):
    w = 0
    for ch in t:
        gl = glifo(f, ch)
        w += gl["a"] if gl else f["upm"] * 0.3
    return w / f["upm"] * s


def tinta(f, t, s):
    top, bot = -1e9, 1e9
    for ch in t:
        if ch == " ":
            continue
        gl = glifo(f, ch)
        if gl:
            top, bot = max(top, gl["b"][3]), min(bot, gl["b"][1])
    if top < -1e8:
        top, bot = f["upm"] * 0.7, 0
    return top / f["upm"] * s, bot / f["upm"] * s


def caminhos(f, t, s, x, y):
    """um caminho PDF por letra; (x, y) = início da linha de base, em pt (y para cima)"""
    e = s / f["upm"]
    res = []
    n = lambda v: f"{v:.3f}"
    for ch in t:
        gl = glifo(f, ch)
        if not gl:
            x += s * 0.3
            continue
        d, i, out = gl["d"], 0, []
        P = lambda gx, gy: n(x + gx * e) + " " + n(y + gy * e)
        while i < len(d):
            op = d[i]
            if op in ("M", "L"):
                out.append(P(d[i + 1], d[i + 2]) + (" m" if op == "M" else " l")); i += 3
            elif op == "C":
                out.append(" ".join([P(d[i + 1], d[i + 2]), P(d[i + 3], d[i + 4]), P(d[i + 5], d[i + 6])]) + " c"); i += 7
            else:
                out.append("h"); i += 1
        if out:
            res.append("\n".join(out))
        x += gl["a"] * e
    return res


def linhas_do_nome(nome, caixa_alta):
    nome = limpar(nome)
    if caixa_alta:
        nome = nome.upper()
    p = nome.split(" ")
    if len(p) == 1:
        return [nome]
    return [p[0], " ".join(p[1:])]


def bloco_nome(f, est, nome, cx, cy, W, H, so_preench=False, cor_unica=None, rel2=0.78, max_s=400.0):
    """nome centrado em (cx, cy), cabendo em W x H pt. 1ª linha estilo 'nome', 2ª estilo 'serie' (como nos kits)."""
    ls = linhas_do_nome(nome, est["nome"]["caixa_alta"])
    def medidas(s):
        tams = [s] + [s * rel2] * (len(ls) - 1)
        tin = [tinta(f, l, z) for l, z in zip(ls, tams)]
        cont = [0 if so_preench else est["nome" if i == 0 else "serie"]["w_rel"] * z / 2 for i, z in enumerate(tams)]
        larg = max(largura(f, l, z) + 2 * c for l, z, c in zip(ls, tams, cont))
        gap = s * 0.06
        alt = sum(tp - bt + 2 * c for (tp, bt), c in zip(tin, cont)) + gap * (len(ls) - 1)
        return tams, tin, cont, larg, alt, gap
    lo, hi = 1.0, max_s + 1e-6
    for _ in range(40):
        mid = (lo + hi) / 2
        _, _, _, L, A, _ = medidas(mid)
        if L <= W and A <= H: lo = mid
        else: hi = mid
    tams, tin, cont, L, A, gap = medidas(lo)
    ops, y = [], cy + A / 2
    for i, (l, z) in enumerate(zip(ls, tams)):
        tp, bt = tin[i]; c = cont[i]
        y -= tp + c
        x = cx - largura(f, l, z) / 2
        est_l = est["nome" if i == 0 else "serie"]
        letras = caminhos(f, l, z, x, y)
        if so_preench:
            ops += ["q", cor_unica or "0 0 0 1 k", "\n".join(letras), "f", "Q"]
        else:
            if est_l["contorno"] and est_l["w_rel"] > 0:
                ops += ["q", "1 J 1 j", f"{est_l['w_rel'] * z:.3f} w", est_l["contorno"]["cor"], "\n".join(letras), "S", "Q"]
            cl = est_l.get("cores_letras")
            if cl:
                for j, lt in enumerate(letras):
                    ops += ["q", cl[j % len(cl)], lt, "f", "Q"]
            else:
                ops += ["q", est_l["preench"], "\n".join(letras), "f", "Q"]
        y -= -bt + c + gap
    return "\n".join(ops), (L, A, lo)


# ---------------------------------------------------------------- montagem da peça
def cola(base, img, x, y, escala):
    """cola RGBA (img) sobre base RGB, em (x, y) px, com escala"""
    h, w = img.shape[:2]
    nw, nh = max(1, int(round(w * escala))), max(1, int(round(h * escala)))
    r = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_LANCZOS4 if escala > 1 else cv2.INTER_AREA)
    if escala > 1.05:   # recupera um pouco de nitidez ao ampliar
        bl = cv2.GaussianBlur(r[..., :3], (0, 0), 1.2)
        r[..., :3] = cv2.addWeighted(r[..., :3], 1.35, bl, -0.35, 0)
    x, y = int(round(x)), int(round(y))
    H, W = base.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + nw), min(H, y + nh)
    if x1 <= x0 or y1 <= y0:
        return
    rr = r[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float32)
    a = rr[..., 3:4] / 255
    base[y0:y1, x0:x1] = (rr[..., :3] * a + base[y0:y1, x0:x1] * (1 - a)).astype(np.uint8)


def fundo_peca(tema, larg_mm, alt_mm, esc_extra=1.0, sangria=SANGRIA, tipo="grande"):
    """fundo da etiqueta grande na altura da peça (+sangria), estendido sem emenda; devolve (img, escala px_render->px_saida)"""
    fundo, pers = tema.etiqueta(tipo)
    h, w = fundo.shape[:2]
    # tira as pontas arredondadas (raio ~ 10% da altura)
    corte = int(h * 0.12)
    fundo = fundo[:, corte:w - corte]
    pers = [dict(p, x=p["x"] - corte) for p in pers]
    alvo_w = int(round((larg_mm + 2 * sangria) / 25.4 * SAIDA_PPI))
    alvo_h = int(round((alt_mm + 2 * sangria) / 25.4 * SAIDA_PPI))
    k = alvo_h / h * esc_extra if esc_extra else alvo_h / h
    return fundo, pers, k, alvo_w, alvo_h


def salva_pdf(caminho, rgb, larg_mm, alt_mm, ops_nome, sangria=SANGRIA, marcas=None):
    W = (larg_mm + 2 * sangria) * MM
    H = (alt_mm + 2 * sangria) * MM
    pdf = pikepdf.new()
    buf = io.BytesIO(); Image.fromarray(rgb).save(buf, "JPEG", quality=93, subsampling=0, dpi=(SAIDA_PPI, SAIDA_PPI))
    im = pikepdf.Stream(pdf, buf.getvalue())
    im.Type, im.Subtype, im.Width, im.Height = pikepdf.Name.XObject, pikepdf.Name.Image, rgb.shape[1], rgb.shape[0]
    im.ColorSpace, im.BitsPerComponent, im.Filter = pikepdf.Name.DeviceRGB, 8, pikepdf.Name.DCTDecode
    conteudo = f"q {W:.3f} 0 0 {H:.3f} 0 0 cm /Fundo Do Q\n" + ops_nome + "\n" + (marcas or "")
    pg = pikepdf.Dictionary(Type=pikepdf.Name.Page, MediaBox=[0, 0, W, H],
                            TrimBox=[sangria * MM, sangria * MM, W - sangria * MM, H - sangria * MM],
                            Resources=pikepdf.Dictionary(XObject=pikepdf.Dictionary(Fundo=im)),
                            Contents=pdf.make_stream(conteudo.encode("latin1")))
    pdf.pages.append(pikepdf.Page(pg))
    pdf.save(caminho)


def px2pt(v):
    return v / SAIDA_PPI * 72


def faixa(tema, nome, larg_mm, alt_mm, sangria=SANGRIA, tipo="grande"):
    """Toalhinha: a etiqueta grande na altura da peça, alongada sem emenda. Personagens na mesma escala e no mesmo
    lado em que estão na etiqueta (os da esquerda presos à esquerda, os da direita à direita); nome no espaço do meio."""
    fundo, pers, k0, alvo_w, alvo_h = fundo_peca(tema, larg_mm, alt_mm, sangria=sangria, tipo=tipo)
    h, w = fundo.shape[:2]
    k = alvo_h / h
    fb = cv2.resize(fundo, (int(round(w * k)), alvo_h), interpolation=cv2.INTER_CUBIC)
    inf = {}
    wl0 = fb.shape[1]
    fb = estende(fb, 1, alvo_w + 10, fb.shape[1] // 3, inf)
    off = (fb.shape[1] - alvo_w) // 2
    base = np.ascontiguousarray(fb[:, off:off + alvo_w])
    seg = sangria / 25.4 * SAIDA_PPI
    trim_w = alvo_w - 2 * seg
    def mapa(x):          # x na etiqueta (já na escala da peça) -> x na peça
        if not inf: return x - off
        if x <= inf["a"]: return x - off
        if x >= inf["b"]: return x + inf["extra"] - off
        return inf["a"] + (x - inf["a"]) * (inf["b"] - inf["a"] + inf["extra"]) / max(1, inf["b"] - inf["a"]) - off
    wl = w * k                                    # largura da etiqueta na escala da peça
    esq_x1, dir_x0 = seg + trim_w * 0.03, alvo_w - seg - trim_w * 0.03
    for p in pers:
        pw = p["img"].shape[1] * k
        x_rel = p["x"] * k
        if p["x"] + p["img"].shape[1] / 2 < w / 2:
            x = x_rel - (wl - alvo_w) * 0                # preso à esquerda (mesma distância da borda)
            x = max(x, 0)
            esq_x1 = max(esq_x1, x + pw)
        else:
            x = alvo_w - (wl - x_rel)                   # preso à direita
            x = min(x, alvo_w - pw)
            dir_x0 = min(dir_x0, x)
        cola(base, p["img"], x, p["y"] * k, k)
    a = tema_area(tema, tipo)
    y_top = a[0] * alvo_h; y_bot = a[1] * alvo_h
    m = trim_w * 0.025
    x0_, x1_ = esq_x1 + m, dir_x0 - m
    if inf and not inf.get("repetitivo", True):
        # fundo com desenho (balão, moldura, paisagem): o nome fica onde estava na etiqueta, acompanhando o fundo
        ar = json.load(open(f"moldes/tema-{tema.t}/areas.json")); ar = [e for e in ar if e["tipo"] == tipo][0]
        c0 = ar["caixa"][0]; corte_px = int(h * 0.12)
        kx = (DPI / 72) * k
        ax0 = mapa((ar["area"]["x0"] - c0) * kx - corte_px * k); ax1 = mapa((ar["area"]["x1"] - c0) * kx - corte_px * k)
        x0_, x1_ = max(ax0, seg + m), min(ax1, alvo_w - seg - m)
    ops, _ = bloco_nome(tema.fonte, tema.estilos, nome, px2pt((x0_ + x1_) / 2), px2pt(alvo_h - (y_top + y_bot) / 2), px2pt(x1_ - x0_), px2pt(y_bot - y_top))
    return base, ops


def tema_area(tema, tipo="grande"):
    """faixa vertical útil (fração da altura) onde o nome cabe na etiqueta, tirada da área-limite do molde"""
    a = json.load(open(f"moldes/tema-{tema.t}/areas.json"))
    e = [x for x in a if x["tipo"] == tipo][0]
    c = e["caixa"]; ar = e["area"]
    return ((ar["y0"] - c[1]) / (c[3] - c[1]), (ar["y1"] - c[1]) / (c[3] - c[1]))


def arranja(grupo):
    """posições dos personagens de um grupo (px do render). Se estão espalhados na etiqueta (ex.: um em cada canto), põe lado a lado."""
    if not grupo:
        return [], 0, 0
    gx0 = min(p["x"] for p in grupo); gy0 = min(p["y"] for p in grupo)
    gx1 = max(p["x"] + p["img"].shape[1] for p in grupo); gy1 = max(p["y"] + p["img"].shape[0] for p in grupo)
    soma = sum(p["img"].shape[0] * p["img"].shape[1] for p in grupo)
    if len(grupo) == 1 or (gx1 - gx0) * (gy1 - gy0) < 1.6 * soma:
        return [(p["img"], p["x"] - gx0, p["y"] - gy0) for p in grupo], gx1 - gx0, gy1 - gy0
    gs = sorted(grupo, key=lambda p: p["x"]); H = max(p["img"].shape[0] for p in gs)
    out, x = [], 0
    for p in gs:
        h, w = p["img"].shape[:2]
        out.append((p["img"], x, H - h)); x += int(w * 0.9)
    W = max(dx + im.shape[1] for im, dx, dy in out)
    return out, W, H


def poe_grupo(base, grupo, cx, y_baixo, max_w, max_h):
    """cola o grupo centrado em cx, com a base em y_baixo; devolve o topo (px)"""
    itens, W, H = arranja(grupo)
    if not itens:
        return y_baixo
    kp = min(max_w / W, max_h / H)
    x0, y0 = cx - W * kp / 2, y_baixo - H * kp
    for im, dx, dy in itens:
        cola(base, im, x0 + dx * kp, y0 + dy * kp, kp)
    return y0


# ---------------------------------------------------------------- peças
def toalhinha(tema, nome, dst):
    base, ops = faixa(tema, nome, 190, 55)
    salva_pdf(dst, base, 190, 55, ops)


def caneca(tema, nome, dst):
    """185x85 mm: duas faces (a 1/4 e 3/4 da volta, que ficam de frente com a alça à direita ou à esquerda):
    uma com os personagens da etiqueta grande, outra com os da média; nome em cima dos personagens nas duas."""
    sang = SANGRIA
    alvo_w = int(round((185 + 2 * sang) / 25.4 * SAIDA_PPI)); alvo_h = int(round((85 + 2 * sang) / 25.4 * SAIDA_PPI))
    seg = sang / 25.4 * SAIDA_PPI; tw, th = alvo_w - 2 * seg, alvo_h - 2 * seg
    fundo, pers_g = tema.etiqueta("grande")
    _, pers_m = tema.etiqueta("media")
    h, w = fundo.shape[:2]; corte = int(h * 0.12); fundo = fundo[:, corte:w - corte]
    k = alvo_h / h
    fb = cv2.resize(fundo, (int(round(fundo.shape[1] * k)), alvo_h), interpolation=cv2.INTER_CUBIC)
    fb = estende(fb, 1, alvo_w + 10, fb.shape[1] // 3)
    off = (fb.shape[1] - alvo_w) // 2
    base = np.ascontiguousarray(fb[:, off:off + alvo_w])
    a = tema_area(tema)
    ops = []
    for frac, grupo in ((0.25, pers_g), (0.75, pers_m or pers_g)):
        cx = seg + tw * frac
        topo = poe_grupo(base, grupo, cx, seg + th * (1 - 0.06), tw * 0.40, th * 0.56)
        y_top = seg + th * max(0.10, a[0]); y_bot = topo + th * 0.02
        ops.append((px2pt(cx), px2pt(alvo_h - (y_top + y_bot) / 2), px2pt(tw * 0.42), px2pt(y_bot - y_top)))
    smin = min(bloco_nome(tema.fonte, tema.estilos, nome, *c)[1][2] for c in ops)
    ops = [bloco_nome(tema.fonte, tema.estilos, nome, *c, max_s=smin)[0] for c in ops]
    salva_pdf(dst, base, 185, 85, "\n".join(ops))


def chaveiro(tema, nome, dst):
    """30x40 mm frente e verso, lado a lado (dobra no meio): frente com os personagens da grande, verso com os da média"""
    sang = 2.0
    alvo_w = int(round((60 + 2 * sang) / 25.4 * SAIDA_PPI)); alvo_h = int(round((40 + 2 * sang) / 25.4 * SAIDA_PPI))
    seg = sang / 25.4 * SAIDA_PPI
    fundo, pers_g = tema.etiqueta("grande")
    _, pers_m = tema.etiqueta("media")
    h, w = fundo.shape[:2]; corte = int(h * 0.12); fundo = fundo[:, corte:w - corte]
    k = alvo_h / h
    fb = cv2.resize(fundo, (int(round(fundo.shape[1] * k)), alvo_h), interpolation=cv2.INTER_CUBIC)
    fb = estende(fb, 1, alvo_w + 10, fb.shape[1] // 3)
    base = np.ascontiguousarray(fb[:, :alvo_w])
    face_w = 30 / 25.4 * SAIDA_PPI; face_h = 40 / 25.4 * SAIDA_PPI
    a = tema_area(tema)
    ops = []
    for i, grupo in enumerate((pers_g, pers_m or pers_g)):
        fx0 = seg + i * face_w
        if grupo:
            topo_pers = poe_grupo(base, grupo, fx0 + face_w / 2, seg + face_h * 0.95, face_w * 0.92, face_h * 0.52)
        else:
            topo_pers = seg + face_h * 0.6
        y_top = seg + face_h * max(0.12, a[0] * 0.9); y_bot = topo_pers - face_h * 0.02
        W_ = px2pt(face_w * 0.86); H_ = px2pt(y_bot - y_top)
        ops.append((px2pt(fx0 + face_w / 2), px2pt(alvo_h - (y_top + y_bot) / 2), W_, H_))
    smin = min(bloco_nome(tema.fonte, tema.estilos, nome, *c)[1][2] for c in ops)
    ops = [bloco_nome(tema.fonte, tema.estilos, nome, *c, max_s=smin)[0] for c in ops]
    # marcas de corte e de dobra (fora da área do chaveiro, na sangria não impressa)
    s = sang * MM; Wp = (60 + 2 * sang) * MM; Hp = (40 + 2 * sang) * MM
    marcas = "q 0 0 0 1 K 0.25 w\n"
    for x in (s, s + 30 * MM, s + 60 * MM):
        marcas += f"{x:.2f} 0 m {x:.2f} {s - 0.6:.2f} l S {x:.2f} {Hp:.2f} m {x:.2f} {Hp - s + 0.6:.2f} l S\n"
    for y in (s, Hp - s):
        marcas += f"0 {y:.2f} m {s - 0.6:.2f} {y:.2f} l S {Wp:.2f} {y:.2f} m {Wp - s + 0.6:.2f} {y:.2f} l S\n"
    marcas += "Q"
    salva_pdf(dst, base, 60, 40, "\n".join(ops), sangria=sang, marcas=marcas)


def garrafa(tema, nome, dst, largura_mm=40):
    """nome para gravação a laser: só preenchimento preto, largura de 40 mm, altura proporcional"""
    f, est = tema.fonte, tema.estilos
    ops, (L, A, s) = bloco_nome(f, est, nome, 0, 0, largura_mm * MM, 1000, so_preench=True, cor_unica="0 0 0 1 k")
    m = 1 * MM
    W, H = L + 2 * m, A + 2 * m
    pdf = pikepdf.new()
    cont = f"q 1 0 0 1 {W / 2:.3f} {H / 2:.3f} cm\n{ops}\nQ"
    pg = pikepdf.Dictionary(Type=pikepdf.Name.Page, MediaBox=[0, 0, W, H], Resources=pikepdf.Dictionary(),
                            Contents=pdf.make_stream(cont.encode("latin1")))
    pdf.pages.append(pikepdf.Page(pg))
    pdf.save(dst)
    return L / MM, A / MM


if __name__ == "__main__":
    t, nome = sys.argv[1], sys.argv[2]
    d = f"saida/{t}"; os.makedirs(d, exist_ok=True)
    tema = Tema(t)
    toalhinha(tema, nome, f"{d}/toalhinha.pdf")
    caneca(tema, nome, f"{d}/caneca.pdf")
    chaveiro(tema, nome, f"{d}/chaveiro.pdf")
    print("garrafa mm", garrafa(tema, nome, f"{d}/garrafa.pdf"))
