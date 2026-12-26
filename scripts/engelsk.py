"""Engelske aksjesider, /en/stocks/{TICKER}/ (steg 1, på grenen claude/engelsk).

Bruker de samme tallene og de samme reglene som den norske aksjesiden:
utbytte_i_tittel(), utbytte_perioder(), forrige_borsdag(), ex_forbehold_gjelder()
og hendelse_uten_mal() fra fetch_stocks.py. Bare ordene er nye. Det som er
oversatt, står i ordlistene øverst, så en sektor eller en merkelapp som
mangler gir en feil i testene, ikke norsk tekst på en engelsk side.

Begrenset lansering 2026-11-28 med 30 aksjer, utvidet 2026-12-12: en aksje får
side når fetch_stocks.har_engelsk_side() sier ja, det vil si når selskapsteksten
er oversatt. /en/stocks/ lister hele katalogen, som /aksjer/ (26.12.2026). fetch_stocks og regenerer_sider kaller
generer_engelske_sider() før sitemapen. FAQ og rapportoppsummeringene er ikke
oversatt; siden lenker til den norske siden for dem.

Sektorsidene (/en/stocks/sectors/, 2026-12-12) er trinn 1 i utvidelsen til
hele nettstedet; se «The whole site in English, step by step» i CLAUDE.md.

    python scripts/engelsk.py --ut KATALOG
"""

import argparse
import datetime
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_stocks as fs  # noqa: E402

ROT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ── Ordliste ─────────────────────────────────────────────────────────────────

SEKTOR_EN = {
    "Energi": "Energy",
    "Energitjenester": "Energy services",
    "Finans": "Financials",
    "Industri": "Industrials",
    "Shipping": "Shipping",
    "Havbruk": "Seafood",
    "Informasjonsteknologi": "Information technology",
    "Materialer": "Materials",
    "Forbruksvarer": "Consumer goods",
    "Kommunikasjonstjenester": "Communication services",
    "Fornybar energi": "Renewable energy",
    "Eiendom": "Real estate",
    "Helsevern": "Health care",
    "Telekommunikasjon": "Telecommunications",
}

LAND_EN = {
    "Norge": "Norway",
    "Bermuda": "Bermuda",
    "Singapore": "Singapore",
    "Kypros": "Cyprus",
    "Marshalløyene": "the Marshall Islands",
    "Luxembourg": "Luxembourg",
    "Færøyene": "the Faroe Islands",
    "Storbritannia": "the United Kingdom",
    "Sverige": "Sweden",
    "Belgia": "Belgium",
    "Sveits": "Switzerland",
    "Danmark": "Denmark",
    "Nederland": "the Netherlands",
}

FREKVENS_EN = {
    "Årlig": "Annual",
    "Halvårlig": "Semi-annual",
    "Kvartalsvis": "Quarterly",
    "Månedlig": "Monthly",
    "Uregelmessig": "Irregular",
}

HENDELSE_EN = {
    "oppkjop": "Takeover offer",
    "fusjon": "Merger",
    "mulig_fusjon": "Possible merger",
    "fusjon_overtar": "Merger, the company continues",
    "avvikling": "Wind-down",
    "bytte_av_marked": "Change of marketplace",
    "bytte_av_hjemland": "Change of domicile",
    "utbytte_pause": "Distributions paused",
    "utdeling_i_aksjer": "Dividend paid in shares of another company",
}

# Merket i sektortabellen (fs.rangering_merke() på norsk).
HENDELSE_KORT_EN = {
    "oppkjop": "takeover",
    "fusjon": "merger",
    "mulig_fusjon": "possible merger",
    "avvikling": "wind-down",
    "bytte_av_marked": "moving to Growth",
    "bytte_av_hjemland": "changing domicile",
    "fusjon_overtar": "taking over in merger",
    "utbytte_pause": "distributions paused",
    "utdeling_i_aksjer": "dividend in shares",
}
RANGERING_KORT_EN = {"salgsproveny": "asset sales"}

MND_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MND_LANG_EN = ["January", "February", "March", "April", "May", "June", "July",
               "August", "September", "October", "November", "December"]

TALLORD_EN = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six",
              7: "seven", 8: "eight", 9: "nine", 10: "ten", 11: "eleven", 12: "twelve"}


# ── Tall og datoer ──────────────────────────────────────────────────────────

def nf(x, d=2):
    """1,234.56. Bare for tekst leseren ser, aldri for SVG eller CSS."""
    if x is None:
        return "—"
    return f"{float(x):,.{d}f}"


def pst(x, d=2):
    return "—" if x is None else f"{float(x):.{d}f}%"


def belop(b, valuta="NOK", d=2):
    """«NOK 15.30», «USD 0.39». Små beløp får de desimalene de har (DNO 0.375)."""
    if b is None:
        return "—"
    b = float(b)
    if b < 1 and round(b, 2) != round(b, 4):
        d = len(f"{b:.4f}".rstrip("0").split(".")[1])
    return f"{valuta} {nf(b, d)}"


def dato(iso):
    """«15 Feb 2027»."""
    if not iso:
        return ""
    d = datetime.date.fromisoformat(str(iso)[:10])
    return f"{d.day} {MND_EN[d.month - 1]} {d.year}"


def maaneder(mnd):
    """«February, May, August and November»."""
    navn = [MND_LANG_EN[m - 1] for m in sorted(mnd)]
    if len(navn) <= 1:
        return "".join(navn)
    return ", ".join(navn[:-1]) + " and " + navn[-1]


def hentet_dato(hentet):
    """Oslo-datoen et UTC-tidspunkt hører til, som «27 Nov 2026», eller ""."""
    if not hentet:
        return ""
    try:
        from zoneinfo import ZoneInfo
        t = datetime.datetime.fromisoformat(str(hentet).replace("Z", "+00:00"))
        if t.tzinfo is None:
            t = t.replace(tzinfo=datetime.timezone.utc)
        return dato(t.astimezone(ZoneInfo("Europe/Oslo")).date().isoformat())
    except (ValueError, TypeError, ImportError):
        return ""


# ── Ord som bygges av reglene ───────────────────────────────────────────────

def arsrate_merke_en(a):
    """Samme regel som arsrate_merke() i fetch_stocks.py, på engelsk."""
    kilde = a.get("arsrate_kilde")
    if kilde == "betalt_12m":
        merke = "last 12 months"
    elif kilde == "siste_utbetalinger":
        n = a.get("arsrate_antall") or 0
        merke = f"last {TALLORD_EN.get(n, n)} payments" if n > 1 else "last payment"
    elif kilde == "kunngjort":
        return "announced payment"
    elif kilde == "betalt_og_kunngjort":
        return "paid and announced"
    elif kilde == "pause":
        return "distributions paused"
    elif kilde == "kun_engangs":
        return "only one-off dividends in the last 12 months"
    else:
        return ""
    return merke + (", excluding one-off dividends" if a.get("arsrate_ekstra_trukket") else "")


def rate_merke_en(a):
    """Merket ved årsraten: regelens merke, ellers «annualised» for den som
    betaler flere ganger i året. Samme valg som _arsrate_ledd()."""
    return arsrate_merke_en(a) or (
        "annualised" if a.get("frekvens") in fs.UTBETALINGER_PR_AAR else "")


def navn_en(a):
    """Selskapsnavnet er et egennavn og oversettes ikke, bortsett fra aksjeklassen."""
    return re.sub(r"\(([AB])-aksje\)", r"(\1 shares)", a["navn"])


def kort_navn(a):
    return fs._kort_selskapsnavn(navn_en(a))


def tittel_og_h1(a, today):
    """(title, h1). Samme beløp som den norske tittelen, ingen yield i H1."""
    navn, ticker = kort_navn(a), a["ticker"]
    aar = fs.aar_i_tittel(a, today)
    t = fs.utbytte_i_tittel(a, today)
    if not t:
        h1 = f"{navn} dividend and yield"
        return f"{h1} | {ticker} | exday.no", h1
    ledd = belop(t["belop"], t["valuta"]) + " per share"
    if t["forbehold"]:
        ledd = "proposed " + ledd
    if fs._flere_i_aaret(a, t):
        ledd += " a year"
    h1 = f"{navn} dividend {aar}: {ledd}"
    tittel = h1 + (f" – ex-date {dato(t['ex'])}" if t["ex"] else "")
    # Samme tak som den norske tittelen: ex-datoen ryker over TITTEL_TAK.
    if len(f"{tittel} | {ticker}") > fs.TITTEL_TAK:
        tittel = h1
    return f"{tittel} | {ticker}", h1


def ingress(a, today):
    """Første avsnitt: beløpet, siste kjøpsdag og betalingsdagen."""
    navn = kort_navn(a)
    t = fs.utbytte_i_tittel(a, today)
    yield_ = a.get("utbytte_yield") or 0
    deler = []
    if t and t["art"] == "neste":
        ex = datetime.date.fromisoformat(t["ex"])
        siste = fs.forrige_borsdag(ex)
        verb = "has proposed" if t["forbehold"] else "pays"
        deler.append(f"{navn} {verb} {belop(t['belop'], t['valuta'])} per share "
                     f"with an ex-dividend date of {dato(t['ex'])}.")
        deler.append(f"To receive it you must own the shares at the close on "
                     f"{dato(siste.isoformat())}, the last trading day before.")
        if t["forbehold"]:
            deler.append("The general meeting has not yet approved it.")
        if a.get("betaling_dato") and a["betaling_dato"] >= t["ex"]:
            deler.append(f"Payment is expected on {dato(a['betaling_dato'])}.")
        if a.get("frekvens") in fs.UTBETALINGER_PR_AAR and (a.get("utbytte_per_aksje") or 0) > 0:
            deler.append(f"Over a year the dividend is {belop(a['utbytte_per_aksje'])} per share "
                         f"({rate_merke_en(a)}), a yield of {pst(yield_)} at today's price.")
    elif t:
        aaret = " a year" if fs._flere_i_aaret(a, t) else ""
        merke = rate_merke_en(a)
        deler.append(f"{navn} pays {belop(t['belop'])} per share{aaret}"
                     + (f" ({merke})" if merke else "")
                     + f", a yield of {pst(yield_)} at today's price.")
        if a.get("utbetalingsmaaneder"):
            deler.append(f"The ex-dividend date has usually been in "
                         f"{maaneder(a['utbetalingsmaaneder'])}.")
    else:
        deler.append(f"Dividend figures for {navn_en(a)} ({a['ticker']}), listed on {a.get('bors') or 'Oslo Børs'}.")
    return " ".join(deler)


def _endring_en(e):
    """«−5.90 (−1.52%)» med ekte minus. Samme klasser som _endring_html()."""
    krs, pct = round(e["krs"], 2), round(e["pct"], 2)
    if krs > 0:
        tegn, klasse, ord_ = "+", "opp", "up"
    elif krs < 0:
        tegn, klasse, ord_ = "\u2212", "ned", "down"
    else:
        tegn, klasse, ord_ = "", "flat", "unchanged"
    return (f'<span class="kh-endring kh-{klasse}" title="Change from previous close, {ord_}">'
            f'{tegn}{nf(abs(krs))} ({tegn}{pst(abs(pct))})</span>')


def kurshode_en(a, today, priser=None):
    """Kurshodet som på den norske siden (_lag_kurshode()), på engelsk:
    kurs med dagens endring, 52-ukers spenn og tre nøkkeltall."""
    valuta = a.get("valuta") or "NOK"
    pris = a.get("pris") or 0
    yield_ = a.get("utbytte_yield") or 0
    upa = a.get("utbytte_per_aksje") or 0
    ex = a.get("ex_dato") or ""
    hoy52, lav52 = a.get("52u_hoy") or 0, a.get("52u_lav") or 0
    kursdag = fs._kursdag(a.get("hentet") or fs.DATA_SIST_OPPDATERT)
    meta = f"Price {dato(kursdag.isoformat())}" if kursdag else "Price"
    if priser is None:
        priser = fs._priser_fra_disk()
    endring = fs.dagsendring(pris, kursdag, priser.get(a.get("ticker") or ""))
    if endring and kursdag:
        meta = f'{_endring_en(endring)} <span class="kh-meta-dato">{meta}</span>'
    spenn = ""
    # Samme vilkår som den norske siden: kursen innenfor spennet, toppen under 3× kursen.
    if 0 < lav52 <= pris <= hoy52 and hoy52 <= 3 * pris and hoy52 > lav52:
        pos = (pris - lav52) / (hoy52 - lav52) * 100
        spenn = (f'<div class="kh-spenn" aria-label="52-week range from {nf(lav52)} to {nf(hoy52)}">'
                 f'<span class="kh-spenn-tekst">52 weeks</span>'
                 f'<span class="kh-spenn-tall">{nf(lav52)}</span>'
                 f'<span class="kh-spenn-linje"><span class="kh-spenn-punkt" style="left:{pos:.1f}%"></span></span>'
                 f'<span class="kh-spenn-tall">{nf(hoy52)}</span></div>')
    forbehold = " · proposed" if fs.ex_forbehold_gjelder(a) else ""
    ex_verdi = dato(ex) if ex and ex >= str(today)[:10] else '<span class="kh-ukjent">Not known</span>'
    merke = rate_merke_en(a)
    upa_note = f'<span class="kh-note">{html.escape(merke)}</span>' if merke else ""
    band = fs.lag_aarsband(a, today, "en", dato,
                           lambda mnd: _og_liste_en(MND_LANG_EN[m - 1] for m in mnd))
    return (f'<div class="kurshode"><div class="kh-topp">'
            f'<div><div class="kh-pris">'
            + (f'<span class="kh-valuta kh-foran">{valuta}</span>{nf(pris)}' if pris else "—") + '</div>'
            f'<div class="kh-meta">{meta}</div></div>{spenn}</div>'
            f'<dl class="kh-tall">'
            f'<div><dt>Yield</dt><dd>{pst(yield_) if yield_ else "—"}</dd></div>'
            f'<div><dt>Dividend/share</dt><dd>{belop(upa, valuta)}{upa_note}</dd></div>'
            f'<div><dt>Ex-date{forbehold}</dt><dd>{ex_verdi}</dd></div>'
            f'</dl>{band}</div>')


def korttall_en(a, today):
    """De samme radene som _lag_korttall() på den norske siden. Tomme utelates."""
    rader = []
    bet = a.get("betaling_dato") or ""
    if bet and bet >= str(today)[:10]:
        rader.append(("Payment date", dato(bet)))
    if a.get("rapport_dato"):
        rader.append(("Next quarterly report", dato(a["rapport_dato"])))
    ex = a.get("ex_dato") or ""
    if not (ex and ex >= str(today)[:10]) and a.get("utbetalingsmaaneder"):
        mnd = a["utbetalingsmaaneder"]
        rader.append(("Usual ex-months", "Every month" if len(mnd) == 12 else ", ".join(MND_EN[m - 1] for m in mnd)))
    if (a.get("snitt_yield_5ar") or 0) > 0:
        rader.append((f"{a.get('snitt_yield_ar') or 5}-year average yield", pst(a["snitt_yield_5ar"])))
    if a.get("ar_med_utbytte"):
        rader.append(("Years with dividend", str(a["ar_med_utbytte"])))
    if (a.get("pe_ratio") or 0) > 0:
        rader.append(("P/E", nf(a["pe_ratio"], 1)))
    # 0 betyr ukjent, ikke lav.
    if (a.get("payout_ratio") or 0) > 0:
        rader.append(("Payout ratio", pst(a["payout_ratio"], 0)))
    if (a.get("markedsverdi_mrd") or 0) > 0:
        rader.append(("Market cap", f"NOK {nf(a['markedsverdi_mrd'], 1)} bn"))
    if not rader:
        return ""
    return '<dl class="korttall">' + "".join(f"<div><dt>{n}</dt><dd>{v}</dd></div>" for n, v in rader) + "</dl>"


EN_FANER = (("oversikt", "Overview"), ("utbytte", "Dividends"), ("nokkeltall", "Key figures"))


def faner_rapport_en(a):
    """fs.lag_aksje_faner(aktiv="rapporter") på engelsk."""
    t = a["ticker"]
    lenker = [f'<a href="{url_en(t)}#{sid}" class="ak-tab">{navn}</a>' for sid, navn in EN_FANER + (("faq", "FAQ"),)]
    lenker.append('<a href="./" class="ak-tab aktiv" aria-current="page">Reports</a>')
    return ('<nav class="ak-tabnav" id="ak-tabnav" aria-label="Page sections">\n    '
            + "\n    ".join(lenker) + "\n  </nav>")


def faner_en(faq=False, rapporter=None):
    """Fanemenyen som på den norske siden. Ankrene har samme id, så sideskriptet
    (AKSJE_SIDE_SKRIPT) markerer aktiv fane på samme måte. «Reports» lenker til
    den norske rapportsiden, som på norsk."""
    faner = EN_FANER + ((("faq", "FAQ"),) if faq else ())
    lenker = "".join(f'<a href="#{sid}" class="ak-tab{" aktiv" if i == 0 else ""}">{navn}</a>'
                     for i, (sid, navn) in enumerate(faner))
    if rapporter:
        sprak = "" if rapporter.startswith("/en/") else ' hreflang="nb"'
        lenker += f'<a href="{rapporter}" class="ak-side"{sprak}>Reports</a>'
    return f'<nav class="ak-tabnav" id="ak-tabnav" aria-label="Page sections">{lenker}</nav>'


def nokkeltall_tabell(a):
    """Seksjonen «Key figures»: fakta om selskapet og aksjen i én tabell."""
    land = a.get("inkorporeringsland") or ""
    rader = [("Company", html.escape(navn_en(a))), ("Ticker", a["ticker"]),
             ("Sector", SEKTOR_EN.get(a.get("sektor"), "—")),
             ("Marketplace", html.escape(a.get("bors") or "Oslo Børs")),
             ("Registered in", LAND_EN.get(land, land) or "—"),
             ("Dividend frequency", FREKVENS_EN.get(a.get("frekvens"), "—"))]
    lav, hoy = a.get("52u_lav") or 0, a.get("52u_hoy") or 0
    if 0 < lav < hoy:
        rader.append(("52-week range", f"{nf(lav)} – {nf(hoy)}"))
    celler = "".join(f'<tr><td>{n}</td><td class="tall">{v}</td></tr>' for n, v in rader)
    return ('<h2>Key figures</h2><div class="tabell-ramme tett-ramme"><table class="en-tabell data-tabell">'
            f'<tbody>{celler}</tbody></table></div>')


def betalt_tabell(a):
    """«Dividends paid»: siste 12 mnd og snitt per år, fra utbytte_perioder()."""
    rader = []
    for p in fs.utbytte_perioder(a):
        if p["periode"] == "12m":
            etikett = "Last 12 months"
        elif p["fra"] == p["til"]:
            etikett = f"{p['fra']}"
        else:
            etikett = f"Average {p['fra']}–{str(p['til'])[2:]}"
        rader.append(f'<tr><td>{etikett}</td><td class="tall">{html.escape(belop(p["belop"]))}</td>'
                     f'<td class="tall">{pst(p["yield"])}</td></tr>')
    if not rader:
        return ""
    return ('<h2 id="paid">Dividends paid</h2>'
            '<div class="tabell-ramme tett-ramme"><table class="en-tabell data-tabell"><thead><tr><th>Period</th>'
            '<th class="tall">Per share a year</th><th class="tall">Yield today</th></tr></thead><tbody>'
            + "".join(rader) + '</tbody></table></div>'
            '<p class="note les">By ex-dividend date. Includes any special dividends. The yield is measured '
            "against today's share price, so it shows what the payments would be worth to a buyer today.</p>")


def historikk(a, today):
    """Samme seksjon som «Historiske utbytter» på den norske aksjesiden:
    søylediagram og tabell med år, utbytte og yield fra historiske_utbytter,
    nyeste først, og inneværende år merket «so far this year»
    (designreviewet 21.12.2026)."""
    hist = a.get("historiske_utbytter") or []
    if not hist:
        return ""
    valuta = a.get("valuta") or "NOK"
    aar = str(today)[:4]
    rader = []
    for h in sorted(hist, key=lambda x: x["ar"], reverse=True):
        celle = str(h["ar"])
        if str(h["ar"]) == aar:
            celle += ' <span class="hist-paagaar">so far this year</span>'
        y = pst(h["yield"]) if h.get("yield") is not None else "—"
        rader.append(f'<tr><td>{celle}</td><td>{html.escape(belop(h["utbytte"], valuta))}</td>'
                     f'<td>{y}</td></tr>')
    # Rekken, ikke antallet år med utbytte («År på rad» i CLAUDE.md).
    rekke = (fs.utbytterekke(a, today) or {}).get("rad") or 0
    linje = (f'<p class="les">{kort_navn(a)} has paid a dividend {rekke} years in a row.</p>'
             if rekke >= 3 else "")
    return ('<h2 id="history">Dividend history</h2>' + linje +
            fs._generer_hist_chart(hist, valuta, "en") +
            '<div class="tett-ramme"><table class="data-tabell tall-kolonner"><thead><tr>'
            '<th>Year</th><th>Dividend</th><th>Yield</th></tr></thead><tbody>' + "".join(rader) +
            '</tbody></table></div>')


def om_selskapet(a):
    """Den oversatte selskapsteksten, bare når den hører til dagens norske tekst."""
    import oversett
    norsk = (fs._redaksjonell_intro(a["ticker"], a.get("sektor", "")) or "").strip()
    tekst = oversett.gjeldende("selskap", a["ticker"], norsk)
    if not tekst:
        return ""
    avsnitt = [html.escape(re.sub(r"\s+", " ", x).strip()) for x in re.split(r"\n\s*\n", tekst) if x.strip()]
    return ('<h2 id="about">About the company</h2><div class="om les">'
            + "".join(f"<p>{x}</p>" for x in avsnitt) + '</div>')


def hendelse_boks(a):
    h = a.get("hendelse") or {}
    if not h.get("type"):
        return ""
    etikett = HENDELSE_EN.get(h["type"], "Corporate event")
    tekst = (" The dividend history may say little about future dividends."
             if fs.hendelse_uten_mal(a) else "")
    lenke = ""
    if h.get("melding"):
        lenke = (f' <a href="https://newsweb.oslobors.no/message/{html.escape(str(h["melding"]))}" '
                 'rel="noopener">Read the stock exchange notice</a>.')
    naar = f" ({dato(h['dato'])})" if h.get("dato") else ""
    return f'<div class="varsel les"><p><strong>{etikett}{naar}.</strong>{tekst}{lenke}</p></div>'


# Kildeskatt, kontrollert 28.11.2026 mot Skatteetaten («Reduced withholding tax
# on dividends», med undersidene «Refunds» og «Future dividends») og PwC
# Worldwide Tax Summaries for Bermuda, Kypros og Singapore. Skatteetaten sier
# ikke «typisk 15 %», så siden nevner ingen avtalesats.
SKATTEETATEN_KILDESKATT = ("https://www.skatteetaten.no/en/person/taxes/get-the-taxes-right/"
                           "shares-and-securities/about-shares-and-securities/"
                           "reduced-withholding-tax-on-dividends/")
UTENLANDSK_KILDESKATT = {
    "Bermuda": "Bermuda does not withhold tax on dividends.",
    "Singapore": "Singapore does not withhold tax on dividends.",
    "Kypros": "Cyprus does not, as a rule, withhold tax on dividends paid to shareholders abroad.",
}


def skatt(a):
    """Kildeskatt for den som bor utenfor Norge, etter hvor selskapet hører hjemme."""
    land = a.get("inkorporeringsland") or "Norge"
    navn = kort_navn(a)
    lenke = f'<a href="{SKATTEETATEN_KILDESKATT}" rel="noopener">the Norwegian Tax Administration</a>'
    if land == "Norge":
        tekst = (f"{navn} is a Norwegian company, and Norwegian companies deduct 25% withholding tax "
                 "on dividends to shareholders resident abroad. If a tax treaty between Norway and "
                 "your country gives a lower rate, you can get it when the dividend is paid by giving "
                 "your custodian or account operator the documentation, or apply to "
                 f"{lenke} for a refund afterwards, within five years. Shareholders resident in the EEA "
                 "may instead claim the shielding deduction where that gives less tax, and "
                 "companies resident in the EEA may be exempt. Your own country may also tax the dividend.")
    else:
        land_en = LAND_EN.get(land, land)
        tekst = (f"{navn} is registered in {land_en}. Norwegian withholding tax is deducted by "
                 "Norwegian companies, so the rules of " + land_en + " apply instead. "
                 + UTENLANDSK_KILDESKATT.get(land, "")
                 + " Your own country may also tax the dividend.").replace("  ", " ")
    if (fs.kapital_andel(a) or 0) > 0:
        tekst += (" The latest payment was a return of paid-in capital rather than a dividend. "
                  "Check how your country treats it.")
    if land == "Norge" and har_fast_side_en(SKATT_ARTIKKEL):
        tekst += (f' Read more in <a href="/en/{SKATT_ARTIKKEL}/">dividends and tax in Norway</a>.')
    return f'<h2 id="tax">Tax for investors outside Norway</h2><p class="les">{tekst}</p>'


# ── Siden ───────────────────────────────────────────────────────────────────

GA_HEAD = """  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){dataLayer.push(arguments);}
    gtag('consent', 'default', {
      analytics_storage: 'denied',
      ad_storage: 'denied',
      ad_user_data: 'denied',
      ad_personalization: 'denied',
      wait_for_update: 500
    });
    gtag('js', new Date());
    gtag('config', 'G-X6C9PERKMB');
  </script>
  <script src="/assets/consent.js" defer></script>"""

