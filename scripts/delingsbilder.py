"""Bildet som vises når noen deler en aksjeside (og:image), ett per aksje.

Alle sidene delte ett bilde til 26.12.2026. Nå tegner datajobben ett per aksje
på hvert språk, med navn, ex-dato og måneder, og legger det ved siden av siden
(aksjer/EQNR/deling.png). Reglene:

- **Ingen tall som endrer seg fra dag til dag.** Facebook husker bildet lenge,
  så kurs og yield er ikke med. Det som står der, er riktig den dagen siden ble
  delt, og en dato er alltid skrevet helt ut.
- **Et bilde tegnes bare når innholdet er nytt.** Innholdet står som en
  kontrollsum i PNG-fila, så fire kjøringer om dagen ikke gir fire nye filer.
  Kontrollsummen står også i adressen (?v=), så et nytt bilde blir hentet.
- **Uten Pillow eller ved en feil går kjøringen videre.** Siden bruker da bildet
  som ligger der, eller det felles.
"""
import datetime
import hashlib
import json
import os

import fetch_stocks as fs

ROT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FELLES = "https://exday.no/assets/og-bilde.png"
MAL = 1          # øk når tegningen endres, så alle bildene lages på nytt
BREDDE, HOYDE, MARG = 1200, 630, 72

TEKST = {
    "nb": {"ex": "Ex-dato {}", "foreslaatt": "Foreslått ex-dato {}", "kjop": "Siste dag å kjøpe: {}",
           "per": "{} per aksje", "vanligvis": "Går vanligvis ex i {}", "hver": "Går ex hver måned",
           "betalt": "Se hva selskapet har betalt", "nokkeltall": "Nøkkeltall og rapporter",
           "band": "Ex-utbytte siste 12 måneder", "neste": "Neste"},
    "en": {"ex": "Ex-dividend {}", "foreslaatt": "Proposed ex-dividend {}", "kjop": "Last day to buy: {}",
           "per": "{} per share", "vanligvis": "Usually goes ex in {}", "hver": "Goes ex every month",
           "betalt": "See what the company has paid", "nokkeltall": "Key figures and reports",
           "band": "Ex-dividend, last 12 months", "neste": "Next"},
}


def innhold(a, i_dag, sprak="nb"):
    """Alt som skal stå på bildet. Ren funksjon, så den kan testes uten Pillow."""
    import engelsk
    T = TEKST[sprak]
    en = sprak == "en"
    maaneder = engelsk.MND_LANG_EN if en else fs.MAANEDSNAVN[1:]

    def dato(d, aar=True):
        dag = f"{d.day} {maaneder[d.month - 1]}" if en else f"{d.day}. {maaneder[d.month - 1]}"
        return f"{dag} {d.year}" if aar else dag

    navn = engelsk.kort_navn(a) if en else fs._kort_selskapsnavn(a["navn"])
    sektor = engelsk.SEKTOR_EN.get(a.get("sektor"), "") if en else (a.get("sektor") or "")
    ex = str(a.get("ex_dato") or "")[:10]
    betalt = sorted({int(str(b.get("ex_dato"))[5:7]) for b in a.get("utbytte_12m_liste") or []
                     if len(str(b.get("ex_dato") or "")) >= 10 and str(b["ex_dato"])[:10] <= i_dag.isoformat()})
    neste, under = None, ""
    if ex > i_dag.isoformat():
        d = datetime.date.fromisoformat(ex)
        neste = d.month
        hoved = T["foreslaatt" if fs.ex_forbehold_gjelder(a, i_dag) else "ex"].format(dato(d))
        t = fs.utbytte_i_tittel(a, i_dag)
        deler = []
        if t and t["art"] == "neste":
            belop = (engelsk.belop(t["belop"], t["valuta"]) if en else fs._kal_belop(t["belop"], t["valuta"]))
            deler.append(T["per"].format(belop))
        deler.append(T["kjop"].format(dato(fs.forrige_borsdag(d), aar=False)))
        under = " · ".join(deler)
    else:
        mnd = a.get("utbetalingsmaaneder") or []
        lopende = (fs.i_rangering(a) and (a.get("utbytte_per_aksje") or 0) > 0
                   and a.get("arsrate_kilde") not in fs.UTEN_LOPENDE_UTBYTTE)
        if lopende and len(mnd) == 12:
            hoved = T["hver"]
        elif lopende and mnd:
            hoved = T["vanligvis"].format(engelsk.maaneder(mnd) if en else fs._maaneder_tekst(mnd))
        else:
            hoved = T["nokkeltall" if fs.uten_utbyttebevis(a) else "betalt"]
    band = (["neste" if m == neste else "ja" if m in betalt else "nei" for m in range(1, 13)]
            if betalt or neste else [])
    return {"navn": navn, "linje": " · ".join(x for x in (a["ticker"], sektor) if x), "hoved": hoved,
            "under": under, "band": band, "bandtekst": T["band"], "neste": T["neste"] if neste else ""}


