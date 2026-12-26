#!/usr/bin/env python3
"""Oppdaterer oversettelsen av en fast side når den norske er endret.

De faste engelske sidene er de norske oversatt i ett stykke (`FASTE_SIDER` og
`DELTEKSTER` i engelsk.py). En endret setning på norsk gjør hele oversettelsen
utdatert, og dette skriptet gjør at bare den setningen må oversettes på nytt:

    python scripts/oversett_side.py tools/fire-calculator             # hva mangler
    python scripts/oversett_side.py tools/fire-calculator --skriv ny.txt

Uten --skriv skrives bitene som mangler, som «norsk ==> ». Fyll ut det engelske
etter pilen, lagre som ny.txt og kjør med --skriv. Teksten lagres gjennom porten i
oversett.py, som før.

Koder i teksten: <a1>, <span2> osv. er lenker og klasser og skal stå rundt de samme
ordene på engelsk. Linjer som begynner med @ er tekst i aria-label, placeholder og
title. Lenker til norske sider byttes til de engelske av skriptet når de finnes.

Resten hentes fra oversettelsen som ligger der: skriptet finner utgaven av den
norske siden den ble laget av, i git-historikken, og parer bitene i rekkefølge.
"""
import argparse
import functools
import html
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engelsk  # noqa: E402
import fetch_stocks as fs  # noqa: E402
import oversett  # noqa: E402

ROT = engelsk.ROT
# Tagger som står inne i en setning. Alle andre deler teksten i biter.
I_TEKSTEN = {"strong", "em", "b", "i", "a", "code", "span", "br", "sup", "sub", "abbr", "wbr"}
_TOKEN = re.compile(r"(<!--.*?-->|<[^>]+>)", re.S)
_ATTR = re.compile(r'\b(aria-label|placeholder|title|alt)="([^"]*[A-Za-zÆØÅæøå]{2,}[^"]*)"')


def _norm(s):
    return re.sub(r"\s+", " ", s).strip()


def biter(t):
    """[(er tekst, html)] i rekkefølge. Biten er teksten mellom to blokktagger."""
    ut, buf = [], []

    def tom():
        if buf:
            s = "".join(buf)
            buf.clear()
            ut.append((bool(re.search(r"\w", re.sub(r"<[^>]+>|<!--.*?-->|&\w+;", "", s))), s))
    for d in _TOKEN.split(t):
        if not d:
            continue
        tagg = re.match(r"</?([a-zA-Z0-9]+)", d) if d.startswith("<") else None
        if d.startswith(("<!--N:", "<!--/N", "<!--AAR")) or (not d.startswith("<!--") and (
                not tagg or tagg.group(1).lower() in I_TEKSTEN)):
            buf.append(d)
        else:
            tom()
            ut.append((False, d))
    tom()
    return ut


def forkort(s):
    """(kort tekst, {kode: tagg}): <a class=… href=…> blir <a1>."""
    koder, stabel = {}, []

    def bytt(m):
        d = m.group(0)
        if d.startswith("<!--"):
            return d
        navn = re.match(r"</?(\w+)", d).group(1)
        if d.startswith("</"):
            for i in range(len(stabel) - 1, -1, -1):
                if stabel[i][0] == navn:
                    return f"</{stabel.pop(i)[1]}>"
            return d
        if navn in ("br", "wbr"):
            return d
        kode = navn
        if " " in d:
            kode = f"{navn}{len(koder) + 1}"
            koder[kode] = d
        stabel.append((navn, kode))
        return f"<{kode}>"
    return _norm(_TOKEN.sub(bytt, s)), koder


def utvid(kort, koder):
    for kode, tagg in koder.items():
        if kort.count(f"<{kode}>") != 1:
            raise ValueError(f"<{kode}> må stå én gang i: {kort[:120]}")
        kort = kort.replace(f"<{kode}>", tagg).replace(f"</{kode}>", f"</{re.match('[a-z]+', kode).group(0)}>")
    rest = re.search(r"</?[a-z]+\d+>", re.sub(r"</?h\d>", "", kort))
    if rest:
        raise ValueError(f"{rest.group(0)} finnes ikke i den norske teksten: {kort[:120]}")
    return kort


def gammel_kilde(slug):
    """Den norske kilden oversettelsen ble laget av, lett fram i git. "" uten treff."""
    sum_ = (oversett.tekster().get("side", {}).get(slug) or {}).get("kilde")
    if oversett.kontrollsum(engelsk.norsk_side_kilde(slug)) == sum_:
        return engelsk.norsk_side_kilde(slug)
    sti = os.path.join(engelsk.SIDEKILDER[slug]["nb"].strip("/"), "index.html")

    def git(*arg):
        return subprocess.run(["git", *arg], cwd=ROT, capture_output=True, text=True).stdout
    for c in git("log", "--format=%H", "-n", "60", "--", sti).split():
        kilde = engelsk.norsk_side_kilde(slug, git("show", f"{c}:{sti}"))
        if kilde and oversett.kontrollsum(kilde) == sum_:
            return kilde
    return ""


def _samme_koder(norske, kort, koder):
    """Kodene i den engelske biten får numrene fra den norske. En lenke som bare finnes
    på engelsk, blir stående skrevet helt ut."""
    ledige = {kode: lenker_en(tagg) for kode, tagg in norske.items()}
    for kode, tagg in koder.items():
        lik = next((k for k, v in ledige.items() if v == tagg), None)
        ledige.pop(lik, None)
        kort = (kort.replace(f"<{kode}>", f"<~{lik}>" if lik else tagg)
                .replace(f"</{kode}>", f"</~{lik}>" if lik else f"</{re.match('[a-z]+', kode).group(0)}>"))
    return kort.replace("<~", "<").replace("</~", "</")