# Grunnstil for oversiktssiden. Aksjesiden bruker den norske sidens CSS
# (fs.AKSJE_SIDE_CSS) i stedet, så de to aksjesidene ser like ut.
CSS_BASIS = """
    body { margin: 0; background: #f9fafb; color: #111827; }
    .dark body { background: #030712; color: #f3f4f6; }
    .wrap { max-width: 56rem; margin: 0 auto; padding: 1rem 1rem 2rem; }
    .sub { color: #4b5563; font-size: 0.9rem; margin: 0.25rem 0 1rem; }
    .dark .sub { color: #9ca3af; }
    .ingress { font-size: 1.02rem; line-height: 1.6; margin: 0 0 1.25rem; }
    h2 { font-size: 1.15rem; font-weight: 700; margin: 2rem 0 0.75rem; }
    /* Bare utenfor aksjesiden: der gjelder h2-regelen i AKSJE_SIDE_CSS, som
       på den norske siden (designreviewet 21.12.2026). */
    section > h2 { margin: 1.75rem 0 0.75rem; font-size: 1.15rem; font-weight: 700; }
    p { line-height: 1.6; }
    a { color: #275f45; } .dark a { color: #6fa98a; }
"""

CSS = """
    .norsk-boks p { color: inherit; }
    section > p.note { margin-top: 0.5rem; }
    .tabell-ramme { overflow-x: auto; -webkit-overflow-scrolling: touch; }
    /* Alle tabellene er .data-tabell eller .tett-tabell i style.css (06.12.2026). */
    .tett-ramme { margin-bottom: 0.5rem; }
    .note { font-size: 0.8rem; color: #6b7280; } .dark .note { color: #9ca3af; }
    .varsel { border-left: 4px solid #b98a3a; background: #fbf8f0; padding: 0.75rem 1rem; border-radius: 0.5rem; margin: 0 0 1.25rem; }
    .dark .varsel { background: rgba(87,61,27,0.25); }
    .varsel p { margin: 0; }
    .om p { margin: 0 0 1rem; }
    .sprak-lenke { display: inline-flex; align-items: center; min-height: 44px; }
    .norsk-boks { background: #fff; border: 1px solid #e5e7eb; border-radius: 0.75rem; padding: 0.25rem 1rem; margin-top: 2rem; }
    .dark .norsk-boks { background: #111827; border-color: #1f2937; }
    .liste-tekst p { margin: 0 0 0.9rem; }
    .en-hopp { display: flex; flex-wrap: wrap; gap: 0.4rem; margin: 0 0 1rem; }
    .en-hopp a { display: inline-flex; align-items: center; min-height: 44px; padding: 0 0.85rem; border: 1px solid #e5e7eb; border-radius: 9999px; background: #fff; color: #374151; font-size: 0.8rem; text-decoration: none; }
    .dark .en-hopp a { background: #111827; border-color: #1f2937; color: #d1d5db; }
    .nylig { list-style: none; padding: 0; margin: 0.75rem 0 1rem; border: 1px solid #e5e7eb; background: #fff; border-radius: 0.6rem; }
    .nylig li { padding: 0 0.75rem; border-top: 1px solid #f3f4f6; font-size: 0.9rem; }
    .nylig li:first-child { border-top: 0; }
    .nylig a, .alle-liste a { display: inline-flex; align-items: center; min-height: 44px; }
    .nylig .dag { display: inline-block; min-width: 6.5rem; color: #6b7280; font-size: 0.82rem; }
    .dark .nylig { background: #111827; border-color: #1f2937; } .dark .nylig li { border-color: #1f2937; }
    .dark .nylig .dag { color: #9ca3af; }
    .alle-rapporter summary { font-weight: 600; cursor: pointer; padding: 0.85rem 0; min-height: 44px; }
    .alle-liste { list-style: none; padding: 0; margin: 0.25rem 0 0; columns: 2 14rem; column-gap: 1.5rem; font-size: 0.9rem; }
    .alle-liste li { break-inside: avoid; }
    .en-faq details { border: 1px solid #e5e7eb; background: #fff; border-radius: 0.6rem; margin-bottom: 0.6rem; }
    .en-faq summary { font-weight: 600; cursor: pointer; padding: 0.85rem 1rem; min-height: 44px; }
    .en-faq details p { margin: 0; padding: 0 1rem 0.85rem; font-size: 0.92rem; }
    .dark .en-faq details { background: #111827; border-color: #1f2937; }
    .en-andre { list-style: none; padding: 0; margin: 0; display: flex; flex-wrap: wrap; gap: 0.5rem; }
    .en-andre a { display: inline-flex; align-items: center; min-height: 44px; padding: 0 0.85rem; border: 1px solid #e5e7eb; border-radius: 0.5rem; background: #fff; color: #374151; font-size: 0.85rem; text-decoration: none; }
    .en-andre a:hover { border-color: #2f7352; color: #275f45; }
    .dark .en-andre a { background: #111827; border-color: #1f2937; color: #d1d5db; }
"""

BRED_CSS = "    .wrap { max-width: 1100px; }\n"


def _footer():
    """Bunnteksten. Lenkene går til de engelske faste sidene der de finnes,
    ellers til de norske, merket «(Norwegian)»."""
    lenker = []
    for slug, nb, navn in (("about", "/om/", "About exday.no"),
                           ("method", "/metode/", "Method and data sources"),
                           ("privacy", "/personvern/", "Privacy"),
                           ("terms", "/vilkaar/", "Terms of use"),
                           ("faq", "/faq/", "Frequently asked questions")):
        if har_fast_side_en(slug):
            lenker.append(f'<a href="/en/{slug}/" style="color:#6b7280;text-decoration:underline;">{navn}</a>')
        elif slug != "faq":
            lenker.append(f'<a href="{nb}" lang="nb" style="color:#6b7280;text-decoration:underline;">{navn} (Norwegian)</a>')
    skille = '\n      <span style="margin:0 0.4rem;">&#183;</span>\n      '
    return f"""  <footer class="std-footer" style="margin-top:2rem;padding-top:1.5rem;border-top:1px solid #e5e7eb;font-size:0.78rem;text-align:center;color:#6b7280;line-height:1.6;">
    <p>Prices and dividend data come from Yahoo Finance, Euronext and the companies' notices to Oslo B&#248;rs. Updated on trading days.</p>
    <p style="max-width:36rem;margin:0.4rem auto;">
      exday.no is not an investment firm and does not give financial advice.
      The data may contain errors or delays, so check against Oslo B&#248;rs or the company's own reports.
      Past dividends are no guarantee of future dividends.
    </p>
    <p style="margin-top:0.5rem;">
      {skille.join(lenker)}
    </p>
    <p style="margin-top:0.75rem;">
      <a href="https://www.facebook.com/share/17rMp8o9yF/?mibextid=wwXIfr" target="_blank" rel="noopener noreferrer" style="display:inline-flex;align-items:center;gap:0.375rem;min-height:44px;color:#6b7280;">
        <svg width="14" height="14" fill="currentColor" viewBox="0 0 24 24" aria-hidden="true"><path d="M22 12c0-5.523-4.477-10-10-10S2 6.477 2 12c0 4.991 3.657 9.128 8.438 9.878v-6.987h-2.54V12h2.54V9.797c0-2.506 1.492-3.89 3.777-3.89 1.094 0 2.238.195 2.238.195v2.46h-1.26c-1.243 0-1.63.771-1.63 1.562V12h2.773l-.443 2.89h-2.33v6.988C18.343 21.128 22 16.991 22 12z"/></svg>
        Follow exday.no on Facebook
      </a>
    </p>
  </footer>
  <style>.dark .std-footer {{ color:#9ca3af !important; border-color:#1f2937 !important; }} .dark .std-footer a {{ color:#9ca3af !important; }}</style>"""

SOL = ('<svg class="sun-icon" width="18" height="18" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">'
       '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M20.354 15.354A9 9 0 018.646 3.646 9.003 9.003 0 0012 21a9.003 9.003 0 008.354-5.646z"/></svg>')
MAANE = ('<svg class="moon-icon" width="18" height="18" fill="none" stroke="currentColor" viewBox="0 0 24 24" style="display:none;" aria-hidden="true">'
         '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 3v1m0 16v1m9-9h-1M4 12H3m15.364 6.364l-.707-.707M6.343 6.343l-.707-.707m12.728 0l-.707.707M6.343 17.657l-.707.707M16 12a4 4 0 11-8 0 4 4 0 018 0z"/></svg>')


TIL_TOPPEN = ('<button class="til-toppen" id="til-toppen" aria-label="Back to top">'
              '<svg width="18" height="18" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">'
              '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M5 15l7-7 7 7"/></svg></button>\n')


def url_en(ticker):
    return f"/en/stocks/{ticker}/"


def url_nb(ticker):
    return f"/aksjer/{ticker}/"


def _meta_av(setninger, haler=(), maks=155):
    """Så mange hele setninger som får plass, i rekkefølge, og den første av
    `haler` det er rom for. Aldri en halv setning."""
    tekst = setninger[0]
    for neste in setninger[1:]:
        if len(tekst) + 1 + len(neste) <= maks:
            tekst += " " + neste
    hale = next((h for h in haler if len(tekst) + 1 + len(h) <= maks), "")
    return (tekst + (" " + hale if hale else ""))[:maks]


def meta_beskrivelse(a, today):
    """Svaret først: beløpet, yielden og når aksjen pleier å gå ex.

    Fram til 22.12.2026 sto det «Equinor (EQNR) dividend per share, yield,
    ex-dividend months and payment history.» på alle sider uten kjent ex-dato:
    en liste over hva siden har, uten et eneste svar. Beløpet følger tittelen
    (fs.utbytte_i_tittel()), så de to aldri sier hvert sitt."""
    t = fs.utbytte_i_tittel(a, today)
    navn = kort_navn(a)
    if t and t["art"] == "neste":
        siste = fs.forrige_borsdag(datetime.date.fromisoformat(t["ex"]))
        verb = "has proposed" if t["forbehold"] else "pays"
        return _meta_av([f"{navn} {verb} {belop(t['belop'], t['valuta'])} per share, ex-dividend "
                         f"{dato(t['ex'])}.", f"Last day to buy: {dato(siste.isoformat())}.",
                         "Yield, history and tax."])
    if t:
        merke = rate_merke_en(a)
        yield_ = a.get("utbytte_yield") or 0
        mnd = a.get("utbetalingsmaaneder") or []
        setn = [f"{navn} pays {belop(t['belop'])} per share a year" + (f" ({merke})" if merke else "")
                + (f", a yield of {pst(yield_, 1)}" if yield_ > 0 else "") + "."]
        if len(mnd) == 12:
            setn.append("It goes ex-dividend every month.")
        elif mnd:
            setn.append(f"Usually ex-dividend in {maaneder(mnd)}.")
        return _meta_av(setn, ("Payment history and tax for investors abroad.", "Payment history and tax."))
    navn_t = navn if navn.lower() == a["ticker"].lower() else f"{navn} ({a['ticker']})"
    start = (f"{navn_t} has paused its distributions." if fs.utdelinger_paa_pause(a)
             else f"{navn_t} dividend history on {a.get('bors') or 'Oslo Børs'}.")
    ex = a.get("ex_dato") or ""
    kommende = [f"Next ex-dividend date: {dato(ex)}."] if ex[:10] >= str(today)[:10] else []
    return _meta_av([start] + kommende + ["See what it has paid per share, year by year, and the tax for investors abroad."])


def _smule(ledd):
    """(html, ld) for en engelsk brødsmule. `ledd` er (navn, url), siste uten lenke."""
    alle = [(fs.BRODSMULE_ROT, "/en/")] + list(ledd)
    skille = f' <span class="brodsmule-skille" aria-hidden="true">{fs.BRODSMULE_SKILLETEGN}</span> '
    deler = [f'<a href="{u}">{html.escape(n)}</a>' for n, u in alle[:-1]]
    deler.append(f'<span aria-current="page">{html.escape(alle[-1][0])}</span>')
    ld = {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": f"https://exday.no{u}"}
        for i, (n, u) in enumerate(alle)]}
    return '<nav class="brodsmule" aria-label="Breadcrumb">' + skille.join(deler) + '</nav>', ld


def _kropp(sti_en, innhold, ramme=True):
    """<body> med menyen, innholdet og bunnteksten. Uten `ramme` står
    innholdet som sidebrede seksjoner, slik den norske forsiden er bygget."""
    meny = fs._site_nav_html(sti_en, "en")
    if "<main" not in innhold:
        innhold = "<main>\n" + innhold + "\n</main>"
    if ramme:
        return "<body>\n" + meny + '\n<div class="wrap">\n' + innhold + "\n" + _footer() + "\n</div>"
    return ('<body class="bg-gray-50 dark:bg-gray-950 text-gray-900 dark:text-gray-100 min-h-screen">\n'
            + meny + "\n" + innhold + '\n<div class="side-bred py-8">\n'
            + _footer() + "\n</div>")


def _dokument(tittel, beskr, sti_en, sti_nb, ld_smule, innhold, aksjeside=False,
              adsense=True, ekstra_head="", ekstra_ld=None, ramme=True, ekstra_skript="", aksje=None,
              bred=False, stil=None):
    """Hele den engelske siden rundt `innhold` (det som står i .wrap etter brødsmulen).

    `bred` gir rammen på 1100 px, som topplistene på norsk har. `stil` er den
    norske sidens egen CSS, når siden bygges av den samme funksjonen."""
    kanonisk = f"https://exday.no{sti_en}"
    import delingsbilder
    bilde = (delingsbilder.bilde_meta(aksje, sprak="en")[0] if aksje
             else f'<meta property="og:image" content="{delingsbilder.FELLES}"/>')
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "@id": kanonisk, "url": kanonisk, "name": tittel,
         "description": beskr, "inLanguage": "en"}, ld_smule] + list(ekstra_ld or [])}
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <script>(function(){{if(localStorage.getItem('tema')!=='light')document.documentElement.classList.add('dark');}})()</script>
{fs.ADSENSE_HEAD if adsense else ""}
{GA_HEAD}{ekstra_head}
  <title>{html.escape(tittel)}</title>
  <meta name="description" content="{html.escape(beskr)}"/>
  <link rel="canonical" href="{kanonisk}"/>{fs.engelsk_hreflang(sti_nb, sti_en)}
  <meta name="theme-color" content="#2f7352"/>
  <link rel="icon" type="image/png" sizes="512x512" href="/favicon.png"/>
  <link rel="icon" type="image/svg+xml" href="/logo/exday_icon_primary.svg"/>
  <link rel="apple-touch-icon" href="/logo/apple_touch_icon_180.png"/>
  <meta property="og:title" content="{html.escape(tittel)}"/>
  <meta property="og:description" content="{html.escape(beskr)}"/>
  <meta property="og:url" content="{kanonisk}"/>
  <meta property="og:type" content="website"/>
  {bilde}
  <meta name="twitter:card" content="summary_large_image"/>
  <meta property="og:locale" content="en_GB"/>
  <meta property="og:locale:alternate" content="nb_NO"/>
  <meta property="og:site_name" content="exday.no"/>
  <script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
  <link rel="stylesheet" href="/assets/tailwind.css"/>
  <link rel="stylesheet" href="/assets/style.css"/>
  <style>{stil or (fs.AKSJE_SIDE_CSS if aksjeside else CSS_BASIS) + CSS}{BRED_CSS if bred else ""}  </style>
</head>
{_kropp(sti_en, innhold, ramme)}
{TIL_TOPPEN + fs.AKSJE_SIDE_SKRIPT if aksjeside else ''}{ekstra_skript}
</body>
</html>
"""


# ── Delene den norske aksjesiden har, på engelsk (trinn 3 A, 2026-12-13) ────
#
# Utbyttedatoer (eller yield mot sektoren), andre aksjer i sektoren, FAQ med
# FAQPage, og en boks om siste kvartalsrapport som lenker til den norske
# oppsummeringen. Alt bygges fra dataene ved hver kjøring; ingen lagret tekst.

def _neste_ex(a, today):
    ex = a.get("ex_dato") or ""
    try:
        return datetime.date.fromisoformat(ex) if ex else None
    except ValueError:
        return None


def datoer_en(a, today, sektor_aksjer=()):
    """«Dividend dates» når selskapet har kunngjort datoer, ellers «Yield
    against the sector». Som overskriften på den norske siden følger innholdet."""
    deler = []
    ex_d = _neste_ex(a, today)
    if ex_d:
        kjop = dato(fs.forrige_borsdag(ex_d).isoformat())
        if ex_d > today:
            belop_tekst = (f"the dividend of {belop(a['annonsert_utbytte'])}"
                           if a.get("annonsert_utbytte") and a.get("annonsert_ex") == a["ex_dato"]
                           else "the dividend")
            deler.append(f"The next ex-dividend date is {dato(a['ex_dato'])}. Buy by the close on "
                         f"{kjop} to receive {belop_tekst}.")
            if fs.ex_forbehold_gjelder(a, today):
                deler.append("The dividend is proposed and has not yet been approved by the general meeting.")
        elif ex_d == today:
            deler.append(f"The ex-dividend date is {dato(a['ex_dato'])}. The shares trade without the "
                         f"dividend from today, and it goes to those who owned them at the close on {kjop}.")
        else:
            deler.append(f"The last recorded ex-dividend date was {dato(a['ex_dato'])}.")
    if a.get("betaling_dato"):
        deler.append(f"The payment date is set to {dato(a['betaling_dato'])}.")
    if deler:
        tittel = "Dividend dates"
    else:
        yld = a.get("utbytte_yield") or 0
        snitt = fs.sektor_snitt_yield(list(sektor_aksjer)) if sektor_aksjer else 0
        sektor = SEKTOR_EN.get(a.get("sektor"), "")
        if not (yld > 0 and snitt and sektor):
            return _kalender_lenke(a)
        if yld > snitt * 1.2:
            forhold = "above"
        elif yld < snitt * 0.8:
            forhold = "below"
        else:
            forhold = "in line with"
        tittel = "Yield against the sector"
        deler.append(f"At {pst(yld)} the yield is {forhold} the average for {sektor}, "
                     f"{pst(snitt)}, counted over the companies that pay a dividend. "
                     "No ex-dividend date has been announced yet.")
    return (f'<div class="analyse"><h2>{tittel}</h2><p>{" ".join(deler)}</p></div>'
            + _kalender_lenke(a))


def _kalender_lenke(a):
    egen = (f' You can also <a href="{KALENDER_URL}#abonner">get them in your own calendar</a>.'
            if fs._har_kommende_ex(a, datetime.date.today()) else "")
    return ('<p class="kalender-lenke">All ex-dividend dates on Oslo Børs are in the '
            f'<a href="{KALENDER_URL}">dividend calendar</a>.{egen}</p>')


def les_mer_en(a):
    """«Read more»: artiklene som svarer på noe akkurat denne siden viser
    (22.12.2026). Ex-datoen gjelder alle; resten kommer bare når den passer,
    så listen er ikke lik på alle sidene."""
    navn = kort_navn(a)
    valg = [(EX_ARTIKKEL, "What the ex-dividend date is, and the last day to buy")]
    if (a.get("payout_ratio") or 0) >= 100 and not fs.utdelinger_paa_pause(a):
        valg.append((PAYOUT_ARTIKKEL, "What a payout ratio above 100% means"))
    if a.get("sektor") == "Finans" and "sparebank" in (a.get("navn") or "").lower():
        valg.append((SPAREBANK_ARTIKKEL, "How equity certificates in Norwegian savings banks work"))
    if a.get("sektor") == "Shipping":
        valg.append((SHIPPING_ARTIKKEL, "Why dividends from shipping companies swing so much"))
    if "growth" in (a.get("bors") or "").lower():
        valg.append((GROWTH_ARTIKKEL, f"{navn} trades on Euronext Growth: the share savings account from 2027"))
    li = "".join(f'<li><a href="/en/{slug}/" class="inline-flex items-center min-h-11 py-1.5">{html.escape(t)}</a></li>'
                 for slug, t in valg if har_fast_side_en(slug))
    return f'<section id="read-more" class="les"><h2>Read more</h2><ul>{li}</ul></section>' if li else ""


def relaterte_en(a, sektor_aksjer):
    """«Other … stocks with a dividend»: samme utvalg som den norske siden."""
    rel = fs.velg_relaterte(a, list(sektor_aksjer))
    sektor = SEKTOR_EN.get(a.get("sektor"), "")
    if not rel or not sektor:
        return ""
    kort = []
    for r in rel:
        href, sprak, navn = _lenke_aksje(r)
        kort.append(f'<a href="{href}"{sprak} class="rel-kort"><span class="rel-ticker">{r["ticker"]}</span>'
                    f'<span class="rel-navn">{navn}</span>'
                    f'<span class="rel-yield">{pst(r.get("utbytte_yield") or 0, 1)}</span></a>')
    return (f'<div class="relaterte"><h2>Other {sektor.lower()} stocks with a dividend</h2>'
            f'<div class="rel-grid">{"".join(kort)}</div></div>')


def faq_par_en(a, today):
    """Spørsmål og svar som ren tekst, bygget fra tallene i denne kjøringen."""
    t, navn = a["ticker"], kort_navn(a)
    qas = []
    ex_d = _neste_ex(a, today)
    if ex_d and ex_d > today:
        kjop = dato(fs.forrige_borsdag(ex_d).isoformat())
        svar = (f"The next ex-dividend date for {navn} is {dato(a['ex_dato'])}. To receive the dividend "
                f"you must own the shares at the close on {kjop}, the last trading day before.")
        if a.get("betaling_dato") and a["betaling_dato"] >= a["ex_dato"]:
            svar += f" Payment is expected on {dato(a['betaling_dato'])}."
        if fs.ex_forbehold_gjelder(a, today):
            svar += " The dividend has not yet been approved by the general meeting."
        qas.append((f"When is the next ex-dividend date for {t}?", svar))
    rate = a.get("utbytte_per_aksje") or 0
    if rate > 0 and (a.get("utbytte_yield") or 0) > 0 and not fs.utdelinger_paa_pause(a):
        merke = rate_merke_en(a)
        qas.append((f"How much dividend does {t} pay?",
                    f"{navn} pays {belop(rate)} per share a year"
                    + (f" ({merke})" if merke else "")
                    + f", a yield of {pst(a['utbytte_yield'])} at today's share price."))
    elif fs.utdelinger_paa_pause(a):
        qas.append((f"How much dividend does {t} pay?",
                    f"{navn} has paused its distributions, so the annual rate is shown as zero. "
                    "The table of past dividends shows what the company has paid."))
    frek = a.get("frekvens")
    if frek in FREKVENS_EN and not fs.uten_utbyttebevis(a) and not fs.utdelinger_paa_pause(a):
        svar = {"Uregelmessig": f"{navn} has paid dividends at irregular intervals, without a fixed rhythm."}.get(
            frek, f"{navn} pays a {FREKVENS_EN[frek].lower()} dividend.")
        if a.get("utbetalingsmaaneder") and frek != "Uregelmessig":
            svar += f" The ex-dividend date has usually been in {maaneder(a['utbetalingsmaaneder'])}."
        qas.append((f"How often does {t} pay a dividend?", svar))
    rekke = fs.utbytterekke(a, today) if a.get("utbytteaar") else None
    if rekke and rekke.get("rad", 0) >= 2:
        svar = (f"{navn} has paid a dividend {rekke['rad']} years in a row, from {rekke['fra']}, "
                "counted in calendar years by ex-dividend date.")
        if rekke.get("brutt"):
            svar += (f" We have recorded a dividend in {rekke['totalt']} years in all, "
                     "so the record has been broken before.")
        qas.append((f"How many years has {t} paid a dividend?", svar))
    return qas


def faq_en(a, today):
    """(html, FAQPage) for den engelske aksjesiden, eller ("", None)."""
    qas = faq_par_en(a, today)
    if not qas:
        return "", None
    poster = "".join(
        f'<div class="faq-item"><details><summary class="faq-q">{html.escape(sp)}</summary>'
        f'<div class="faq-svar les">{html.escape(sv)}</div></details></div>' for sp, sv in qas)
    ld = {"@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": sp, "acceptedAnswer": {"@type": "Answer", "text": sv}}
        for sp, sv in qas]}
    return f'<div class="faq"><h2>Frequently asked questions about {a["ticker"]}</h2>{poster}</div>', ld


# ── Rapportoppsummeringer på engelsk (2026-12-20) ──────────────────────────
# Oversatt gjennom porten i oversett.py (art «rapport»), så hvert tall og hver
# enhet er de samme som i den norske oppsummeringen. Bare tickerens egne
# rapporter (ikke en B-aksjes), og bare oversettelser som hører til kilden.

def periode_en(periode):
    """«2026-Q3» → «Third quarter 2026», «2026-H1» → «First half 2026»."""
    p = periode or ""
    if len(p) >= 7 and p[5] in "QH" and p[6:7].isdigit():
        n = int(p[6])
        ord_ = {1: "First", 2: "Second", 3: "Third", 4: "Fourth"}.get(n, str(n))
        return f"{ord_} {'quarter' if p[5] == 'Q' else 'half'} {p[:4]}"
    if p.endswith("-AR"):
        return f"Full year {p[:4]}"
    return p


def periode_kort_en(periode):
    """«2026-Q3» → «Q3 2026», «2026-AR» → «2026». Til tabellhoder."""
    return fs._periode_kode(periode)


def _forrige_aar(periode):
    p = periode or ""
    return f"{int(p[:4]) - 1}{p[4:]}" if p[:4].isdigit() else ""


def rapporter_en(ticker, alle):
    """[(norsk oppsummering, engelske felt)] for tickerens egne rapporter med en
    oversettelse som hører til kilden, nyeste først."""
    import oversett
    data = oversett.tekster().get("rapport", {})
    ut = []
    for r in (alle or {}).get(ticker) or []:
        rad = data.get(oversett.rapport_nokkel(ticker, r)) or {}
        if rad.get("kilde") == oversett.kontrollsum(oversett.rapport_kilde(r)):
            ut.append((r, json.loads(rad["tekst"])))
    return ut


def url_rapporter_en(ticker):
    return f"/en/stocks/{ticker}/reports/"


def _rapport_endring_en(e):
    """fs._rapport_endring_tekst() med engelsk tallformat."""
    if not e:
        return ""
    v = e["verdi"]
    tegn = "+" if v > 0 else "\u2212" if v < 0 else ""
    return f"{tegn}{nf(abs(float(v)), e['desimaler'])}" + ("\u00a0pp" if e["type"] == "pp" else "%")


# Ordene på rapportsiden og i boksen på aksjesiden: de samme nøklene som fs.RAPPORT_NB.
RAPPORT_EN = {
    "periode_kort": periode_kort_en, "periode": periode_en,
    "nokkeltall": "Key figure", "naa": "Now", "endring": "Change", "fra_forrige": "from the previous report",
    "forrige": "Previous report", "i_fjor": "Same period last year",
    "endring_sr": "Change from the previous report: ", "pp": "percentage points",
    "endring_tekst": _rapport_endring_en,
    "forklaring": ("«Previous report» is the report for the period right before. We work out the change ourselves, in "
                   "percentage points (pp) for percentages, and it takes no account of one-off items. A dash in a "
                   "cell means the figure is not in the summary."),
    "utvikling": "Development over time",
    "utvikling_tekst": ("Key figures that appear under the same name in several reports, the newest on the left. Under "
                        "a figure stands the change from the report to its right, when that covers the period right "
                        "before."),
    "utvikling_navn": "Key figures report by report",
    "lagt_fram": lambda iso: f"Presented {dato(iso)}" if iso else "",
    "kilde": "Source: the stock exchange notice on NewsWeb",
    "resultat": "Results", "utbytte": "Dividend", "plan": "Dividend plan", "ellers": "Also in the report",
    "kort": kort_navn,
    "h1": lambda kort: f"{kort}: quarterly reports and dividend",
    "sub": lambda a: (f"The main points from the reports {html.escape(navn_en(a))} ({a['ticker']}) has presented: the "
                      "results, the dividend and the dividend plan, report by report. Written from the company's own "
                      "notices to Oslo Børs."),
    "faner": faner_rapport_en,
    "hopp": "Jump to report",
    "om": ("<strong>How we write the summaries.</strong> The text is written from the stock exchange notice and the "
           "report the company presented, with the help of a language model. Every figure is checked against the source "
           "before it is published. The summary is written in Norwegian and translated, and a check confirms that every "
           "figure and unit is the same. It is not updated after it is written, so read the notice for the full "
           "picture. This is not investment advice."),
    "metode": '<a href="/en/method/">Read more about the method</a>',
    "cta": lambda kort: f"Dividend history, key figures and ex-dividend dates for {html.escape(kort)}",
    "cta_lenke": lambda t: f'<a href="{url_en(t)}">Go to the {t} stock page</a>',
    "ruter": "The dividend now", "neste_ex": "Next ex-dividend date", "ikke_kunngjort": "Not announced",
    "kjop": lambda iso: f"Last day to buy {dato(iso)}", "dato": dato,
    "kunngjort": "Announced dividend", "foreslaatt": "per share, proposed, not approved",
    "for_neste": "per share, for the next ex-date", "aarlig": "Annual dividend", "per_aksje": "per share",
    "belop": belop,
    "merke": lambda a: arsrate_merke_en(a) or (
        "annualised" if a.get("frekvens") in ("Kvartalsvis", "Halvårlig", "Månedlig") else ""),
    "frekvens": lambda a: FREKVENS_EN.get(a.get("frekvens"), "").lower(),
    "utbetales": "Paid", "rundt": "around",
    "rute_kilde": lambda t: ('The figures in the tiles come from notices to Oslo Børs and from Yahoo Finance, and are '
                             'described under <a href="/en/method/">Method and data sources</a>. '
                             f'<a href="{url_en(t)}">The stock page</a> shows when they were last fetched.'),
}


def _med_visning(rapporter):
    """De norske oppsummeringene med den engelske teksten i «vis», så tall og
    endringer regnes fra kilden og bare teksten byttes."""
    return [{**r, "vis": e} for r, e in rapporter]


def rapport_side_en(a, rapporter, today=None):
    """/en/stocks/{TICKER}/reports/: de oversatte oppsummeringene, nyeste først,
    bygget av fs.rapportside_innhold()."""
    ticker = a["ticker"]
    today = str(today or datetime.date.today())[:10]
    kort = kort_navn(a)
    nyeste = rapporter[0][0]
    pk = periode_kort_en(nyeste.get("periode"))
    tittel = f"{kort} {pk} report and dividend | exday.no"
    beskr = (f"The {pk} report from {kort} ({ticker}) in short: the results, the dividend "
             "and the dividend plan, from the company's notice to Oslo Børs.")
    if len(beskr) > 155:
        beskr = f"The {pk} report from {kort} ({ticker}) in short: the results, the dividend and the dividend plan."
    smule, ld = _smule(sti_sektor_en(a.get("sektor")) + [(ticker, url_en(ticker)),
                                                       ("Reports", url_rapporter_en(ticker))])
    innhold, stil = fs.rapportside_innhold(a, _med_visning(rapporter), today, smule, RAPPORT_EN)
    return _dokument(tittel, beskr, url_rapporter_en(ticker), f"/aksjer/{ticker}/rapporter/", ld, innhold,
                     aksje=a, stil=stil)


def rapport_boks_en(a, alle):
    """Siste kvartalsrapport. Med en engelsk oppsummering lenker boksen dit og
    viser resultatet; ellers sier den hvilken periode den norske gjelder."""
    import kvartalsrapport as kr
    egne = rapporter_en(a["ticker"], alle)
    if egne:
        r, e = egne[0]
        p = r.get("periode") or ""
        url = url_rapporter_en(a["ticker"])
        meta = f'<p class="rapport-meta">Presented {dato(r["dato"])}</p>' if r.get("dato") else ""
        boks = (f'<div class="rapport-seksjon" id="kvartalsrapport">'
                f'<h2>Latest quarterly report: {html.escape(periode_kort_en(p))}</h2>{meta}'
                f'<p>{fs._rt(e["resultat"])}</p>'
                f'{fs._rapport_tall_tabell({**r, "vis": e}, maks_rader=3, o=RAPPORT_EN)}'
                f'<p class="rapport-lenke"><a href="{url}#{html.escape(kr.anker(p))}">'
                'Read the full summary</a></p></div>')
        return boks, url
    rapporter = fs.rapporter_for(a["ticker"], alle or {})
    side = fs._rapport_side_ticker(a["ticker"], alle or {})
    if not rapporter or not side:
        return "", None
    r = rapporter[0]
    p = r.get("periode") or ""
    url = f"/aksjer/{html.escape(side)}/rapporter/"
    meta = f'<p class="rapport-meta">Presented {dato(r["dato"])}</p>' if r.get("dato") else ""
    boks = (f'<div class="rapport-seksjon" id="kvartalsrapport">'
            f'<h2>Latest quarterly report: {html.escape(fs._periode_kode(p))}</h2>{meta}'
            '<p>We summarise the companies\' quarterly reports in Norwegian, from their own notices '
            'to Oslo Børs. The summary covers the results, the dividend and the dividend plan.</p>'
            f'<p class="rapport-lenke"><a href="{url}#{html.escape(kr.anker(p))}" hreflang="nb">'
            'Read the summary (Norwegian)</a></p></div>')
    return boks, url


# ── Utbytterekken og året (gruppe B) ────────────────────────────────────────
# Samme regler som fs._lag_utbytterekken() og fs._lag_utbetalingsaar(), med
# tekst skrevet på engelsk. Seksjonene vises på de samme sidene som de norske.

REKKE_KRISER_EN = {
    2008: "the financial crisis of 2008",
    2014: "the oil price fall of 2014",
    2020: "the pandemic in 2020",
    2022: "the rate rises from 2022",
}


def _ganger_en(n):
    """«once», «twice», «three times» … «12 times»."""
    if n == 1:
        return "once"
    if n == 2:
        return "twice"
    return f"{TALLORD_EN.get(n, n)} times"


def _og_liste_en(deler):
    deler = list(deler)
    if len(deler) <= 1:
        return "".join(deler)
    return ", ".join(deler[:-1]) + " and " + deler[-1]


def utbytterekke_en(a, today=None):
    """«{TICKER}'s dividend streak», bare med 12 år eller mer på rad."""
    rekke = fs.utbytterekke(a)
    if not rekke or rekke["rad"] < 12:
        return ""
    iaar = (today or datetime.date.today()).year
    navn = html.escape(navn_en(a))
    start = rekke["fra"]
    kriser = [REKKE_KRISER_EN[k] for k in fs.rekke_kriser(start)]
    if len(kriser) >= 2:
        gjennom = (f"The streak goes back at least to {start}, and has come through "
                   f"{_og_liste_en(kriser)}.")
    elif kriser:
        gjennom = f"The streak goes back at least to {start} and has come through {kriser[0]}."
    else:
        gjennom = f"The streak goes back at least to {start}."
    jevnhet = ""
    ned = fs.rekke_nedganger(a, iaar)
    if ned:
        nedganger, noen_ned = ned
        if nedganger == 0 and not noen_ned:
            jevnhet = (" In the years we have figures for, the dividend has never fallen "
                       "from one year to the next.")
        elif nedganger == 0:
            jevnhet = (" In the years we have figures for, the dividend has never fallen "
                       "by more than 5% from one year to the next.")
        elif nedganger == 1:
            jevnhet = (" The dividend fell in a single year in the period we have figures "
                       "for, and rose or held the rest of the time.")
        else:
            jevnhet = (f" A long streak does not mean a steady level: the dividend has been "
                       f"cut {_ganger_en(nedganger)} in the period we have figures for.")
    return (f'<div class="rekke-seksjon">'
            f'<h2>{a["ticker"]}\'s dividend streak</h2>'
            f'<p>{navn} has paid a dividend {rekke["rad"]} years in a row. {gjennom}{jevnhet}</p>'
            f'<p>A long streak is no guarantee, but it shows something a single yield does '
            f'not: that the dividend has been a priority also in years when it cost something '
            f'to keep it up.</p></div>')


