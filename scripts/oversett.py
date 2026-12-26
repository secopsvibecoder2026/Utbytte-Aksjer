"""Porten for engelske oversettelser av de håndskrevne tekstene.

Bare det som er skrevet for hånd, oversettes: sektortekstene i
sektortekster.py (SEKTOR_REDAKSJONELL) og selskapstekstene (innledningen i
tickers.json). Alt med tall bygges på engelsk av engelsk.py fra dataene.

Oversettelsene ligger i data/tekster_en.json med en kontrollsum av den norske
kilden. Endres den norske teksten, regnes oversettelsen som utdatert, og
engelsk.py viser den ikke før den er oversatt på nytt.

    python scripts/oversett.py --ko 10                 # neste i køen
    python scripts/oversett.py --kilde selskap EQNR    # kilde og ordlistetreff
    python scripts/oversett.py --skriv selskap EQNR fil.txt
    python scripts/oversett.py --kilde rapport EQNR/2026-Q3
    python scripts/oversett.py --kilde hendelse SKUE   # boksen om fusjon, bud osv.
    python scripts/oversett.py --sjekk [--streng]
    python scripts/oversett.py --dekning              # hva som mangler på engelsk (for /status)

Rapportoppsummeringene (data/rapporter/) oversettes som JSON med samme form
som kilden. Porten krever at hver tabellcelle har de samme tallene, samme
fortegn og samme enhet (mill. → million, kr → NOK), og at hvert prosafelt har
de samme tallene som det norske.
"""

import argparse
import hashlib
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEKSTER = os.path.join(ROT, "data", "tekster_en.json")
ORDLISTE = os.path.join(ROT, "data", "ordliste_en.json")
ARTER = ("sektor", "selskap", "side", "rapport", "hendelse")

# Engelsk er lengre enn norsk i ord (sammensatte ord deles), men ikke mye.
ORD_FORHOLD = (0.85, 1.6)
# De faste sidene kan tilpasses lesere utenfor Norge (FAQ om norsk skatt), så
# de får mer rom nedover.
SIDE_FORHOLD = (0.6, 1.6)

# Norske småord som ikke finnes på engelsk. «for» og «i» er utelatt.
NORSK_RE = re.compile(r"\b(og|ikke|det|som|av|med|også|eller|har|blir|ble|selskapet|"
                      r"utbytte\w*|aksje\w*|banken|ved|etter|mellom|når)\b", re.I)


