"""Promobilder for utbyttekalenderen for 2027 (/utbyttekalender/).

Lager to JPEG-er:

* facebook-kalender-2027.jpg   1200×628   (lenkebilde for Facebook)
* instagram-kalender-2027.jpg  1080×1350  (Instagram, 4:5)

Et tips, ikke en kunngjøring. Bildet har **ingen tall som kan drive** og
navngir ingen aksje. Månedsrutene er en illustrasjon av månedsoversikten under
tabellen: hvilke måneder som har ringer og prikker, er valgt fritt
(ILLUSTRASJON nedenfor) og er ikke et mål på hvor mange aksjer som går ex.
Ringene står for «pleier å gå ex» (anslag ut fra tidligere år), de fylte
prikkene for en kunngjort ex-dato, slik siden skiller mellom de to.

Kjør: python promo/generate_kalender_2027_post.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from promo_felles import (  # noqa: E402
    ImageDraw, ROOT, GRONN, GRONN_L, GRONN_XL, LYS, HVIT, GRA, KORT, KANT,
    fnt, bredde, bakgrunn, logo, merkelapp,
)

URL = "exday.no/utbyttekalender/"
MANEDER = ("jan", "feb", "mar", "apr", "mai", "jun",
           "jul", "aug", "sep", "okt", "nov", "des")

# Måned -> (antall ringer, antall fylte prikker). Fritt valgt illustrasjon,
# ikke data. Ingen måned har mer enn tre merker, så rutene leses som et
# mønster og ikke som et antall.
ILLUSTRASJON = {
    1: (1, 1), 2: (2, 1), 3: (3, 0), 4: (2, 0), 5: (3, 0), 6: (1, 0),
    7: (1, 0), 8: (2, 0), 9: (1, 0), 10: (1, 0), 11: (3, 0), 12: (1, 0),
}
TOM_RUTE = (16, 46, 28)


def ring(draw, cx, cy, r, bredde_px):
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=GRONN_L, width=bredde_px)


def prikk(draw, cx, cy, r):
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=GRONN_L)


def kalenderkort(draw, x, y, w, h, s=1.0):
    """Utbyttekalenderen for 2027 som tolv månedsruter, uten tall."""
    draw.rounded_rectangle([x, y, x + w, y + h], radius=int(18 * s), fill=KORT)
    draw.rounded_rectangle([x, y, x + w, y + h], radius=int(18 * s), outline=KANT, width=2)

    pad = int(28 * s)
    draw.text((x + pad, y + pad), "Utbyttekalender 2026 og 2027", font=fnt(int(20 * s)), fill=HVIT)
    draw.text((x + pad, y + pad + int(32 * s)), "Når aksjene pleier å gå ex",
              font=fnt(int(14 * s), False), fill=GRA)

    gy = y + pad + int(66 * s)
    kol = 6
    mellom = int(10 * s)
    rb = (w - 2 * pad - mellom * (kol - 1)) / kol
    rh = int(66 * s)
    mf = fnt(int(13 * s), False)
    r = int(6 * s)
    for i, navn in enumerate(MANEDER):
        rx = x + pad + (i % kol) * (rb + mellom)
        ry = gy + (i // kol) * (rh + mellom)
        draw.rounded_rectangle([rx, ry, rx + rb, ry + rh], radius=int(8 * s),
                               fill=TOM_RUTE, outline=KANT, width=1)
        draw.text((rx + (rb - bredde(draw, navn, mf)) / 2, ry + int(9 * s)), navn, font=mf, fill=GRA)
        ringer, prikker = ILLUSTRASJON[i + 1]
        merker = ["p"] * prikker + ["r"] * ringer
        avstand = 3 * r
        start = rx + rb / 2 - (len(merker) - 1) * avstand / 2
        my = ry + rh - int(20 * s)
        for j, m in enumerate(merker):
            cx = start + j * avstand
            if m == "p":
                prikk(draw, cx, my, r)
            else:
                ring(draw, cx, my, r, max(2, int(2 * s)))

    # Forklaring av merkene.
    ly = gy + 2 * rh + mellom + int(30 * s)
    lf = fnt(int(15 * s), False)
    ring(draw, x + pad + r, ly + int(10 * s), r, max(2, int(2 * s)))
    draw.text((x + pad + 3 * r + int(4 * s), ly), "Pleier å gå ex: anslag ut fra tidligere år",
              font=lf, fill=LYS)
    ly += int(32 * s)
    prikk(draw, x + pad + r, ly + int(10 * s), r)
    draw.text((x + pad + 3 * r + int(4 * s), ly), "Kunngjort ex-dato", font=lf, fill=LYS)

    ly += int(46 * s)
    draw.line([x + pad, ly, x + w - pad, ly], fill=KANT, width=1)
    ly += int(16 * s)
    draw.text((x + pad, ly), "Pengene kommer én til to uker etter ex-dato",
              font=fnt(int(15 * s)), fill=GRONN_XL)

    draw.text((x + pad, y + h - pad - int(16 * s)), "Illustrasjon, ikke data",
              font=fnt(int(13 * s), False), fill=GRA)


def facebook():
    W, H = 1200, 628
    img = bakgrunn(W, H)
    img = logo(img, 60, 44, 180)
    d = ImageDraw.Draw(img)
    LX = 60

    merkelapp(d, LX, 116, "TIPS")
    d.text((LX, 166), "Når går aksjene", font=fnt(44), fill=HVIT)
    d.text((LX, 220), "ex i 2027?", font=fnt(44), fill=GRONN_L)

    d.text((LX, 296), "Månedsoversikten viser når de pleier å gå ex.", font=fnt(19, False), fill=LYS)
    d.text((LX, 324), "Et anslag, ikke kunngjorte datoer.", font=fnt(19, False), fill=LYS)

    by = 400
    knapp = "Se utbyttekalenderen  →"
    d.rounded_rectangle([LX, by, LX + bredde(d, knapp, fnt(19)) + 44, by + 52], radius=12, fill=GRONN)
    d.text((LX + 22, by + 13), knapp, font=fnt(19), fill=HVIT)
    d.text((LX, by + 68), URL, font=fnt(13, False), fill=GRONN_XL)

    kalenderkort(d, 640, 84, 500, 460)

    d.text((LX, H - 44), "exday.no  ·  Utbytteaksjer på Oslo Børs", font=fnt(14, False), fill=GRA)
    return img


def instagram():
    W, H = 1080, 1350
    img = bakgrunn(W, H)
    img = logo(img, 72, 64, 220)
    d = ImageDraw.Draw(img)
    LX = 72

    merkelapp(d, LX, 170, "TIPS", 18)
    d.text((LX, 236), "Når går aksjene", font=fnt(62), fill=HVIT)
    d.text((LX, 310), "ex i 2027?", font=fnt(62), fill=GRONN_L)
    d.text((LX, 404), "Månedsoversikten viser når de pleier å gå ex.", font=fnt(27, False), fill=LYS)
    d.text((LX, 442), "Et anslag, ikke kunngjorte datoer.", font=fnt(27, False), fill=LYS)

    kalenderkort(d, LX, 520, W - 2 * LX, 560, s=1.3)

    d.text((LX, 1150), "Se utbyttekalenderen på exday.no", font=fnt(28), fill=HVIT)
    d.text((LX, 1194), "Utbytteaksjer på Oslo Børs", font=fnt(20, False), fill=GRONN_XL)
    return img


if __name__ == "__main__":
    for navn, lag in (("facebook-kalender-2027.jpg", facebook),
                      ("instagram-kalender-2027.jpg", instagram)):
        ut = os.path.join(ROOT, "promo", navn)
        lag().convert("RGB").save(ut, "JPEG", quality=92, optimize=True, progressive=True)
        print("Lagret:", ut)