def utbetalingsaar_en(a, today=None):
    """«The dividend through the year», bare for aksjer som betaler flere ganger."""
    mnd = a.get("utbetalingsmaaneder") or []
    if len(mnd) < 2 or fs.utdelinger_paa_pause(a):
        return ""
    navn = html.escape(navn_en(a))
    upa = a.get("utbytte_per_aksje") or 0
    maaneder = _og_liste_en(MND_LANG_EN[m - 1] for m in mnd)
    forventet = fs.UTBETALINGER_PR_AAR.get(a.get("frekvens"))
    kilde, kilde_ar, meldt = fs.maaneder_kilde(a, mnd, today)
    if forventet == len(mnd):
        per_gang = (f" Roughly, that is {belop(upa / len(mnd))} per share each time."
                    if upa else "")
        innledning = (f"{navn} pays a dividend {_ganger_en(len(mnd))} a year, with "
                      f"ex-dividend dates in {maaneder}.{per_gang}")
    else:
        blant = "among others, " if forventet and len(mnd) < forventet else ""
        if kilde == "aar":
            innledning = f"In {kilde_ar}, the ex-dividend dates of {navn} fell in {blant}{maaneder}."
        else:
            innledning = (f"In recent years, the ex-dividend dates of {navn} have fallen in "
                          f"{blant}{maaneder}.")
    if kilde == "aar":
        hvor = f"The months are the ex-dividend dates in {kilde_ar}"
        if meldt:
            hvor += f", where {MND_LANG_EN[meldt - 1]} is announced but has not passed yet"
        hvor += "."
    else:
        hvor = ("The months are ex-dividend dates derived from the months that recur over "
                "several years, not from a single payment.")
    tekst = (f"{innledning} {hvor} The money itself usually arrives one to two weeks after "
             f"the ex-dividend date, so an ex-dividend date late in the month is paid in the next.")
    return (f'<div class="utbetalingsaar-seksjon"><h2>The dividend through the year</h2>'
            f'<p>{tekst}</p></div>')


def aksje_side_en(a, today, alle=None, sektor_aksjer=None):
    """Hele den engelske aksjesiden som HTML."""
    today = datetime.date.fromisoformat(str(today)[:10])
    ticker = a["ticker"]
    tittel, h1 = tittel_og_h1(a, today)
    beskr = meta_beskrivelse(a, today)
    sub = " · ".join(x for x in [
        f"{html.escape(navn_en(a))} ({ticker})",
        SEKTOR_EN.get(a.get("sektor"), ""),
        (FREKVENS_EN[a["frekvens"]] + (" dividends" if a["frekvens"] == "Uregelmessig" else " dividend"))
        if a.get("frekvens") in FREKVENS_EN else "",
        html.escape(a.get("bors") or "Oslo Børs"),
    ] if x)
    smule, ld = _smule(sti_sektor_en(a.get("sektor")) + [(ticker, url_en(ticker))])
    hentet = hentet_dato(a.get("hentet"))
    hentet_linje = f'<p class="note">Figures fetched {hentet}.</p>' if hentet else ""
    om = om_selskapet(a)
    kurs_hist = a.get("kurs_historikk") or fs._last_kurshistorikk_fra_disk(
        ticker, os.path.join(ROT, "data", "kurs")) or []
    graf = fs.kursgraf_html(ticker, kurs_hist, a.get("valuta") or "NOK", "en", a.get("utbetalinger"))
    sektor_aksjer = sektor_aksjer or []
    faq_html, faq_ld = faq_en(a, today)
    rapport_html, rapport_url = rapport_boks_en(a, alle)
    innhold = f"""  {smule}
  <h1 class="side-h1">{html.escape(h1)}</h1>
  <p class="sub">{sub}</p>
  {hendelse_boks(a)}
  <p class="ingress les">{html.escape(ingress(a, today))}</p>

  {kurshode_en(a, today)}

  {faner_en(bool(faq_html), rapport_url)}

  <section id="oversikt" class="les">
  {graf}
  {korttall_en(a, today)}
  {hentet_linje}
  {betalt_tabell(a)}
  {om}
  {rapport_html}
  </section>

  <section id="utbytte" class="les">
  {datoer_en(a, today, sektor_aksjer)}
  {historikk(a, today)}
  {utbytterekke_en(a, today)}
  {utbetalingsaar_en(a, today)}
  {skatt(a)}
  </section>

  <section id="nokkeltall">
  {nokkeltall_tabell(a)}
  </section>
{f'<section id="faq">{faq_html}</section>' if faq_html else ''}

  {les_mer_en(a)}

  {relaterte_en(a, sektor_aksjer)}

  <div class="norsk-boks les">
    <p>{"More" if om else "The company description and more"} analysis of the dividend
    are on the <a href="{url_nb(ticker)}" hreflang="nb">Norwegian page for {ticker}</a>.</p>
  </div>"""
    return _dokument(tittel, beskr, url_en(ticker), url_nb(ticker), ld, innhold, aksjeside=True,
                     ekstra_ld=[faq_ld] if faq_ld else None, aksje=a)


OVERSIKT_TITTEL = "Norwegian dividend stocks: yields and ex-dates | exday.no"
OVERSIKT_BESKR = ("Dividend per share, yield and ex-dividend dates for dividend-paying "
                  "companies on Oslo Børs, with notes on tax for investors outside Norway.")


def _ex_celle(a, today):
    """fs.tett_ex_celle() på engelsk."""
    today = datetime.date.fromisoformat(str(today)[:10])
    ex = fs._iso_dato(a.get("ex_dato"))
    if ex and ex >= today:
        forslag = ' <span class="tett-merk">proposed</span>' if fs.ex_forbehold_gjelder(a, today) else ""
        return dato(ex.isoformat()) + forslag
    mnd = [m for m in (a.get("utbetalingsmaaneder") or []) if 1 <= m <= 12]
    if len(set(mnd)) == 12:
        return "every month"
    if mnd:
        return '<span class="tett-merk tett-for">usually</span> ' + ", ".join(MND_EN[m - 1] for m in mnd)
    return "—"


def _markedsplass_en(aksjer):
    """«Oslo Børs and Euronext Growth» når listen har aksjer på begge."""
    growth = any("growth" in (a.get("bors") or "").lower() for a in aksjer)
    return "Oslo Børs and Euronext Growth" if growth else "Oslo Børs"


def _merke_en(a):
    """Hvorfor aksjen ikke rangeres, på engelsk, som fs.rangering_merke()."""
    if fs.hendelse_uten_mal(a):
        return HENDELSE_KORT_EN.get(a["hendelse"]["type"], "")
    return RANGERING_KORT_EN.get(a.get("utenfor_rangering") or "", "")


def _lenke_aksje(a):
    """(adresse, hreflang-attributt, navn) for en aksje på de engelske sidene.
    En aksje uten engelsk side lenker til den norske, og navnet sier det."""
    navn = html.escape(kort_navn(a))
    if fs.har_engelsk_side(a):
        return url_en(a["ticker"]), "", navn
    return url_nb(a["ticker"]), ' hreflang="nb"', navn + " (Norwegian page)"


def _endring_celle_en(e):
    if not e:
        return '<span class="tett-ukjent">–</span>'
    p = round(e["pct"], 2)
    if p > 0:
        return f'<span class="tett-opp">+{p:.2f}%</span>'
    if p < 0:
        return f'<span class="tett-ned">−{abs(p):.2f}%</span>'
    return '<span class="tett-flat">0.00%</span>'


# Ordene i de tette aksjetabellene. Radene og kolonnene bygges av
# fs.tett_rad() og fs.tett_tabell(), de samme som på de norske sidene.
TETT_EN = {
    "sprak": "en",
    "hode": {"aksje": "Stock", "yield": "Yield", "idag": "Today", "kurs": "Price", "linje": "1 year",
             "rate": "Dividend a year", "ex": "Ex-dividend", "sektor": "Sector"},
    "lenke": _lenke_aksje,
    "sektor": lambda s: (url_sektor_en(s) if fs.engelsk_sektorside(s) else None, SEKTOR_EN.get(s, "—")),
    "frekvens": lambda a: FREKVENS_EN.get(a["frekvens"], "").lower(),
    "pst": pst,
    "tall": nf,
    "rate": belop,
    "endring": _endring_celle_en,
    "ex": _ex_celle,
    "kilde": ('<p class="tett-kilde">The yield is the annual dividend measured against today\'s price, «Today» is '
              'the change from the previous close, and the line shows the price over the past year. '
              '<span data-kurstid></span><a href="/en/method/">Method and data sources</a>.</p>'),
}

KURSTABELL = '\n<script src="/assets/kurstabell.js" defer></script>'


def tabell_en(aksjer, today, etikett, kurs=None, priser=None, sektor=False, klasse="", maal=None, rang=False):
    """fs.tett_tabell() på engelsk. `maal` er (overskrift, funksjon) på topplistene."""
    rader = [fs.tett_rad(a, today, (kurs or {}).get(a["ticker"]), priser, sektor=sektor, merke=_merke_en(a),
                         rang=i if rang else None, maal=maal[1](a) if maal else None, ordbok=TETT_EN)
             for i, a in enumerate(aksjer, 1)]
    return fs.tett_tabell(rader, html.escape(etikett), sektor=sektor, klasse=klasse,
                          maal=html.escape(maal[0]) if maal else None, ordbok=TETT_EN)


def sist_oppdatert_en():
    """fs.sist_oppdatert_html() på engelsk: datoen tallene ble hentet, ikke byggedatoen."""
    d = fs._iso_dato(str(fs.DATA_SIST_OPPDATERT)[:10])
    return (f'  <p class="updated">The figures were fetched on {d.day} {MND_LANG_EN[d.month - 1]} {d.year}</p>'
            if d else "")


# Ordene på /en/stocks/: de samme nøklene som fs.OVERSIKT_NB, så siden er en
# oversettelse av /aksjer/ (eieren 26.12.2026).
OVERSIKT_EN = {
    "tabell": lambda: TETT_EN,
    "h1": "Norwegian dividend stocks",
    "ingress": ("A complete overview of the dividend payers on Oslo Børs. Yield, ex-dividend dates, history and "
                "analysis. Updated every trading day."),
    "ruter": ("Stocks", "Pay a dividend", "Average yield", "Sectors"), "ruter_navn": "The overview in figures",
    "snarveier": "Top lists and sectors", "sektorer": "Sectors",
    "lister": (
        ("/en/stocks/highest-yield/", "Highest yield", "Highest yield", "The stocks with the highest dividend yield"),
        ("/en/stocks/dividend-growth/", "Dividend growth", "Strongest dividend growth",
         "Companies that raise the dividend every year"),
        ("/en/stocks/consistent-dividends/", "Most consistent", "Most consistent",
         "The longest unbroken dividend records"),
        ("/en/stocks/lowest-payout/", "Lowest payout", "Lowest payout", "A sustainable dividend with a wide margin"),
    ),
    "alle": lambda n: f"All {n} stocks", "sortert": "Sorted by yield", "alle_navn": "All the stocks",
    "topplister": "Top lists", "se_alle": "See all →",
    "hoyest": "Highest dividend yield right now",
    "kalkulator": ("Calculate future dividends",
                   "How much do you need to live off dividends? Use our dividend calculator to work it out.",
                   "/en/how-to-calculate-dividends/", "Open the calculator →"),
    "stabile": "Consistent dividend payers", "hyppige": "Monthly and quarterly dividends",
    "utforsk": "Explore by sector", "alle_sektorer": ("/en/stocks/sectors/", "All sectors →"),
    "pst": pst,
    "navn": navn_en,
    "frekvens": lambda a: FREKVENS_EN.get(a.get("frekvens"), ""),
    "rekke": lambda n: "1 year in a row" if n == 1 else f"{n} years in a row",
    "antall": lambda n: f"{n} stocks",
    "merke": _merke_en,
    "oppdatert": sist_oppdatert_en,
}


def oversikt_side_en(aksjer, today, kurs=None, priser=None):
    """/en/stocks/: /aksjer/ på engelsk, bygget av fs.oversikt_innhold()."""
    today = datetime.date.fromisoformat(str(today)[:10])
    smule, ld = _smule([("Stocks", "/en/stocks/")])
    return _dokument(OVERSIKT_TITTEL, OVERSIKT_BESKR, "/en/stocks/", "/aksjer/", ld,
                     fs.oversikt_innhold(aksjer, today, kurs, priser, smule, OVERSIKT_EN),
                     stil=fs.OVERSIKT_CSS, ekstra_skript=KURSTABELL)


# ── Sektorsidene (2026-12-12) ───────────────────────────────────────────────
#
# /en/stocks/sectors/{slug}/ for hver sektor med en oversatt sektortekst
# (fs.engelsk_sektorside()), og /en/stocks/sectors/ over dem. Tabellen tar med
# alle aksjene i sektoren, som den norske; en aksje uten engelsk side lenker
# til den norske siden. Den genererte norske analyseteksten er ikke oversatt.

SEKTORER_URL = "/en/stocks/sectors/"
SEKTORER_TITTEL = "Norwegian dividend stocks by sector | exday.no"
SEKTORER_BESKR = ("Dividend stocks on Oslo Børs by sector, from energy and shipping to banks "
                  "and seafood, with how dividends work in each sector.")


def sektor_slug_en(sektor):
    return SEKTOR_EN[sektor].lower().replace(" ", "-")


def url_sektor_en(sektor):
    return f"{SEKTORER_URL}{sektor_slug_en(sektor)}/"


def url_sektor_nb(sektor):
    return f"/aksjer/sektor/{fs._sektor_slug(sektor)}/"


def sti_sektor_en(sektor):
    """Brødsmulen ned til sektoren, eller bare «Stocks» når sektoren ikke har engelsk side."""
    if sektor in SEKTOR_EN and fs.engelsk_sektorside(sektor):
        return [("Stocks", "/en/stocks/"), ("Sectors", SEKTORER_URL),
                (SEKTOR_EN[sektor], url_sektor_en(sektor))]
    return [("Stocks", "/en/stocks/")]


def _sektor_smaa(sektor):
    """Sektornavnet midt i en setning: «energy services», men «Oslo» o.l. beholdes."""
    return SEKTOR_EN[sektor].lower()


def sektortekst_en(sektor):
    """Den oversatte sektorteksten, bare når den hører til dagens norske tekst."""
    import oversett
    import sektortekster
    norsk = (sektortekster.SEKTOR_REDAKSJONELL.get(sektor) or "").strip()
    return oversett.gjeldende("sektor", sektor, norsk)