def minne(slug):
    """{norsk bit: engelsk bit} fra oversettelsen som ligger der."""
    engelsk_t = (oversett.tekster().get("side", {}).get(slug) or {}).get("tekst", "")
    norsk = gammel_kilde(slug)
    nb, en = ([b for er, b in biter(t) if er] for t in (norsk, engelsk_t))
    if not nb or len(nb) != len(en):
        return {}
    ut = {forkort(a)[0]: _samme_koder(forkort(a)[1], *forkort(b)) for a, b in zip(nb, en)}
    attr = [[m.group(2) for m in _ATTR.finditer(t)] for t in (norsk, engelsk_t)]
    if len(attr[0]) == len(attr[1]):
        ut.update({"@" + a: b for a, b in zip(*attr)})
    return ut


def tall_en(s):
    """En bit som bare er tall: «37,84&nbsp;%» → «37.84%». None når det står ord der."""
    if re.search(r"[A-Za-zÆØÅæøå]{2,}", html.unescape(re.sub(r"<[^>]+>|<!--.*?-->", "", s))):
        return None
    s = re.sub(r"(\d)(?:&nbsp;|\u00a0| )%", r"\1%", s)
    s = re.sub(r"(\d)(?:&nbsp;|\u00a0| )(?=\d{3}\b)", r"\1§", s)
    return re.sub(r"(\d),(\d)", r"\1.\2", s).replace("§", ",")


@functools.lru_cache(maxsize=None)
def _faste_lenker():
    faste = {c["nb"]: f"/en/{s}/" for s, c in engelsk.FASTE_SIDER.items()}
    faste.update({"/": "/en/", "/aksjer/": "/en/stocks/", "/aksjer/sektor/": "/en/stocks/sectors/",
                  "/utbyttekalender/": engelsk.KALENDER_URL, "/rapportkalender/": engelsk.RAPPORTKALENDER_URL,
                  "/utbyttekalender/exday.ics": engelsk.KALENDER_URL + "exday.ics"})
    faste.update({f"/aksjer/{s}/": engelsk.url_toppliste_en(s) for s in engelsk.TOPPLISTER_EN})
    faste.update({f"/aksjer/sektor/{fs._sektor_slug(s)}/": engelsk.url_sektor_en(s) for s in engelsk.SEKTOR_EN})
    faste.update({engelsk.url_nb(a["ticker"]): engelsk.url_en(a["ticker"])
                  for a in oversett._aksjer().values() if fs.har_engelsk_side(a)})
    return faste


def lenker_en(t):
    """Bytter lenker til norske sider med de engelske. En side uten engelsk utgave
    får hreflang="nb"; skriv «(in Norwegian)» i teksten."""
    faste = _faste_lenker()

    def bytt(m):
        sti, _, anker = m.group(1).partition("#")
        if sti in faste:
            return f'href="{faste[sti]}{"#" + anker if anker else ""}"'
        return m.group(0) + (' hreflang="nb"' if sti.startswith("/") and not sti.startswith("/en/") else "")
    return re.sub(r'href="([^"]*)"', bytt, t)


def bygg(slug, nytt):
    """(engelsk tekst, manglende biter)."""
    kilde, kjent, ut, mangler = engelsk.norsk_side_kilde(slug), {**minne(slug), **nytt}, [], []
    for er_tekst, b in biter(kilde):
        if not er_tekst:
            ut.append(b)
            continue
        kort, koder = forkort(b)
        en = kjent.get(kort) or tall_en(kort)
        if en is None:
            mangler.append(kort)
            continue
        ut.append(re.match(r"\s*", b).group(0) + utvid(en, koder) + re.search(r"\s*$", b).group(0))
    t = "".join(ut)
    for m in _ATTR.finditer(kilde):
        if "@" + m.group(2) not in kjent:
            mangler.append("@" + m.group(2))
    t = _ATTR.sub(lambda m: f'{m.group(1)}="{kjent.get("@" + m.group(2), m.group(2))}"', t)
    for a, b in engelsk.VERDIER_EN.get(slug, ()):
        t = t.replace(a, b)
    return lenker_en(t), list(dict.fromkeys(mangler))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("slug", help="f.eks. tools/fire-calculator, faq, forside")
    p.add_argument("--skriv", metavar="FIL", help="fil med «norsk ==> engelsk» per linje")
    a = p.parse_args()
    if a.slug not in engelsk.SIDEKILDER:
        sys.exit(f"Ukjent side. Velg blant: {', '.join(engelsk.SIDEKILDER)}")
    nytt = {}
    if a.skriv:
        with open(a.skriv, encoding="utf-8") as f:
            nytt = {_norm(x): _norm(y) for x, y in (linje.split(" ==> ", 1) for linje in f if " ==> " in linje) if _norm(y)}
    tekst, mangler = bygg(a.slug, nytt)
    if mangler:
        print("\n".join(f"{m} ==> " for m in mangler))
        sys.exit(1 if a.skriv else 0)
    if not a.skriv:
        print("Ingenting mangler.")
        return
    kilde = engelsk.norsk_side_kilde(a.slug)
    feil = oversett.valider("side", a.slug, tekst, kilde)
    if feil:
        sys.exit("Ikke lagret:\n" + "\n".join(f"  - {f}" for f in feil))
    oversett.lagre("side", a.slug, tekst, kilde)
    print(f"Lagret side {a.slug}")


if __name__ == "__main__":
    main()