def versjon(inn):
    return hashlib.sha256(json.dumps([MAL, inn], ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:8]


def tegn(inn):
    """Bildet som en PIL-tegning, 1200 × 630."""
    from PIL import Image, ImageDraw, ImageFont

    def skrift(px, vekt):
        f = ImageFont.truetype(os.path.join(ROT, "scripts", "deling", "Inter-latin.ttf"), px)
        f.set_variation_by_axes([vekt])
        return f

    def passende(tekst, storrelser, vekt, linjer_maks):
        """Største skrift der teksten får plass, brutt på mellomrom."""
        for px in storrelser:
            f, linjer = skrift(px, vekt), [""]
            for ord_ in tekst.split(" "):
                ny = (linjer[-1] + " " + ord_).strip()
                if f.getlength(ny) <= BREDDE - 2 * MARG or not linjer[-1]:
                    linjer[-1] = ny
                else:
                    linjer.append(ord_)
            if len(linjer) <= linjer_maks and all(f.getlength(l) <= BREDDE - 2 * MARG for l in linjer):
                break
        return f, px, linjer[:linjer_maks]

    bilde = Image.new("RGB", (BREDDE, HOYDE), "#1c2631")
    t = ImageDraw.Draw(bilde)
    logo = Image.open(os.path.join(ROT, "logo", "exday_logo_inverse.png")).convert("RGBA")
    logo = logo.crop(logo.getbbox())
    logo = logo.resize((round(logo.width * 52 / logo.height), 52), Image.LANCZOS)
    bilde.paste(logo, (MARG, 60), logo)
    f = skrift(32, 500)
    t.text((BREDDE - MARG, 86), inn["linje"], font=f, fill="#cbd5e1", anchor="rm")

    y = 168
    f, px, linjer = passende(inn["navn"], (88, 76, 64, 54), 700, 1)
    t.text((MARG, y), linjer[0], font=f, fill="#ffffff", anchor="la")
    y += round(px * 1.2) + 26
    f, px, linjer = passende(inn["hoved"], (50, 44, 38), 600, 2)
    for l in linjer:
        t.text((MARG, y), l, font=f, fill="#ffffff", anchor="la")
        y += round(px * 1.25)
    if inn["under"]:
        t.text((MARG, y + 8), inn["under"], font=skrift(32, 400), fill="#cbd5e1", anchor="la")

    if inn["band"]:
        topp, gap = 486, 12
        bredde = (BREDDE - 2 * MARG - 11 * gap) / 12
        t.text((MARG, topp - 40), inn["bandtekst"], font=skrift(24, 500), fill="#94a3b8", anchor="la")
        for i, slag in enumerate(inn["band"]):
            x = MARG + i * (bredde + gap)
            farge = {"ja": "#3f8a63", "neste": "#ffffff", "nei": "#2f3b49"}[slag]
            t.rounded_rectangle((x, topp, x + bredde, topp + 40), 8, fill=farge)
            t.text((x + bredde / 2, topp + 70), "JFMAMJJASOND"[i], font=skrift(26, 600),
                   fill="#ffffff" if slag != "nei" else "#94a3b8", anchor="mm")
        if inn["neste"]:
            f = skrift(24, 600)
            x = BREDDE - MARG
            t.text((x, topp - 40), inn["neste"], font=f, fill="#ffffff", anchor="ra")
            x -= f.getlength(inn["neste"]) + 30
            t.rounded_rectangle((x, topp - 34, x + 20, topp - 14), 5, fill="#ffffff")
    return bilde


def _sti(a, rot, sprak):
    mappe = ("en", "stocks") if sprak == "en" else ("aksjer",)
    return os.path.join(rot, *mappe, a["ticker"], "deling.png")


def lag_bilder(aksjer, rot, i_dag=None, sprak="nb"):
    """Tegner bildene som mangler eller har nytt innhold. Returnerer antallet.
    Aksjer uten mappe hoppes over, så et bilde aldri lager en side."""
    i_dag = i_dag or datetime.date.today()
    try:
        from PIL import Image, PngImagePlugin
    except ImportError:
        print("Delingsbilder: Pillow mangler, bildene er ikke oppdatert")
        return 0
    laget = 0
    for a in aksjer:
        sti = _sti(a, rot, sprak)
        if not os.path.isdir(os.path.dirname(sti)):
            continue
        try:
            inn = innhold(a, i_dag, sprak)
            v = versjon(inn)
            if os.path.exists(sti):
                with Image.open(sti) as gammel:
                    if gammel.info.get("exday") == v:
                        continue
            info = PngImagePlugin.PngInfo()
            info.add_text("exday", v)
            tegn(inn).quantize(64).save(sti, optimize=True, pnginfo=info)
            laget += 1
        except Exception as e:   # et bilde skal aldri stoppe datajobben
            print(f"Delingsbilder: {a.get('ticker')} ({sprak}): {e}")
    return laget


def bilde_meta(a, rot=ROT, i_dag=None, sprak="nb"):
    """og:image-linjene for sidene til en aksje. Det felles bildet når aksjen ikke har et eget."""
    import html
    i_dag = i_dag or datetime.date.today()
    url, alt = FELLES, ""
    if os.path.exists(_sti(a, rot, sprak)):
        inn = innhold(a, i_dag, sprak)
        mappe = "en/stocks" if sprak == "en" else "aksjer"
        url = f"https://exday.no/{mappe}/{a['ticker']}/deling.png?v={versjon(inn)}"
        alt = html.escape(f"{inn['navn']}: {inn['hoved']}")
    return (f'<meta property="og:image" content="{url}"/>\n'
            '  <meta property="og:image:width" content="1200"/>\n'
            '  <meta property="og:image:height" content="630"/>'
            + (f'\n  <meta property="og:image:alt" content="{alt}"/>' if alt else "")), url