# fs._SEKTOR_DRIVER_UTDYPET på engelsk. Testene krever de samme nøklene.
SEKTOR_DRIVER_EN = {
    "Energi": (
        "The dividend is driven mainly by oil and gas prices. High commodity prices leave room for "
        "extraordinary payments, while low prices can quickly squeeze the cash flow. Production volume, "
        "field development and investment programmes are important secondary factors. Follow the company's "
        "guidance on free cash flow, since that is what pays for the dividend."),
    "Finans": (
        "Net interest income, the difference between lending and deposit rates, is the most important "
        "source of revenue. The policy rate set by Norges Bank affects the margins directly. Loan losses "
        "and the authorities' capital requirements (the CET1 ratio) set the upper limit for what can be "
        "paid out. Follow the quarterly reports for lending growth and defaults."),
    "Havbruk": (
        "The salmon price is by far the most important factor. A strong quarter for salmon can more than "
        "double the capacity to pay dividends from a weak year. Biological risk, such as sea lice, disease "
        "and smolt survival, cannot be planned for fully and can lead to surprisingly weak quarters. Follow "
        "the spot price of salmon and the company's reports on biology."),
    "Shipping": (
        "Freight rates decide earnings almost alone. They swing sharply with the balance between the supply "
        "of ships and the demand from global trade. New ships from the order book, scrapping of older ships "
        "and geopolitics (the Red Sea, the Suez Canal) are important drivers. Many shipping companies pay "
        "out most of their profit. Frequent dividends are common, but a high yield can disappear as quickly "
        "as it came."),
    "Eiendom": (
        "Rent from leases gives a predictable cash flow, but refinancing risk and property values depend "
        "heavily on interest rates. Vacancy and lease renewals in the portfolio are key figures to follow. "
        "When interest rates are high, financing costs rise and can squeeze the dividend even if the rental "
        "income is stable."),
    "Telekommunikasjon": (
        "A stable subscriber base makes earnings highly predictable. Competition for subscribers, investment "
        "in 5G infrastructure and regulatory decisions on spectrum affect the long-term capacity for dividend "
        "growth. The sector is defensive, but a saturated market limits how much it can grow."),
    "Industri": (
        "The order intake gives 6–18 months of visibility on earnings. The size of the order backlog and the "
        "book-to-bill ratio are the most important leading indicators. Sensitivity to the business cycle "
        "varies: companies with long defence or infrastructure contracts are more defensive than those that "
        "live off short industrial assignments."),
    "Fornybar energi": (
        "Power prices in the Nordic market and access to licences are decisive. High power prices give "
        "extraordinary earnings and room for generous dividends, while low prices, especially in wet years "
        "with plenty of hydropower, can halve the capacity to pay. Follow the forward curves for power and "
        "the company's production guidance."),
    "Sjømat": (
        "Export prices, biological results and market access are the three key variables. EU tariffs and trade "
        "agreements can affect the margin considerably. Biological risk makes the quarters swing widely, and "
        "good biological years leave room for extraordinary dividends."),
    "Kommunikasjonstjenester": (
        "Revenue comes from subscriptions, advertising or content, and how predictable it is depends on which "
        "of them dominates. Subscription-based companies have a stable cash flow and carry a dividend well, "
        "while those funded by advertising are exposed to the business cycle, because advertising budgets are "
        "cut early in a downturn. Follow subscriber numbers and advertising revenue separately."),
    "Materialer": (
        "Commodity prices (aluminium, fertiliser, timber and others) and exchange rates drive the margin. The "
        "sector is sensitive to global macro trends and to demand from China. Capacity utilisation and energy "
        "costs are the operational key figures."),
    "Helsevern": (
        "Product approvals, patent status and reimbursement decisions by health authorities are the most "
        "important events. The margin is fairly stable, but one negative regulatory decision can change the "
        "picture quickly. The dividend is typically lower and steadier than in cyclical sectors."),
    "Forbruksvarer": (
        "Purchasing power and consumer confidence drive volume. Competition from online retail and private "
        "labels squeezes margins in retail. Strong brands and distribution networks are lasting competitive "
        "advantages that give a stable cash flow over time."),
    "Forsyning": (
        "Tariffs regulated by the authorities make earnings very predictable, which makes the sector defensive "
        "and sensitive to interest rates. Rising rates increase financing costs and make the stock less "
        "attractive compared with bonds. Dividend growth is typically low and steady."),
    "Energitjenester": (
        "Activity on the Norwegian continental shelf and in offshore markets abroad is the primary driver. The "
        "oil price affects how willing customers are to start new projects. Contract coverage and day rates "
        "for rigs and vessels show directly what earnings may look like."),
    "Informasjonsteknologi": (
        "Revenue growth and margins are driven by contracts, consultant capacity and product licences. The IT "
        "sector is generally less cyclical than energy and shipping, but the dividend is rarely high, because "
        "companies prefer to reinvest in growth."),
}


def sektor_analyse_en(sektor, i_sektor, alle):
    """fs._sektor_analyse() på engelsk, fra de samme tallene (fs.sektor_fakta())."""
    f = fs.sektor_fakta(i_sektor, alle)
    if not f:
        return ""
    navn = SEKTOR_EN[sektor]
    n = len(i_sektor)
    if abs(f["diff"]) < 0.5:
        plass = f"roughly in line with the rest of the exchange, where the median is {pst(f['median_bors'])}"
    else:
        retning = "above" if f["diff"] > 0 else "below"
        plass = (f"{nf(abs(f['diff']), 1)} percentage points {retning} the median for Oslo Børs as a whole, "
                 f"{pst(f['median_bors'])}")
    spenn = ""
    if n > 1 and f["hoyest"] > 0 and f["lavest"] > 0:
        if f["hoyest"] / max(f["lavest"], 0.01) >= 3:
            spenn = (f" The spread is wide: from {pst(f['lavest'])} at the bottom to {pst(f['hoyest'])} at the top. "
                     "An average therefore says little about a single stock here, since the differences within the "
                     "sector are larger than the difference from the exchange as a whole.")
        else:
            spenn = (f" The spread is moderate, from {pst(f['lavest'])} to {pst(f['hoyest'])}, so the average is "
                     "fairly representative.")
    if n == 1:
        a1 = (f"exday.no follows one dividend-paying stock in {navn}: {navn_en(i_sektor[0])}. The dividend yield is "
              f"{pst(f['median_sektor'])}, {plass}. With a single company this is no sector statistic: the figure "
              "describes this stock, not an industry.")
    else:
        a1 = (f"exday.no follows {n} stocks in {navn}. The median yield among those that pay a dividend is "
              f"{pst(f['median_sektor'])}, {plass}.{spenn}")

    deler, kjente, ukjente, over = [], f["kjente"], f["ukjente"], f["over_100"]
    if kjente and n == 1:
        deler.append(f"The payout ratio is {pst(kjente[0], 0)} of earnings")
    elif len(kjente) == 1:
        deler.append(f"Only one of the stocks has a known payout ratio, and it is {pst(kjente[0], 0)}")
    elif kjente:
        deler.append(f"The median payout ratio among the {len(kjente)} stocks with a known figure is "
                     f"{pst(f['median_payout'], 0)}")
    if over and n > 1:
        hvem = "One of them pays out more than it earns" if over == 1 else f"Of them, {over} pay out more than they earn"
        deler.append(f"{hvem}, which can hold for a while, but not for good unless earnings recover")
    if ukjente:
        if not kjente:
            deler.append("We have no payout ratio for any of them, so it cannot be assessed here")
        else:
            deler.append(f"For {'one' if ukjente == 1 else ukjente} of the stocks we show no payout ratio, because "
                         "the company pays no dividend now, made a loss or has no earnings figure. A blank field "
                         "means unknown, not low")
    a2 = ". ".join(deler) + "." if deler else ""

    flere, en_gang, eldst = f["flere_ganger"], f["en_gang"], f["eldst"]
    ar = eldst.get("ar_med_utbytte") or 0
    if n == 1:
        a3 = f"The dividend is paid {'several times' if flere else 'once'} a year"
        a3 += f", and the company has paid a dividend in {ar} years." if ar else "."
    else:
        if en_gang == n:
            a3 = ("All of them pay once a year. If you build your cash flow on this sector alone, the whole "
                  "year's income arrives within a few weeks.")
        elif flere == n:
            a3 = ("All of them pay several times a year, which gives a steadier cash flow than the exchange "
                  "in general.")
        else:
            rytme = [f"{'one' if k == 1 else k} pay{'s' if k == 1 else ''} {naar}" for k, naar in
                     ((flere, "several times a year"), (en_gang, "once a year")) if k]
            a3 = f"Of the {n} stocks, {' and '.join(rytme)}. " if rytme else ""
            a3 += "The rest have no fixed rhythm or have not paid a dividend." if flere + en_gang < n else ""
            a3 = a3.strip()
        lange = len(f["lange"])
        if lange:
            a3 += (f" In all, {'one' if lange == 1 else lange} of the stocks {'has' if lange == 1 else 'have'} paid a "
                   f"dividend in ten years or more, and {navn_en(eldst)} has the longest history, with {ar} years.")
        else:
            a3 += (" None of them has ten years of dividends yet, so the sector has not been tested through a full "
                   "downturn in this form.")
    tekst = sektortekst_en(sektor)
    redaksjonell = f"  <h2>How dividends work in {_sektor_smaa(sektor)}</h2>\n{tekst}\n" if tekst else ""
    return f"""
  <div class="sektor-analyse les" id="{fs.SEKTOR_ANALYSE_ID}">
  <h2>{navn} as a dividend sector</h2>
  <p>{html.escape(a1)}</p>
  {f'<p>{html.escape(a2)}</p>' if a2 else ''}
  <p>{html.escape(a3)}</p>
{redaksjonell}  <h2>What drives the dividend in {navn}?</h2>
  <p>{html.escape(SEKTOR_DRIVER_EN[sektor])}</p>
  <h2>How to use the table</h2>
  <p>The stocks are sorted by dividend yield, highest first. Remember that the yield is the dividend divided by the
  price: it rises just as readily because the price falls as because the dividend grows. A stock that stands out
  sharply from the rest of {navn} is therefore a question worth looking into, not automatically a bargain. Open a
  company page to see the whole dividend history, the payout ratio and how many years in a row the company has
  paid.</p>
  </div>
"""


def _sektorartikkel_en(sektor):
    if sektor == "Finans" and har_fast_side_en(SPAREBANK_ARTIKKEL):
        return f'Read more: <a href="/en/{SPAREBANK_ARTIKKEL}/">why the dividends of the savings banks are steady</a>.'
    if sektor == "Shipping" and har_fast_side_en(SHIPPING_ARTIKKEL):
        return (f'Read more: <a href="/en/{SHIPPING_ARTIKKEL}/">why shipping dividends swing, and what to look at '
                'instead of P/E</a>.')
    return ""


# Ordene på en sektorside: de samme nøklene som fs.SEKTORSIDE_NB.
SEKTORSIDE_EN = {
    "tabell": lambda: TETT_EN,
    "h1": lambda s: f"{SEKTOR_EN[s]} dividend stocks on Oslo Børs",
    "sub": lambda s, n: (f"{n} {'stock' if n == 1 else 'stocks'} in {_sektor_smaa(s)} on Oslo Børs, sorted by "
                         "dividend yield."),
    "ruter": ("Stocks", "Average yield", "Highest yield"), "ruter_navn": "The sector in figures",
    "hopp": lambda s: f"Read what drives the dividend in {SEKTOR_EN[s]}",
    "tabellnavn": lambda s: f"{SEKTOR_EN[s]} stocks",
    "analyse": sektor_analyse_en,
    "pst": lambda x: pst(x, 1),
    "merke": _merke_en,
    "artikkel": _sektorartikkel_en,
    "cta": "",
    "oppdatert": sist_oppdatert_en,
}


def sektor_side_en(sektor, i_sektor, today, kurs=None, priser=None, alle=None):
    """Hele den engelske sektorsiden, bygget av fs.sektorside_innhold()."""
    today = datetime.date.fromisoformat(str(today)[:10])
    navn = SEKTOR_EN[sektor]
    smule, ld = _smule(sti_sektor_en(sektor))
    tittel = f"{navn} dividend stocks on Oslo Børs | exday.no"
    if len(tittel) > fs.TITTEL_MAKS:
        tittel = f"{navn} dividend stocks | exday.no"
    beskr = (f"Dividend per share, yield and ex-dividend dates for {_sektor_smaa(sektor)} companies "
             "on Oslo Børs, and how dividends work in the sector.")[:155]
    return _dokument(tittel, beskr, url_sektor_en(sektor), url_sektor_nb(sektor), ld,
                     fs.sektorside_innhold(sektor, i_sektor, alle or i_sektor, today, kurs, priser, smule,
                                           SEKTORSIDE_EN),
                     stil=fs.SEKTORSIDE_CSS, ekstra_skript=KURSTABELL)


# Ordene på /en/stocks/sectors/: de samme nøklene som fs.SEKTOROVERSIKT_NB.
SEKTOROVERSIKT_EN = {
    "sektor": TETT_EN["sektor"],
    "h1": "Explore by sector",
    "ingress": lambda n: (f"Norwegian dividend stocks on Oslo Børs in {n} sectors. Compare yields, find your "
                          "favourites and build a diversified portfolio."),
    "tips": ('<strong>Tip:</strong> Spreading your holdings across sectors reduces the risk in a dividend portfolio. '
             'With the <a href="/en/tools/sector-rebalancing/" style="text-decoration:underline;">sector rebalancing '
             'tool</a> you can set a target per sector and see how far your portfolio is from it.'),
    "antall": lambda n: f"{n} {'stock' if n == 1 else 'stocks'}",
    "snitt": lambda y: f"average {pst(y, 1)}",
    "topp": "Top",
    "om_tittel": "Sectors pay in different ways",
    "om": (
        "The banks and insurers in Financials usually pay once a year, after the annual accounts. Many shipping and "
        "energy companies pay every quarter and let the amount follow the results, so the dividend can change a lot "
        "from one quarter to the next. In Seafood and Materials the dividend follows the prices of salmon, aluminium "
        "and fertiliser.",
        "The average on each card covers the stocks that pay a dividend today. Stocks that are about to merge, be "
        "taken over or be wound up are left out of the average and the top, because the dividend behind the figure "
        "will not come again. Each sector page shows all the stocks sorted by dividend yield, upcoming ex-dividend "
        "dates where they are known, and what drives the dividend in that sector.",
    ),
    "oppdatert": sist_oppdatert_en,
}


def sektorer_side_en(sektorer, today):
    """/en/stocks/sectors/: /aksjer/sektor/ på engelsk, bygget av
    fs.sektoroversikt_innhold(). `sektorer` er {norsk sektornavn: [aksjer]}."""
    smule, ld = _smule([("Stocks", "/en/stocks/"), ("Sectors", SEKTORER_URL)])
    return _dokument(SEKTORER_TITTEL, SEKTORER_BESKR, SEKTORER_URL, "/aksjer/sektor/", ld,
                     fs.sektoroversikt_innhold(sektorer, smule, SEKTOROVERSIKT_EN),
                     stil=fs.SEKTOROVERSIKT_CSS)


def generer_sektorsider_en(aksjer, root_dir, today, kurs=None, priser=None):
    """Skriver /en/stocks/sectors/ og én side per sektor med oversatt tekst,
    og fjerner sider for sektorer som ikke lenger er med."""
    import shutil
    from collections import defaultdict
    sektorer = defaultdict(list)
    for a in aksjer:
        s = a.get("sektor")
        if s in SEKTOR_EN and fs.engelsk_sektorside(s):
            sektorer[s].append(a)
    ut = os.path.join(root_dir, "en", "stocks", "sectors")
    os.makedirs(ut, exist_ok=True)
    for sektor, i_sektor in sektorer.items():
        mappe = os.path.join(ut, sektor_slug_en(sektor))
        os.makedirs(mappe, exist_ok=True)
        with open(os.path.join(mappe, "index.html"), "w", encoding="utf-8") as f:
            f.write(sektor_side_en(sektor, i_sektor, today, kurs, priser, aksjer))
    with open(os.path.join(ut, "index.html"), "w", encoding="utf-8") as f:
        f.write(sektorer_side_en(sektorer, today))
    beholdes = {sektor_slug_en(s) for s in sektorer}
    for navn in os.listdir(ut):
        sti = os.path.join(ut, navn)
        if os.path.isdir(sti) and navn not in beholdes:
            shutil.rmtree(sti)
    return sorted(sektorer)


# ── Topplistene (trinn 4, 2026-12-12) ───────────────────────────────────────
#
# /en/stocks/{slug}/ for de fire topplistene. Utvalget er fs.toppliste_utvalg(),
# det samme som de norske listene bruker. Analyseteksten bygges her fra denne
# kjøringens tall, som den norske i fs._toppliste_analyse(); ingenting lagres.
# Slugene er små bokstaver og kan derfor ikke kollidere med en ticker.

def _vekst(a):
    return f'+{pst(a["utbytte_vekst_5ar"], 1)}/yr'


TOPPLISTER_EN = {
    "hoyest-utbytte": {
        "slug": "highest-yield", "smule": "Highest yield",
        "h1": "Highest dividend yield on Oslo Børs",
        "tittel": "Highest dividend yield stocks on Oslo Børs | exday.no",
        "beskr": ("The {n} Norwegian stocks with the highest dividend yield right now, "
                  "with dividend per share, ex-dividend dates and what a high yield means."),
        "sub": "Sorted by dividend yield, highest first.",
        "maal": None,
        "ruter": [("Average yield", lambda t: pst(sum(a["utbytte_yield"] for a in t) / len(t), 1)),
                  ("Highest yield", lambda t: pst(t[0]["utbytte_yield"], 2))],
    },
    "utbyttevekst": {
        "slug": "dividend-growth", "smule": "Dividend growth",
        "h1": "Best dividend growth on Oslo Børs",
        "tittel": "Norwegian stocks with the best dividend growth | exday.no",
        "beskr": ("The {n} Norwegian stocks whose dividend has grown fastest over five years, "
                  "measured as compound annual growth from whole years."),
        "sub": "Sorted by average annual dividend growth over five years (CAGR).",
        "maal": ("Growth 5 yrs", _vekst),
        "ruter": [("Average growth",
                   lambda t: f'+{pst(sum(a["utbytte_vekst_5ar"] for a in t) / len(t), 1)}/yr'),
                  ("Highest growth", lambda t: _vekst(t[0]))],
    },
    "konsistente-utbytteaksjer": {
        "slug": "consistent-dividends", "smule": "Consistent dividends",
        "h1": "Most consistent dividend stocks on Oslo Børs",
        "tittel": "Most consistent dividend stocks on Oslo Børs | exday.no",
        "beskr": ("The {n} Norwegian stocks that have paid a dividend the most years in a row. "
                  "One year without a dividend breaks the streak."),
        "sub": "Sorted by years in a row with a dividend, longest first. A year without a dividend breaks the streak.",
        "maal": ("Years in a row", lambda a: f"{fs._stabile_ar(a)} yrs"),
        "ruter": [("Average streak",
                   lambda t: f"{nf(sum(fs._stabile_ar(a) for a in t) / len(t), 0)} yrs"),
                  ("Longest streak", lambda t: f"{fs._stabile_ar(t[0])} yrs")],
    },
    "lavest-payout": {
        "slug": "lowest-payout", "smule": "Lowest payout",
        "h1": "Lowest payout ratio on Oslo Børs",
        "tittel": "Lowest payout ratio dividend stocks on Oslo Børs | exday.no",
        "beskr": ("The {n} Norwegian dividend stocks that pay out the smallest share of their "
                  "earnings, and why a low payout ratio leaves room for bad years."),
        "sub": "Sorted by payout ratio (the share of earnings paid as dividend), lowest first.",
        "maal": ("Payout", lambda a: pst(a["payout_ratio"], 0)),
        "ruter": [("Average payout", lambda t: pst(sum(a["payout_ratio"] for a in t) / len(t), 0)),
                  ("Lowest payout", lambda t: pst(t[0]["payout_ratio"], 0))],
    },
}


def url_toppliste_en(slug_nb):
    return f'/en/stocks/{TOPPLISTER_EN[slug_nb]["slug"]}/'


def _toppliste_tekst_en(slug, topp, alle):
    """(overskrift, avsnitt) for listen, regnet ut fra denne kjøringens tall."""
    import statistics
    y = [a.get("utbytte_yield") or 0 for a in alle if (a.get("utbytte_yield") or 0) > 0]
    median_bors = statistics.median(y) if y else 0
    n = len(topp)
    if slug == "hoyest-utbytte":
        ukjent = sum(1 for a in topp if not a.get("payout_ratio"))
        over100 = sum(1 for a in topp if (a.get("payout_ratio") or 0) > 100)
        lange = sum(1 for a in topp if (a.get("ar_med_utbytte") or 0) >= 10)
        if ukjent + over100:
            utbetaling = (f"Of the {n} stocks on this list, {over100} pay out more than they earn, and "
                          f"for {ukjent} we show no payout ratio, because the company made a loss, "
                          f"earned next to nothing or has no earnings figure. That leaves {ukjent + over100} of {n} where the payout ratio does "
                          f"not confirm that the dividend is covered.")
        else:
            utbetaling = (f"All {n} stocks on the list have a known payout ratio below 100%, which is "
                          f"unusual for a high-yield list.")
        return "What a high yield actually means", [
            f"The dividend yield is the dividend divided by the share price, so it rises when the "
            f"price falls just as it does when the dividend grows. A stock far above the median on "
            f"Oslo Børs ({pst(median_bors, 2)}) is first of all a question: what is the market "
            f"pricing in that you have not seen yet?",
            utbetaling,
            f"{lange} of them have paid a dividend for ten years or more. A short history is not a "
            f"warning in itself, but it means the company has not been seen through a downturn.",
            "Watch for one-off payments. A company that sells a business and pays out the proceeds "
            "shows a spectacular yield for twelve months, and then it is gone. The sign is a single "
            "year that stands far above the others in the dividend history.",
        ]
    if slug == "utbyttevekst":
        ty = [a.get("utbytte_yield") or 0 for a in topp if (a.get("utbytte_yield") or 0) > 0]
        median_liste = statistics.median(ty) if ty else 0
        return "How to read dividend growth", [
            "The figure is the compound annual growth rate (CAGR) of the dividend paid over five "
            "whole years. It measures how fast the payout has grown, not how much you get today, "
            "and not whether the growth can continue.",
            "The main trap is the starting point. A company that cut its dividend hard five years "
            "ago and has since recovered gets a large growth rate for getting back to where it was. "
            "Look at the whole dividend history, not only the percentage: a steady rise is very "
            "different from a V-shaped recovery.",
            f"High growth and a high yield rarely come together. A company that already pays out "
            f"most of its profit has little left to raise. The median yield on this list is "
            f"{pst(median_liste, 2)}, against {pst(median_bors, 2)} for the whole exchange.",
            "For a long-term portfolio the growth list often matters most. A stock yielding 3% "
            "today that raises its dividend by 10% a year will pass a stock yielding 7% that stands "
            "still. It only takes time.",
        ]
    if slug == "konsistente-utbytteaksjer":
        from collections import Counter
        storst, antall = Counter(a.get("sektor") or "" for a in topp).most_common(1)[0]
        under = sum(1 for a in topp if 0 < (a.get("utbytte_yield") or 0) < median_bors)
        return "Why consistency is worth measuring", [
            "This list counts how many years in a row the company has paid a dividend. One year "
            "without a dividend resets the streak, even for a company with a long history "
            "otherwise. It is the simplest test of whether a company protects its dividend in good "
            "years and bad, and for a dividend investor it often says more than today's yield.",
            "A company that has paid a dividend twenty years in a row has done it through the "
            "financial crisis, the oil price fall of 2014 to 2016 and the pandemic. That is why some "
            "well-known dividend names rank lower than you might expect: several held back the "
            "dividend in 2009 or 2020.",
            f"Note the concentration: {antall} of the {n} stocks here are in "
            f"{SEKTOR_EN.get(storst, storst).lower()}. Businesses with steady, predictable earnings "
            f"can carry a fixed dividend, while cyclical companies have to adjust. A portfolio built "
            f"from this list alone is poorly spread.",
            f"Consistency and a high yield are different things. {under} of the {n} stocks here "
            f"yield less than the exchange median of {pst(median_bors, 2)}.",
        ]
    return "What a low payout ratio tells you", [
        "The payout ratio is the dividend divided by earnings per share. A low ratio means the "
        "company keeps most of its profit and has room to hold the dividend even if earnings fall.",
        "A company that pays out 30% of its profit can see earnings halve and still pay the same. "
        "One that pays out 95% has no such buffer.",
        "The list only includes companies with a known payout ratio between 0 and 100%. Companies "
        "without an earnings figure are left out on purpose: a missing figure is unknown, not low.",
        f"The other side is that a low payout and a high yield rarely go together. Read the list "
        f"with today's yield: a stock with a low payout ratio and a yield near the exchange median "
        f"of {pst(median_bors, 2)} is usually a sounder starting point than the top of the "
        f"high-yield list.",
    ]


def toppliste_side_en(slug, aksjer, today, kurs=None, priser=None):
    """Hele den engelske topplisten som HTML, eller None når listen er tom."""
    today = datetime.date.fromisoformat(str(today)[:10])
    cfg = TOPPLISTER_EN[slug]
    topp = fs.toppliste_utvalg(aksjer, slug)
    if not topp:
        return None
    n = len(topp)
    ruter = fs.tallruter_html([("Companies", str(n))] + [(e, f(topp)) for e, f in cfg["ruter"]],
                              "The list in figures")
    overskrift, avsnitt = _toppliste_tekst_en(slug, topp, aksjer)
    tekst = "\n  ".join(f"<p>{html.escape(t)}</p>" for t in avsnitt)
    if slug == "hoyest-utbytte" and har_fast_side_en(YIELD_ARTIKKEL):
        tekst += (f'\n  <p>Why sites show different yields for the same stock, and how exday.no '
                  f'calculates it: <a href="/en/{YIELD_ARTIKKEL}/">what is dividend yield?</a></p>')
    andre = "".join(f'<li><a href="{url_toppliste_en(s)}">{html.escape(c["smule"])}</a></li>'
                    for s, c in TOPPLISTER_EN.items() if s != slug)
    smule, ld = _smule([("Stocks", "/en/stocks/"), (cfg["smule"], url_toppliste_en(slug))])
    liste_ld = {"@type": "ItemList", "name": cfg["h1"], "numberOfItems": n,
                "itemListElement": [
                    {"@type": "ListItem", "position": i,
                     "url": "https://exday.no" + (url_en(a["ticker"]) if fs.har_engelsk_side(a)
                                                   else url_nb(a["ticker"])),
                     "name": kort_navn(a)}
                    for i, a in enumerate(topp, 1)]}
    innhold = f"""  {smule}
  <h1 class="side-h1">{html.escape(cfg["h1"])}</h1>
  <p class="sub">{html.escape(cfg["sub"])}</p>
  {ruter}
  <div class="les liste-tekst"><h2>{html.escape(overskrift)}</h2>
  {tekst}
  </div>
{tabell_en(topp, today, cfg["h1"], kurs, priser, maal=cfg["maal"], rang=True)}
  {TETT_EN["kilde"]}
  <div class="les"><h2>Other lists</h2><ul class="en-andre">{andre}</ul></div>"""
    return _dokument(cfg["tittel"], cfg["beskr"].format(n=n)[:155], url_toppliste_en(slug),
                     f"/aksjer/{slug}/", ld, innhold, ekstra_ld=[liste_ld], bred=True,
                     ekstra_skript=KURSTABELL)


