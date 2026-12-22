"""Promobilde for artikkelen om Euronext Growth på ASK (/artikler/euronext-growth-ask/).

Lager facebook-growth-ask-2027.jpg, 1200×628. Bare Facebook, siden exday.no
ikke har Instagram. Bildet navngir ingen aksje og har ingen yield. De to
stegene i kortet er regelen for aksjer man alt eier: selg på vanlig konto,
kjøp på nytt på ASK.

Kjør: python promo/generate_growth_ask_post.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from promo_felles import (  # noqa: E402
    ImageDraw, ROOT, GRONN, GRONN_L, GRONN_XL, LYS, HVIT, GRA, KORT, KANT,
    fnt, bredde, bakgrunn, logo, merkelapp, skriv_brutt,
)

URL = "exday.no/artikler/euronext-growth-ask/"
STEG = (16, 46, 28)


def steg(d, x, y, w, h, nr, tittel, tekst, farge):
    d.rounded_rectangle([x, y, x + w, y + h], radius=12, fill=STEG, outline=KANT, width=1)
    d.ellipse([x + 20, y + 22, x + 60, y + 62], fill=farge)
    f = fnt(20)
    d.text((x + 40 - bredde(d, nr, f) / 2, y + 30), nr, font=f, fill=KORT)
    d.text((x + 80, y + 20), tittel, font=fnt(20), fill=HVIT)
    skriv_brutt(d, x + 80, y + 50, tekst, fnt(15, False), w - 100, LYS, 22)


def pil_ned(d, cx, y):
    d.line([cx, y, cx, y + 16], fill=GRONN_L, width=4)
    d.polygon([(cx - 9, y + 14), (cx + 9, y + 14), (cx, y + 26)], fill=GRONN_L)


def kort(d, x, y, w, h):
    d.rounded_rectangle([x, y, x + w, y + h], radius=18, fill=KORT, outline=KANT, width=2)
    d.text((x + 28, y + 26), "Eier du aksjen fra før?", font=fnt(22), fill=HVIT)
    d.text((x + 28, y + 58), "Den kan ikke flyttes rett over.", font=fnt(16, False), fill=GRA)
    steg(d, x + 28, y + 98, w - 56, 112, "1", "Selg på vanlig konto",
         "Gevinst skattlegges. Tap gir fradrag.", GRONN_L)
    pil_ned(d, x + w / 2, y + 217)
    steg(d, x + 28, y + 250, w - 56, 112, "2", "Kjøp på nytt på ASK",
         "Derfra utsettes skatten til du tar ut mer enn du har satt inn.", GRONN_XL)
    d.text((x + 28, y + h - 46), "Spør megleren om de tilbyr det", font=fnt(15), fill=GRONN_XL)


def facebook():
    W, H = 1200, 628
    img = logo(bakgrunn(W, H), 60, 44, 180)
    d = ImageDraw.Draw(img)
    LX = 60
    merkelapp(d, LX, 116, "NYTT FRA 2027")
    d.text((LX, 166), "Euronext Growth", font=fnt(46), fill=HVIT)
    d.text((LX, 224), "på ASK", font=fnt(46), fill=GRONN_L)
    d.text((LX, 304), "Aksjer på Euronext Growth kan stå på", font=fnt(19, False), fill=LYS)
    d.text((LX, 332), "aksjesparekonto når selskapet hører", font=fnt(19, False), fill=LYS)
    d.text((LX, 360), "hjemme i EØS.", font=fnt(19, False), fill=LYS)
    by, knapp = 420, "Les hva som endrer seg  →"
    d.rounded_rectangle([LX, by, LX + bredde(d, knapp, fnt(19)) + 44, by + 52], radius=12, fill=GRONN)
    d.text((LX + 22, by + 13), knapp, font=fnt(19), fill=HVIT)
    d.text((LX, by + 68), URL, font=fnt(14, False), fill=GRONN_XL)
    kort(d, 640, 84, 500, 430)
    d.text((LX, H - 44), "exday.no  ·  Generell informasjon, ikke investeringsrådgivning",
           font=fnt(14, False), fill=GRA)
    return img


if __name__ == "__main__":
    ut = os.path.join(ROOT, "promo", "facebook-growth-ask-2027.jpg")
    facebook().convert("RGB").save(ut, "JPEG", quality=92, optimize=True, progressive=True)
    print("Lagret:", ut)