def _les(sti, standard):
    try:
        with open(sti, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return standard


def ordliste():
    return _les(ORDLISTE, {"termer": {}, "unngaa": []})


def tekster():
    return _les(TEKSTER, {art: {} for art in ARTER})


def kontrollsum(tekst):
    return hashlib.sha256(tekst.strip().encode("utf-8")).hexdigest()[:16]


def _aksjer():
    with open(os.path.join(ROT, "data", "aksjer.json"), encoding="utf-8") as f:
        return {a["ticker"]: a for a in json.load(f)["aksjer"]}


# ── Rapportoppsummeringer ───────────────────────────────────────────────────
# Nøkkelen er «TICKER/PERIODE» (EQNR/2026-Q3). Bare feltene leseren ser,
# oversettes; tittelen på børsmeldingen og delingsteksten står ikke på siden.

RAPPORT_PROSA = ("resultat", "utbytte", "plan")

# Enheter i tabellcellene: norsk mønster → engelske former, minst én må stå.
RAPPORT_ENHET = (
    (r"\bmill\b", ("million",)), (r"\bmrd\b", ("billion",)), (r"\btusen\b", ("thousand",)),
    (r"\bkr\b|\bkroner\b", ("NOK",)), (r"\btonn\b", ("tonnes", "tons")),
    (r"\bfoe\b|\bo\.\s*e\.", ("boe", "oil equivalent")), (r"\bfat\b", ("barrel",)),
    (r"\bper dag\b", ("per day", "/day")), (r"\bunderskudd\b", ("loss", "deficit")),
    (r"%", ("%",)),
)
RAPPORT_KODER = ("USD", "EUR", "DKK", "SEK", "CHF", "GBP", "GWh", "boepd", "mboepd", "pp")


def rapport_felt(r):
    """Feltene i en oppsummering som oversettes, i en fast form."""
    return {
        "resultat": r.get("resultat") or "",
        "nokkeltall": [{"navn": t.get("navn") or "", "naa": t.get("naa") or "",
                        "forrige": t.get("forrige") or ""} for t in (r.get("nokkeltall") or [])],
        "utbytte": r.get("utbytte") or "",
        "plan": r.get("plan") or "",
        "ellers": [x for x in (r.get("ellers") or []) if x],
    }


def rapport_kilde(r):
    """Den norske kilden til en oppsummering som tekst; kontrollsummen tas av den."""
    return json.dumps(rapport_felt(r), ensure_ascii=False, indent=1, sort_keys=True)


def rapport_nokkel(ticker, r):
    return f"{ticker}/{r.get('periode') or ''}"


def _finn_rapport(nokkel):
    ticker, _, periode = nokkel.partition("/")
    import kvartalsrapport as kr
    for r in kr.les_rapporter(ROT).get(ticker) or []:
        if r.get("periode") == periode:
            return r
    return None


def _negativ(celle):
    return bool(re.search(r"[−-]\s*\d|underskudd|\bloss\b|\bdeficit\b", celle, re.I))


def _celle_feil(sted, no, en):
    feil = []
    if bool(no.strip()) != bool(en.strip()):
        return [f"{sted}: tom på det ene språket"]
    if _tall(no) != _tall(en):
        feil.append(f"{sted}: tallene «{no}» og «{en}» er ikke de samme")
    if _negativ(no) != _negativ(en):
        feil.append(f"{sted}: fortegnet i «{no}» og «{en}» er ikke det samme")
    for monster, former in RAPPORT_ENHET:
        if re.search(monster, no, re.I) and not any(f.lower() in en.lower() for f in former):
            feil.append(f"{sted}: «{no}» skal ha {' / '.join(former)} på engelsk")
    for kode in RAPPORT_KODER:
        if re.search(r"\b" + re.escape(kode) + r"\b", no) and kode not in en:
            feil.append(f"{sted}: «{kode}» mangler i «{en}»")
    return feil


def _prosa_tall(no):
    """Tallene et prosafelt må ha på engelsk. «3. kvartal» og «1. halvår» kan
    skrives med ord («third quarter»), så de sifrene kreves ikke."""
    ord_ = {m.group(1) for m in re.finditer(r"\b(\d)\.\s*(kvartal|halvår)", no)}
    return _tall(no) - ord_


def valider_rapport(engelsk, norsk, navn=""):
    """Feil i en oversatt oppsummering. Formen, tallene og enhetene først,
    så de vanlige språkkravene på all prosa samlet."""
    try:
        en = json.loads(engelsk)
        no = json.loads(norsk)
    except ValueError as e:
        return [f"ikke gyldig JSON: {e}"]
    if not isinstance(en, dict) or set(en) != set(no):
        return [f"feltene skal være {sorted(no)}"]
    feil = []
    for felt in RAPPORT_PROSA:
        n, e = no[felt], en[felt]
        if not isinstance(e, str) or bool(n.strip()) != bool(e.strip()):
            feil.append(f"{felt}: tom på det ene språket")
            continue
        mangler = _prosa_tall(n) - _tall(e)
        if mangler:
            feil.append(f"{felt}: tall som mangler: {sorted(mangler)}")
    if not isinstance(en["ellers"], list) or len(en["ellers"]) != len(no["ellers"]):
        feil.append(f"ellers: skal ha {len(no['ellers'])} punkter")
    else:
        for i, (n, e) in enumerate(zip(no["ellers"], en["ellers"])):
            mangler = _prosa_tall(n) - _tall(e)
            if mangler:
                feil.append(f"ellers {i + 1}: tall som mangler: {sorted(mangler)}")
    if not isinstance(en["nokkeltall"], list) or len(en["nokkeltall"]) != len(no["nokkeltall"]):
        feil.append(f"nokkeltall: skal ha {len(no['nokkeltall'])} rader")
    else:
        for i, (n, e) in enumerate(zip(no["nokkeltall"], en["nokkeltall"])):
            if not isinstance(e, dict) or set(e) != {"navn", "naa", "forrige"}:
                feil.append(f"nokkeltall {i + 1}: skal ha navn, naa og forrige")
                continue
            if not e["navn"].strip():
                feil.append(f"nokkeltall {i + 1}: navnet er tomt")
            for k in ("naa", "forrige"):
                feil += _celle_feil(f"nokkeltall {i + 1} {k}", n[k], e[k])
    if feil:
        return feil
    # Prosa og radnavn samlet, mot de vanlige kravene (lengde, ordliste, norske ord, streker).
    def prosa(d):
        return "\n\n".join([d["resultat"], d["utbytte"], d["plan"]] + list(d["ellers"])
                            + [t["navn"] for t in d["nokkeltall"]])
    return valider("rapport", "", prosa(en), prosa(no), navn)


def kilde(art, nokkel, aksjer=None):
    """Den norske kildeteksten, eller "" når den ikke finnes."""
    if art == "rapport":
        r = _finn_rapport(nokkel)
        return rapport_kilde(r) if r else ""
    if art == "side":
        import engelsk
        return engelsk.norsk_side_kilde(nokkel) if nokkel in engelsk.SIDEKILDER else ""
    if art == "sektor":
        import sektortekster
        return (sektortekster.SEKTOR_REDAKSJONELL.get(nokkel) or "").strip()
    import fetch_stocks as fs
    a = (aksjer or _aksjer()).get(nokkel)
    if not a:
        return ""
    if art == "hendelse":
        # Teksten om en hendelse i tickers.json (fusjon, bud …), vist i boksen på aksjesiden.
        h = a.get("hendelse")
        return h["tekst"].strip() if fs.gyldig_hendelse(h) else ""
    return (fs._redaksjonell_intro(nokkel, a.get("sektor", "")) or "").strip()


def _ord(tekst):
    return re.findall(r"[^\W\d_]+(?:[-'][^\W\d_]+)*", re.sub(r"<[^>]+>", " ", tekst))


def _tall(tekst):
    """Tall som mengde av sifferstrenger, uten tusen- og desimalskille. En
    HTML-tagg skiller to tall, så «<td>5</td><td>129 000 kr</td>» er 5 og 129000,
    ikke 5129000. Entiteter løses opp, så «5&nbsp;000» er 5000."""
    return {re.sub(r"\D", "", t) for t in re.findall(r"\d[\d\s.,]*\d|\d", html.unescape(re.sub(r"<[^>]+>", " | ", tekst)))
            if re.sub(r"\D", "", t)}


def _tagger(tekst):
    return re.findall(r"</?([a-z0-9]+)", tekst)


def ordlistetreff(norsk, liste=None):
    """[(norsk stamme, [engelske former])] for termene som står i kilden."""
    liste = liste or ordliste()
    treff = []
    for stamme, former in liste["termer"].items():
        if re.search(r"(?<!\w)(" + stamme + ")", re.sub(r"\s+", " ", norsk), re.I):
            treff.append((stamme, former))
    return treff


def valider(art, nokkel, engelsk, norsk, navn=""):
    """Liste med feil. Tom liste betyr at teksten kan lagres."""
    feil = []
    if not engelsk.strip():
        return ["teksten er tom"]
    liste = ordliste()
    n_no, n_en = len(_ord(norsk)), len(_ord(engelsk))
    lav_g, hoy_g = SIDE_FORHOLD if art == "side" else ORD_FORHOLD
    if n_no and not (lav_g <= n_en / n_no <= hoy_g):
        feil.append(f"lengde: {n_en} ord mot {n_no} i kilden (forhold {n_en / n_no:.2f})")
    uten_unntak = engelsk
    for unntak in liste.get("tall_unntak", []):
        uten_unntak = uten_unntak.replace(unntak, " ")
    ekstra = _tall(uten_unntak) - _tall(norsk)
    if ekstra:
        feil.append(f"tall som ikke står i kilden: {sorted(ekstra)}")
    mangler = {t for t in _tall(norsk) if len(t) == 4 and t.startswith(("19", "20"))} - _tall(engelsk)
    if mangler:
        feil.append(f"årstall i kilden som mangler: {sorted(mangler)}")
    if art == "sektor" and _tagger(engelsk) != _tagger(norsk):
        feil.append("HTML-taggene er ikke de samme som i kilden, i samme rekkefølge")
    lav = re.sub(r"\s+", " ", engelsk.lower())
    for stamme, former in ordlistetreff(norsk, liste):
        if not any(f.lower() in lav for f in former):
            feil.append(f"ordliste: «{stamme}» skal bli {' / '.join(former)}")
    for ord_ in liste["unngaa"]:
        if ord_.lower() in lav:
            feil.append(f"unngå: «{ord_.strip()}»")
    renset = re.sub(r"<[^>]+>", " ", engelsk)
    for egennavn in sorted(filter(None, [navn] + liste.get("egennavn", [])), key=len, reverse=True):
        renset = renset.replace(egennavn, " ")
    norske = NORSK_RE.findall(renset)
    if norske:
        feil.append(f"norske ord: {sorted(set(norske))[:8]}")
    if re.search("[«»]", engelsk):
        feil.append("anførselstegn: bruk “ ” på engelsk, ikke « »")
    # Tankestrek: ingen, bortsett fra mellom tall (2021–2025).
    # En strek alene i et felt («–» til kalkulatoren har svart) er ikke en setning.
    streker = re.findall(r"(?<!\d)[—–](?!\d)", re.sub(r"<[^>]+>", " ", re.sub(r">\s*[—–]\s*<", "><", engelsk)))
    if streker:
        feil.append(f"{len(streker)} tankestrek(er); skriv om setningen")
    return feil


def lagre(art, nokkel, engelsk, norsk):
    # Lås, så to agenter som lagrer samtidig ikke skriver over hverandre.
    import fcntl
    with open(TEKSTER + ".las", "w") as las:
        fcntl.flock(las, fcntl.LOCK_EX)
        data = tekster()
        data.setdefault(art, {})[nokkel] = {"tekst": engelsk.strip(), "kilde": kontrollsum(norsk)}
        for a in ARTER:
            data[a] = dict(sorted(data.get(a, {}).items()))
        midl = TEKSTER + ".tmp"
        with open(midl, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(midl, TEKSTER)


def gjeldende(art, nokkel, norsk):
    """Oversettelsen når den hører til denne kilden, ellers ""."""
    rad = tekster().get(art, {}).get(nokkel) or {}
    return rad.get("tekst", "") if norsk and rad.get("kilde") == kontrollsum(norsk) else ""


def ko(antall):
    """Sektorene først, så selskapene etter markedsverdi. Utdaterte før nye."""
    import sektortekster
    data, aksjer = tekster(), _aksjer()
    i_bruk = {a.get("sektor") for a in aksjer.values()}
    # Forsyning har tekst men ingen aksjer siden ELMRA gikk ut; den har ingen side.
    import engelsk
    kandidater = [("side", k, 2e9) for k in engelsk.SIDEKILDER]
    kandidater += [("sektor", k, 1e9) for k in sektortekster.SEKTOR_REDAKSJONELL if k in i_bruk]
    # Bare selskaper som kan få en engelsk side (fetch_stocks.kan_faa_engelsk_side()):
    # B-aksjer, sider uten utbyttebevis og selskaper på vei ut av børsen får ingen.
    import fetch_stocks as fs
    kandidater += [("selskap", t, a.get("markedsverdi_mrd") or 0) for t, a in aksjer.items()
                   if fs.kan_faa_engelsk_side(a)]
    kandidater += [("hendelse", t, 3e9) for t, a in aksjer.items()
                   if a.get("hendelse") and fs.kan_faa_engelsk_side(a)]
    ut = []
    for art, nokkel, vekt in kandidater:
        norsk = kilde(art, nokkel, aksjer)
        if not norsk:
            continue
        rad = data.get(art, {}).get(nokkel)
        if rad and rad.get("kilde") == kontrollsum(norsk):
            continue
        ut.append((0 if rad else 1, -vekt, art, nokkel, "utdatert" if rad else "ny"))
    ut.sort()
    return [(art, n, status) for _, _, art, n, status in ut[:antall]]


def dekning(aksjer=None, rot=ROT):
    """Hva som mangler eller er utdatert på engelsk, til den interne statussiden.

    Teller bare det som kan få en engelsk side: aksjer etter
    fetch_stocks.kan_faa_engelsk_side(), sektorer med aksjer, de faste sidene
    og rapportene til aksjer med engelsk side. Aksjer og rapporter står
    største selskap først."""
    import engelsk
    import fetch_stocks as fs
    import kvartalsrapport as kr
    import sektortekster
    aksjer = aksjer or _aksjer()
    data = tekster()
    etter_verdi = sorted(aksjer.values(), key=lambda a: -(a.get("markedsverdi_mrd") or 0))

    def status(art, nokkel, norsk):
        rad = data.get(art, {}).get(nokkel)
        if not rad:
            return "mangler"
        return "ok" if rad.get("kilde") == kontrollsum(norsk) else "utdatert"

    ut = {"aksjer_mulige": 0, "aksjer_uten_side": [], "utdatert": {}, "mangler": {},
          "rapporter": 0, "rapporter_oversatt": 0, "rapporter_uten": []}
    for a in etter_verdi:
        if not fs.kan_faa_engelsk_side(a):
            continue
        ut["aksjer_mulige"] += 1
        st = status("selskap", a["ticker"], kilde("selskap", a["ticker"], aksjer))
        if st == "mangler":
            ut["aksjer_uten_side"].append(a["ticker"])
        elif st == "utdatert":
            ut["utdatert"].setdefault("selskap", []).append(a["ticker"])
        norsk = kilde("hendelse", a["ticker"], aksjer)
        st = status("hendelse", a["ticker"], norsk) if norsk else "ok"
        if st != "ok":
            ut["mangler" if st == "mangler" else "utdatert"].setdefault("hendelse", []).append(a["ticker"])
    i_bruk = {a.get("sektor") for a in aksjer.values()}
    for sektor in sektortekster.SEKTOR_REDAKSJONELL:
        if sektor in i_bruk:
            st = status("sektor", sektor, kilde("sektor", sektor, aksjer))
            if st != "ok":
                ut["mangler" if st == "mangler" else "utdatert"].setdefault("sektor", []).append(sektor)
    for slug in engelsk.SIDEKILDER:
        norsk = kilde("side", slug, aksjer)
        if norsk:
            st = status("side", slug, norsk)
            if st != "ok":
                ut["mangler" if st == "mangler" else "utdatert"].setdefault("side", []).append(slug)
    alle = kr.les_rapporter(rot)
    for a in etter_verdi:
        if not fs.har_engelsk_side(a):
            continue
        for r in alle.get(a["ticker"]) or []:
            ut["rapporter"] += 1
            st = status("rapport", rapport_nokkel(a["ticker"], r), rapport_kilde(r))
            if st == "ok":
                ut["rapporter_oversatt"] += 1
            else:
                if st == "utdatert":
                    ut["utdatert"].setdefault("rapport", []).append(rapport_nokkel(a["ticker"], r))
                if a["ticker"] not in ut["rapporter_uten"]:
                    ut["rapporter_uten"].append(a["ticker"])
    return ut


def dekning_tekst(d, vis=10):
    """Dekningen som korte linjer, klare for statussiden."""
    def liste(xs):
        if not xs:
            return "ingen"
        return ", ".join(xs[:vis]) + (f" og {len(xs) - vis} til" if len(xs) > vis else "")
    linjer = [
        f"Engelske aksjesider: {d['aksjer_mulige'] - len(d['aksjer_uten_side'])} av "
        f"{d['aksjer_mulige']} mulige. Mangler selskapstekst: {liste(d['aksjer_uten_side'])}.",
        f"Rapporter på engelsk: {d['rapporter_oversatt']} av {d['rapporter']}. "
        f"Største uten: {liste(d['rapporter_uten'])}.",
    ]
    for art in ARTER:
        if d["utdatert"].get(art):
            linjer.append(f"Utdatert ({art}): {liste(d['utdatert'][art])}.")
        if d["mangler"].get(art):
            linjer.append(f"Mangler ({art}): {liste(d['mangler'][art])}.")
    if not d["utdatert"] and not d["mangler"]:
        linjer.append("Ingen utdaterte eller manglende sektortekster, sider eller selskapstekster.")
    return "\n".join(linjer)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--ko", type=int, metavar="N")
    p.add_argument("--kilde", nargs=2, metavar=("ART", "NØKKEL"))
    p.add_argument("--skriv", nargs=3, metavar=("ART", "NØKKEL", "FIL"))
    p.add_argument("--sjekk", action="store_true")
    p.add_argument("--dekning", action="store_true")
    p.add_argument("--streng", action="store_true")
    a = p.parse_args()

    if a.dekning:
        print(dekning_tekst(dekning()))
        return 0
    if a.ko:
        for art, n, status in ko(a.ko):
            print(f"{art}\t{n}\t{status}")
        return 0
    if a.kilde:
        art, n = a.kilde
        norsk = kilde(art, n)
        if not norsk:
            print(f"Ingen kilde for {art} {n}", file=sys.stderr)
            return 1
        print(norsk)
        print("\n--- Ordliste ---")
        for stamme, former in ordlistetreff(norsk):
            print(f"{stamme} → {' / '.join(former)}")
        return 0
    if a.skriv:
        art, n, fil = a.skriv
        if art not in ARTER:
            print(f"Ukjent art: {art}", file=sys.stderr)
            return 1
        with open(fil, encoding="utf-8") as f:
            engelsk = f.read()
        norsk = kilde(art, n)
        navn = _aksjer().get(n.split("/")[0], {}).get("navn", "") if art in ("selskap", "rapport", "hendelse") else ""
        if not norsk:
            feil = [f"ingen kilde for {art} {n}"]
        elif art == "rapport":
            feil = valider_rapport(engelsk, norsk, navn)
        else:
            feil = valider(art, n, engelsk, norsk, navn)
        if feil:
            print(f"IKKE LAGRET {art} {n}:")
            for f_ in feil:
                print(f"  - {f_}")
            return 1
        if art == "rapport":
            engelsk = json.dumps(json.loads(engelsk), ensure_ascii=False, indent=1)
        lagre(art, n, engelsk, norsk)
        print(f"Lagret {art} {n} ({len(_ord(engelsk))} ord)")
        return 0
    if a.sjekk:
        aksjer, antall_feil, utdatert = _aksjer(), 0, []
        for art, rader in tekster().items():
            for n, rad in rader.items():
                norsk = kilde(art, n, aksjer)
                if rad.get("kilde") != kontrollsum(norsk):
                    utdatert.append(f"{art} {n}")
                    continue
                navn = aksjer.get(n.split("/")[0], {}).get("navn", "") if art in ("selskap", "rapport", "hendelse") else ""
                sjekk = (valider_rapport(rad["tekst"], norsk, navn) if art == "rapport"
                         else valider(art, n, rad["tekst"], norsk, navn))
                for f_ in sjekk:
                    print(f"{art} {n}: {f_}")
                    antall_feil += 1
        for u in utdatert:
            print(f"utdatert (kilden er endret): {u}")
        print(f"{antall_feil} feil, {len(utdatert)} utdaterte")
        return 1 if a.streng and antall_feil else 0
    p.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