def generer_topplister_en(aksjer, root_dir, today, kurs=None, priser=None):
    """Skriver de fire topplistene under /en/stocks/. Gir slugene som ble skrevet."""
    import shutil
    skrevet = []
    for slug, cfg in TOPPLISTER_EN.items():
        mappe = os.path.join(root_dir, "en", "stocks", cfg["slug"])
        side = toppliste_side_en(slug, aksjer, today, kurs, priser)
        if side is None:
            if os.path.isdir(mappe):
                shutil.rmtree(mappe)
            continue
        os.makedirs(mappe, exist_ok=True)
        with open(os.path.join(mappe, "index.html"), "w", encoding="utf-8") as f:
            f.write(side)
        skrevet.append(cfg["slug"])
    return skrevet


# ── Rapportkalenderen (trinn 4, 2026-12-12) ─────────────────────────────────
#
# /en/report-calendar/: de samme datoene som /rapportkalender/
# (fs.rapport_kommende()), som ferdig HTML. Teksten bygges her fra kjøringens
# tall. Oppsummeringene av rapportene er på norsk og lenkes fra siden (trinn 5).

RAPPORTKALENDER_URL = fs.RAPPORTKALENDER_EN
RAPPORTKALENDER_NB = "/rapportkalender/"


def _maaneder_og(navn):
    return navn[0] if len(navn) == 1 else ", ".join(navn[:-1]) + " and " + navn[-1]


def rapport_faq_en():
    """(spørsmål, svar), brukt både synlig og i FAQPage, ordrett likt."""
    return [
        ("What is a report calendar?",
         "A report calendar shows when the companies on Oslo Børs publish their quarterly and "
         "annual results. The dates come from the companies' own financial calendars, which "
         "they announce to the exchange in advance."),
        ("When do companies on Oslo Børs report?",
         "The reporting season is short and busy. Fourth-quarter and annual results come in "
         "February, the first quarter in April and May, the second quarter in July and August, "
         "and the third quarter in October and November. Outside these periods there are very "
         "few reports."),
        ("Why does the report date matter for dividends?",
         "Because the dividend is usually announced in the same release as the results. The "
         "amount, the ex-dividend date and the payment date become known there. The report date "
         "tells you when the next dividend is likely to be decided, while the ex-dividend date "
         "only confirms something already approved."),
        ("Are the dates confirmed?",
         "The dates are taken from the companies' announced financial calendars and are the "
         "same as those reported to Oslo Børs. Companies can still move a date, and sometimes "
         "do. If the date matters to you, check it on the company's investor page."),
        ("Does a weak quarterly report mean the dividend will be cut?",
         "Not necessarily. Many Norwegian companies pay a dividend through weak years, and a "
         "single quarter says little on its own. What matters is whether the company pays out "
         "more than it earns over time, and what it says about its dividend policy."),
        ("How often is the report calendar updated?",
         "The page is rebuilt every time the data is updated, several times each trading day. "
         "New report dates appear as soon as the company has announced them."),
    ]


def _rapport_tekst_en(kommende, per_maaned, aksjer):
    ant = len(kommende)
    selskaper = len({h["ticker"] for h in kommende})
    tickere = {h["ticker"] for h in kommende}
    plass = _markedsplass_en([a for a in aksjer if a.get("ticker") in tickere])
    travleste = max(per_maaned, key=lambda k: len(per_maaned[k]))
    topp_to = sorted(per_maaned.items(), key=lambda kv: len(kv[1]), reverse=True)[:2]
    i_topp_to = sum(len(v) for _, v in topp_to)
    navn = [MND_LANG_EN[m - 1] for _, m in sorted(k for k, _ in topp_to)]
    from collections import Counter
    sekt = Counter((h["_aksje"].get("sektor") or "") for h in per_maaned[travleste])
    sekt.pop("", None)
    sektor = ""
    if sekt:
        s_navn, s_ant = sekt.most_common(1)[0]
        if s_ant >= 3 and s_navn in SEKTOR_EN:
            sektor = f" The largest group that month is {SEKTOR_EN[s_navn].lower()}, with {s_ant} reports."
    if len(per_maaned) > 1:
        spredning = (f"{i_topp_to} of them ({round(i_topp_to / ant * 100)}%) fall in "
                     f"{_maaneder_og(navn)}, and {MND_LANG_EN[travleste[1] - 1]} alone has "
                     f"{len(per_maaned[travleste])}.")
    else:
        spredning = f"All of them fall in {MND_LANG_EN[travleste[1] - 1]}."
    med_ex = sum(1 for a in aksjer if a.get("ex_dato"))
    med_utbytte = sum(1 for a in aksjer if (a.get("utbytte_yield") or 0) > 0)
    return [
        ("The reporting season right now", [
            f"We know {ant} report dates for {selskaper} companies on {plass}. {spredning}{sektor} "
            f"The reporting season on Oslo Børs is short and busy: the exchange goes from almost no "
            f"releases to over a hundred within a few weeks, and then quiet again."]),
        ("Why the report date matters more than the ex-dividend date", [
            "A company rarely announces its dividend on its own. The amount, the ex-dividend date "
            "and the payment date usually come in the same release as the quarterly or annual "
            "results. That makes the report date the one that tells you something about the "
            "future, while the ex-dividend date only confirms what has already been decided.",
            f"The coverage shows it: {med_utbytte} companies we follow pay a dividend, but only "
            f"{med_ex} have a confirmed ex-dividend date right now. The rest are waiting for the "
            f"report below. To know when the next dividend is likely to be announced, follow this "
            f"page rather than the dividend calendar."]),
        ("What to look for", [
            "For a dividend investor, three things in a quarterly report decide whether the "
            "dividend holds: cash flow from operations, debt, and what the company itself says "
            "about its dividend policy. Falling earnings are not a warning in themselves, since "
            "many Norwegian companies pay through weak years. But a company that pays out more "
            "than it earns over time has to borrow or cut. The payout ratio is the quickest "
            "measure of how close a company is to that line."]),
    ]


def nylig_framlagt_en(aksjer, alle, maks=8):
    """«Recently published»: de nyeste rapportene med engelsk oppsummering, og
    én lenke til hvert selskap som har en. Samme oppbygging som
    fs.lag_nylig_framlagt() (22.12.2026: 135 engelske rapportsider hadde bare
    én lenke inn, fra aksjesiden)."""
    import kvartalsrapport as kr
    rader = [(r.get("dato") or "", a, r) for a in aksjer if fs.har_engelsk_side(a)
             for r, _ in rapporter_en(a["ticker"], alle)]
    if not rader:
        return ""
    rader.sort(key=lambda x: x[0], reverse=True)

    def _lenke(a, r):
        p = r.get("periode") or ""
        return (f'<a href="{url_rapporter_en(a["ticker"])}#{html.escape(kr.anker(p))}">'
                f'{html.escape(kort_navn(a))}: {html.escape(periode_kort_en(p))}</a>')

    li = "".join(f'<li><span class="dag">{dato(d) if d else ""}</span> {_lenke(a, r)}</li>'
                 for d, a, r in rader[:maks])
    nyeste = {}
    for _, a, r in rader:
        nyeste.setdefault(a["ticker"], (a, r))
    alle_html = ""
    if len(nyeste) > maks:
        alle_li = "".join(f"<li>{_lenke(a, r)}</li>"
                          for a, r in sorted(nyeste.values(), key=lambda x: kort_navn(x[0]).casefold()))
        alle_html = (f'<details class="alle-rapporter"><summary>All {len(nyeste)} companies with a '
                     f'report summary</summary><ul class="alle-liste">{alle_li}</ul></details>')
    return ('<section id="recently-published"><h2>Recently published, with a summary</h2>'
            "<p>The results, the key figures and the dividend from each report, written from the "
            f'company\'s own stock exchange notice.</p><ul class="nylig">{li}</ul>{alle_html}</section>')


def rapportkalender_side_en(aksjer, today, alle=None):
    """Hele /en/report-calendar/ som HTML, eller None uten kommende datoer."""
    today = datetime.date.fromisoformat(str(today)[:10])
    kommende, per_maaned = fs.rapport_kommende(aksjer, today)
    if not kommende:
        return None
    seksjoner = []
    for (y, m), hs in sorted(per_maaned.items()):
        rader = []
        for h in hs:
            a = h["_aksje"]
            href, hl, merke = _aksjelenke_en(a["ticker"], a)
            y_ = a.get("utbytte_yield") or 0
            s = a.get("sektor") or ""
            sektor = (f'<td class="tett-sektor"><a href="{url_sektor_en(s)}">{SEKTOR_EN[s]}</a></td>'
                      if s in SEKTOR_EN and fs.engelsk_sektorside(s)
                      else f'<td>{SEKTOR_EN.get(s, "—")}</td>')
            ex = a.get("ex_dato") or ""
            rader.append(
                f'<tr><td><a href="{href}"{hl}><span class="tett-ticker">{a["ticker"]}</span>'
                f'<span class="tett-navn">{html.escape(kort_navn(a))}{merke}</span></a></td>'
                f'<td>{_kort_dato_en(datetime.date.fromisoformat(h["dato"]))}</td>'
                f'<td class="tall tett-yield">{pst(y_) if y_ > 0 else "—"}</td>'
                f'<td>{dato(ex) if ex >= today.isoformat() else "—"}</td>{sektor}</tr>')
        mnd = f"{MND_LANG_EN[m - 1]} {y}"
        seksjoner.append(
            f'<section id="month-{y}-{m:02d}"><h2>{mnd} <span class="note">'
            f'{len(hs)} {"report" if len(hs) == 1 else "reports"}</span></h2>'
            f'<div class="tabell-ramme tett-ramme"><table class="tett-tabell tabell-fast tett-stablet" '
            f'aria-label="Reports in {mnd}"><thead><tr><th scope="col">Stock</th>'
            f'<th scope="col" class="k-dato">Report</th><th scope="col" class="tall k-yield">Yield</th>'
            f'<th scope="col" class="k-ex">Ex-dividend</th><th scope="col" class="k-sektor">Sector</th>'
            f'</tr></thead><tbody>{"".join(rader)}</tbody></table></div></section>')
    tekst = "".join(
        f'<h2>{html.escape(o)}</h2>' + "".join(f"<p>{html.escape(t)}</p>" for t in avsnitt)
        for o, avsnitt in _rapport_tekst_en(kommende, per_maaned, aksjer))
    faq = rapport_faq_en()
    faq_html = "".join(f"<details><summary>{html.escape(q)}</summary><p>{html.escape(sv)}</p></details>"
                       for q, sv in faq)
    faq_ld = {"@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": sv}}
        for q, sv in faq]}
    selskaper = len({h["ticker"] for h in kommende})
    ruter = fs.tallruter_html([("Upcoming reports", str(len(kommende))),
                               ("Companies", str(selskaper)),
                               ("Months", str(len(per_maaned)))], "The report calendar in figures")
    hopp = "".join(f'<a href="#month-{y}-{m:02d}">{MND_EN[m - 1]} {y}</a>' for y, m in sorted(per_maaned))
    smule, ld = _smule([("Report calendar", RAPPORTKALENDER_URL)])
    innhold = f"""  {smule}
  <h1 class="side-h1">Oslo Børs report calendar {today.year}</h1>
  <p class="ingress les">When do the companies publish their results? Every known report date for
  the Norwegian dividend stocks we follow, month by month, with the dividend yield and ex-dividend
  date alongside. Updated every trading day.</p>
  {ruter}
  <nav class="en-hopp" aria-label="Jump to month">{hopp}</nav>
  <div class="les liste-tekst">{tekst}</div>
  {"".join(seksjoner)}
  <p class="note les">The yield is the annual dividend measured against today's share price. A dash
  under Ex-dividend means no upcoming ex-dividend date is announced. Announced dividends are in the <a href="{KALENDER_URL}">dividend calendar</a>.</p>
  {nylig_framlagt_en(aksjer, alle or {})}
  <div class="les en-faq"><h2>Frequently asked questions</h2>{faq_html}</div>"""
    tittel = f"Oslo Børs report calendar {today.year}: quarterly results | exday.no"
    if len(tittel) > fs.TITTEL_MAKS:
        tittel = f"Oslo Børs report calendar {today.year} | exday.no"
    beskr = ("When the companies on Oslo Børs publish their quarterly results, month by month, "
             "with dividend yield and ex-dividend dates for each stock.")
    return _dokument(tittel, beskr, RAPPORTKALENDER_URL, RAPPORTKALENDER_NB, ld, innhold,
                     ekstra_ld=[faq_ld])


def generer_rapportkalender_en(aksjer, root_dir, today):
    import shutil
    mappe = os.path.join(root_dir, "en", "report-calendar")
    import kvartalsrapport as kr
    side = rapportkalender_side_en(aksjer, today, kr.les_rapporter(root_dir))
    if side is None:
        if os.path.isdir(mappe):
            shutil.rmtree(mappe)
        return False
    os.makedirs(mappe, exist_ok=True)
    with open(os.path.join(mappe, "index.html"), "w", encoding="utf-8") as f:
        f.write(side)
    return True


# ── Forsiden (trinn 7a, 2026-12-12) ─────────────────────────────────────────
#
# /en/: tallene og de to listene fra den norske forsiden (fs.forside_tall(),
# fs.forside_grupper()), og lenker til de engelske sidene. Teksten skrives her
# på engelsk; den har ingen tall som lagres.

FORSIDE_URL = "/en/"
FORSIDE_TITTEL = "Norwegian dividend stocks: yield and ex-dates | exday.no"
FORSIDE_BESKR = ("Free overview of dividend stocks on Oslo Børs: yield, dividend per share, "
                 "ex-dividend dates and payment history, with tax notes for investors abroad.")


# ── Forsiden (trinn 7a 12.12, samme oppsett som den norske 13.12.2026) ─────
#
# Samme seksjoner i samme rekkefølge og med samme klasser som index.html:
# toppen med søk, tre tall og OSEBX, de to listene, «This week» og sektorene.
# Stilene leses fra den norske forsidens egen <style>, så de to ikke kan gli
# fra hverandre. Delene etter «This week» er den norske HTML-en med engelsk
# tekst (_forside_tekst_en(), 26.12.2026).

def _forside_stil(root_dir):
    """Den første <style>-blokken i den norske forsiden, eller ""."""
    try:
        with open(os.path.join(root_dir, "index.html"), encoding="utf-8") as f:
            tekst = f.read()
    except OSError:
        return ""
    m = re.search(r"<style>.*?</style>", tekst, re.S)
    return "\n  " + m.group(0) if m else ""


def _osebx_en(osebx, hentet=None):
    siste = fs.osebx_siste(osebx)
    if not siste:
        return ""
    dag, naa, p = siste
    t = fs.osebx_hentet_underveis(dag, hentet)
    naar = (f"Fetched {dato(dag.isoformat())}, {t:%H:%M} Oslo time" if t
            else f"Close {dato(dag.isoformat())}")
    retning = "opp" if p > 0 else ("ned" if p < 0 else "flat")
    fortegn = "+" if p > 0 else ("−" if p < 0 else "")
    return (f'<p class="topp-marked"><span>OSEBX <b>{naa:,.2f}</b> '
            f'<span class="topp-{retning}">{fortegn}{abs(p):.2f}%</span></span>'
            f'<span>{naar}</span></p>')


def sokerader_en(aksjer):
    """Radene i søket: som fs.sokerader(), med engelsk sektor og lenken til
    den engelske siden, eller den norske der den engelske ikke finnes."""
    return [[a["ticker"], kort_navn(a), SEKTOR_EN.get(a.get("sektor"), ""),
             round(a.get("utbytte_yield") or 0, 2),
             url_en(a["ticker"]) if fs.har_engelsk_side(a) else url_nb(a["ticker"])]
            for a in sorted(aksjer, key=lambda a: -(a.get("markedsverdi_mrd") or 0))
            if fs._TICKER_RE.match(a.get("ticker") or "")]


def _topp_en(aksjer, today, osebx):
    t = fs.forside_tall(aksjer, today)
    median = pst(t["median_yield"], 1) if t["median_yield"] is not None else "—"
    tall = ('  <dl class="topp-tall">\n'
            f'    <div><dt>Stocks</dt><dd>{t["aksjer"]}<small>{_markedsplass_en(aksjer)}</small></dd></div>\n'
            f'    <div><dt>Median yield</dt><dd>{median}<small>{t["betalere"]} pay a dividend</small></dd></div>\n'
            f'    <div><dt>Ex-dates</dt><dd>{t["ex_dager"]}<small>announced, next {fs.FORSIDE_EX_DAGER} days</small></dd></div>\n'
            '  </dl>')
    data = json.dumps(sokerader_en(aksjer), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    marked = _osebx_en(osebx)
    return (tall + ("\n  " + marked if marked else "")
            + f'\n  <script type="application/json" id="sok-data">{data}</script>')


def _gruppe_en(tittel, aksjer, today, kurs, priser):
    n = fs.FORSIDE_LISTE_SYNLIG
    deler = ['    <div class="forside-gruppe">',
             f'      <h3 class="forside-gruppe-tittel">{tittel}</h3>',
             tabell_en(aksjer[:n], today, tittel, kurs, priser)]
    if len(aksjer) > n:
        flere = TALLORD_EN.get(len(aksjer) - n, str(len(aksjer) - n))
        deler += [f'      <details class="forside-flere"><summary>Show {flere} more</summary>',
                  tabell_en(aksjer[n:], today, f"{tittel}, the rest", kurs, priser), "      </details>"]
    deler.append("    </div>")
    return "\n".join(deler)


def _liste_en(aksjer, today, kurs, priser):
    g = fs.forside_grupper(aksjer)
    grupper = []
    if g["storst"]:
        grupper.append(_gruppe_en("Largest companies", g["storst"], today, kurs, priser))
    if g["hoyest"]:
        grupper.append(_gruppe_en("Highest yield among the rest", g["hoyest"], today, kurs, priser))
    if not grupper:
        return ""
    hentet = hentet_dato(fs.DATA_SIST_OPPDATERT)
    gronn = "text-green-700 dark:text-green-400 hover:underline font-medium"
    return "\n".join([
        '  <section class="forside-liste side-bred py-8 sm:py-10" aria-labelledby="liste-tittel">',
        '    <h2 id="liste-tittel" class="text-xl sm:text-2xl font-bold text-gray-900 dark:text-gray-100 mb-2">Dividend stocks on Oslo Børs</h2>',
        '    <p class="text-sm text-gray-500 dark:text-gray-400 mb-4 les">The largest companies that pay a dividend, '
        "and those with the highest yield among the rest. The yield is the annual dividend measured against "
        "today's price, «Today» is the change from the previous close, and the line shows the price over the "
        "past year. Stocks on their way off the exchange or with a paused dividend are left out.</p>",
        '    <div class="forside-grupper">', *grupper, "    </div>",
        f'    <p class="forside-liste-kilde">{("Figures fetched " + hentet + ". ") if hentet else ""}'
        '<span data-kurstid></span>How we choose and calculate: <a href="/en/method/">Method and data sources</a>.</p>',
        f'    <p class="forside-liste-videre text-sm"><a href="/en/stocks/" class="{gronn}">All stocks</a>'
        f'<a href="{url_toppliste_en("hoyest-utbytte")}" class="{gronn}">Highest yield</a>'
        f'<a href="{KALENDER_URL}" class="{gronn}">Dividend calendar</a></p>',
        "  </section>"])


def _finn(aksjer, ticker, navn=""):
    return next((x for x in aksjer if x.get("ticker") == ticker), {"ticker": ticker, "navn": navn or ticker})


def _uka_en(aksjer, today):
    h = fs.uka_hendelser(aksjer, today)
    gronn = "text-green-700 dark:text-green-400 hover:underline"

    def kort(tittel, forklaring, rader, linje, tom, mer):
        deler = ['      <div class="rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-5">',
                 f'        <h3 class="font-semibold text-gray-900 dark:text-gray-100 mb-1">{tittel}</h3>',
                 f'        <p class="text-xs text-gray-500 dark:text-gray-400 mb-3">{forklaring}</p>']
        if rader:
            deler.append('        <ul class="space-y-2 text-sm">')
            for r in rader[:fs.UKA_MAKS_RADER]:
                href, sprak, navn = _lenke_aksje(_finn(aksjer, r["ticker"], r["navn"]))
                deler.append(f'          <li><a href="{href}"{sprak} class="font-semibold text-gray-900 dark:text-gray-100 hover:underline">{r["ticker"]}</a> '
                             f'<span class="text-gray-700 dark:text-gray-300">{navn}</span><br>'
                             f'<span class="text-xs text-gray-500 dark:text-gray-400">{linje(r)}</span></li>')
            deler.append("        </ul>")
            if len(rader) > fs.UKA_MAKS_RADER:
                deler.append(f'        <p class="text-xs mt-3"><a href="{mer}" class="{gronn}">See all {len(rader)}</a></p>')
        else:
            deler.append(f'        <p class="text-sm text-gray-600 dark:text-gray-400">{tom}</p>')
        deler.append("      </div>")
        return "\n".join(deler)

    def kr(b):
        return f" · NOK {nf(b)}" if b else ""

    def ex_linje(r):
        t = f"Ex {dato(str(r['dato']))} · buy by {dato(str(r['kjop_senest']))}{kr(r['belop'])}"
        return t + (" · proposed, not approved" if r.get("forslag") else "")

    def tom(nokkel, flertall, entall):
        n = h["neste"].get(nokkel)
        if not n:
            return f"No {flertall} in the next seven days."
        href, sprak, navn = _lenke_aksje(_finn(aksjer, n["ticker"], n["navn"]))
        return (f"No {flertall} in the next seven days. The next {entall} is on {dato(str(n['dato']))}, for "
                f'<a href="{href}"{sprak} class="{gronn}">{navn}</a>.')

    kortene = [
        kort("Ex-dividend", "Own the shares at the close on the last day to buy, and you get the dividend.",
             h["ex"], ex_linje, tom("ex", "ex-dividend dates", "ex-dividend date"), KALENDER_URL),
        kort("Payment", "The dividend reaches the account on this day.",
             h["utbetaling"], lambda r: f"{dato(str(r['dato']))}{kr(r['belop'])}",
             "No known payments in the next seven days.", KALENDER_URL),
        kort("Quarterly report", "Dividends are usually announced with the report.",
             h["rapport"], lambda r: dato(str(r["dato"])), tom("rapport", "reports", "report"),
             RAPPORTKALENDER_URL),
    ]
    return "\n".join([
        '  <section class="side-bred py-8 sm:py-10" aria-labelledby="uka-tittel">',
        '    <div class="flex items-center justify-between mb-2">',
        '      <h2 id="uka-tittel" class="text-xl sm:text-2xl font-bold text-gray-900 dark:text-gray-100">This week on Oslo Børs</h2>',
        '      <a href="/en/this-week/" class="inline-flex items-center min-h-11 text-sm hover:underline font-medium text-green-700 dark:text-green-400">The whole week →</a>',
        "    </div>",
        f'    <p class="text-sm text-gray-500 dark:text-gray-400 mb-6">The next seven days from {dato(today.isoformat())}.'
        + (f" The figures were fetched on {hentet_dato(fs.DATA_SIST_OPPDATERT)}." if fs.DATA_SIST_OPPDATERT else "") + '</p>',
        '    <div class="grid gap-4 sm:grid-cols-3">', *kortene, "    </div>", "  </section>"])


_IKONFLATE = ("background:var(--ib);color:var(--ib-c);align-self:flex-start;flex-shrink:0;width:2.25rem;"
              "height:2.25rem;min-width:2.25rem;border-radius:0.5rem;display:flex;align-items:center;"
              "justify-content:center;")


def _forside_artikler_en():
    """De nyeste engelske artiklene som kort, som «Siste artikler» på den norske forsiden."""
    return fs.lag_artikkel_kort([
        {"slug": f"/en/{slug}/", "tittel": cfg["artikkel"], "ingress": cfg["beskr"], "meta": dato(pub), "tags": []}
        for slug, cfg, pub in artikler_en()[:fs.FORSIDE_ARTIKLER]])


def _forside_tekst_en(aksjer, today):
    """Sektorene, verktøyene, artiklene, forklaringen og FAQ: den norske forsidens
    egen HTML med engelsk tekst, gjennom porten i oversett.py."""
    import oversett
    tekst = ((oversett.tekster().get("side") or {}).get("forside") or {}).get("tekst") or ""
    tekst = _fyll_markorer(tekst, fs.antall_verdier(aksjer))
    return (tekst.replace("<!--ARTIKLER-->", "\n" + _forside_artikler_en() + "\n")
            .replace("<!--AAR-->", f" {kalenderaar_en(today)}"))


def _sektorkort_en(aksjer, lenke=True):
    per = {}
    for a in aksjer:
        if a.get("sektor"):
            per.setdefault(a["sektor"], []).append(a)
    sektorer = sorted((s for s in per if fs.engelsk_sektorside(s) and SEKTOR_EN.get(s)),
                      key=lambda s: -len(per[s]))
    kort = []
    for s in sektorer:
        snitt = fs.sektor_snitt_yield(per[s])
        under = f"{len(per[s])} stocks" + (f" · average yield {pst(snitt, 1)}" if snitt else "")
        kort.append(
            f'      <a href="{url_sektor_en(s)}" class="sektor-kort bg-white dark:bg-gray-900 rounded-xl p-4 border '
            'border-gray-200 dark:border-gray-800 flex flex-col gap-2 no-underline" style="min-width:0;">\n'
            f'        <div style="{_IKONFLATE}">{fs._sektor_ikon(s, klasse="w-5 h-5")}</div>\n'
            '        <div>\n'
            f'          <div class="font-semibold text-sm text-gray-900 dark:text-gray-100" style="hyphens:auto;overflow-wrap:break-word;">{SEKTOR_EN[s]}</div>\n'
            f'          <div class="text-xs text-gray-500 dark:text-gray-400">{under}</div>\n'
            '        </div>\n'
            '      </a>')
    if not kort:
        return ""
    return "\n".join([
        '  <section class="side-bred py-8 sm:py-10">',
        '    <div class="flex items-center justify-between mb-6">',
        '      <h2 class="text-xl sm:text-2xl font-bold text-gray-900 dark:text-gray-100">Explore by sector</h2>',
        *(['      <a href="/en/explore/" class="inline-flex items-center min-h-11 text-sm text-green-700 dark:text-green-400 hover:underline">'
           "Lists and calendars</a>"] if lenke else []),
        "    </div>",
        '    <div class="grid grid-cols-2 sm:grid-cols-4 gap-3">', *kort, "    </div>", "  </section>"])


_SOK_SKJEMA = """      <form class="topp-sok" role="search" action="/en/stocks/">
        <label for="sok-felt" class="sr-only">Search for a stock or ticker</label>
        <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7" fill="none" stroke="currentColor" stroke-width="2"/><path d="M20 20l-3.5-3.5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>
        <input id="sok-felt" type="search" autocomplete="off" spellcheck="false" placeholder="Search for a stock or ticker" role="combobox" aria-autocomplete="list" aria-controls="sok-treff" aria-expanded="false">
        <ul id="sok-treff" class="topp-treff" role="listbox" aria-label="Results" hidden></ul>
      </form>"""


def forside_side_en(aksjer, today, root_dir=ROT, osebx=None):
    today = datetime.date.fromisoformat(str(today)[:10])
    kurs, priser = fs.tett_kursdata(fs.forside_utvalg(aksjer), root_dir)
    _, ld = _smule([("English", FORSIDE_URL)])
    tekst = _forside_tekst_en(aksjer, today)
    innhold = f"""  <section class="forside-topp border-b border-gray-100 dark:border-gray-900 bg-white dark:bg-gray-950">
    <div class="side-bred py-8 sm:py-10">
      <h1 class="side-h1 text-gray-900 dark:text-gray-100 mb-3">
        Norwegian dividend stocks: yield, ex-dates and history
      </h1>
      <p class="topp-ingress text-gray-600 dark:text-gray-400 leading-relaxed text-sm sm:text-base les">
        See which stocks on Oslo Børs pay a dividend, the last day you can buy, and what the
        companies have actually paid. Free, with no login.
      </p>
{_SOK_SKJEMA}
{_topp_en(aksjer, today, osebx)}
    </div>
  </section>

{_liste_en(aksjer, today, kurs, priser)}

{_uka_en(aksjer, today)}

{tekst}"""
    return _dokument(FORSIDE_TITTEL, FORSIDE_BESKR, FORSIDE_URL, "/", ld, innhold,
                     ekstra_head=_forside_stil(root_dir), ramme=False, ekstra_ld=_faq_ld(tekst),
                     ekstra_skript='\n<script src="/assets/forside-sok.js" defer></script>' + KURSTABELL)


def generer_forside_en(aksjer, root_dir, today):
    osebx = None
    try:
        with open(os.path.join(root_dir, "data", "aksjer.json"), encoding="utf-8") as f:
            osebx = (json.load(f) or {}).get("osebx_historikk")
    except (OSError, ValueError, AttributeError):
        pass
    os.makedirs(os.path.join(root_dir, "en"), exist_ok=True)
    with open(os.path.join(root_dir, "en", "index.html"), "w", encoding="utf-8") as f:
        f.write(forside_side_en(aksjer, today, root_dir, osebx))


# ── Faste sider (trinn 2, 2026-12-12) ──────────────────────────────────────
#
# Om, metode, personvern, vilkår og FAQ på engelsk. Teksten er håndskrevet og
# lagres som HTML i data/tekster_en.json under «side», gjennom porten i
# oversett.py, med kontrollsum mot den norske siden (norsk_side_kilde()). En
# utdatert oversettelse vises fortsatt, siden siden ellers ville forsvinne, men
# oversett.py --ko setter den først i køen. Tellemarkørene (<!--N:aksjer-->)
# fylles her, siden oppdater_antall_i_sider() går før denne genereringen.

VERKTOY_URL = "/en/tools/"
ARTIKLER_URL = "/en/articles/"
VERKTOY_NB = "/verktoy/"

# Stilen fra /utbyttekalkulator/: regnebokser, verktøylenken og tabeller som
# ruller sidelengs på mobil.
_REGNE_STIL = """
  <style>
    .prose table { width: 100%; border-collapse: collapse; margin: 1.5rem 0; font-size: 0.9rem; display: block; overflow-x: auto; -webkit-overflow-scrolling: touch; }
    .prose th { text-align: left; padding: 0.6rem 0.9rem; background: #f3f4f6; font-weight: 600; border: 1px solid #e5e7eb; }
    .dark .prose th { background: #1f2937; border-color: #374151; }
    .prose td { padding: 0.6rem 0.9rem; border: 1px solid #e5e7eb; }
    .dark .prose td { border-color: #374151; }
    .regne { border-left: 4px solid #2f7352; background: #f3f7f5; padding: 1rem 1.25rem; border-radius: 0 0.5rem 0.5rem 0; margin: 1.5rem 0; font-size: 0.95rem; line-height: 1.7; }
    .dark .regne { background: #0f251b; border-color: #6fa98a; }
    .tool-cta { display: flex; align-items: center; gap: 1rem; background: #f3f7f5; border: 1px solid #c6dccf; border-radius: 0.75rem; padding: 1rem 1.25rem; margin: 1.75rem 0; text-decoration: none; color: inherit; }
    .tool-cta:hover { border-color: #3f8a63; }
    .dark .tool-cta { background: rgba(27,63,47,0.2); border-color: #214d39; }
    .tool-cta-icon { width: 2.5rem; height: 2.5rem; background: #3f8a63; border-radius: 0.5rem; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
  </style>"""

FASTE_SIDER = {
    "about": {"nb": "/om/", "smule": "About",
              "tittel": "About exday.no: Norwegian dividend stocks | exday.no",
              "beskr": "Who runs exday.no, where the dividend figures come from and how the site is checked."},
    "method": {"nb": "/metode/", "smule": "Method and data sources",
               "tittel": "Method and data sources | exday.no",
               "beskr": "How exday.no chooses the dividend yield, which sources each figure comes from, "
                        "when the data is updated and how it is checked."},
    "privacy": {"nb": "/personvern/", "smule": "Privacy",
                "tittel": "Privacy and cookies | exday.no",
                "beskr": "What exday.no stores, which cookies Google Analytics and AdSense use, "
                         "and how to change your consent.",
                "adsense": False,
                "head": '\n  <script async src="https://fundingchoicesmessages.google.com/i/'
                        'pub-3981936786393038?ers=1"></script>'},
    "terms": {"nb": "/vilkaar/", "smule": "Terms of use",
              "tittel": "Terms of use | exday.no",
              "beskr": "The terms for using exday.no: no financial advice, no guarantee for the data, "
                       "and what you may reuse."},
    "explore": {"nb": "/utforsk/", "smule": "Explore",
                "tittel": "Explore Norwegian dividend stocks | exday.no",
                "beskr": "Norwegian dividend stocks on Oslo Børs by sector, with the top lists, "
                         "the dividend calendar and the report calendar.",
                "data": "utforsk"},
    "this-week": {"nb": "/uke/", "smule": "This week",
                  "tittel": "Dividends this week on Oslo Børs | exday.no",
                  "beskr": "Ex-dividend dates, dividend payments and quarterly reports on Oslo Børs "
                           "in the next two weeks, with the last day to buy.",
                  "data": "uke"},
    "movers": {"nb": "/bevegelser/", "smule": "Price movers",
               "tittel": "Price movers among dividend stocks | exday.no",
               "beskr": "The day's biggest gainers and losers among Norwegian dividend stocks on "
                        "Oslo Børs, with the price and the yield.",
               "data": "bevegelser"},
    "tools/sector-rebalancing": {
        "forelder": ("Tools", VERKTOY_URL),
        "nb": "/verktoy/sektorrebalansering/", "smule": "Sector rebalancing",
        "tittel": "Sector rebalancing calculator for a portfolio | exday.no",
        "beskr": "Enter what you hold in each sector and your target weights, and see how much to "
                 "buy or sell in each sector to get back on target.",
        "data": "rebalansering",
        "skript": '\n<script src="/assets/sektorrebalansering.js" defer></script>'},
    "tools/dividend-calculator": {
        "forelder": ("Tools", VERKTOY_URL),
        "nb": "/verktoy/kalkulator/", "smule": "Dividend calculator",
        "tittel": "Dividend calculator with reinvestment (DRIP) | exday.no",
        "beskr": "Project dividend income and portfolio value year by year, with or without "
                 "reinvesting the dividend, your own tax rate and inflation.",
        "data": "kalkulator"},
    "how-to-calculate-dividends": {
        "forelder": ("Tools", VERKTOY_URL),
        "nb": "/utbyttekalkulator/", "smule": "How to calculate dividends",
        "tittel": "How to calculate dividend income yourself | exday.no",
        "beskr": "The formulas behind dividend income, with worked examples: annual dividend, "
                 "tax in Norway and abroad, and what reinvesting does over 20 years.",
        "head": _REGNE_STIL},
    # Artikler (trinn 6, 2026-12-20): én per PR. Den norske artikkelen markerer
    # teksten som oversettes med EN-KILDE; stilen leses fra den norske siden.
    "articles/what-is-the-ex-dividend-date": {
        "nb": "/artikler/hva-er-ex-dato/", "smule": "What is the ex-dividend date?",
        "tittel": "Ex-dividend date: last day to buy and T+2 | exday.no",
        "beskr": "The ex-dividend date is the first trading day a share trades without the right to "
                 "the dividend, so buy no later than the trading day before. How T+2 works.",
        "artikkel": "What is the ex-dividend date? Last day to buy, price drop and T+2"},
    "articles/what-is-dividend-yield": {
        "nb": "/artikler/hva-er-direkteavkastning/", "smule": "What is dividend yield?",
        "tittel": "Dividend yield: how it is calculated and why sites differ",
        "beskr": "One stock can have three different dividend yields on the same day. How each is "
                 "calculated, what makes them differ, and how to check the figure yourself.",
        "artikkel": "What is dividend yield? How the figure is calculated, and why sites show different answers"},
    "articles/how-dividends-are-approved": {
        "nb": "/artikler/slik-vedtas-utbytte/", "smule": "How dividends are approved",
        "tittel": "How Norwegian dividends are proposed and approved | exday.no",
        "beskr": "Next year's dividend calendar is almost empty in December. How a dividend on Oslo "
                 "Børs goes from proposal to approval, ex-dividend date and payment.",
        "artikkel": "Dividends in 2027: when companies propose, approve and pay"},
    "articles/savings-banks-oslo-bors": {
        "nb": "/artikler/sparebanker-oslo-bors/", "smule": "Savings banks on Oslo Børs",
        "tittel": "Norwegian savings banks: equity certificates and dividends",
        "beskr": "Most Norwegian savings banks on Oslo Børs issue equity certificates, not shares. "
                 "What a certificate entitles you to, and why the dividend is so steady.",
        "artikkel": "Savings banks on Oslo Børs: why their dividends are steady year after year"},
    "articles/norwegian-shipping-stocks": {
        "nb": "/artikler/norske-shippingaksjer/", "smule": "Norwegian shipping stocks",
        "tittel": "Norwegian shipping stocks: dividends, cycles and risk",
        "beskr": "What the shipping companies on Oslo Børs have paid in dividends, why the amounts "
                 "swing so much from quarter to quarter, and what to look at instead of P/E.",
        "artikkel": "Norwegian shipping stocks and dividends: high yields, cycles and risk"},
    "articles/euronext-growth-share-savings-account": {
        "nb": "/artikler/euronext-growth-ask/", "smule": "Euronext Growth in the ASK account",
        "tittel": "Euronext Growth in Norway's ASK account from 2027 | exday.no",
        "beskr": "From 2027 shares on Euronext Growth can be held in a Norwegian share savings "
                 "account (ASK). The requirements, the shares, and what a switch costs.",
        "artikkel": "Euronext Growth in the share savings account (ASK) from 2027: what changes"},
    "articles/share-savings-account-ask": {
        "nb": "/artikler/aksjesparekonto-ask/", "smule": "Share savings account (ASK)",
        "tittel": "Norway's share savings account (ASK) explained | exday.no",
        "beskr": "How the Norwegian share savings account (ASK) works for dividend investors: which shares are allowed, how withdrawals are taxed, what deferral gives.",
        "artikkel": "The share savings account (ASK) for dividend investors: a complete guide"},
    "articles/reinvesting-dividends": {
        "nb": "/artikler/reinvestering-av-utbytte/", "smule": "Reinvesting dividends",
        "tittel": "Reinvesting dividends: compounding over 20 years | exday.no",
        "beskr": "What reinvesting the dividend does over 20 years, before and after Norwegian tax, and how to do it in practice when no plan does it for you.",
        "artikkel": "Reinvesting dividends: compounding over 20 years"},
    "articles/how-to-read-the-dividend-calendar": {
        "nb": "/artikler/slik-leser-du-utbyttekalenderen/", "smule": "How to read the dividend calendar",
        "tittel": "How to read a dividend calendar for Oslo Børs | exday.no",
        "beskr": "What the dates in the dividend calendar mean, why it is nearly empty most of the year, and which companies on Oslo Børs pay annually, quarterly or monthly.",
        "artikkel": "How to read the dividend calendar"},
    "articles/dividends-and-tax-norway": {
        "nb": "/artikler/utbytte-og-skatt/", "smule": "Dividends and tax in Norway",
        "tittel": "Dividend tax in Norway: rates and shielding deduction",
        "beskr": "How dividends are taxed in Norway: 37.84% for residents, the shielding deduction, withholding tax for shareholders abroad and return of capital.",
        "artikkel": "Dividends and tax in Norway: 37.84%, the shielding deduction and ASK"},
    "articles/pay-down-mortgage-or-invest": {
        "nb": "/artikler/nedbetale-boliglan-eller-investere/", "smule": "Pay down the mortgage or invest?",
        "tittel": "Pay down the mortgage or invest in Norway? | exday.no",
        "beskr": "Paying down a Norwegian mortgage gives a certain return. How the interest deduction and share tax change the comparison with investing in shares.",
        "artikkel": "Pay down the mortgage or invest? The calculation after tax"},
    "articles/dividend-portfolio-sector-weights": {
        "nb": "/artikler/utbytteportefolje-sektorvekting/", "smule": "Sector weights in a dividend portfolio",
        "tittel": "Building a dividend portfolio: sector weights | exday.no",
        "beskr": "How to spread a dividend portfolio across sectors on Oslo Børs, set target weights and rebalance, with figures for the main sectors.",
        "artikkel": "How to build a dividend portfolio: sector weights and rebalancing"},
    "articles/what-is-payout-ratio": {
        "nb": "/artikler/hva-er-payout-ratio/", "smule": "What is the payout ratio?",
        "tittel": "Payout ratio: what it says about a dividend | exday.no",
        "beskr": "The payout ratio shows how much of its profit a company pays out. How to read it, what lies behind a ratio above 100%, and when it says nothing.",
        "artikkel": "What is the payout ratio, and what does it say about the dividend?"},
    "faq": {"nb": "/faq/", "smule": "FAQ",
            "tittel": "Dividend stocks on Oslo Børs: frequently asked questions | exday.no",
            "beskr": "Answers about dividends on Oslo Børs: ex-dates, the last day to buy, payment, "
                     "yield and how exday.no works."},
}

_MARKOR = re.compile(r"(<!--N:(\w+)-->)(.*?)(<!--/N-->)", re.S)


# Tekst som oversettes gjennom den samme porten, men som ikke er en egen side:
# forsiden etter «Denne uka», satt inn av forside_side_en() (26.12.2026).
DELTEKSTER = {"forside": {"nb": "/"}}
SIDEKILDER = {**FASTE_SIDER, **DELTEKSTER}


def norsk_side_kilde(slug):
    """Innholdet i den norske siden som oversettes: <body> uten menyen,
    brødsmulen, skript, stil og bunnteksten, og med tellemarkørene tømt, så et
    nytt antall aksjer ikke gjør oversettelsen utdatert."""
    nb = SIDEKILDER[slug]["nb"]
    sti = os.path.join(ROT, nb.strip("/"), "index.html")
    try:
        with open(sti, encoding="utf-8") as f:
            t = f.read()
    except OSError:
        return ""
    deler = re.findall(r"<!--EN-KILDE:START-->(.*?)<!--EN-KILDE:SLUTT-->", t, flags=re.S)
    if deler:
        # Sider der resten bygges av data (uke, bevegelser, utforsk): bare den
        # håndskrevne teksten oversettes.
        t = "\n".join(deler)
    else:
        t = t.split("<body", 1)[-1].split(">", 1)[-1]
        t = re.split(r"<footer\b", t, 1)[0]
    t = re.sub(r"<script\b.*?</script>|<style\b.*?</style>", "", t, flags=re.S)
    # Hoppankeret hører til menyen (`_site_nav_html()`), ikke til teksten.
    t = re.sub(r'\s*<span id="etter-menyen"[^>]*></span>', "", t)
    t = re.sub(r'<nav class="site-nav".*?</nav>\s*(?:</div>\s*)?', "", t, flags=re.S)
    t = re.sub(r'<nav class="brodsmule".*?</nav>', "", t, flags=re.S)
    # <main> rundt hele siden er ramme, ikke tekst; den engelske får sin i _kropp().
    t = re.sub(r'\s*<main id="innhold">|\s*</main><!--/innhold-->', "", t)
    # Lenken «In English» på den norske siden hører ikke til teksten som oversettes.
    t = re.sub(r'\s*<p class="til-engelsk".*?</p>', "", t, flags=re.S)
    t = re.sub(r'<nav\b[^>]*aria-label="(?:Main menu|Hovedmeny)".*?</nav>', "", t, flags=re.S)
    t = _MARKOR.sub(lambda m: m.group(1) + m.group(4), t)
    # Tallblokkene i kalenderguiden bygges på engelsk (frekvens_blokker_en()), så
    # innholdet er ikke kilde; ellers ble oversettelsen utdatert ved hver kjøring.
    t = fs._FREKV_MONSTER.sub(lambda m: f"<!--FREKV:{m.group(1)}--><!--/FREKV-->", t)
    # Artikkelkortene på forsiden bygges av de engelske artiklene, og årstallet i
    # lenken til kalenderen settes ved hver kjøring.
    t = re.sub(r"<!--ARTIKLER:START-->.*?<!--ARTIKLER:SLUTT-->", "<!--ARTIKLER-->", t, flags=re.S)
    if slug == "forside":
        t = re.sub(r"(utbyttekalender) \d{4}(?: og \d{4})?", r"\1<!--AAR-->", t)
    t = re.sub(r"<!--(?!N:|/N|FREKV:|/FREKV|ARTIKLER-->|AAR-->).*?-->", "", t, flags=re.S)
    return re.sub(r"[ \t]+\n", "\n", re.sub(r"\n\s*\n+", "\n\n", t)).strip()


EX_ARTIKKEL = "articles/what-is-the-ex-dividend-date"
YIELD_ARTIKKEL = "articles/what-is-dividend-yield"
VEDTAK_ARTIKKEL = "articles/how-dividends-are-approved"
SPAREBANK_ARTIKKEL = "articles/savings-banks-oslo-bors"
SHIPPING_ARTIKKEL = "articles/norwegian-shipping-stocks"
GROWTH_ARTIKKEL = "articles/euronext-growth-share-savings-account"
SKATT_ARTIKKEL = "articles/dividends-and-tax-norway"
PAYOUT_ARTIKKEL = "articles/what-is-payout-ratio"


def har_fast_side_en(slug):
    import oversett
    return bool((oversett.tekster().get("side") or {}).get(slug, {}).get("tekst"))


def _fyll_markorer(tekst, verdier):
    return _MARKOR.sub(lambda m: m.group(1) + str(verdier.get(m.group(2), m.group(3))) + m.group(4), tekst)


def _faq_ld(innhold):
    """FAQPage fra <details><summary>spørsmål</summary>svar</details>, ordrett."""
    par = []
    for d in re.findall(r"<details\b.*?</details>", innhold, flags=re.S):
        m = re.search(r"<summary\b[^>]*>(.*?)</summary>(.*)</details>", d, flags=re.S)
        if not m:
            continue
        sp, sv = (re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip() for x in m.groups())
        if sp and sv:
            par.append({"@type": "Question", "name": sp,
                        "acceptedAnswer": {"@type": "Answer", "text": sv}})
    return [{"@type": "FAQPage", "mainEntity": par}] if par else []


_ANTALL_ORD_EN = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six",
                  7: "seven", 8: "eight", 9: "nine", 10: "ten"}


def _data_dato_en():
    """«22 December 2026» fra fs.DATA_SIST_OPPDATERT, eller tom streng uten dato."""
    try:
        d = datetime.date.fromisoformat(str(fs.DATA_SIST_OPPDATERT or "")[:10])
    except ValueError:
        return ""
    return d.strftime("%-d %B %Y")


def _ramse_en(deler):
    return deler[0] if len(deler) == 1 else ", ".join(deler[:-1]) + " and " + deler[-1]


def frekvens_blokker_en(grupper, dato_tekst=""):
    """fs.lag_frekvens_blokker() på engelsk, med de samme reglene: en setning som
    trekker en slutning fra tallene, skrives bare når tallene bærer den."""
    def andel(g):
        return pst(fs._syklisk_andel(g), 0)

    def median(v):
        return "—" if v is None else f"{v:g}"

    blokker = {}
    rader = [f'          <tr><td><strong>{FREKVENS_EN[f]}</strong></td><td>{g["antall"]}</td>'
             f'<td>{andel(g)}</td><td>{median(g["rekke"])}</td><td>{pst(g["yield"])}</td></tr>'
             for f, g in grupper.items()]
    sykliske = _ramse_en([SEKTOR_EN[s] for s in fs.SYKLISKE_SEKTORER])
    fra = f"The figures are from {dato_tekst}. " if dato_tekst else ""
    kol = "".join(f"<th>{k}</th>" for k in ("Frequency", "Stocks", "Cyclical",
                                            "Median years in a row", "Median yield"))
    blokker["tabell"] = "\n".join([
        "", "      <table>", f"        <thead><tr>{kol}</tr></thead>", "        <tbody>", *rader,
        "        </tbody>", "      </table>", "",
        '      <p class="text-xs text-gray-500 dark:text-gray-400 -mt-2">',
        f"        {fra}Cyclical sectors are {sykliske}. \"Years in a row\" is the unbroken run of "
        "years with a dividend up to today. The median yield covers every stock in the group, "
        "including those that pay nothing now.", "      </p>", "      "])
    kv, ar = grupper.get("Kvartalsvis"), grupper.get("Årlig")
    ha, ur, mnd = grupper.get("Halvårlig"), grupper.get("Uregelmessig"), grupper.get("Månedlig")
    if kv and ar:
        t = (f"Look at the column for cyclical sectors. <strong>{andel(kv)} of the quarterly payers "
             f"are cyclical companies, against {andel(ar)} of the annual payers.</strong>")
        topp = [(s, n) for s, n in kv["sektorer"] if s in SEKTOR_EN][:3]
        if len(topp) >= 2:
            t += (f" Of the {kv['antall']} quarterly payers, "
                  + _ramse_en([f"{n} are in {SEKTOR_EN[s]}" if not i else f"{n} in {SEKTOR_EN[s]}"
                               for i, (s, n) in enumerate(topp)]) + ".")
        finans = dict(ar["sektorer"]).get("Finans", 0)
        if finans:
            t += f" On the other side, {finans} of the {ar['antall']} annual payers are financial companies"
            t += ", most of them savings banks." if ar["sparebanker"] * 2 > finans else "."
        blokker["analyse"] = t
    if kv and ar and ha and None not in (kv["rekke"], ar["rekke"], ha["rekke"]):
        k, a_, h = (median(g["rekke"]) for g in (kv, ar, ha))
        if kv["rekke"] < min(ar["rekke"], ha["rekke"]):
            blokker["rekke"] = (
                f"The median number of years in a row tells the same story: {k} for the quarterly payers, "
                f"against {a_} for the annual and {h} for the semi-annual ones. The stocks that pay "
                "most often have the shortest record of managing it.")
        else:
            blokker["rekke"] = (f"The median number of years in a row is {k} for the quarterly payers, "
                                f"{a_} for the annual and {h} for the semi-annual ones.")
    if ur:
        n, k = ur["antall"], ur["betaler"]
        t = (f"The {n} stocks marked <strong>\"Irregular\"</strong> have no fixed rhythm. Some have paid "
             "now and then, often after a single good year or a sale")
        t += (", and some have paid nothing at all in the years we have figures for."
              if ur["aldri"] else ".")
        ord_ = _ANTALL_ORD_EN.get(k, str(k))
        t += (" None of them has a running dividend yield today." if k == 0 else
              f" Only {ord_} of them {'has' if k == 1 else 'have'} a running dividend yield today."
              if k * 2 <= n else f" {k} of them have a running dividend yield today.")
        t += (" In practice these are mostly not dividend stocks, and you should not build cash flow "
              "plans on them." if k * 2 <= n else
              " The payments still come without a fixed rhythm, so do not build cash flow plans on them.")
        blokker["uregelmessig"] = t
    slutt = (" If you want something that resembles a monthly salary, you have to put it together "
             "yourself from quarterly and semi-annual payers with staggered payment cycles.")
    if not mnd:
        blokker["manedlig"] = ("Among the stocks exday.no follows, <strong>none currently pays "
                               "monthly</strong>." + slutt)
    else:
        lenker = []
        for a in mnd["aksjer"]:
            href, sprak, _ = _lenke_aksje(a)
            lenker.append(f'<a href="{href}"{sprak} class="text-green-700 dark:text-green-400 underline">'
                          f'{html.escape(kort_navn(a))} ({a["ticker"]})</a>')
        yielder = [f'{pst(a["utbytte_yield"])} for {a["ticker"]}' for a in mnd["aksjer"]
                   if (a.get("utbytte_yield") or 0) > 0]
        n = len(lenker)
        t = (f"Among the stocks exday.no follows, <strong>only {_ANTALL_ORD_EN.get(n, n)} currently "
             f"{'pays' if n == 1 else 'pay'} monthly</strong>: {_ramse_en(lenker)}.")
        if yielder:
            t += (f" The dividend yield was {_ramse_en(yielder)} on {dato_tekst}." if dato_tekst
                  else f" The dividend yield is now {_ramse_en(yielder)}.")
        if all(a.get("sektor") in fs.SYKLISKE_SEKTORER for a in mnd["aksjer"]):
            t += {1: " The company is in a cyclical sector.",
                  2: " Both are in cyclical sectors."}.get(n, " All are in cyclical sectors.")
        t += " One stock is not a portfolio." if n == 1 else " So few stocks are not a portfolio."
        blokker["manedlig"] = t + slutt
    if ha and kv:
        andeler = f"{andel(ha)} of them are cyclical, against {andel(kv)} of the quarterly payers"
        t = ("If you still want to aim for more even payments, the <strong>semi-annual</strong> payers "
             f"are an interesting middle ground: {andeler}"
             if fs._syklisk_andel(ha) < fs._syklisk_andel(kv) else
             f"Look at the <strong>semi-annual</strong> payers too: {andeler}")
        lengst = max((g["rekke"] for g in grupper.values() if g["rekke"] is not None), default=None)
        if ha["rekke"] is not None:
            t += (f", and the group has the longest record of all, with a median of {median(ha['rekke'])} "
                  "years in a row." if ha["rekke"] == lengst else
                  f", and the group has a median of {median(ha['rekke'])} years in a row.")
        else:
            t += "."
        blokker["halvarlig"] = t
    return blokker


def fast_side_en(slug, aksjer, today=None):
    """Den engelske faste siden som HTML, eller "" uten oversettelse."""
    import oversett
    rad = (oversett.tekster().get("side") or {}).get(slug) or {}
    if not rad.get("tekst"):
        return ""
    cfg = FASTE_SIDER[slug]
    innhold = _fyll_markorer(rad["tekst"], fs.antall_verdier(aksjer))
    if "<!--FREKV:" in innhold:
        blokker = frekvens_blokker_en(fs.frekvensfordeling(aksjer, today), _data_dato_en())
        innhold = fs._FREKV_MONSTER.sub(
            lambda m: f"<!--FREKV:{m.group(1)}-->{blokker.get(m.group(1), '')}<!--/FREKV-->", innhold)
    if cfg.get("data"):
        topp, bunn = _DATABLOKKER[cfg["data"]](aksjer, today or datetime.date.today())
        innhold = f"{topp}\n{innhold}\n{bunn}"
    forelder = cfg.get("forelder") or (("Articles", ARTIKLER_URL) if cfg.get("artikkel") else None)
    smule, ld = _smule(([forelder] if forelder else [])
                       + [(cfg["smule"], f"/en/{slug}/")])
    head, ekstra_ld = cfg.get("head", ""), (_faq_ld(innhold) if slug == "faq" else [])
    if cfg.get("artikkel"):
        stil, artikkel_ld = _artikkel_deler(slug, cfg)
        head += stil
        ekstra_ld = ekstra_ld + [artikkel_ld]
    return _dokument(cfg["tittel"], cfg["beskr"][:155], f"/en/{slug}/", cfg["nb"], ld,
                     f"  {smule}\n{innhold}", adsense=cfg.get("adsense", True),
                     ekstra_head=head, ekstra_ld=ekstra_ld or None,
                     ekstra_skript=cfg.get("skript", ""))


def _artikkel_deler(slug, cfg):
    """Stilen og Article-JSON-LD for en oversatt artikkel. Stilen er den norske
    artikkelens egen <style>, så de to ser like ut; datoene leses fra den norske
    artikkelens JSON-LD, så de følger når den norske oppdateres."""
    sti = os.path.join(ROT, cfg["nb"].strip("/"), "index.html")
    try:
        with open(sti, encoding="utf-8") as f:
            t = f.read()
    except OSError:
        t = ""
    m = re.search(r"<style>.*?</style>", t, flags=re.S)
    stil = "\n  " + m.group(0) if m else ""
    datoer = {k: (re.search(rf'"{k}":\s*"([\d-]+)"', t) or [None, None])[1]
              for k in ("datePublished", "dateModified")}
    url = f"https://exday.no/en/{slug}/"
    ld = {"@type": "Article", "headline": cfg["artikkel"], "description": cfg["beskr"][:155],
          "url": url, "inLanguage": "en", "mainEntityOfPage": {"@type": "WebPage", "@id": url},
          "author": {"@type": "Organization", "name": "exday.no"},
          "publisher": {"@id": "https://exday.no/#organisasjon"}}
    ld.update({k: v for k, v in datoer.items() if v})
    return stil, ld


_H1 = '  <h1 class="side-h1 text-gray-900 dark:text-gray-100 mb-2">{}</h1>'
_INGRESS = '  <p class="text-sm text-gray-600 dark:text-gray-400 mb-6 les">{}</p>'
_H2 = '    <h2 class="text-lg font-bold text-gray-900 dark:text-gray-100 mb-3">{}</h2>'
_LENKE = "text-green-700 dark:text-green-400 hover:underline"


def _yield_celle(a, pris=None):
    rate = fs._arsrate_til_liste(a) if a else 0
    pris = pris or (a or {}).get("pris") or 0
    return pst(rate / pris * 100) if rate and pris > 0 else "–"


def _aksjecelle(a):
    href, sprak, navn = _lenke_aksje(a)
    return (f'<td><a href="{href}"{sprak}><span class="tett-ticker">{a["ticker"]}</span>'
            f'<span class="tett-navn">{navn}</span></a></td>')


def _liten_tabell(etikett, hode, rader):
    tall = ' class="tall"'
    th = "".join(f'<th scope="col"{tall if i else ""}>{h}</th>' for i, h in enumerate(hode))
    return "\n".join([
        f'    <div class="tabell-ramme tett-ramme"><table class="tett-tabell tabell-fast tett-stablet tett-auto" '
        f'aria-label="{html.escape(etikett)}">', f"      <thead><tr>{th}</tr></thead>", "      <tbody>",
        *rader, "      </tbody>", "    </table></div>"])


def _uke_blokk(aksjer, today):
    """/en/this-week/: de neste to ukene, fra fs.uka_hendelser() som forsiden."""
    h = fs.uka_hendelser(aksjer, today, dager=14)
    slutt = today + datetime.timedelta(days=14)
    deler = [_H1.format("Dividends this week on Oslo Børs"),
             _INGRESS.format(f"Ex-dividend dates, payments and quarterly reports from {dato(today.isoformat())} "
                             f"to {dato(slutt.isoformat())}, the earliest first. Built from the same data as "
                             f'the <a href="{KALENDER_URL}" class="{_LENKE}">dividend calendar</a>.')]

    def seksjon(tittel, forklaring, rader, datocelle):
        if not rader:
            return ""
        linjer = []
        for r in rader:
            a = _finn(aksjer, r["ticker"], r["navn"])
            linjer.append(f"        <tr>{_aksjecelle(a)}"
                          f'<td class="tall">{datocelle(r)}</td><td class="tall tett-yield">{_yield_celle(a)}</td></tr>')
        return "\n".join(['  <section class="mb-8">', _H2.format(tittel),
                          f'    <p class="text-xs text-gray-500 dark:text-gray-400 mb-3">{forklaring}</p>',
                          _liten_tabell(tittel, ["Stock", "Date", "Yield"], linjer), "  </section>"])

    def ex_dato(r):
        t = f"{dato(str(r['dato']))}<br><span class=\"tett-merk\">buy by {dato(str(r['kjop_senest']))}</span>"
        if r.get("belop"):
            t += f'<br><span class="tett-merk">NOK {nf(r["belop"])}</span>'
        return t + ('<br><span class="tett-merk">proposed, not approved</span>' if r.get("forslag") else "")

    biter = [
        seksjon("Ex-dividend dates", "Buy by the trading day before at the latest to get the dividend.",
                h["ex"], ex_dato),
        seksjon("Dividend payments", "The money reaches your account on this day.", h["utbetaling"],
                lambda r: dato(str(r["dato"])) + (f'<br><span class="tett-merk">NOK {nf(r["belop"])}</span>'
                                                  if r.get("belop") else "")),
        seksjon("Quarterly reports", "The next dividend is usually announced with the report.", h["rapport"],
                lambda r: dato(str(r["dato"]))),
    ]
    biter = [b for b in biter if b]
    if not biter:
        biter = ['  <p class="text-sm text-gray-600 dark:text-gray-400 mb-8">No known ex-dividend dates, '
                 "payments or reports in the next two weeks.</p>"]
    return "\n".join(deler + biter), ""


def _bevegelser_blokk(aksjer, today):
    """/en/movers/: dagens endring fra data/priser.json, bare den nyeste børsdagen."""
    priser = fs._priser_fra_disk() or {}
    per = {a["ticker"]: a for a in aksjer if a.get("ticker")}
    rader = [(t, p) for t, p in priser.items()
             if t in per and isinstance(p, dict) and p.get("dato") and p.get("pris")]
    nyeste = max((p["dato"] for _, p in rader), default="")
    rader = sorted(((t, p) for t, p in rader if p["dato"] == nyeste and p.get("endring_pct") is not None),
                   key=lambda x: -x[1]["endring_pct"])
    deler = [_H1.format("Price movers among dividend stocks")]
    if not rader:
        deler.append(_INGRESS.format("No price data is available yet."))
        return "\n".join(deler), ""
    opp = [x for x in rader if round(x[1]["endring_pct"], 2) > 0]
    ned = [x for x in rader if round(x[1]["endring_pct"], 2) < 0][::-1]
    flat = len(rader) - len(opp) - len(ned)
    dag = "today" if nyeste == today.isoformat() else f"on {dato(nyeste)}"
    deler.append(_INGRESS.format(
        f"Change in price {dag} for the dividend stocks on exday.no: {len(opp)} rose, {len(ned)} fell and "
        f"{flat} were unchanged. This page is updated a few times a day, so a stock page "
        f"can show a newer price. Prices from Yahoo Finance and Euronext."))

    def linjer(utvalg):
        return [f"        <tr>{_aksjecelle(per[t])}"
                f'<td class="tall tett-idag">{_endring_celle_en({"pct": p["endring_pct"]})}</td>'
                f'<td class="tall">{nf(p["pris"])}</td>'
                f'<td class="tall tett-yield">{_yield_celle(per[t], p["pris"])}</td></tr>' for t, p in utvalg]

    hode = ["Stock", "Change", "Price (NOK)", "Yield"]
    for tittel, utvalg in ((f"Biggest gainers {dag}", opp[:10]), (f"Biggest losers {dag}", ned[:10]),
                           ("All movements", rader)):
        if utvalg:
            deler += ['  <section class="mb-8">', _H2.format(tittel), _liten_tabell(tittel, hode, linjer(utvalg)),
                      "  </section>"]
    return "\n".join(deler), ""


def _utforsk_blokk(aksjer, today):
    """/en/explore/: tittel og ingress over teksten, sektorkortene og listene under."""
    topp = "\n".join([_H1.format("Explore Norwegian dividend stocks"), _INGRESS.format(
        f"<!--N:aksjer-->{fs.antall_i_katalog(aksjer)}"
        f"<!--/N--> Norwegian stocks on {_markedsplass_en(aksjer)} with dividend data, ex-dividend dates "
        "and history, sorted by sector.")])
    lenker = [(f"/en/stocks/{s}/", t) for s, t in (
        ("highest-yield", "Highest dividend yield"), ("dividend-growth", "Dividend growth"),
        ("consistent-dividends", "Consistent dividends"), ("lowest-payout", "Lowest payout ratio"))]
    lenker += [(KALENDER_URL, "Dividend calendar"), (RAPPORTKALENDER_URL, "Report calendar"),
               ("/en/this-week/", "Dividends this week"), ("/en/movers/", "Price movers"),
               ("/en/stocks/", "All stocks")]
    liste = "\n".join(f'      <li><a href="{u}" class="{_LENKE}">{t}</a></li>' for u, t in lenker)
    bunn = "\n".join([_sektorkort_en(aksjer, lenke=False).replace("side-bred ", ""),
                      '  <section class="mb-10">', _H2.format("Lists and calendars"),
                      f'    <ul class="space-y-2 text-sm">\n{liste}\n    </ul>', "  </section>"])
    return topp, bunn


_SB_TH = "pb-2 text-left text-xs font-medium text-gray-500 dark:text-gray-400"


def _rebalansering_blokk(aksjer, today):
    """/en/tools/sector-rebalancing/: kalkulatoren på engelsk. Radene fylles av
    assets/sektorrebalansering.js, som leser språket fra <html lang>."""
    kolonner = "".join(f'<th class="{_SB_TH}">{t}</th>' for t in
                       ("Sector", "Current (NOK)", "Now %", "Target %", "Difference", "Buy / sell"))
    topp = f"""{_H1.format("Sector rebalancing")}
{_INGRESS.format("Enter the current value of each sector in your portfolio and set the target weights. "
                 "The calculator shows how much to buy or sell in each sector to reach them, without "
                 "selling the whole portfolio.")}
  <div class="rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-5 sm:p-6 shadow-sm mb-8">
    <div class="flex items-center justify-between mb-5 pb-4 border-b border-gray-100 dark:border-gray-800">
      <div>
        <p class="text-xs text-gray-500 dark:text-gray-400 mb-0.5">Total portfolio value</p>
        <p id="sb-total" class="text-2xl font-bold text-green-600 dark:text-green-400 tabular-nums">NOK 0</p>
      </div>
      <div class="text-right">
        <p class="text-xs text-gray-500 dark:text-gray-400 mb-0.5">Sum of targets</p>
        <p id="sb-total-maal" class="text-2xl font-semibold tabular-nums text-amber-500">100.0%</p>
      </div>
    </div>
    <div style="overflow-x:auto;-webkit-overflow-scrolling:touch;">
      <table class="w-full min-w-[520px]">
        <thead><tr class="border-b border-gray-200 dark:border-gray-700">{kolonner}<th class="pb-2 w-6" aria-label="Remove"></th></tr></thead>
        <tbody id="sb-tabell"></tbody>
      </table>
    </div>
    <div class="flex items-center gap-3 mt-4 flex-wrap">
      <label for="sb-legg-til-select" class="sr-only">Add a sector</label>
      <select id="sb-legg-til-select" class="text-sm border border-gray-300 dark:border-gray-600 rounded-lg px-3 py-1.5 bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-300 focus:outline-none focus:ring-2 focus:ring-slate-400">
        <option value="">+ Add a sector...</option>
      </select>
      <button id="sb-tilbakestill" class="text-xs px-3 py-1.5 rounded-lg border border-gray-300 dark:border-gray-600 text-gray-500 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors">Reset to default</button>
    </div>
    <div id="sb-oppsummering" class="hidden mt-5 grid grid-cols-1 sm:grid-cols-2 gap-3">
      <div class="rounded-xl bg-amber-50 dark:bg-amber-900/20 border border-amber-200 dark:border-amber-800 p-4">
        <p class="text-xs font-semibold text-amber-700 dark:text-amber-400 uppercase tracking-wide mb-1">Most overweight</p>
        <p id="sb-overvekt-navn" class="text-sm font-bold text-gray-800 dark:text-gray-200">–</p>
        <p id="sb-overvekt-kr" class="text-xs text-amber-600 dark:text-amber-400 mt-0.5">–</p>
      </div>
      <div class="rounded-xl bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800 p-4">
        <p class="text-xs font-semibold text-green-700 dark:text-green-400 uppercase tracking-wide mb-1">Most underweight</p>
        <p id="sb-undervekt-navn" class="text-sm font-bold text-gray-800 dark:text-gray-200">–</p>
        <p id="sb-undervekt-kr" class="text-xs text-green-600 dark:text-green-400 mt-0.5">–</p>
      </div>
    </div>
    <noscript><p class="text-sm text-gray-600 dark:text-gray-400 mt-4">The calculator needs JavaScript.</p></noscript>
  </div>"""
    return topp, ""


def _felt(id_, etikett, verdi, ekstra=""):
    return (f'<div><label class="block text-xs font-medium text-gray-600 dark:text-gray-400 mb-1" '
            f'for="{id_}">{etikett}</label><input id="{id_}" type="number" value="{verdi}" {ekstra} '
            'class="filter-input w-full" /></div>')


def _kalkulator_blokk(aksjer, today):
    """/en/tools/dividend-calculator/: kalkulatoren på engelsk, med de samme id-ene
    som den norske siden, så assets/kalkulator.js regner likt. Skattesatsen
    står som 25 %, kildeskatten norske selskaper trekker for aksjonærer bosatt
    i utlandet (samme regel som skatt()); leseren skriver inn sin egen."""
    kort = "rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900"
    th = "px-4 py-2.5"
    felter = "\n        ".join([
        _felt("k-start", "Starting amount (NOK)", "100000", 'min="0"'),
        _felt("k-yield", "Dividend yield (%)", "6", 'min="0" max="100" step="0.1"'),
        _felt("k-ar", "Number of years", "10", 'min="1" max="50"'),
        _felt("k-vekst", "Share price growth per year (%)", "3", 'min="-20" max="50" step="0.1"'),
        _felt("k-sparing", "Monthly saving (NOK)", "0", 'min="0"'),
    ])
    topp = f"""{_H1.format("Dividend calculator")}
{_INGRESS.format("Project dividend income and portfolio value year by year, with or without reinvesting "
                 "the dividend (DRIP), with your own tax rate and adjusted for inflation.")}
  <div class="{kort} p-5 space-y-4 mb-6">
    <p class="text-sm font-semibold uppercase tracking-widest text-gray-500 dark:text-gray-400">Input</p>
    <div class="grid grid-cols-2 gap-4">
        {felter}
        <div class="flex items-end pb-1">
          <label class="flex items-center gap-2 cursor-pointer select-none min-h-11">
            <input id="k-drip" type="checkbox" checked class="w-4 h-4 accent-green-600 rounded" />
            <span class="text-sm font-medium">DRIP (reinvest the dividend)</span>
          </label>
        </div>
    </div>
    <div>
      <button id="avansert-toggle" aria-expanded="false" aria-controls="avansert-panel" class="flex items-center gap-1.5 text-xs font-medium text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-200 transition-colors mt-1">
        <svg id="avansert-chevron" class="w-3.5 h-3.5" style="transition:transform 0.2s ease;" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7"/></svg>
        Tax and inflation
      </button>
      <div id="avansert-panel" class="hidden mt-3 space-y-3 pl-1 border-l-2 border-gray-100 dark:border-gray-800">
        <div class="flex items-center gap-3 flex-wrap">
          <label class="flex items-center gap-2 cursor-pointer min-h-11">
            <input id="k-skatt-aktiv" type="checkbox" class="w-4 h-4 accent-amber-500 rounded" />
            <span class="text-sm font-medium">Tax on the dividend</span>
          </label>
          <div class="flex items-center gap-1">
            <label for="k-skatt" class="sr-only">Tax rate (%)</label>
            <input id="k-skatt" type="number" value="25" min="0" max="100" step="0.01" class="filter-input w-24 text-sm" />
            <span class="text-xs text-gray-500 dark:text-gray-400">%</span>
          </div>
        </div>
        <p class="text-xs text-gray-500 dark:text-gray-400">Enter the rate that applies to you. Norwegian companies deduct 25% withholding tax on dividends to shareholders resident abroad, less if a tax treaty gives a lower rate, and your own country may tax the dividend as well. For a Norwegian resident the effective rate is 37.84%.</p>
        <div class="flex items-center gap-3 flex-wrap">
          <label class="flex items-center gap-2 cursor-pointer min-h-11">
            <input id="k-infl-aktiv" type="checkbox" class="w-4 h-4 accent-green-700 rounded" />
            <span class="text-sm font-medium">Adjust for inflation</span>
          </label>
          <div class="flex items-center gap-1">
            <label for="k-infl" class="sr-only">Inflation per year (%)</label>
            <input id="k-infl" type="number" value="2.5" min="0" max="20" step="0.1" class="filter-input w-24 text-sm" />
            <span class="text-xs text-gray-500 dark:text-gray-400">% a year</span>
          </div>
        </div>
        <p class="text-xs text-gray-500 dark:text-gray-400">Shows the amounts in current purchasing power.</p>
      </div>
    </div>
    <button id="k-beregn" class="w-full bg-green-600 hover:bg-green-700 text-white font-semibold py-2.5 rounded-lg transition-colors text-sm min-h-11">Calculate</button>
  </div>
  <div id="k-resultat" class="hidden space-y-4 mb-8">
    <div class="grid grid-cols-2 gap-3">
      <div class="stat-card"><div class="stat-label">Portfolio value</div><div class="stat-value" id="k-verdi">–</div><div class="text-xs text-gray-500 dark:text-gray-400 mt-0.5" id="k-verdi-real"></div></div>
      <div class="stat-card"><div class="stat-label">Annual dividend</div><div class="stat-value" id="k-utbytte">–</div><div class="text-xs text-gray-500 dark:text-gray-400 mt-0.5" id="k-utbytte-netto"></div></div>
      <div class="stat-card"><div class="stat-label">Total paid in</div><div class="stat-value" id="k-innbetalt">–</div></div>
      <div class="stat-card"><div class="stat-label">Gain from DRIP</div><div class="stat-value" id="k-drip-gevinst">–</div></div>
    </div>
    <div id="k-skatt-kort" class="hidden bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800/50 rounded-xl p-4">
      <p class="text-sm font-semibold text-amber-800 dark:text-amber-300">Estimated tax on the dividend</p>
      <p class="text-xl font-bold text-amber-700 dark:text-amber-400 mt-0.5" id="k-skatt-total">–</p>
      <p class="text-xs text-amber-700 dark:text-amber-400 mt-1">In total over the period, at the rate you entered.</p>
    </div>
    <div class="{kort} p-4">
      <div class="flex items-center justify-between mb-3 flex-wrap gap-2">
        <p class="text-sm font-semibold">Portfolio value over time</p>
        <div class="flex items-center gap-3 text-xs text-gray-500 dark:text-gray-400">
          <span class="flex items-center gap-1"><span class="inline-block w-5 h-0.5 bg-slate-500"></span>With DRIP</span>
          <span class="flex items-center gap-1"><span class="inline-block w-5" style="border-top:2px dashed #9ca3af;"></span>Without DRIP</span>
        </div>
      </div>
      <svg id="k-chart" viewBox="0 0 560 180" style="width:100%;height:auto;display:block;" preserveAspectRatio="none" role="img" aria-label="Portfolio value with and without reinvested dividends"></svg>
    </div>
    <div class="{kort} overflow-hidden">
      <div style="overflow-x:auto;-webkit-overflow-scrolling:touch;">
        <table class="w-full text-sm">
          <thead class="bg-gray-50 dark:bg-gray-800 text-xs uppercase tracking-wide text-gray-500 dark:text-gray-400">
            <tr><th class="text-left {th}">Year</th><th class="text-right {th}">Portfolio value</th><th class="text-right {th}">Annual dividend</th><th class="text-right {th} k-kol-netto hidden">Net dividend</th></tr>
          </thead>
          <tbody id="k-tbody"></tbody>
        </table>
      </div>
    </div>
  </div>
  <script src="/assets/kalkulator.js"></script>
  <noscript><p class="text-sm text-gray-600 dark:text-gray-400 mb-6">The calculator needs JavaScript.</p></noscript>"""
    bunn = f"""  <p class="text-sm text-gray-600 dark:text-gray-400 mt-8 les">The formulas behind the calculator,
    with worked examples: <a href="/en/how-to-calculate-dividends/" class="{_LENKE}">how to calculate dividend income yourself</a>.</p>
  <p class="text-sm text-gray-600 dark:text-gray-400 mt-2 les">More tools:
    <a href="/en/tools/sector-rebalancing/" class="{_LENKE}">sector rebalancing</a>.
    To see real yields, go to the <a href="/en/stocks/" class="{_LENKE}">Norwegian dividend stocks</a>.</p>"""
    return topp, bunn


_DATABLOKKER = {"uke": _uke_blokk, "bevegelser": _bevegelser_blokk, "utforsk": _utforsk_blokk,
                "rebalansering": _rebalansering_blokk, "kalkulator": _kalkulator_blokk}


def generer_faste_sider_en(aksjer, root_dir):
    """Skriver /en/{slug}/ for hver fast side med oversettelse, og fjerner en
    side som har mistet oversettelsen."""
    import shutil
    laget = []
    for slug in FASTE_SIDER:
        mappe = os.path.join(root_dir, "en", slug)
        side = fast_side_en(slug, aksjer)
        if not side:
            if os.path.isdir(mappe):
                shutil.rmtree(mappe)
            continue
        os.makedirs(mappe, exist_ok=True)
        with open(os.path.join(mappe, "index.html"), "w", encoding="utf-8") as f:
            f.write(side)
        laget.append(slug)
    return laget


# ── Verktøyoversikten (trinn 7b, 2026-12-19) ───────────────────────────────
#
# /en/tools/ viser bare verktøyene som finnes på engelsk. Den norske
# /verktoy/ går gjennom alle fire, så teksten oversettes ikke; den skrives her,
# som analyseteksten på topplistene. FIRE- og huslånkalkulatoren regner med
# norsk skatt og står bare som lenker til de norske sidene.

_KORT = ("group block rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 "
         "p-5 shadow-sm hover:border-green-300 dark:hover:border-green-800 hover:shadow-md transition-all")
_PIL = ('<svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">'
        '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M9 5l7 7-7 7"/></svg>')
VERKTOY_EN = [
    ("/en/tools/dividend-calculator/", "Dividend calculator",
     "Project dividend income and portfolio value year by year, with or without reinvesting the "
     "dividend, with your own tax rate and adjusted for inflation.",
     "M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10"
     "m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z"),
    ("/en/tools/sector-rebalancing/", "Sector rebalancing",
     "Compare the sector weights in your portfolio with the weights you want, and see how much to buy "
     "or sell in each sector.",
     "M11 3.055A9.001 9.001 0 1020.945 13H11V3.055z M20.488 9H15V3.512A9.025 9.025 0 0120.488 9z"),
    ("/en/how-to-calculate-dividends/", "How to calculate dividends",
     "The formulas behind the calculator, worked through by hand: annual dividend, tax in Norway and "
     "abroad, and what reinvesting does over 20 years.",
     "M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18"
     "s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13"
     "C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253"),
]


# Sidens egen h2-regel ligger utenfor @layer og slår Tailwind-klassene, og
# kortet er en lenke. Kortene skal se ut som på /verktoy/.
_VERKTOY_STIL = """
  <style>
    a.verktoy-kort { color: inherit; text-decoration: none; }
    a.verktoy-kort h2 { font-size: 1rem; font-weight: 600; margin: 0; color: #111827; }
    .dark a.verktoy-kort h2 { color: #f3f4f6; }
    a.verktoy-kort:hover h2 { color: #275f45; }
    .dark a.verktoy-kort:hover h2 { color: #6fa98a; }
  </style>"""


def verktoy_side_en():
    """/en/tools/ som HTML."""
    kort = []
    for url, navn, tekst, sti in VERKTOY_EN:
        kort.append(f"""    <a href="{url}" class="verktoy-kort {_KORT}">
      <div class="flex items-start gap-4">
        <div class="shrink-0 w-10 h-10 rounded-lg bg-slate-100 dark:bg-slate-800 flex items-center justify-center text-slate-600 dark:text-slate-300">
          <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="{sti}"/></svg>
        </div>
        <div>
          <h2 class="font-semibold text-base group-hover:text-green-700 dark:group-hover:text-green-400 transition-colors">{navn}</h2>
          <p class="text-sm text-gray-500 dark:text-gray-400 mt-1 leading-relaxed">{tekst}</p>
          <span class="inline-flex items-center gap-1 mt-3 text-xs font-medium text-green-700 dark:text-green-400">Open {_PIL}</span>
        </div>
      </div>
    </a>""")
    innhold = f"""{_H1.format("Tools for dividend investors")}
{_INGRESS.format("Free calculators for investors in Norwegian dividend stocks on Oslo Børs. They run in "
                 "your browser, and nothing you enter is sent anywhere.")}
  <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-10">
{chr(10).join(kort)}
  </div>
  <section class="space-y-4 text-sm leading-relaxed text-gray-600 dark:text-gray-400 les mb-8">
    <h2 class="text-lg font-bold text-gray-900 dark:text-gray-100">Which tool answers which question?</h2>
    <p>The <a href="/en/tools/dividend-calculator/" class="{_LENKE}">dividend calculator</a> answers
    «what will I be paid, and what does it grow into?». It shows the difference between taking the
    dividend out and reinvesting it, which is small in the first year and large after twenty.</p>
    <p><a href="/en/tools/sector-rebalancing/" class="{_LENKE}">Sector rebalancing</a> answers «is my
    portfolio as spread as I think?». Norwegian dividend stocks are heavily weighted towards a few
    sectors, so the answer is often a surprise.</p>
    <p>To see which yields the companies actually pay today, go to the
    <a href="/en/stocks/" class="{_LENKE}">Norwegian dividend stocks</a> or the
    <a href="/en/stocks/highest-yield/" class="{_LENKE}">highest-yield list</a>.</p>
    <p>Three more tools assume Norwegian tax rules and are only in Norwegian: a
    <a href="/verktoy/utbytteskatt/" hreflang="nb" class="{_LENKE}">dividend tax calculator</a>, a
    <a href="/verktoy/fire-kalkulator/" hreflang="nb" class="{_LENKE}">FIRE calculator</a> and a
    comparison of <a href="/verktoy/huslan-vs-investering/" hreflang="nb" class="{_LENKE}">paying down
    a mortgage against investing</a>.</p>
  </section>"""
    smule, ld = _smule([("Tools", VERKTOY_URL)])
    return _dokument("Dividend calculators and tools | exday.no",
                     "Free tools for Norwegian dividend stocks: a dividend calculator with reinvestment "
                     "and your own tax rate, and a sector rebalancing calculator.",
                     VERKTOY_URL, VERKTOY_NB, ld, f"  {smule}\n{innhold}",
                     ekstra_head=_VERKTOY_STIL)


def generer_verktoy_en(root_dir):
    mappe = os.path.join(root_dir, "en", "tools")
    os.makedirs(mappe, exist_ok=True)
    with open(os.path.join(mappe, "index.html"), "w", encoding="utf-8") as f:
        f.write(verktoy_side_en())


# ── Artikkeloversikten (2026-12-22) ────────────────────────────────────────
#
# /en/articles/ viser artiklene som finnes på engelsk, nyeste først etter
# datePublished i den norske. Kortene bygges av FASTE_SIDER, så en ny oversatt
# artikkel står der av seg selv.

def artikler_en():
    """[(slug, oppføring, publiseringsdato)] for de oversatte artiklene, nyeste først."""
    ut = [(slug, cfg, _artikkel_deler(slug, cfg)[1].get("datePublished", ""))
          for slug, cfg in FASTE_SIDER.items() if cfg.get("artikkel") and har_fast_side_en(slug)]
    return sorted(ut, key=lambda x: x[2], reverse=True)


def artikler_side_en():
    """/en/articles/ som HTML."""
    kort = "\n".join(
        f"""    <a href="/en/{slug}/" class="verktoy-kort {_KORT}">
      <h2 class="font-semibold text-base group-hover:text-green-700 dark:group-hover:text-green-400 transition-colors">{html.escape(cfg["artikkel"])}</h2>
      <p class="text-sm text-gray-500 dark:text-gray-400 mt-1 leading-relaxed">{html.escape(cfg["beskr"])}</p>
      <p class="text-xs text-gray-500 dark:text-gray-400 mt-3">{dato(pub)}</p>
    </a>""" for slug, cfg, pub in artikler_en())
    innhold = f"""{_H1.format("Articles about Norwegian dividend stocks")}
{_INGRESS.format("Guides to dividends on Oslo Børs: the dates, the tax, the figures and the sectors. "
                 "They are translated from Norwegian.")}
  <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-10">
{kort}
  </div>"""
    smule, ld = _smule([("Articles", ARTIKLER_URL)])
    return _dokument("Articles on dividends and Oslo Børs | exday.no",
                     "Guides to Norwegian dividend stocks: ex-dividend dates, yield, tax in Norway, the share "
                     "savings account, savings banks and shipping.",
                     ARTIKLER_URL, "/artikler/", ld, f"  {smule}\n{innhold}", ekstra_head=_VERKTOY_STIL)


def generer_artikler_en(root_dir):
    mappe = os.path.join(root_dir, "en", "articles")
    os.makedirs(mappe, exist_ok=True)
    with open(os.path.join(mappe, "index.html"), "w", encoding="utf-8") as f:
        f.write(artikler_side_en())


# ── Utbyttekalenderen (trinn 3, 2026-12-12) ────────────────────────────────
#
# /en/dividend-calendar/ med de samme radene som /utbyttekalender/
# (fs.kalender_rader()), som ferdig HTML-tabell uten skript, og en egen
# abonnerbar .ics-fil på engelsk. Ingenting her trenger oversettelse, så siden
# finnes alltid. Filter og sortering i assets/utbyttekalender.js er norske og
# er ikke med.

KALENDER_URL = "/en/dividend-calendar/"
KALENDER_NB = "/utbyttekalender/"
_KAL_STATUS_EN = {"foreslatt": "Proposed", "vedtatt": "Approved", "betalt": "Paid"}
_UKEDAG_EN = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def kalenderaar_en(today):
    """«2026», eller «2026 and 2027» i de samme månedene som den norske siden."""
    return " and ".join(str(a) for a in fs.kalenderaar(today))


def kalender_tittel_en(today):
    return f"Oslo Børs dividend calendar {kalenderaar_en(today)}: ex-dividend dates"


def kalender_meta_en(today):
    """Uten tall som flytter seg, som den norske (kalender_meta())."""
    tekst = (f"Every ex-dividend date on Oslo Børs in {kalenderaar_en(today)} with the dividend "
             "per share, the last day to buy and the payment date.")
    if len(tekst + " Updated daily.") <= 155:
        tekst += " Updated daily."
    return tekst[:155]


def _kort_dato_en(d):
    """«Thu 17 Dec»."""
    return f"{_UKEDAG_EN[d.weekday()]} {d.day} {MND_EN[d.month - 1]}"


def _kal_tid(d):
    return f'<time datetime="{d.isoformat()}">{dato(d.isoformat())}</time>' if d else "—"


def _kal_belop_en(r):
    return belop(r["belop"], r["valuta"] or "NOK") if r["belop"] else "—"


def _aksjelenke_en(ticker, aksje):
    """(href, hreflang-attributt, merke) til den engelske siden, ellers den norske."""
    if aksje and fs.har_engelsk_side(aksje):
        return url_en(ticker), "", ""
    return url_nb(ticker), ' hreflang="nb"', " (Norwegian page)"


def _kal_rad_en(r, aksje):
    href, hl, merke = _aksjelenke_en(r["ticker"], aksje)
    sektor = SEKTOR_EN.get(r["sektor"], "")
    if sektor and fs.engelsk_sektorside(r["sektor"]):
        sektor = f'<a href="{url_sektor_en(r["sektor"])}">{sektor}</a>'
    status = r["status"]
    return (f'<tr><td class="kal-selskap"><a href="{href}"{hl}><span class="tett-ticker">{r["ticker"]}</span>'
            f'<span class="tett-navn">{html.escape(r["navn"])}{merke}</span></a></td>'
            f'<td>{_kal_tid(r["ex"])}</td><td>{_kal_tid(r["kjop"])}</td>'
            f'<td class="tall">{html.escape(_kal_belop_en(r))}</td>'
            f'<td class="tall tett-yield">{pst(r["yield"]) if r["yield"] else "—"}</td>'
            f'<td>{_kal_tid(r["betaling"])}</td>'
            f'<td class="kal-status kal-status-{status}">{_KAL_STATUS_EN[status]}</td>'
            f'<td>{FREKVENS_EN.get(r["frekvens"], "—")}</td>'
            f'<td class="kal-sektor tett-sektor">{sektor or "—"}</td></tr>')


def kalender_side_en(aksjer, today, hentet=None):
    """Hele /en/dividend-calendar/ som HTML."""
    today = datetime.date.fromisoformat(str(today)[:10])
    per_ticker = {a.get("ticker"): a for a in aksjer}
    rader = fs.kalender_rader(aksjer, today)
    aar = kalenderaar_en(today)
    tabell_aar = " and ".join(str(a) for a in fs.tabellaar(today))
    fjor = fs.kalender_fjorrader(aksjer, today)
    slutt = today + datetime.timedelta(days=fs.KAL_NESTE_DAGER)
    uka = [r for r in rader if today < r["ex"] <= slutt]
    kommende = sum(1 for r in rader if r["kommende"])

    if uka:
        linjer = []
        for r in uka:
            href, hl, merke = _aksjelenke_en(r["ticker"], per_ticker.get(r["ticker"]))
            bel = (f"{html.escape(_kal_belop_en(r))} per share" if r["belop"]
                   else "no amount in kroner announced yet")
            forslag = " · proposed, not yet approved" if r["status"] == "foreslatt" else ""
            linjer.append(
                '        <li class="kal-uke-rad">'
                f'<a href="{href}"{hl} class="kal-navn font-semibold text-gray-900 dark:text-gray-100 '
                f'hover:underline">{html.escape(r["navn"])}</a>{merke} '
                f'<span class="text-gray-500 dark:text-gray-400">{r["ticker"]}</span>'
                f'<br><span class="text-xs text-gray-600 dark:text-gray-400">{bel} · '
                f'ex {_kort_dato_en(r["ex"])} · buy by {_kort_dato_en(r["kjop"])}{forslag}</span></li>')
        uke = ('      <ul class="grid gap-3 sm:grid-cols-2 text-sm">\n'
               + "\n".join(linjer) + "\n      </ul>")
    else:
        neste = next((r for r in rader if r["ex"] > slutt), None)
        tekst = ""
        if neste:
            href, hl, merke = _aksjelenke_en(neste["ticker"], per_ticker.get(neste["ticker"]))
            tekst = (f' The next is <a href="{href}"{hl} class="text-green-700 dark:text-green-400 '
                     f'hover:underline">{html.escape(neste["navn"])}</a>{merke} on '
                     f'{_kort_dato_en(neste["ex"])}.')
        uke = ('      <p class="text-sm text-gray-600 dark:text-gray-400">No ex-dividend dates in '
               'the next seven days.' + tekst + "</p>")

    hentet_tekst = f" Figures fetched {hentet_dato(hentet)}." if hentet_dato(hentet) else ""
    hode = "".join(
        '<th scope="col"' + (' class="tall"' if k in ("utbytte", "yield") else "") + f">{t}</th>"
        for k, t in (("aksje", "Stock"), ("ex", "Ex-dividend date"), ("kjop", "Last day to buy"),
                     ("utbytte", "Dividend per share"), ("yield", "Yield"), ("betaling", "Payment"),
                     ("status", "Status"), ("frekvens", "Frequency"), ("sektor", "Sector")))
    tabell = "\n".join(_kal_rad_en(r, per_ticker.get(r["ticker"])) for r in rader)
    passerte = len(rader) - kommende
    if passerte:
        oppsummering = (f"{len(rader)} ex-dividend dates: {kommende} upcoming, earliest first, "
                        f"and {passerte} past, most recent first.")
    else:   # de første dagene i januar
        oppsummering = ("1 upcoming ex-dividend date." if kommende == 1
                        else f"{kommende} upcoming ex-dividend dates, earliest first.")
    snarvei = fjor_html = ""
    if fjor:
        snarvei = "\n" + fs.kalender_snarveier(
            [("kal-tittel", f"Ex-dividend dates {today.year}"),
             ("kal-fjor-tittel", f"Ex-dividend dates {today.year - 1}")], "Shortcuts in the calendar")
        fjor_rader = "\n".join(_kal_rad_en(r, per_ticker.get(r["ticker"])) for r in fjor)
        fjor_html = f"""
    <section class="space-y-3" aria-labelledby="kal-fjor-tittel">
      <h2 id="kal-fjor-tittel" class="text-lg font-bold text-gray-900 dark:text-gray-100">Ex-dividend dates and dividends in {today.year - 1}</h2>
      <p class="text-sm text-gray-600 dark:text-gray-400 les">These dividends went ex last year. The dates
      for {today.year} often come at about the same time of year, but the amounts can differ. The
      yield is today's dividend yield, not last year's.</p>
      <details class="text-sm"><summary class="cursor-pointer py-3 text-green-700 dark:text-green-400">Show all {len(fjor)} ex-dividend dates in {today.year - 1}</summary>
      <div class="kal-ramme tabell-ramme tett-ramme">
      <table class="kal-tabell tett-tabell tabell-fast tett-stablet" aria-label="Ex-dividend dates on Oslo Børs {today.year - 1}">
      <thead><tr>{hode}</tr></thead>
      <tbody>
{fjor_rader}
      </tbody></table></div></details>
    </section>"""
    smule, ld = _smule([("Dividend calendar", KALENDER_URL)])
    lenke = 'class="text-green-700 dark:text-green-400 hover:underline"'
    ekstra = []
    if har_fast_side_en(EX_ARTIKKEL):
        ekstra.append(f'New to this? Read <a href="/en/{EX_ARTIKKEL}/" {lenke}>what the '
                      'ex-dividend date is and how T+2 settlement works</a>.')
    if har_fast_side_en(VEDTAK_ARTIKKEL):
        ekstra.append(f'Why the calendar fills up from February, and what «Proposed» means: '
                      f'<a href="/en/{VEDTAK_ARTIKKEL}/" {lenke}>how dividends are proposed and '
                      'approved</a>.')
    ekstra.append('Most dividends are announced with the quarterly results. See when each company '
                  f'reports in the <a href="{RAPPORTKALENDER_URL}" {lenke}>report calendar</a>.')
    uka_lenke = ""
    if har_fast_side_en("this-week"):
        uka_lenke = ('      <p class="text-xs text-gray-500 dark:text-gray-400">See also '
                     f'<a href="/en/this-week/" {lenke}>this week on Oslo Børs</a> with payments '
                     'and reports.</p>\n')
    ekstra_html = "\n".join(
        f'      <p class="text-sm text-gray-600 dark:text-gray-400 les">{t}</p>' for t in ekstra)
    # Samme oppbygging og klasser som lag_kalender_kropp() på /utbyttekalender/
    # (designreviewet 21.12.2026): topp, kort med de neste sju dagene, tabellen.
    innhold = f"""<main class="side-bred py-6 space-y-8 kal-side">
    <div class="space-y-3 max-w-3xl">
      {smule}
      <h1 class="side-h1">Dividend calendar {aar}</h1>
      <p class="text-sm sm:text-base text-gray-600 dark:text-gray-400 leading-relaxed les">You must
      own the shares before the ex-dividend date to receive the dividend, so the last day to buy is
      the trading day before. This is every ex-dividend date on Oslo Børs and Euronext Growth this
      year, with the amount per share, the last day to buy and the payment date. The money usually
      reaches the account one to two weeks after the ex-dividend date.</p>
{fs.kalender_abonnement('https://exday.no' + KALENDER_URL + 'exday.ics', 'en')}{snarvei}
    </div>
    <section class="rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-5 space-y-3" aria-labelledby="kal-uke-tittel">
      <h2 id="kal-uke-tittel" class="text-lg font-bold text-gray-900 dark:text-gray-100">Ex-dividend dates in the next seven days</h2>
{uke}
{uka_lenke}    </section>
    <section class="space-y-3" aria-labelledby="kal-tittel">
      <h2 id="kal-tittel" class="text-lg font-bold text-gray-900 dark:text-gray-100">All ex-dividend dates {tabell_aar}</h2>
      <p class="text-sm text-gray-600 dark:text-gray-400 les">{oppsummering}{hentet_tekst}</p>
      <div class="kal-ramme tabell-ramme tett-ramme">
      <table class="kal-tabell tett-tabell tabell-fast tett-stablet" aria-label="Ex-dividend dates on Oslo Børs {tabell_aar}">
      <thead><tr>{hode}</tr></thead>
      <tbody>
{tabell}
      </tbody></table></div>
      <p class="text-xs text-gray-500 dark:text-gray-400 les">The dividend is per share, in the
      currency the company announced. Past amounts are in Norwegian kroner, as they were paid. The
      yield is the stock's annual dividend at today's price, not the yield of the single payment.
      «Paid» without a known payment date means the ex-dividend date is more than
      {fs.KAL_BETALT_ETTER_DAGER} days old. Investors outside Norway pay withholding tax on the
      dividend; each company page explains it.</p>
    </section>{fjor_html}
    <section class="space-y-3">
{ekstra_html}
    </section>
  </main>"""
    return _dokument(kalender_tittel_en(today), kalender_meta_en(today), KALENDER_URL,
                     KALENDER_NB, ld, innhold, ramme=False, ekstra_head=_KALENDER_STIL)


_KALENDER_STIL = """
  <style>
    /* CSS_BASIS og CSS har ulagde regler for h2, p og a som ellers slår
       Tailwind-klassene og gjør siden ulik /utbyttekalender/. */
    .kal-side h2 { font-size: 1.125rem; line-height: 1.75rem; margin: 0; }
    .kal-side p { line-height: revert-layer; }
    .kal-side a.kal-navn { color: #111827; text-decoration: none; }
    .dark .kal-side a.kal-navn { color: #f3f4f6; }
    .kal-side a.kal-navn:hover { text-decoration: underline; }
  </style>"""


def kalender_ics_en(aksjer, today):
    """Abonnerbar kalender på engelsk, samme form som fs.lag_kalender_ics()."""
    today = datetime.date.fromisoformat(str(today)[:10])
    per_ticker = {a.get("ticker"): a for a in aksjer}
    linjer = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//exday.no//Dividend calendar//EN",
              "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "X-WR-CALNAME:Dividend calendar exday.no",
              "X-PUBLISHED-TTL:PT12H"]
    for r in sorted(fs.kalender_rader(aksjer, today), key=lambda r: (r["ex"], r["ticker"])):
        ex = r["ex"]
        href = _aksjelenke_en(r["ticker"], per_ticker.get(r["ticker"]))[0]
        bel = _kal_belop_en(r) if r["belop"] else ""
        beskr = "\n".join(x for x in [
            f"Last day to buy with the right to the dividend: {dato(r['kjop'].isoformat())}.",
            f"Dividend: {bel} per share." if bel else "",
            "The dividend is proposed, not yet approved." if r["status"] == "foreslatt" else "",
            f"Payment: {dato(r['betaling'].isoformat())}." if r["betaling"] else "",
            f"https://exday.no{href}"] if x)
        tittel = f"Ex-dividend {r['navn']} ({r['ticker']})" + (f" {bel}" if bel else "")
        linjer += [
            "BEGIN:VEVENT", f"UID:{r['ticker']}-{ex:%Y%m%d}-en@exday.no",
            f"DTSTAMP:{today:%Y%m%d}T000000Z",
            f"DTSTART;VALUE=DATE:{ex:%Y%m%d}",
            f"DTEND;VALUE=DATE:{ex + datetime.timedelta(days=1):%Y%m%d}",
            f"SUMMARY:{fs._ics_tekst(tittel)}", f"DESCRIPTION:{fs._ics_tekst(beskr)}",
            f"URL:https://exday.no{href}",
            "BEGIN:VALARM", "ACTION:DISPLAY",
            "DESCRIPTION:" + fs._ics_tekst(f"Buy {r['ticker']} by tomorrow to receive the dividend"),
            f"TRIGGER:-PT{((ex - r['kjop']).days + 1) * 24 - 9}H", "END:VALARM", "END:VEVENT"]
    linjer.append("END:VCALENDAR")
    return "\r\n".join(fs._ics_brett(l) for l in linjer) + "\r\n"


def generer_kalender_en(aksjer, root_dir, today, hentet=None):
    """Skriver /en/dividend-calendar/index.html og exday.ics."""
    mappe = os.path.join(root_dir, "en", "dividend-calendar")
    os.makedirs(mappe, exist_ok=True)
    with open(os.path.join(mappe, "index.html"), "w", encoding="utf-8") as f:
        f.write(kalender_side_en(aksjer, today, hentet))
    with open(os.path.join(mappe, "exday.ics"), "w", encoding="utf-8", newline="") as f:
        f.write(kalender_ics_en(aksjer, today))


def generer_engelske_sider(aksjer, root_dir, today):
    """Skriver /en/stocks/ og én side per aksje med har_engelsk_side(),
    største først, sektorsidene under /en/stocks/sectors/, og fjerner sider
    for tickere som ikke lenger er med."""
    import shutil
    med = sorted((a for a in aksjer if fs.har_engelsk_side(a)),
                 key=lambda x: -(x.get("markedsverdi_mrd") or 0))
    ut = os.path.join(root_dir, "en", "stocks")
    os.makedirs(ut, exist_ok=True)
    import kvartalsrapport as kr
    alle = kr.les_rapporter(root_dir)
    sektorer_map = {}
    for x in aksjer:
        sektorer_map.setdefault(x.get("sektor"), []).append(x)
    kurs, priser = fs.tett_kursdata(aksjer, root_dir)
    import delingsbilder
    delingsbilder.lag_bilder(med, root_dir, sprak="en")
    for a in med:
        mappe = os.path.join(ut, a["ticker"])
        os.makedirs(mappe, exist_ok=True)
        with open(os.path.join(mappe, "index.html"), "w", encoding="utf-8") as f:
            f.write(aksje_side_en(a, today, alle, sektorer_map.get(a.get("sektor"), [])))
        rapporter, rmappe = rapporter_en(a["ticker"], alle), os.path.join(mappe, "reports")
        if rapporter:
            os.makedirs(rmappe, exist_ok=True)
            with open(os.path.join(rmappe, "index.html"), "w", encoding="utf-8") as f:
                f.write(rapport_side_en(a, rapporter, today))
        elif os.path.isdir(rmappe):
            shutil.rmtree(rmappe)
    with open(os.path.join(ut, "index.html"), "w", encoding="utf-8") as f:
        f.write(oversikt_side_en(aksjer, today, kurs, priser))
    sektorer = generer_sektorsider_en(aksjer, root_dir, today, kurs, priser)
    faste = generer_faste_sider_en(aksjer, root_dir)
    generer_kalender_en(aksjer, root_dir, today, fs.DATA_SIST_OPPDATERT)
    lister = generer_topplister_en(aksjer, root_dir, today, kurs, priser)
    generer_rapportkalender_en(aksjer, root_dir, today)
    generer_forside_en(aksjer, root_dir, today)
    generer_verktoy_en(root_dir)
    generer_artikler_en(root_dir)
    beholdes = {a["ticker"] for a in med} | {"sectors"} | set(lister)
    for navn in os.listdir(ut):
        sti = os.path.join(ut, navn)
        if os.path.isdir(sti) and navn not in beholdes:
            shutil.rmtree(sti)
    print(f"Engelske sider: {len(med)} aksjer, {len(sektorer)} sektorer, "
          f"{len(faste)} faste sider, {len(lister)} topplister + kalender og oversikter")
    return [a["ticker"] for a in med]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ut", required=True, help="Rotkatalogen sidene skrives under (en/stocks/…)")
    p.add_argument("--dato", default=None, help="Dagens dato, ÅÅÅÅ-MM-DD (for tester)")
    args = p.parse_args()
    with open(os.path.join(ROT, "data", "aksjer.json"), encoding="utf-8") as f:
        data = json.load(f)
    generer_engelske_sider(data["aksjer"], args.ut, args.dato or datetime.date.today().isoformat())


if __name__ == "__main__":
    main()
