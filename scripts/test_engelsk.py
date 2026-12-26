"""Tester for de engelske aksjesidene (scripts/engelsk.py). Ingen nettverk."""
import datetime
import html
import json
import os
import re
import sys
import unittest
import unittest.mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engelsk as en  # noqa: E402
import fetch_stocks as fs  # noqa: E402

ROT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DAG = datetime.date(2026, 11, 27)


def _data():
    with open(os.path.join(ROT, "data", "aksjer.json"), encoding="utf-8") as f:
        return json.load(f)["aksjer"]


def _synlig_tekst(side):
    kropp = re.split(r"<body[^>]*>", side, 1)[1]
    kropp = re.sub(r"<script.*?</script>|<style.*?</style>", " ", kropp, flags=re.S)
    # Lenker merket lang="nb" er norske med vilje («Norsk»).
    kropp = re.sub(r'<a [^>]*lang="nb"[^>]*>.*?</a>', " ", kropp, flags=re.S)
    return html.unescape(re.sub(r"<[^>]+>", " ", kropp))


class TestOrdliste(unittest.TestCase):
    def test_alle_verdier_i_katalogen_er_oversatt(self):
        for a in _data():
            if a.get("sektor"):
                self.assertIn(a["sektor"], en.SEKTOR_EN, a["ticker"])
            if a.get("frekvens"):
                self.assertIn(a["frekvens"], en.FREKVENS_EN, a["ticker"])
            if a.get("inkorporeringsland"):
                self.assertIn(a["inkorporeringsland"], en.LAND_EN, a["ticker"])
            if (a.get("hendelse") or {}).get("type"):
                self.assertIn(fs.HENDELSE_TITTEL[a["hendelse"]["type"]], en.SETNINGER_EN, a["ticker"])

    def test_arsratemerket_finnes_der_det_norske_finnes(self):
        for kilde in ["betalt_12m", "siste_utbetalinger", "kunngjort", "betalt_og_kunngjort",
                      "pause", "kun_engangs", None, "annet"]:
            for ekstra in (False, True):
                a = {"arsrate_kilde": kilde, "arsrate_antall": 4, "arsrate_ekstra_trukket": ekstra}
                self.assertEqual(bool(fs.arsrate_merke(a)), bool(en.arsrate_merke_en(a)), kilde)


class TestFormat(unittest.TestCase):
    def test_tall_og_datoer(self):
        self.assertEqual(en.nf(1234.5), "1,234.50")
        self.assertEqual(en.pst(4.031), "4.03%")
        self.assertEqual(en.dato("2027-02-15"), "15 Feb 2027")
        self.assertEqual(en.belop(15.3), "NOK 15.30")
        self.assertEqual(en.belop(0.375), "NOK 0.375")
        self.assertEqual(en.maaneder([11, 2, 5]), "February, May and November")


class TestSide(unittest.TestCase):
    def test_hele_katalogen_uten_norsk_tekst(self):
        norsk = re.compile(r"\b(utbytte\w*|aksje\w*|og|siste|årlig|kvartalsvis|halvårlig|"
                           r"betalt|kr|hittil|selskapet|ingen|mnd)\b", re.I)
        for a in _data():
            side = en.aksje_side_en(a, DAG)
            tekst = _synlig_tekst(side).replace("Oslo Børs", "")
            # Selskapsnavn er egennavn («Høland og Setskog Sparebank»).
            import oversett
            navn_liste = [en.navn_en(a), en.kort_navn(a), *oversett.ordliste().get("egennavn", [])]
            for navn in sorted(navn_liste, key=len, reverse=True):
                tekst = tekst.replace(navn, "")
            treff = norsk.findall(tekst)
            self.assertEqual(treff, [], f"{a['ticker']}: {treff[:5]}")

    def test_hode(self):
        a = next(x for x in _data() if x["ticker"] == "EQNR")
        side = en.aksje_side_en(a, DAG)
        self.assertIn('<html lang="en">', side)
        self.assertNotIn("noindex", side)
        self.assertIn('href="https://exday.no/en/stocks/EQNR/"', side)
        self.assertIn('hreflang="nb" href="https://exday.no/aksjer/EQNR/"', side)
        self.assertIn("localStorage.getItem('tema')!=='light'", side)

    def test_kildeskatt_etter_hjemland(self):
        a = {"navn": "Test ASA", "inkorporeringsland": "Norge"}
        self.assertIn("25%", en.skatt(a))
        a["inkorporeringsland"] = "Bermuda"
        self.assertIn("Bermuda does not withhold", en.skatt(a))
        a["inkorporeringsland"] = "Sverige"
        self.assertIn("rules of Sweden apply", en.skatt(a))
        self.assertNotIn("  ", en.skatt(a))
        # Ingen avtalesats som Skatteetaten ikke oppgir.
        self.assertNotIn("15%", en.skatt({"navn": "X ASA"}))



# De 30 sidene fra den begrensede lanseringen 2026-11-28. Regelen som kom
# 2026-12-12 skal ikke ta bort noen av dem.
LANSERT = ("EQNR", "DNB", "KOG", "AKRBP", "TEL", "GJF", "NHY", "MOWI", "VAR", "FRO",
           "ORK", "YAR", "SB1NO", "STB", "SALM", "AKER", "WAWI", "CMBTO", "HAFNI", "VEND",
           "PROT", "WWI", "SBNOR", "BWLPG", "DOF", "MING", "VEI", "HAUTO", "OET", "SPOL")


class TestLansering(unittest.TestCase):
    """Hvilke aksjer som får engelsk side (fetch_stocks.har_engelsk_side())."""

    def _rad(self, t):
        return next(a for a in _data() if a["ticker"] == t)

    def test_de_lanserte_sidene_staar(self):
        med = {a["ticker"] for a in _data() if fs.har_engelsk_side(a)}
        self.assertEqual([t for t in LANSERT if t not in med], [])

    def test_ingen_side_uten_oversatt_selskapstekst(self):
        # En side med bare tall og maltekst er mønsteret AdSense avviste.
        oversatt = fs.engelsk_oversatte()
        feil = [a["ticker"] for a in _data() if fs.har_engelsk_side(a) and a["ticker"] not in oversatt]
        self.assertEqual(feil, [])
        a = dict(self._rad("EQNR"), ticker="UOVERSATT")
        self.assertTrue(fs.kan_faa_engelsk_side(a))
        self.assertFalse(fs.har_engelsk_side(a))

    def test_b_aksjer_uten_bevis_og_selskaper_paa_vei_ut_faar_ingen_side(self):
        wwi = self._rad("WWI")
        self.assertFalse(fs.kan_faa_engelsk_side(dict(wwi, ticker="WWIB")))
        self.assertFalse(fs.kan_faa_engelsk_side(dict(wwi, ticker="ODFB")))
        tom = {"ticker": "EQNR", "utbytte_yield": 0, "ar_med_utbytte": 0, "historiske_utbytter": []}
        self.assertTrue(fs.uten_utbyttebevis(tom))
        self.assertFalse(fs.har_engelsk_side(tom))
        h = {"type": "fusjon", "dato": "2026-12-01", "tekst": "Skal slås sammen."}
        self.assertFalse(fs.har_engelsk_side(dict(self._rad("EQNR"), hendelse=h)))
        # SUBC er oversatt, men skal fusjonere med Saipem.
        self.assertIn("SUBC", fs.engelsk_oversatte())
        self.assertFalse(fs.har_engelsk_side(self._rad("SUBC")))

    def test_utdatert_oversettelse_beholder_siden(self):
        # Rettes den norske teksten, står siden; bare «About the company» faller bort.
        a = dict(self._rad("EQNR"), beskrivelse="En helt ny norsk tekst om selskapet.")
        self.assertTrue(fs.har_engelsk_side(a))

    def test_koen_tar_bare_med_selskaper_som_kan_faa_side(self):
        import oversett
        koen = {n for art, n, _ in oversett.ko(500) if art == "selskap"}
        rader = {a["ticker"]: a for a in _data()}
        self.assertEqual([t for t in koen if not fs.kan_faa_engelsk_side(rader[t])], [])

    def test_generering_rydder_og_lager_oversikt(self):
        import tempfile
        rot = tempfile.mkdtemp()
        gammel = os.path.join(rot, "en", "stocks", "UTGAATT")
        os.makedirs(gammel)
        data = [a for a in _data() if a["ticker"] in ("EQNR", "DNB", "ZZZ")]
        laget = en.generer_engelske_sider(data, rot, DAG)
        self.assertEqual(laget, ["EQNR", "DNB"])
        self.assertFalse(os.path.exists(gammel))
        with open(os.path.join(rot, "en", "stocks", "index.html"), encoding="utf-8") as f:
            oversikt = f.read()
        self.assertIn('href="/en/stocks/EQNR/"', oversikt)
        self.assertIn('hreflang="nb" href="https://exday.no/aksjer/"', oversikt)
        tekst = _synlig_tekst(oversikt)
        self.assertEqual(re.findall(r"\b(utbytte|aksje\w*|og|siste)\b", tekst.replace("Oslo Børs", "")), [])

    def test_norsk_side_peker_til_engelsk(self):
        a = next(x for x in _data() if x["ticker"] == "EQNR")
        side = fs._aksje_side_html(a, DAG.isoformat())
        self.assertIn('hreflang="en" href="https://exday.no/en/stocks/EQNR/"', side)
        # Språkknappen i menyen tar over for lenken «In English» (2026-12-13).
        self.assertNotIn("In English", side)
        b = next(x for x in _data() if not fs.har_engelsk_side(x))
        self.assertNotIn("/en/stocks/", fs._aksje_side_html(b, DAG.isoformat()))


class TestSektorsiderEn(unittest.TestCase):
    """/en/stocks/sectors/ (trinn 1 av den engelske utvidelsen, 2026-12-12)."""

    def test_alle_sektorer_med_oversatt_tekst_faar_side(self):
        import tempfile
        rot = tempfile.mkdtemp()
        gammel = os.path.join(rot, "en", "stocks", "sectors", "utgaatt")
        os.makedirs(gammel)
        data = _data()
        en.generer_engelske_sider(data, rot, DAG)
        self.assertFalse(os.path.exists(gammel))
        i_bruk = {a["sektor"] for a in data if a.get("sektor")}
        for s in i_bruk:
            self.assertTrue(fs.engelsk_sektorside(s), s)
            sti = os.path.join(rot, "en", "stocks", "sectors", en.sektor_slug_en(s), "index.html")
            self.assertTrue(os.path.isfile(sti), s)
        # Aksjeryddingen tar ikke sektormappen.
        self.assertTrue(os.path.isfile(os.path.join(rot, "en", "stocks", "sectors", "index.html")))

    def test_ingen_norsk_tekst(self):
        data = _data()
        import oversett
        egennavn = oversett.ordliste().get("egennavn", [])
        norsk = re.compile(r"\b(utbytte\w*|aksje\w*|og|siste|årlig|kvartalsvis|selskapet|ingen)\b", re.I)
        sider = [en.sektorer_side_en({s: [a for a in data if a.get("sektor") == s]
                                      for s in {a["sektor"] for a in data}}, DAG)]
        for s in {a["sektor"] for a in data}:
            sider.append(en.sektor_side_en(s, [a for a in data if a.get("sektor") == s], DAG))
        navn = sorted({en.kort_navn(a) for a in data} | set(egennavn), key=len, reverse=True)
        for side in sider:
            tekst = _synlig_tekst(side).replace("Oslo Børs", "")
            for n in navn:
                tekst = tekst.replace(n, "")
            self.assertEqual(norsk.findall(tekst), [])

    def test_tabellen_har_hele_sektoren_og_lenker_riktig(self):
        data = _data()
        energi = [a for a in data if a.get("sektor") == "Energi"]
        side = en.sektor_side_en("Energi", energi, DAG)
        for a in energi:
            if fs.har_engelsk_side(a):
                self.assertIn(f'href="/en/stocks/{a["ticker"]}/"', side)
            else:
                self.assertIn(f'href="/aksjer/{a["ticker"]}/" hreflang="nb"', side)
        self.assertIn('hreflang="nb" href="https://exday.no/aksjer/sektor/energi/"', side)
        self.assertIn("How dividends work in energy", side)

    def test_norsk_og_engelsk_peker_paa_hverandre(self):
        data = _data()
        a = next(x for x in data if x["ticker"] == "EQNR")
        self.assertIn('href="/en/stocks/sectors/energy/"', en.aksje_side_en(a, DAG))
        self.assertEqual(fs.engelsk_sektor_sti("Energi"), "/en/stocks/sectors/energy/")
        self.assertIsNone(fs.engelsk_sektor_sti("Ukjent sektor"))
        oversikt = en.oversikt_side_en([x for x in data if fs.har_engelsk_side(x)], DAG)
        self.assertIn('<a href="/en/stocks/sectors/energy/">Energy</a>', oversikt)


class TestTopplisterEn(unittest.TestCase):
    """De fire topplistene på engelsk (trinn 4, 2026-12-12)."""

    def test_samme_aksjer_som_de_norske_listene(self):
        data = _data()
        for slug in en.TOPPLISTER_EN:
            side = en.toppliste_side_en(slug, data, DAG)
            tickere = re.findall(r'tett-ticker">([^<]+)<', side)
            self.assertEqual(tickere, [a["ticker"] for a in fs.toppliste_utvalg(data, slug)], slug)
            self.assertTrue(all(fs.i_rangering(a) for a in fs.toppliste_utvalg(data, slug)))

    def test_sidene_skrives_og_ryddes_ikke_bort(self):
        import tempfile
        rot = tempfile.mkdtemp()
        en.generer_engelske_sider(_data(), rot, DAG)
        for cfg in en.TOPPLISTER_EN.values():
            self.assertTrue(os.path.isfile(os.path.join(rot, "en", "stocks", cfg["slug"], "index.html")))
            self.assertEqual(cfg["slug"], cfg["slug"].lower())

    def test_tittel_og_tekst(self):
        data = _data()
        import oversett
        norsk = re.compile(r"\b(utbytte\w*|aksje\w*|og|siste|årlig|selskapet|ingen)\b", re.I)
        navn = sorted({en.kort_navn(a) for a in data} | set(oversett.ordliste().get("egennavn", [])),
                      key=len, reverse=True)
        for slug in en.TOPPLISTER_EN:
            side = en.toppliste_side_en(slug, data, DAG)
            tittel = re.search(r"<title>(.*?)</title>", side).group(1)
            self.assertLessEqual(len(html.unescape(tittel)), fs.TITTEL_MAKS, tittel)
            prosa = re.search(r'liste-analyse les">(.*?)</div>', side, re.S).group(1)
            self.assertNotIn("—", prosa)
            self.assertNotRegex(prosa, r"\D–|–\D")
            tekst = _synlig_tekst(side).replace("Oslo Børs", "")
            for n in navn:
                tekst = tekst.replace(n, "")
            self.assertEqual(norsk.findall(tekst), [], slug)

    def test_norsk_liste_peker_til_engelsk(self):
        import tempfile
        rot = tempfile.mkdtemp()
        fs.generer_topplistesider(_data(), rot)
        side = open(os.path.join(rot, "aksjer", "hoyest-utbytte", "index.html"), encoding="utf-8").read()
        self.assertIn('hreflang="en" href="https://exday.no/en/stocks/highest-yield/"', side)
        # Språkknappen i menyen tar over for lenken «In English» (2026-12-13).
        self.assertNotIn("In English", side)
        self.assertIn('hreflang="nb" href="https://exday.no/aksjer/hoyest-utbytte/"',
                      en.toppliste_side_en("hoyest-utbytte", _data(), DAG))


def _skjelett(side):
    """Elementene i <main> i rekkefølge, med klasse, uten tekst og språkknapp."""
    kropp = side[side.index("<main"):side.index("</main>")]
    return re.findall(r'<(\w+)(?: class="([^"]*)")?', kropp)


class TestSammeSideSomNorsk(unittest.TestCase):
    """De engelske sidene er en oversettelse av de norske: samme elementer i samme
    rekkefølge (2026-12-26)."""

    def _norsk(self, bygg, *sti):
        import tempfile
        rot = tempfile.mkdtemp()
        os.makedirs(os.path.join(rot, "data"))
        for navn in ("priser.json", "rapporter", "kurs"):
            os.symlink(os.path.join(ROT, "data", navn), os.path.join(rot, "data", navn))
        bygg(rot)
        return open(os.path.join(rot, *sti, "index.html"), encoding="utf-8").read()

    def _likt(self, norsk, engelsk, hva):
        a, b = _skjelett(norsk), _skjelett(engelsk)
        for i, (x, y) in enumerate(zip(a, b)):
            self.assertEqual(x, y, f"{hva}: element {i}, {a[max(0, i - 3):i + 3]} mot {b[max(0, i - 3):i + 3]}")
        self.assertEqual(len(a), len(b), hva)

    def test_topplistene(self):
        data = _data()
        kurs, priser = fs.tett_kursdata(data, ROT)
        for slug in en.TOPPLISTER_EN:
            norsk = self._norsk(lambda rot: fs.generer_topplistesider(data, rot), "aksjer", slug)
            self._likt(norsk, en.toppliste_side_en(slug, data, datetime.date.today(), kurs, priser), slug)

    def test_rapportkalenderen(self):
        import kvartalsrapport as kr
        data = _data()
        norsk = self._norsk(lambda rot: fs.generer_rapportkalender(data, rot, DAG), "rapportkalender")
        self._likt(norsk, en.rapportkalender_side_en(data, DAG, kr.les_rapporter(ROT)), "rapportkalender")

    def test_sidens_stil_staar_etter_style_css(self):
        """Fram til 26.12.2026 sto den før på de faste sidene, og style.css vant på engelsk."""
        def stil(side):
            hode = side[side.index("assets/style.css"):side.index("</head>")]
            return "".join(re.findall(r"<style>(.*?)</style>", hode, re.S)).split()
        for slug, cfg in en.FASTE_SIDER.items():
            if en.har_fast_side_en(slug):
                norsk = en._norsk_fil(cfg["nb"])
                self.assertEqual(stil(en.fast_side_en(slug, _data(), DAG)), stil(norsk), slug)

    def test_ingen_ingress_uten_norsk_ingress(self):
        for a in _data():
            if fs.har_engelsk_side(a):
                self.assertEqual(bool(fs.NB.ingress(a, DAG)), bool(en.EN.ingress(a, DAG)), a["ticker"])


class TestRapportkalenderEn(unittest.TestCase):
    """/en/report-calendar/ (trinn 4, 2026-12-12)."""

    def test_samme_datoer_som_den_norske(self):
        data = _data()
        side = en.rapportkalender_side_en(data, DAG)
        kommende, _ = fs.rapport_kommende(data, DAG)
        self.assertEqual(re.findall(r'tett-ticker">([^<]+)<', side), [h["ticker"] for h in kommende])

    def test_faq_ordrett_og_ingen_norsk(self):
        data = _data()
        side = en.rapportkalender_side_en(data, DAG)
        tittel = re.search(r"<title>(.*?)</title>", side).group(1)
        self.assertLessEqual(len(html.unescape(tittel)), fs.TITTEL_MAKS)
        for q, sv in fs._rapport_faq(en.EN):
            self.assertIn(html.escape(sv), side)
            self.assertIn(json.dumps(sv, ensure_ascii=False), side)
        import oversett
        norsk = re.compile(r"\b(utbytte\w*|aksje\w*|og|siste|selskapet|rapport\w*kalender)\b", re.I)
        navn = sorted({en.kort_navn(a) for a in data} | set(oversett.ordliste().get("egennavn", [])),
                      key=len, reverse=True)
        tekst = _synlig_tekst(side).replace("Oslo Børs", "")
        for n in navn:
            tekst = tekst.replace(n, "")
        self.assertEqual(norsk.findall(tekst), [])
        self.assertNotIn("—", re.search(r'liste-analyse les">(.*?)</div>', side, re.S).group(1))

    def test_norsk_side_peker_til_engelsk(self):
        import tempfile
        rot = tempfile.mkdtemp()
        fs.generer_rapportkalender(_data(), rot, DAG)
        side = open(os.path.join(rot, "rapportkalender", "index.html"), encoding="utf-8").read()
        self.assertIn('hreflang="en" href="https://exday.no/en/report-calendar/"', side)
        # Språkknappen i menyen tar over for lenken «In English» (2026-12-13).
        self.assertNotIn("In English", side)
        en.generer_engelske_sider(_data(), rot, DAG)
        self.assertTrue(os.path.isfile(os.path.join(rot, "en", "report-calendar", "index.html")))


class TestForsideEn(unittest.TestCase):
    """/en/ (trinn 7a, 2026-12-12)."""

    def test_samme_utvalg_og_lenker(self):
        data = _data()
        side = en.forside_side_en(data, DAG)
        g = fs.forside_grupper(data)
        self.assertEqual(re.findall(r'tett-ticker">([^<]+)<', side),
                         [a["ticker"] for a in g["storst"] + g["hoyest"]])
        for u in ("/en/stocks/", "/en/dividend-calendar/", "/en/report-calendar/",
                  "/en/stocks/highest-yield/"):
            self.assertIn(f'href="{u}"', side)
        self.assertIn('hreflang="nb" href="https://exday.no/"', side)
        self.assertLessEqual(len(html.unescape(re.search(r"<title>(.*?)</title>", side).group(1))),
                             fs.TITTEL_MAKS)

    def test_norsk_forside_peker_til_engelsk(self):
        nb = open(os.path.join(ROT, "index.html"), encoding="utf-8").read()
        self.assertIn('hreflang="en" href="https://exday.no/en/"', nb)
        self.assertNotIn("In English", nb)


class TestFasteSiderEn(unittest.TestCase):
    """/en/about/, /en/method/, /en/privacy/, /en/terms/ og /en/faq/ (trinn 2)."""

    def _sider(self):
        data = _data()
        return {s: en.fast_side_en(s, data) for s in en.FASTE_SIDER}

    def test_menyen_er_ikke_kilde(self):
        # Hoppankeret etter menyen gjorde fem oversettelser utdaterte (24.12.2026).
        for slug in en.FASTE_SIDER:
            kilde = en.norsk_side_kilde(slug)
            self.assertNotIn("etter-menyen", kilde, slug)
            self.assertNotIn("site-nav", kilde, slug)

    def test_alle_fem_er_oversatt_og_bygges(self):
        for slug, side in self._sider().items():
            self.assertTrue(side, slug)
            self.assertIn('<html lang="en">', side)
            self.assertIn(f'<link rel="canonical" href="https://exday.no/en/{slug}/"/>', side)
            nb = en.FASTE_SIDER[slug]["nb"]
            self.assertIn(f'hreflang="nb" href="https://exday.no{nb}"', side)
            self.assertEqual(side.count("<h1"), 1, slug)

    def test_ingen_norsk_tekst_og_ingen_tomme_markorer(self):
        import oversett
        egennavn = sorted(oversett.ordliste().get("egennavn", []), key=len, reverse=True)
        norsk = re.compile(r"\b(utbytte\w*|aksje\w*|og|siste|årlig|selskapet|ingen|ikke|på|av|til)\b", re.I)
        for slug, side in self._sider().items():
            tekst = _synlig_tekst(side).replace("Oslo Børs", "")
            for n in egennavn:
                tekst = tekst.replace(n, "")
            self.assertEqual(norsk.findall(tekst)[:5], [], slug)
            self.assertNotRegex(side, r"<!--N:\w+--><!--/N-->", slug)

    def test_personvern_uten_adsense_med_samtykkeknapp(self):
        side = self._sider()["privacy"]
        self.assertNotIn("adsbygoogle", side)
        self.assertIn("fundingchoicesmessages.google.com", side)
        self.assertIn("data-samtykke-endre", side)
        self.assertIn("adsbygoogle", self._sider()["about"])

    def test_faq_har_faqpage_som_staar_paa_siden(self):
        side = self._sider()["faq"]
        ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', side, re.S).group(1))
        faq = next(g for g in ld["@graph"] if g["@type"] == "FAQPage")
        self.assertGreaterEqual(len(faq["mainEntity"]), 5)
        tekst = re.sub(r"\s+", " ", _synlig_tekst(side))
        for q in faq["mainEntity"]:
            self.assertIn(q["name"], tekst)

    def test_norsk_side_peker_til_engelsk_uten_aa_endre_kilden(self):
        for slug, cfg in en.FASTE_SIDER.items():
            with open(os.path.join(ROT, cfg["nb"].strip("/"), "index.html"), encoding="utf-8") as f:
                nb = f.read()
            self.assertIn(f'hreflang="en" href="https://exday.no/en/{slug}/"', nb)
            self.assertNotIn("In English", nb)  # språkknappen i menyen tar over
            # Lenken «In English» er ikke en del av teksten som oversettes.
            self.assertNotIn("In English", en.norsk_side_kilde(slug))

    def test_bunnteksten_lenker_til_de_engelske_sidene(self):
        side = en.aksje_side_en(next(x for x in _data() if x["ticker"] == "EQNR"), DAG)
        for slug, cfg in en.FASTE_SIDER.items():
            if slug not in ("about", "method", "privacy", "terms", "faq"):
                continue
            self.assertIn(f'href="/en/{slug}/"', side)
        self.assertNotIn("(Norwegian)", side.split("<footer", 1)[1])


class TestKalenderEn(unittest.TestCase):
    """/en/dividend-calendar/ (trinn 3 av den engelske utvidelsen, 2026-12-12)."""

    def test_alle_rader_og_riktige_lenker(self):
        data = _data()
        dag = datetime.date(2026, 12, 12)
        side = en.kalender_side_en(data, dag, "2026-12-12T17:00:00Z")
        rader = fs.kalender_rader(data, dag)
        tbody = side.split('<tbody id="kal-rader">', 1)[1].split("</tbody>", 1)[0]
        self.assertEqual(tbody.count("<tr data-ticker="), len(rader))
        self.assertEqual(side.count("<h1"), 1)
        self.assertIn('<link rel="canonical" href="https://exday.no/en/dividend-calendar/"/>', side)
        self.assertIn('hreflang="nb" href="https://exday.no/utbyttekalender/"', side)
        per_ticker = {a["ticker"]: a for a in data}
        for r in rader:
            if fs.har_engelsk_side(per_ticker[r["ticker"]]):
                self.assertIn(f'href="/en/stocks/{r["ticker"]}/"', tbody)
            else:
                self.assertIn(f'href="/aksjer/{r["ticker"]}/" hreflang="nb"', tbody)
        self.assertLessEqual(len(re.search(r"<title>(.*?)</title>", side).group(1)), fs.TITTEL_MAKS)

    def test_ingen_norsk_tekst(self):
        data = _data()
        import oversett
        egennavn = oversett.ordliste().get("egennavn", [])
        norsk = re.compile(r"\b(utbytte\w*|aksje\w*|og|siste|årlig|kvartalsvis|vedtatt|foreslått|"
                           r"betalt|kjøp|ingen)\b", re.I)
        tekst = _synlig_tekst(en.kalender_side_en(data, datetime.date(2026, 12, 12))).replace("Oslo Børs", "")
        for n in sorted({en.kort_navn(a) for a in data} | {fs._kort_selskapsnavn(a["navn"]) for a in data}
                        | set(egennavn), key=len, reverse=True):
            tekst = tekst.replace(n, "")
        self.assertEqual(norsk.findall(tekst), [])

    def test_samme_deler_som_den_norske(self):
        """Eieren 26.12.2026: den engelske siden er bare en oversettelse. Søk og
        filtre, månedsoversikten, planleggingen og FAQ manglet på engelsk."""
        data, dag = _data(), datetime.date(2026, 12, 12)
        self.assertEqual(set(en.KALENDER_EN), set(fs.KALENDER_NB))
        self.assertEqual(set(en.EXMND_EN), set(fs.EXMND_NB))
        with open(os.path.join(ROT, "utbyttekalender", "index.html"), encoding="utf-8") as f:
            norsk = f.read()
        nb = (fs.lag_kalender_kropp(fs.kalender_rader(data, dag), dag) + fs.lag_exmnd_blokk(data, dag)
              + norsk.split("<!--EN-KILDE:START-->")[1].split("<!--EN-KILDE:SLUTT-->")[0])
        side = en.kalender_side_en(data, dag)
        hoved = side.split("<main", 1)[1].split("</main>", 1)[0]
        for tagg in ("h1", "h2", "h3", "th", "table", "section", "details", "li", "tr"):
            with self.subTest(tagg=tagg):
                self.assertEqual(len(re.findall(rf"<{tagg}\b", hoved)), len(re.findall(rf"<{tagg}\b", nb)))
        self.assertEqual(re.findall(r'data-kol="(\w+)"', hoved), re.findall(r'data-kol="(\w+)"', nb))
        self.assertIn('id="kal-kontroller"', hoved)
        self.assertIn('src="/assets/utbyttekalender.js"', side)
        self.assertIn('"@type": "FAQPage"', side)
        self.assertNotIn("<!--N:exdato--><!--/N-->", side)   # tallene er fylt
        # Skriptet filtrerer på ordene i radene, så de må være de samme som i listene der.
        with open(os.path.join(ROT, "assets", "utbyttekalender.js"), encoding="utf-8") as f:
            js = f.read()
        for norsk_ord, engelsk_ord in en.FREKVENS_EN.items():
            self.assertIn(f"'{norsk_ord}'", js)
            self.assertIn(f"'{engelsk_ord}'", js)

    def test_aaret_folger_den_norske_siden(self):
        self.assertEqual(en.kalenderaar_en(datetime.date(2026, 11, 30)), "2026")
        self.assertEqual(en.kalenderaar_en(datetime.date(2026, 12, 1)), "2026 and 2027")
        self.assertEqual(en.kalenderaar_en(datetime.date(2027, 1, 2)), "2026 and 2027")
        self.assertEqual(en.kalenderaar_en(datetime.date(2027, 6, 1)), "2027")

    def test_fjoraaret_staar_til_og_med_mai(self):
        """22.12.2026: uten dette gikk siden til to rader ved nyttår."""
        data = _data()
        dag = datetime.date(2027, 1, 2)
        side = en.kalender_side_en(data, dag)
        fjor = fs.kalender_fjorrader(data, dag)
        self.assertGreater(len(fjor), 200)
        self.assertEqual((side.count("<tr data-ticker="), side.count("<tr><td")),
                         (len(fs.kalender_rader(data, dag)), len(fjor)))
        self.assertIn("All ex-dividend dates 2027</h2>", side)
        self.assertIn('href="#kal-fjor-tittel"', side)
        self.assertNotIn("kal-fjor-tittel", en.kalender_side_en(data, datetime.date(2027, 6, 1)))
        # Ingen tall som flytter seg i beskrivelsen, bare årstallene.
        self.assertEqual(set(re.findall(r"\d+", en.kalender_meta_en(datetime.date(2026, 12, 12)))),
                         {"2026", "2027"})

    def test_ics(self):
        data = _data()
        ics = en.kalender_ics_en(data, datetime.date(2026, 12, 12))
        antall = len(fs.kalender_rader(data, datetime.date(2026, 12, 12)))
        self.assertEqual(ics.count("BEGIN:VEVENT"), antall)
        self.assertTrue(ics.endswith("END:VCALENDAR\r\n"))
        for linje in ics.split("\r\n"):
            self.assertLessEqual(len(linje.encode("utf-8")), 75)
        self.assertNotIn("Siste dag", ics)
        self.assertIn("-en@exday.no", ics)

    def test_norsk_kalender_peker_hit(self):
        kropp = fs.lag_kalender_kropp([], datetime.date(2026, 12, 12))
        self.assertNotIn("In English", kropp)
        with open(os.path.join(ROT, "utbyttekalender", "index.html"), encoding="utf-8") as f:
            nb = f.read()
        self.assertIn('hreflang="en" href="https://exday.no/en/dividend-calendar/"', nb)
        # Hreflang står utenfor markørene, så datakjøringen ikke tar den.
        self.assertLess(nb.index("<!--KAL-HODE:SLUTT-->"), nb.index('hreflang="en"'))

    def test_skrives_med_de_andre_sidene(self):
        import tempfile
        rot = tempfile.mkdtemp()
        en.generer_engelske_sider(_data(), rot, DAG)
        for fil in ("index.html", "exday.ics"):
            self.assertTrue(os.path.isfile(os.path.join(rot, "en", "dividend-calendar", fil)))


class TestOrdlisteISkatt(unittest.TestCase):
    """skatt() bruker ordlistens ord for skjermingsfradrag (2026-12-12)."""

    def test_skjermingsfradrag(self):
        a = next(x for x in _data() if (x.get("inkorporeringsland") or "Norge") == "Norge")
        tekst = en.skatt(a)
        self.assertIn("shielding deduction", tekst)
        self.assertNotIn("risk-free return allowance", tekst)


class TestSammeUtseende(unittest.TestCase):
    """Den engelske aksjesiden bruker de samme delene som den norske."""

    def test_samme_deler_som_den_norske(self):
        a = next(x for x in _data() if x["ticker"] == "EQNR")
        side = en.aksje_side_en(a, DAG)
        for del_ in ('class="kurshode"', 'class="kh-tall"', 'class="ak-tabnav"', 'class="korttall"',
                     'id="oversikt"', 'id="utbytte"', 'id="nokkeltall"', 'id="til-toppen"'):
            self.assertIn(del_, side)
        self.assertIn(fs.AKSJE_SIDE_CSS, side)
        self.assertIn(fs.AKSJE_SIDE_SKRIPT, side)
        # Temaknappen styres av meny.js alene: to skript ville slått mørk modus av og på igjen.
        self.assertEqual(side.count('src="/assets/meny.js"'), 1)
        self.assertNotIn("getElementById('dark-toggle')", side)

    def test_tabellene_har_samme_stil_som_de_norske(self):
        """Tabellene på aksjesiden er .data-tabell og oversikten er en tett aksjetabell med
        fast aksjekolonne, som på /aksjer/ (06.12.2026). Ingen egne tabellregler i sidens CSS."""
        data = _data()
        a = next(x for x in data if x["ticker"] == "EQNR")
        side = en.aksje_side_en(a, DAG)
        self.assertEqual(len(re.findall(r'<table class="[^"]*data-tabell', side)), side.count("<table"))
        oversikt = en.oversikt_side_en([x for x in data if fs.har_engelsk_side(x)], DAG)
        self.assertIn('<table class="tett-tabell tabell-fast"', oversikt)
        self.assertIn('<span class="tett-ticker">EQNR</span>', oversikt)
        self.assertNotRegex(side, r"(?:en-tabell|en-oversikt)[^{}]*\{")

    def test_kursgrafen_er_lik_bortsett_fra_ordene(self):
        hist = [{"d": "2026-01-02", "k": 100.0}, {"d": "2026-06-01", "k": 110.0}]
        nb, en_ = fs.kursgraf_html("X", hist, "NOK"), fs.kursgraf_html("X", hist, "NOK", "en")
        self.assertIn("Price chart", en_)
        self.assertNotIn("Kursgraf", en_)
        self.assertEqual(fs.kursgraf_html("X", [], "NOK", "en"), "")
        for kode in ("pentAkse", "kurs-canvas-X", "kp-btn"):
            self.assertEqual(nb.count(kode), en_.count(kode))


class TestOversettPort(unittest.TestCase):
    """scripts/oversett.py: porten som lagrer engelske tekster."""

    def setUp(self):
        import tempfile
        import oversett
        self.ov = oversett
        self.mappe = tempfile.mkdtemp()
        self._gammel = oversett.TEKSTER
        oversett.TEKSTER = os.path.join(self.mappe, "tekster_en.json")

    def tearDown(self):
        self.ov.TEKSTER = self._gammel

    NORSK = ("Sparebanken utsteder egenkapitalbevis, og den betalte utbytte i 2023 og 2024. "
             "Banken har vært notert siden 1994.")
    GOD = ("The savings bank issues equity certificates and paid a dividend in 2023 and 2024. "
           "The bank has been listed since 1994.")

    def test_god_tekst_slipper_gjennom(self):
        self.assertEqual(self.ov.valider("selskap", "X", self.GOD, self.NORSK), [])

    def test_feil_blir_stoppet(self):
        feil = " ".join(self.ov.valider("selskap", "X",
            "The bank — a robust lender og more — paid 7% in 2023 and 2024, listed since 1994.",
            self.NORSK))
        for ord_ in ("tall som ikke", "equity certificate", "robust", "norske ord", "tankestrek"):
            self.assertIn(ord_, feil)
        self.assertIn("årstall", " ".join(self.ov.valider("selskap", "X", self.GOD.replace("1994", "long"), self.NORSK)))

    def test_linjeskift_og_faguttrykk_med_siffer(self):
        no = "Banken har ren kjernekapital langt over kravet, og den er en sparebank."
        en_ = "The bank has CET1 capital well above the requirement, and it is a savings\nbank."
        self.assertEqual(self.ov.valider("selskap", "X", en_, no), [])

    def test_html_taggene_maa_vaere_like(self):
        no, en_ = "<p>Banken er <strong>stor</strong>.</p>", "<p>The bank is big.</p>"
        self.assertTrue(any("HTML" in f for f in self.ov.valider("sektor", "X", en_, no)))

    def test_utdatert_oversettelse_vises_ikke(self):
        self.ov.lagre("selskap", "X", self.GOD, self.NORSK)
        self.assertEqual(self.ov.gjeldende("selskap", "X", self.NORSK), self.GOD)
        self.assertEqual(self.ov.gjeldende("selskap", "X", self.NORSK + " Ny setning."), "")

    def test_ordlisten_har_gyldige_uttrykk(self):
        liste = self.ov.ordliste()
        for stamme, former in liste["termer"].items():
            re.compile(stamme)
            self.assertTrue(former, stamme)




class TestFellesRamme(unittest.TestCase):
    """Norsk og engelsk har samme meny og bunntekst, bare på hvert sitt språk
    (2026-12-13)."""

    def _lenker(self, nav):
        import re
        return re.findall(r'<li[^>]*>\s*<a href="([^"]+)"', nav)

    def test_samme_menypunkter_i_samme_rekkefolge(self):
        nb, en_ = fs._site_nav_html(), fs._site_nav_html(sprak="en")
        self.assertEqual(len(self._lenker(nb)), len(self._lenker(en_)))
        self.assertEqual(nb.count("has-dropdown"), en_.count("has-dropdown"))
        for punkt in fs.MENY:
            self.assertIn(f'>{punkt[3]}</a>', en_)

    def test_sprakknapp_og_ingen_app_paa_engelsk(self):
        en_ = fs._site_nav_html(sprak="en")
        self.assertIn('class="site-sprak-btn" hreflang="nb" lang="nb" aria-label="NO, norsk versjon">NO</a>', en_)
        self.assertNotIn("site-app-btn", en_)
        self.assertIn('class="site-app-btn"', fs._site_nav_html())

    def test_engelske_sider_bruker_felles_meny_og_bunntekst(self):
        a = next(x for x in _data() if x["ticker"] == "EQNR")
        side = en.aksje_side_en(a, DAG)
        self.assertIn(fs._site_nav_html("/en/stocks/EQNR/", "en"), side)
        self.assertIn("Follow exday.no on Facebook", side)
        self.assertIn('<a href="/en/">exday.no</a>', side)


class TestForsideSomNorsk(unittest.TestCase):
    """Den engelske forsiden har samme seksjoner og klasser som index.html
    (2026-12-13)."""

    def test_samme_seksjoner(self):
        side = en.forside_side_en(_data(), DAG, ROT, {"2026-12-10": 2000, "2026-12-11": 2010})
        with open(os.path.join(ROT, "index.html"), encoding="utf-8") as f:
            nb = f.read()
        for kjenne in ('class="forside-topp', 'class="topp-sok"', 'id="sok-data"', 'class="topp-tall"',
                       'class="forside-liste', 'class="forside-gruppe"', 'id="uka-tittel"', "sektor-kort"):
            self.assertIn(kjenne, nb)
            self.assertIn(kjenne, side)
        self.assertIn("/assets/forside-sok.js", side)
        self.assertIn('<p class="topp-marked">', side)
        self.assertIn('href="/en/stocks/EQNR/"', side)


def _hoder(side):
    """Klassene på kolonnene i hver aksjetabell, i rekkefølge."""
    return [re.findall(r'<th scope="col" class="([^"]+)"', t)
            for t in re.findall(r'<table class="tett-tabell.*?</thead>', side, re.S)]


class TestListeneMatcherNorsk(unittest.TestCase):
    """Eieren 26.12.2026: de engelske sidene skal være en oversettelse av de
    norske. Listene sto uten kurs, dagens endring, kurslinje og ferske kurser,
    og /en/stocks/ manglet aksjene uten engelsk side."""

    @classmethod
    def setUpClass(cls):
        import tempfile
        cls.rot = tempfile.mkdtemp()
        data = _data()
        cls.data = data
        kurs = {a["ticker"]: [{"d": f"2026-{m:02d}-01", "k": 100 + m} for m in range(1, 13)] for a in data}
        cls.kurs = kurs
        fs.generer_topplistesider(data, cls.rot)
        fs.generer_sektorsider(data, cls.rot)

    def _nb(self, *sti):
        with open(os.path.join(self.rot, "aksjer", *sti, "index.html"), encoding="utf-8") as f:
            return f.read()

    def _likt(self, nb, side, navn):
        self.assertEqual(_hoder(nb), _hoder(side), navn)
        self.assertEqual(re.findall(r'<tr data-t="([^"]+)"', nb), re.findall(r'<tr data-t="([^"]+)"', side), navn)
        self.assertEqual(nb.count("data-kurstid"), side.count("data-kurstid"), navn)
        self.assertIn('src="/assets/kurstabell.js"', side, navn)

    def test_topplistene(self):
        for slug in en.TOPPLISTER_EN:
            self._likt(self._nb(slug), en.toppliste_side_en(slug, self.data, DAG), slug)

    def test_sektorsidene(self):
        for s in sorted({a["sektor"] for a in self.data}):
            i_sektor = [a for a in self.data if a.get("sektor") == s]
            nb = self._nb("sektor", fs._sektor_slug(s))
            side = en.sektor_side_en(s, i_sektor, DAG, alle=self.data)
            self._likt(nb, side, s)
            # Appknappen er bare på norsk. Ellers samme deler, også analysen.
            self._samme_oppbygning(re.sub(r'<div class="cta">.*?</div>', "", nb), side)
            self.assertIn(fs.SEKTORSIDE_CSS, side)
        self.assertEqual(set(fs.SEKTORSIDE_NB), set(en.SEKTORSIDE_EN))

    def test_sektordriverne_er_oversatt(self):
        self.assertEqual(set(en.SEKTOR_DRIVER_EN), set(fs._SEKTOR_DRIVER_UTDYPET))
        for t in en.SEKTOR_DRIVER_EN.values():
            self.assertNotIn("—", t)

    def test_resten_er_ikke_en_gang_i_aaret(self):
        """«Resten utbetaler én gang årlig» sto også om dem som aldri har betalt."""
        def a(t, frekvens, y, aar):
            return {"ticker": t, "navn": t, "frekvens": frekvens, "utbytte_yield": y, "ar_med_utbytte": aar,
                    "historiske_utbytter": [{"ar": 2025}] if aar else [], "payout_ratio": 50 if y else 0}
        rader = [a("A", "Kvartalsvis", 5, 12), a("B", "Årlig", 4, 3), a("C", "Uregelmessig", 0, 0)]
        nb = fs._sektor_analyse("Energi", rader, rader)
        self.assertIn("betaler én flere ganger i året og én én gang i året. Resten har ingen fast rytme", nb)
        self.assertIn("The rest have no fixed rhythm", en.sektor_analyse_en("Energi", rader, rader))

    def test_oversikten_har_hele_katalogen(self):
        side = en.oversikt_side_en(self.data, DAG, self.kurs)
        with open(os.path.join(ROT, "aksjer", "index.html"), encoding="utf-8") as f:
            nb = f.read()
        self.assertEqual(_hoder(nb), _hoder(side))
        self.assertEqual(sorted(re.findall(r'<tr data-t="([^"]+)"', side)), sorted(a["ticker"] for a in self.data))
        self.assertIn('<svg class="kurslinje', side)
        self.assertIn("Price over the past year", side)
        self.assertIn("data-kurstid", side)
        self.assertIn('src="/assets/kurstabell.js"', side)

    def _samme_oppbygning(self, nb, side):
        """Taggene med klasser i <main>, uten attributter: teksten er det
        eneste som får skille de to."""
        def skjelett(x):
            x = x[x.index("<main>"):x.index("</main>")]
            x = re.sub(r"<svg.*?</svg>", "", x, flags=re.S)
            return re.findall(r'<(?:/?(?:section|nav|h[1-6]|dl|dt|table|div)\b)(?: class="[^"]*")?', x)
        self.assertEqual(skjelett(nb), skjelett(side))

    def test_oversikten_er_bygget_likt(self):
        """/en/stocks/ manglet hero, tallruter, snarveier, kortene og sektorene."""
        import tempfile
        rot = tempfile.mkdtemp()
        with unittest.mock.patch.object(fs, "_aksje_side_html", return_value=""):
            fs.generer_aksjesider(self.data, rot)
        with open(os.path.join(rot, "aksjer", "index.html"), encoding="utf-8") as f:
            nb = f.read()
        side = en.oversikt_side_en(self.data, DAG)
        self._samme_oppbygning(nb, side)
        self.assertEqual(set(fs.OVERSIKT_NB), set(en.OVERSIKT_EN))
        self.assertIn(fs.OVERSIKT_CSS, side)
        self.assertIn(fs.OVERSIKT_CSS, nb)

    def test_sektoroversikten_er_bygget_likt(self):
        sektorer = {}
        for a in self.data:
            sektorer.setdefault(a["sektor"], []).append(a)
        side = en.sektorer_side_en(sektorer, DAG)
        self._samme_oppbygning(self._nb("sektor"), side)
        self.assertEqual(set(fs.SEKTOROVERSIKT_NB), set(en.SEKTOROVERSIKT_EN))
        self.assertIn(fs.SEKTOROVERSIKT_CSS, side)

    def test_rapportsidene_er_bygget_likt(self):
        """Den engelske rapportsiden manglet fanene, rutene, «Endring» og «Forrige rapport»."""
        import kvartalsrapport as kr
        alle = kr.les_rapporter(ROT)
        self.assertEqual(set(fs.RAPPORT_NB), set(en.RAPPORT_EN))
        flere = 0
        for a in self.data:
            egne = en.rapporter_en(a["ticker"], alle)
            if not egne or len(egne) != len(alle[a["ticker"]]):
                continue
            nb = fs._rapportside_html(a, alle[a["ticker"]], str(DAG)[:10])
            side = en.rapport_side_en(a, egne, DAG)
            self._samme_oppbygning(nb, side)
            self.assertEqual(nb.count("<th"), side.count("<th"), a["ticker"])
            punkter = [x[x.index("<main>"):x.index("</main>")].count("<li") for x in (nb, side)]
            self.assertEqual(*punkter, a["ticker"])
            if "rapport-flere" in nb:
                flere += 1
                self.assertIn("Previous report", side)
                # Endringen er den samme, bare tallformatet er engelsk.
                e_nb = re.findall(r'class="endring"><span class="sr-only">[^<]*</span>([^<]+)', nb)
                e_en = re.findall(r'class="endring"><span class="sr-only">[^<]*</span>([^<]+)', side)
                rens = lambda x: re.sub(r"[ ,.%\s]", "", x)
                self.assertEqual([rens(x) for x in e_nb], [rens(x) for x in e_en], a["ticker"])
        self.assertGreater(flere, 2)

    def test_forsiden(self):
        with open(os.path.join(ROT, "index.html"), encoding="utf-8") as f:
            nb = f.read()
        side = en.forside_side_en(self.data, DAG, ROT)
        self.assertEqual(_hoder(nb), _hoder(side))
        # Sektorene, verktøyene, artiklene, forklaringen og FAQ er den norske
        # HTML-en med engelsk tekst: samme klasser i samme rekkefølge.
        klasser = lambda x: re.findall(r' class="([^"]*)"', re.sub(
            r"<!--ARTIKLER:START-->.*?<!--ARTIKLER:SLUTT-->|<!--ARTIKLER-->", "", x, flags=re.S))
        kilde = re.search(r"<!--EN-KILDE:START-->(.*?)<!--EN-KILDE:SLUTT-->", nb, re.S).group(1)
        import oversett
        tekst = oversett.tekster()["side"]["forside"]["tekst"]
        self.assertEqual(klasser(kilde), klasser(tekst))
        self.assertEqual(nb.count("artikel-kort group"), side.count("artikel-kort group"))
        for m in ("<!--ARTIKLER-->", "<!--AAR-->"):
            self.assertIn(m, tekst)
            self.assertNotIn(m, side)
        self.assertIn('"@type": "FAQPage"', side)
        self.assertRegex(side, r"dividend calendar \d{4}")
        self.assertIn("data-kurstid", side)
        self.assertIn('src="/assets/kurstabell.js"', side)

    def test_ordboken_har_de_samme_noklene(self):
        self.assertEqual(set(en.TETT_EN), set(fs.TETT_NB))
        self.assertEqual(set(en.TETT_EN["hode"]), set(fs.TETT_NB["hode"]))

    def test_foreslaatt_utbytte_merkes(self):
        a = {"ex_dato": "2027-04-20", "ex_forbehold": "2027-04-15", "utbetalingsmaaneder": [4]}
        d = datetime.date(2027, 3, 1)
        self.assertIn("foreslått", fs.tett_ex_celle(a, d))
        self.assertIn("proposed", en._ex_celle(a, d))


class TestOsebxLinjeEn(unittest.TestCase):
    def test_close_forst_etter_stengetid(self):
        o = {"2026-12-22": 2121.0, "2026-12-23": 2153.87}
        self.assertIn("<span>Fetched 23 Dec 2026, 11:50 Oslo time</span>", en._osebx_en(o, "2026-12-23T10:50:49Z"))
        self.assertIn("<span>Close 23 Dec 2026</span>", en._osebx_en(o, "2026-12-23T16:52:00Z"))
        self.assertIn("<span>Close 23 Dec 2026</span>", en._osebx_en(o, "2026-12-24T07:50:00Z"))


class TestSeoEn2212(unittest.TestCase):
    """SEO-runden for de engelske sidene (22.12.2026): beskrivelser med svar,
    lenker til artiklene og til alle rapportsidene."""

    def test_beskrivelsen_har_beloep_yield_og_maaneder(self):
        a = {"ticker": "DNB", "navn": "DNB Bank ASA", "pris": 280.0, "utbytte_per_aksje": 18.0,
             "utbytte_yield": 6.43, "frekvens": "Årlig", "utbetalingsmaaneder": [4]}
        m = en.meta_beskrivelse(a, "2026-12-22")
        self.assertIn("pays NOK 18.00 per share a year, a yield of 6.4%. Usually ex-dividend in April.", m)
        b = dict(a, ex_dato="2027-01-05", annonsert_ex="2027-01-05", annonsert_utbytte=1.5,
                 ex_forbehold="2027-01-04")
        self.assertIn("has proposed NOK 1.50", en.meta_beskrivelse(b, "2026-12-22"))

    def test_beskrivelsene_i_katalogen(self):
        alle = [en.meta_beskrivelse(a, DAG) for a in _data() if fs.har_engelsk_side(a)]
        self.assertEqual(len(alle), len(set(alle)))
        for m in alle:
            self.assertTrue(70 <= len(m) <= 155 and m.endswith("."), m)

    def test_les_mer_foelger_siden(self):
        a = {"ticker": "X", "navn": "X Sparebank", "sektor": "Finans", "payout_ratio": 40, "bors": "Oslo Børs"}
        t = fs.lag_les_mer(a, en.EN)
        self.assertIn(en.EX_ARTIKKEL, t)
        self.assertIn(en.SPAREBANK_ARTIKKEL, t)
        for slug in (en.PAYOUT_ARTIKKEL, en.SHIPPING_ARTIKKEL, en.GROWTH_ARTIKKEL):
            self.assertNotIn(slug, t)
        b = dict(a, navn="X ASA", sektor="Shipping", payout_ratio=130, bors="Euronext Growth Oslo")
        t = fs.lag_les_mer(b, en.EN)
        self.assertNotIn(en.SPAREBANK_ARTIKKEL, t)
        for slug in (en.PAYOUT_ARTIKKEL, en.SHIPPING_ARTIKKEL, en.GROWTH_ARTIKKEL):
            self.assertIn(slug, t)

    def test_skatt_lenker_til_artikkelen_for_norske_selskaper(self):
        norsk = {"ticker": "X", "navn": "X ASA", "inkorporeringsland": "Norge"}
        self.assertIn(en.SKATT_ARTIKKEL, en.skatt(norsk))
        self.assertNotIn(en.SKATT_ARTIKKEL, en.skatt(dict(norsk, inkorporeringsland="Bermuda")))

    def test_rapportkalenderen_lenker_til_alle_engelske_rapportsider(self):
        import kvartalsrapport as kr
        data, alle = _data(), kr.les_rapporter(ROT)
        t = fs.lag_nylig_framlagt(alle, data, o=en.EN)
        med = [a["ticker"] for a in data if fs.har_engelsk_side(a) and en.rapporter_en(a["ticker"], alle)]
        self.assertGreater(len(med), 100)
        for ticker in med:
            self.assertIn(f'href="/en/stocks/{ticker}/reports/#', t)
        # Et selskap uten engelsk rapportside står der likevel, som på norsk, og sier fra.
        for lenke in re.findall(r'<a href="/aksjer/[^<]*</a>', t):
            self.assertIn('hreflang="nb"', lenke)
            self.assertIn("(in Norwegian)", lenke)
        norsk = fs.lag_nylig_framlagt(alle, data)
        self.assertEqual(t.count("<li>"), norsk.count("<li>"))
        self.assertEqual(fs.lag_nylig_framlagt({}, data, o=en.EN), "")


class TestAksjesideDelerEn(unittest.TestCase):
    """Datoer, FAQ med FAQPage, andre aksjer i sektoren og rapportboksen på
    den engelske aksjesiden, som på den norske (2026-12-13)."""

    def _side(self, ticker):
        import kvartalsrapport as kr
        data = _data()
        a = next(x for x in data if x["ticker"] == ticker)
        sektor = [x for x in data if x.get("sektor") == a.get("sektor")]
        return a, en.aksje_side_en(a, DAG, kr.les_rapporter(ROT), sektor)

    def test_faq_og_faqpage_stemmer(self):
        _, side = self._side("EQNR")
        self.assertIn('<section id="faq">', side)
        ld = next(json.loads(x) for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', side, re.S)
                  if '"FAQPage"' in x)
        self.assertGreaterEqual(len(ld["mainEntity"]), 5)
        for q in ld["mainEntity"]:
            self.assertIn(q["name"], side)
            self.assertIn(q["acceptedAnswer"]["text"], side)
        self.assertIn('href="#faq"', side)

    def test_andre_aksjer_i_sektoren_i_rangering(self):
        a, side = self._side("EQNR")
        self.assertIn("Other energy stocks with a dividend", side)
        for t in re.findall(r'class="rel-ticker">(\w+)', side):
            r = next(x for x in _data() if x["ticker"] == t)
            self.assertTrue(fs.i_rangering(r))

    def test_datoer_eller_sektor(self):
        a = {"ticker": "X", "navn": "X ASA", "ex_dato": "2026-12-20", "betaling_dato": "2026-12-30",
             "annonsert_utbytte": 2.0, "annonsert_ex": "2026-12-20", "sektor": "Energi"}
        with unittest.mock.patch.object(fs.datetime, "date", _Dag.paa(2026, 12, 13)):
            tekst = fs._lag_analyse_tekst(a, {}, en.EN)
        self.assertIn("The next ex-dividend date is 20 Dec 2026. Buy by the close on 18 Dec to receive "
                      "the dividend of NOK 2.00.", tekst)  # børsdagen før
        uten = fs._lag_analyse_tekst({"ticker": "Y", "sektor": "Energi", "utbytte_yield": 9.0}, {"Energi": 4.0}, en.EN)
        self.assertEqual(uten, "The yield of 9.0% is 5.0 percentage points above the average for the Energy sector (4.0%).")

    def test_rapportboks_lenker_til_norsk_oppsummering(self):
        import kvartalsrapport as kr
        alle = kr.les_rapporter(ROT)
        t = next(iter(alle))
        a = next((x for x in _data() if x["ticker"] == t), None)
        if a is None or not fs.har_engelsk_side(a):
            self.skipTest("ingen rapport for en aksje med engelsk side")
        # Alle rapportene kan være oversatt, så testen later som ingen er det.
        with unittest.mock.patch.object(en, "rapporter_en", return_value=[]):
            _, side = self._side(t)
        self.assertIn('id="kvartalsrapport"', side)
        self.assertIn(f'href="/aksjer/{t}/rapporter/', side)
        self.assertIn(">Reports</a>", side)


class _Dag(datetime.date):
    """datetime.date med en fast dato for today()."""

    @classmethod
    def paa(cls, *ymd):
        return type("Dag", (cls,), {"today": classmethod(lambda k: datetime.date(*ymd))})


class TestAksjetekster(unittest.TestCase):
    """Aksjesiden skrives av de samme funksjonene på begge språk (26.12.2026).
    Hver norske setning i o("…") må ha en engelsk i aksjetekster_en.py."""

    @staticmethod
    def _maler():
        import ast
        with open(os.path.join(ROT, "scripts", "fetch_stocks.py"), encoding="utf-8") as f:
            tre = ast.parse(f.read())
        ut = {n.args[0].value for n in ast.walk(tre)
              if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "o"
              and n.args and isinstance(n.args[0], ast.Constant)}
        for d in (fs.SEKTOR_RISIKOER, fs.BRANSJE_RISIKOER):
            ut |= {r for v in d.values() for r in v}
        for d in (fs.EIER_RISIKOER, fs._BRANSJE_DRIVER_UTDYPET, fs._SEKTOR_DRIVER_UTDYPET, fs.HENDELSE_TITTEL,
                  fs.REKKE_KRISER):
            ut |= set(d.values())
        return ut | set(fs.STANDARD_RISIKOER)

    def test_alle_setningene_er_oversatt_med_de_samme_feltene(self):
        maler = self._maler()
        self.assertGreater(len(maler), 400)
        self.assertEqual(sorted(maler - set(en.SETNINGER_EN)), [], "mangler i scripts/aksjetekster_en.py")
        self.assertEqual(sorted(set(en.SETNINGER_EN) - maler), [], "ikke lenger i bruk i fetch_stocks.py")
        for nb in maler:
            eng = en.SETNINGER_EN[nb]
            with self.subTest(setning=nb[:60]):
                felt = lambda t: sorted(set(re.findall(r"\{(\w+)", t)))   # noqa: E731
                self.assertEqual(felt(nb), felt(eng))
                self.assertEqual(re.findall(r"</?\w+", nb), re.findall(r"</?\w+", eng))
                if not eng.startswith("— means"):   # forklarer streken i tabellen
                    self.assertNotRegex(eng, r"(?<![\d}])[—–](?![\d{])")

    def test_begge_sidene_har_de_samme_delene(self):
        """Samme overskrifter, tabeller, rader og spørsmål i samme rekkefølge. Bare
        skatten for lesere utenfor Norge er egen på engelsk."""
        import kvartalsrapport as kr
        data, alle = _data(), kr.les_rapporter(ROT)
        per_sektor = {}
        for a in data:
            per_sektor.setdefault(a.get("sektor"), []).append(a)
        snitt = fs.sektorsnitt_per_sektor(per_sektor)

        def skjelett(side):
            hoved = side.split("<main>", 1)[1].split("</main>", 1)[0]
            hoved = re.sub(r'<div class="kontoer-seksjon" id="tax">.*?</div>', "", hoved, flags=re.S)
            hoved = re.sub(r"<(svg|script|style)\b.*?</\1>", "", hoved, flags=re.S)
            hoved = re.sub(r'<div class="rapport-seksjon".*?</div>\s*(?=<|$)', "", hoved, flags=re.S)
            ut = re.findall(r"<(h1|h2|h3|section|table|tr|th|td|details|dt|dd|ul|li)\b", hoved)
            return ut, re.findall(r'<(?:section|div) (?:id|class)="([\w -]+)"', hoved)

        for a in data:
            if not fs.har_engelsk_side(a):
                continue
            a = {**a, "kurs_historikk": [{"d": "2026-11-20", "p": 1}], "utbyttehistorikk_tekst": ""}
            rel = fs.velg_relaterte(a, per_sektor[a["sektor"]])
            nb = fs._aksje_side_html(a, "2026-11-27", rel, snitt, alle)
            eng = en.aksje_side_en(a, "2026-11-27", alle, per_sektor[a["sektor"]], snitt)
            with self.subTest(aksje=a["ticker"]):
                self.assertEqual(skjelett(nb)[0], skjelett(eng)[0])

    def test_rekke_og_maaneder(self):
        a = {"ticker": "XX", "navn": "Test ASA", "utbytteaar": list(range(2005, 2027)),
             "historiske_utbytter": [{"ar": y, "utbytte": 1.0 + (y - 2005) * 0.1}
                                     for y in range(2005, 2026)],
             "utbetalingsmaaneder": [5, 11], "frekvens": "Halvårlig",
             "utbytte_per_aksje": 4.0}
        with unittest.mock.patch.object(fs.datetime, "date", _Dag.paa(2026, 11, 27)):
            rekke = fs._lag_utbytterekken(a, en.EN)
            aar = fs._lag_utbetalingsaar(a, en.EN)
        self.assertIn("years in a row", rekke)
        self.assertIn("the financial crisis of 2008", rekke)
        self.assertIn("never fallen from one year to the next", rekke)
        self.assertIn("Test ASA pays out twice a year", aar)
        self.assertIn("May and November", aar)
        self.assertIn("NOK 2.00 per share each time", aar)
        band = fs._lag_kurshode({**a, "ex_dato": "2027-02-15",
                                 "utbytte_12m_liste": [{"ex_dato": "2026-05-13", "belop": 2.0}]},
                                "NOK", today="2026-12-23", priser={}, o=en.EN)
        self.assertIn('aria-label="Ex-dividend, last 12 months: May. Next: ', band)

    def test_en_ukjent_setning_feiler(self):
        with self.assertRaises(KeyError):
            en.EN("En setning som ikke er oversatt")

    def test_hendelsen_er_oversatt_eller_sier_hvor_den_staar(self):
        for a in _data():
            if a.get("hendelse") and fs.har_engelsk_side(a):
                self.assertGreater(len(en.EN.hendelse(a)), 100, a["ticker"])
        endret = {"ticker": "SKUE", "hendelse": {"type": "fusjon_overtar", "tekst": "Ny tekst."}}
        self.assertEqual(en.EN.hendelse(endret), "The company's stock exchange notice has the details.")


class TestUtforskUkeBevegelserEn(unittest.TestCase):
    """/en/this-week/ og /en/movers/: listene skrives av de samme funksjonene som på
    norsk (26.12.2026)."""

    PRISER = {"AAA": {"pris": 1434.5, "endring_pct": -2.0, "dato": "2026-12-18"},
              "BBB": {"pris": 20, "endring_pct": 3.0, "dato": "2026-12-18"},
              "CCC": {"pris": 30, "endring_pct": 9.0, "dato": "2026-12-17"}}
    AKSJER = [{"ticker": "AAA", "navn": "A ASA", "pris": 10, "utbytte_per_aksje": 100, "utbytte_yield": 10},
              {"ticker": "BBB", "navn": "B ASA", "pris": 20, "utbytte_per_aksje": 1, "utbytte_yield": 5},
              {"ticker": "CCC", "navn": "C ASA", "pris": 30}]

    @staticmethod
    def _skjelett(t):
        return re.findall(r"<(section|h2|p|table|tr|th|td|div)\b", t)

    def test_bevegelser(self):
        nb, side = (fs.lag_bevegelser(self.AKSJER, self.PRISER, "2026-12-18T16:00:00Z", o) for o in (fs.NB, en.EN))
        self.assertEqual(self._skjelett(nb), self._skjelett(side))
        self.assertIn("Change from the previous close, Friday 18 December.", side)
        self.assertNotIn(">CCC<", side)   # en gammel børsdag
        self.assertLess(side.index("Biggest gainers"), side.index("Biggest losers"))
        self.assertIn("+3.00%", side)
        self.assertIn(">1,434.50<", side)
        # Aksjer uten engelsk side har adressen til den norske i dataene til skriptet.
        self.assertIn('"BBB":["B (Norwegian page)",1,"/aksjer/BBB/"]', side)
        self.assertIn('"BBB":["B",1]', nb)

    def test_uke(self):
        data = [{**self.AKSJER[1], "ex_dato": "2026-12-03", "annonsert_ex": "2026-12-03", "annonsert_utbytte": 1.5,
                 "utbetaling_dato": "2026-12-10"}, {**self.AKSJER[0], "rapport_dato": "2026-12-02"}]
        nb, side = (fs.lag_uke_liste(data, DAG, "2026-12-18T16:00:00Z", o) for o in (fs.NB, en.EN))
        self.assertGreaterEqual(nb.count("<section"), 2)
        self.assertEqual(self._skjelett(nb), self._skjelett(side))
        self.assertIn("Figures fetched Fri 18 Dec at 17:00.", side)
        self.assertRegex(side, r"buy by \d+ \w{3}<")
        tom = fs.lag_uke_liste([], DAG, "", en.EN)
        self.assertIn("no ex-dividend dates, no payments and no reports", tom)
        self.assertIn('href="/en/dividend-calendar/"', tom)


class TestForklaringEn(unittest.TestCase):
    """/en/how-to-calculate-dividends/ (2026-12-19): forklaringssiden på engelsk,
    med skattedelen for lesere i utlandet."""

    def test_siden_finnes_med_kildeskatt_og_lenke_til_kalkulatoren(self):
        side = en.fast_side_en("how-to-calculate-dividends", _data(), DAG)
        self.assertTrue(side)
        self.assertIn("25% withholding tax", side)
        self.assertIn('href="/en/tools/dividend-calculator/"', side)
        self.assertIn(".regne {", side)
        self.assertIn('<link rel="canonical" href="https://exday.no/en/how-to-calculate-dividends/"/>', side)

    def test_norsk_side_peker_til_engelsk_og_nevner_kildeskatten(self):
        with open(os.path.join(en.ROT, "utbyttekalkulator", "index.html"), encoding="utf-8") as f:
            t = f.read()
        self.assertIn('hreflang="en" href="https://exday.no/en/how-to-calculate-dividends/"', t)
        self.assertIn("25&nbsp;% kildeskatt", en.norsk_side_kilde("how-to-calculate-dividends"))

    def test_porten_skiller_tall_i_hver_sin_celle(self):
        import oversett
        self.assertEqual(oversett._tall("<td>5</td><td>129 000 kr</td>"), {"5", "129000"})
        self.assertEqual(oversett._tall("NOK 5,300"), {"5300"})


class TestFasteSiderErOversettelser(unittest.TestCase):
    """Verktøyene, artiklene og de andre faste sidene er de norske oversatt i ett stykke
    (26.12.2026). Før sto mange av dem som egne, kortere sider."""

    SLUGS = list(en.FASTE_SIDER)

    @staticmethod
    def _skjelett(t):
        t = t[t.index("<main"):t.index("</main>")]
        t = re.sub(r"<script\b.*?</script>|<svg\b.*?</svg>|<!--.*?-->", "", t, flags=re.S)
        return [m[0] + (" " + m[1] if m[1] else "")
                for m in re.findall(r"<([a-z0-9]+)\b(?:[^>]*?\bid=\"([^\"]+)\")?", t)
                if m[0] not in ("strong", "b", "em", "a", "i", "small", "td", "tr", "code", "br", "option")]

    def test_alle_norske_verktoy_har_en_engelsk_side(self):
        mapper = {f"/verktoy/{d}/" for d in os.listdir(os.path.join(en.ROT, "verktoy"))
                  if os.path.isdir(os.path.join(en.ROT, "verktoy", d))} | {"/verktoy/"}
        self.assertEqual(mapper - {en.FASTE_SIDER[s]["nb"] for s in self.SLUGS}, set())

    def test_samme_skjelett_stil_og_skript(self):
        for slug in self.SLUGS:
            with self.subTest(slug=slug):
                nb, side = en._norsk_fil(en.FASTE_SIDER[slug]["nb"]), en.fast_side_en(slug, _data(), DAG)
                # Listene datajobben fyller: samme dag og data på begge språk.
                for navn, blokk in (("UKE", lambda: fs.lag_uke_liste(_data(), DAG, fs.DATA_SIST_OPPDATERT)),
                                    ("BEV", lambda: fs.lag_bevegelser(_data(), *fs._priser_med_tid(en.ROT)))):
                    nb = re.sub(rf"<!--{navn}-LISTE:START-->.*?<!--{navn}-LISTE:SLUTT-->", lambda m: blokk(), nb, flags=re.S)
                self.assertTrue(side)
                self.assertEqual(self._skjelett(nb), self._skjelett(side))
                self.assertNotRegex(side, r"<!--(SKRIPT|BLOKK)")
                skript = [set(re.findall(r'<script src="(/assets/[^"]+)"', t)) - {"/assets/consent.js"}
                          for t in (nb, side)]
                self.assertEqual(*skript)
                self.assertIn(f'<link rel="canonical" href="https://exday.no/en/{slug}/"/>', side)
                self.assertIn(f'hreflang="en" href="https://exday.no/en/{slug}/"', nb)

    def test_ingen_norsk_i_skjult_tekst_eller_skript(self):
        """Porten leser teksten mellom taggene. aria-label og placeholder leses her,
        og skript skrevet inn på siden kan bare være kall."""
        import oversett
        for slug in self.SLUGS:
            side = en.fast_side_en(slug, _data(), DAG)
            kropp = side[side.index("<main"):side.index("</main>")]
            for navn, verdi in re.findall(r'(aria-label|placeholder|title)="([^"]*)"', kropp):
                self.assertFalse(oversett.NORSK_RE.findall(verdi), (slug, navn, verdi))
            for s in re.findall(r"<script>(.*?)</script>", kropp, re.S):
                self.assertRegex(s.strip(), r"^\w+\(\);$")

    def test_menyen_og_brodsmulen(self):
        meny = fs._site_nav_html("/en/tools/", "en")
        for slug in self.SLUGS:
            if slug.startswith("tools") or slug in ("delisted-stocks", "articles", "this-week", "movers"):
                self.assertIn(f'href="/en/{slug}/"', meny)
        smule = en.fast_side_en("tools/fire-calculator", _data(), DAG).split('<nav class="brodsmule"', 1)[1]
        self.assertIn('<a href="/en/tools/">Tools</a>', smule.split("</nav>", 1)[0])

    def test_en_endring_paa_norsk_er_ogsaa_gjort_paa_engelsk(self):
        """Eierens regel: en endring på en norsk side er ikke ferdig før den engelske
        har den. Feiler denne, kjør python scripts/oversett_side.py SIDE."""
        import oversett
        rader = oversett.tekster()["side"]
        for slug in en.SIDEKILDER:
            self.assertEqual(rader[slug]["kilde"], oversett.kontrollsum(en.norsk_side_kilde(slug)),
                             f"python scripts/oversett_side.py {slug}")

    def test_oversett_side_ber_bare_om_det_som_er_endret(self):
        import oversett, oversett_side as os_   # noqa: E401
        def rens(t):
            return re.sub(r"\s+", "", t)
        for slug in en.SIDEKILDER:   # uendret: nøyaktig den lagrede teksten kommer ut igjen
            tekst, mangler = os_.bygg(slug, {})
            self.assertEqual(mangler, [], slug)
            self.assertEqual(rens(tekst), rens(oversett.tekster()["side"][slug]["tekst"]), slug)
        ekte = en._norsk_fil("/verktoy/fire-kalkulator/")
        ny = ekte.replace("Målet er å bygge opp nok kapital", "Målet er å spare opp nok kapital")
        self.assertNotEqual(ny, ekte)
        gammel = en.norsk_side_kilde("tools/fire-calculator")
        with unittest.mock.patch.object(en, "_norsk_fil", lambda nb: ny), \
                unittest.mock.patch.object(os_, "gammel_kilde", lambda slug: gammel):
            _, mangler = os_.bygg("tools/fire-calculator", {})
            self.assertEqual(len(mangler), 1)
            tekst, _ = os_.bygg("tools/fire-calculator", {mangler[0]: "The aim is to save enough."})
        self.assertIn("The aim is to save enough.", tekst)
        self.assertIn('href="/en/articles/share-savings-account-ask/"', tekst)

    def test_ingen_merker_fra_oversettelsen_blir_staaende(self):
        for slug in self.SLUGS:
            side = en.fast_side_en(slug, _data(), DAG)
            self.assertNotRegex(side, r"<(a|span|strong|em|b)\d+>|<!--SMULE", slug)
            self.assertEqual(side.count('<nav class="brodsmule"'), 1, slug)
            self.assertEqual(side.count("<h1"), 1, slug)

    def test_datablokkene_er_de_samme_paa_engelsk(self):
        aksjer = _data()
        def rader(slug, id_):
            return json.loads(re.search(rf'id="{id_}">(.*?)</script>', en.fast_side_en(slug, aksjer, DAG), re.S)[1])
        nb = fs.skattedata(aksjer)
        self.assertEqual([r[:3] for r in rader("tools/dividend-tax", "us-data")], [r[:3] for r in nb])
        land = {r[3]["l"] for r in rader("tools/dividend-tax", "us-data") if len(r) > 3 and "l" in r[3]}
        self.assertIn("in the Marshall Islands", land)
        bygg = rader("tools/dividend-year", "by-data")
        self.assertEqual([(r[0], r[3], r[4]) for r in bygg],
                         [(r[0], r[3], r[4]) for r in fs.bygg_aar_data(aksjer, DAG)])
        self.assertLessEqual({r[2] for r in bygg}, set(en.SEKTOR_EN.values()))

    def test_tallene_i_teksten_er_de_samme(self):
        """Tallene i FIRE- og huslånsteksten regnes om av JS-testene på norsk. Den
        engelske må ha de samme, i samme rekkefølge."""
        def tall(t, attr):
            ut = re.findall(rf'<span {attr}="([^"]+)" data-felt="(\w+)">([^<]+)<', t)
            return [(a, f, re.sub(r"&nbsp;|[ ,.%\u00a0]", "", v)) for a, f, v in ut]
        for slug, attr in (("tools/fire-calculator", "data-fire"), ("tools/mortgage-vs-investing", "data-hl")):
            nb = tall(en._norsk_fil(en.FASTE_SIDER[slug]["nb"]), attr)
            self.assertGreater(len(nb), 5)
            self.assertEqual(sorted(nb), sorted(tall(en.fast_side_en(slug, _data(), DAG), attr)))

    def test_kalkulatoren_har_satsen_for_lesere_i_utlandet(self):
        side = en.fast_side_en("tools/dividend-calculator", _data(), DAG)
        self.assertIn('id="k-skatt" type="number" value="25"', side)
        self.assertIn("25% withholding tax", side)

    def test_skriptet_tegner_resultatet_for_siden_vises(self):
        """Med defer kom resultatet etter første tegning, og siden hoppet (CLS 0,16
        i kalkulatoren og 0,29 i sektorrebalanseringen på 320 px)."""
        for slug, id_, skript in (("tools/dividend-calculator", "k-tbody", "kalkulator.js"),
                                  ("tools/sector-rebalancing", "sb-tabell", "sektorrebalansering.js")):
            for t in (en._norsk_fil(en.FASTE_SIDER[slug]["nb"]), en.fast_side_en(slug, _data(), DAG)):
                self.assertNotIn(f'{skript}" defer', t)
                self.assertLess(t.index(f'id="{id_}"'), t.index(f'src="/assets/{skript}"'))
                self.assertLess(t.index(f'src="/assets/{skript}"'), t.index("</main>"))
                self.assertEqual(t.count(f'src="/assets/{skript}"'), 1)


class TestRapporterEn(unittest.TestCase):
    """Rapportoppsummeringer på engelsk (2026-12-20): porten krever samme tall,
    fortegn og enhet i hver celle, og siden finnes bare med en gyldig oversettelse."""

    NO = {"resultat": "Resultatet ble 9,8 milliarder kroner i 3. kvartal.",
          "nokkeltall": [{"navn": "Resultat etter skatt", "naa": "9,8 mrd. kr", "forrige": "−204 mill. USD"}],
          "utbytte": "Utbyttet er 2,30 kroner per aksje.", "plan": "", "ellers": ["Gjelden falt 5 %."]}
    EN = {"resultat": "Net profit was 9.8 billion kroner in the third quarter.",
          "nokkeltall": [{"navn": "Net profit", "naa": "NOK 9.8 billion", "forrige": "−204 million USD"}],
          "utbytte": "The dividend is 2.30 kroner per share.", "plan": "", "ellers": ["Debt fell 5%."]}

    def _feil(self, en):
        import oversett
        return oversett.valider_rapport(json.dumps(en), json.dumps(self.NO, ensure_ascii=False, sort_keys=True))

    def test_gyldig_oversettelse_godtas(self):
        self.assertEqual(self._feil(self.EN), [])

    def test_feil_tall_enhet_og_fortegn_avvises(self):
        import copy
        for felt, verdi in (("naa", "NOK 9.9 billion"), ("naa", "NOK 9.8 million"),
                            ("forrige", "204 million USD"), ("forrige", "−204 million NOK")):
            en = copy.deepcopy(self.EN)
            en["nokkeltall"][0][felt] = verdi
            self.assertTrue(self._feil(en), verdi)
        en = copy.deepcopy(self.EN)
        en["utbytte"] = "The dividend is 2.40 kroner per share."
        self.assertTrue(self._feil(en))
        en = copy.deepcopy(self.EN)
        en["ellers"] = []
        self.assertTrue(self._feil(en))

    def test_lagrede_oversettelser_bestaar(self):
        import oversett, kvartalsrapport as kr
        alle = kr.les_rapporter(ROT)
        for nokkel, rad in oversett.tekster().get("rapport", {}).items():
            t, _, p = nokkel.partition("/")
            r = next((x for x in alle.get(t, []) if x.get("periode") == p), None)
            if r is None or rad["kilde"] != oversett.kontrollsum(oversett.rapport_kilde(r)):
                continue  # utdatert: siden viser den ikke
            self.assertEqual(oversett.valider_rapport(rad["tekst"], oversett.rapport_kilde(r)), [], nokkel)

    def test_side_og_lenker(self):
        import kvartalsrapport as kr
        alle = kr.les_rapporter(ROT)
        a = next(x for x in _data() if x["ticker"] == "EQNR")
        rapporter = en.rapporter_en("EQNR", alle)
        self.assertTrue(rapporter)
        side = en.rapport_side_en(a, rapporter)
        self.assertIn('href="https://exday.no/en/stocks/EQNR/reports/"', side)
        self.assertIn("Third quarter 2026", side)
        self.assertIn("11.95 billion USD", side)
        self.assertNotIn("milliarder", side)
        boks, url = en.rapport_boks_en(a, alle)
        self.assertEqual(url, "/en/stocks/EQNR/reports/")
        self.assertNotIn('hreflang="nb"', en.faner_en(True, url))
        # Uten oversettelse: ingen engelsk side, boksen lenker til den norske.
        self.assertEqual(en.rapporter_en("EQNR", {"EQNR": [dict(alle["EQNR"][0], resultat="Endret.")]}), [])

    def test_periode_en(self):
        self.assertEqual(en.periode_en("2026-Q3"), "Third quarter 2026")
        self.assertEqual(en.periode_en("2026-H1"), "First half 2026")
        self.assertEqual(en.periode_en("2026-AR"), "Full year 2026")


class TestValutaForan(unittest.TestCase):
    """Kurshodet skrev «15.49 NOK» og ingressen «NOK 15.49» (26.12.2026)."""

    def test_kurshodet_har_valutaen_foran(self):
        a = next(x for x in _data() if x["ticker"] == "EQNR")
        hode = re.sub(r"<[^>]+>", "", fs._lag_kurshode(a, "NOK", today="2026-12-26", o=en.EN))
        self.assertIn("NOK" + en.nf(a["pris"]), hode)
        self.assertNotRegex(hode, r"\d ?NOK\b(?! ?\d)")


class TestDekning(unittest.TestCase):
    """oversett.py --dekning til statussiden (2026-12-20): teller det som
    mangler eller er utdatert på engelsk, og bare det som kan få en side."""

    def test_dekning_paa_dataene(self):
        import oversett
        d = oversett.dekning()
        self.assertGreater(d["aksjer_mulige"], 100)
        self.assertLessEqual(d["rapporter_oversatt"], d["rapporter"])
        self.assertNotIn("EQNR", d["rapporter_uten"])  # oversatt 20.12.2026
        tekst = oversett.dekning_tekst(d)
        self.assertIn("Engelske aksjesider:", tekst)
        self.assertIn("Rapporter på engelsk:", tekst)

    def test_mangler_og_utdatert_skilles(self):
        import oversett
        aksjer = {a["ticker"]: a for a in _data()}
        a = next(x for x in aksjer.values() if fs.har_engelsk_side(x))
        ekte = oversett.tekster
        data = json.loads(json.dumps(ekte()))
        data["selskap"][a["ticker"]]["kilde"] = "0" * 16
        try:
            oversett.tekster = lambda: data
            d = oversett.dekning(aksjer)
            self.assertIn(a["ticker"], d["utdatert"].get("selskap", []))
            self.assertNotIn(a["ticker"], d["aksjer_uten_side"])
            del data["selskap"][a["ticker"]]
            d = oversett.dekning(aksjer)
            self.assertIn(a["ticker"], d["aksjer_uten_side"])
        finally:
            oversett.tekster = ekte
        self.assertIn("og 2 til", oversett.dekning_tekst(
            {"aksjer_mulige": 3, "aksjer_uten_side": ["A", "B", "C"], "utdatert": {}, "mangler": {},
             "rapporter": 0, "rapporter_oversatt": 0, "rapporter_uten": []}, vis=1))

class TestArtikkelEn(unittest.TestCase):
    """Trinn 6: den første artikkelen på engelsk, «Hva er ex-dato?»."""

    SLUG = "articles/what-is-the-ex-dividend-date"
    NB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "artikler", "hva-er-ex-dato",
                      "index.html")

    def test_siden_finnes_med_article_ld(self):
        side = en.fast_side_en(self.SLUG, _data(), DAG)
        self.assertIn('<h1 class="side-h1 mb-4">What is the ex-dividend date?', side)
        self.assertIn('"@type": "Article"', side)
        self.assertIn('hreflang="nb" href="https://exday.no/artikler/hva-er-ex-dato/"', side)

    def test_datoene_folger_den_norske(self):
        with open(self.NB, encoding="utf-8") as f:
            nb = f.read()
        side = en.fast_side_en(self.SLUG, _data(), DAG)
        for k in ("datePublished", "dateModified"):
            verdi = re.search(rf'"{k}":\s*"([\d-]+)"', nb).group(1)
            self.assertIn(f'"{k}": "{verdi}"', side)

    def test_norsk_peker_til_engelsk_og_kalenderen_lenker(self):
        with open(self.NB, encoding="utf-8") as f:
            nb = f.read()
        self.assertIn(f'hreflang="en" href="https://exday.no/en/{self.SLUG}/"', nb)
        self.assertIn(f'href="/en/{self.SLUG}/"', en.kalender_side_en(_data(), DAG))


class TestArtikkelEnYield(unittest.TestCase):
    """Trinn 6: «Hva er direkteavkastning?» på engelsk."""

    SLUG = "articles/what-is-dividend-yield"
    NB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "artikler",
                      "hva-er-direkteavkastning", "index.html")

    def test_side_med_article_ld_og_hreflang(self):
        side = en.fast_side_en(self.SLUG, _data(), DAG)
        self.assertIn("What is dividend yield?", side)
        self.assertIn('"@type": "Article"', side)
        self.assertIn('"dateModified": "2026-10-21"', side)
        self.assertNotIn("Les også", side)
        with open(self.NB, encoding="utf-8") as f:
            self.assertIn(f'hreflang="en" href="https://exday.no/en/{self.SLUG}/"', f.read())

    def test_hoyest_yield_lenker_til_artikkelen(self):
        self.assertIn(f'href="/en/{self.SLUG}/"',
                      en.toppliste_side_en("hoyest-utbytte", _data(), DAG))


class TestArtikkelEnVedtak(unittest.TestCase):
    """Trinn 6: «Slik vedtas utbytte» på engelsk."""

    SLUG = "articles/how-dividends-are-approved"
    NB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "artikler",
                      "slik-vedtas-utbytte", "index.html")

    def test_side_med_article_ld_og_hreflang(self):
        side = en.fast_side_en(self.SLUG, _data(), DAG)
        self.assertIn("Dividends in 2027: when companies propose, approve and pay", side)
        self.assertIn('"@type": "Article"', side)
        self.assertNotIn("Les også", side)
        with open(self.NB, encoding="utf-8") as f:
            self.assertIn(f'hreflang="en" href="https://exday.no/en/{self.SLUG}/"', f.read())

    def test_kalenderen_lenker_til_artikkelen(self):
        self.assertIn(f'href="/en/{self.SLUG}/"', en.kalender_side_en(_data(), DAG))



class TestArtikkelEnSparebank(unittest.TestCase):
    """Trinn 6: «Sparebanker på Oslo Børs» på engelsk."""

    SLUG = "articles/savings-banks-oslo-bors"
    NB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "artikler",
                      "sparebanker-oslo-bors", "index.html")

    def test_side_med_article_ld_og_hreflang(self):
        side = en.fast_side_en(self.SLUG, _data(), DAG)
        self.assertIn("Savings banks on Oslo Børs: why their dividends are steady", side)
        self.assertIn('"@type": "Article"', side)
        self.assertNotIn("Les også", side)
        with open(self.NB, encoding="utf-8") as f:
            self.assertIn(f'hreflang="en" href="https://exday.no/en/{self.SLUG}/"', f.read())

    def test_finanssiden_lenker_til_artikkelen(self):
        aksjer = [a for a in _data() if a.get("sektor") == "Finans"]
        self.assertIn(f'href="/en/{self.SLUG}/"', en.sektor_side_en("Finans", aksjer, DAG))


class TestArtikkelEnShipping(unittest.TestCase):
    """Trinn 6: «Norske shippingaksjer» på engelsk (22.12.2026)."""

    SLUG = "articles/norwegian-shipping-stocks"
    NB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "artikler",
                      "norske-shippingaksjer", "index.html")

    def test_side_med_article_ld_og_hreflang(self):
        side = en.fast_side_en(self.SLUG, _data(), DAG)
        self.assertIn("Norwegian shipping stocks and dividends", side)
        self.assertIn('"@type": "Article"', side)
        self.assertNotIn("Les også", side)
        with open(self.NB, encoding="utf-8") as f:
            nb = f.read()
        self.assertIn(f'hreflang="en" href="https://exday.no/en/{self.SLUG}/"', nb)
        # Vedtatt 14.12.2026 (Lovvedtak 20 (2026-2027), skatteloven § 10-21).
        self.assertIn("Stortinget vedtok 14. desember 2026", nb)
        self.assertNotIn("Forslaget blir lov", nb)

    def test_shippingsiden_lenker_til_artikkelen(self):
        aksjer = [a for a in _data() if a.get("sektor") == "Shipping"]
        self.assertIn(f'href="/en/{self.SLUG}/"', en.sektor_side_en("Shipping", aksjer, DAG))

    def test_hardt_mellomrom_deler_ikke_tallet(self):
        import oversett
        self.assertEqual(oversett._tall("skip på 5&nbsp;000 tonn"), {"5000"})


class TestArtikkelEnGrowth(unittest.TestCase):
    """Trinn 6: «Euronext Growth på ASK» på engelsk (22.12.2026)."""

    NB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "artikler",
                      "euronext-growth-ask", "index.html")

    def test_side_med_article_ld_og_hreflang(self):
        side = en.fast_side_en(en.GROWTH_ARTIKKEL, _data(), DAG)
        self.assertIn("Euronext Growth in the share savings account (ASK)", side)
        self.assertIn('"@type": "Article"', side)
        self.assertNotIn("Les også", side)
        with open(self.NB, encoding="utf-8") as f:
            self.assertIn(f'hreflang="en" href="https://exday.no/en/{en.GROWTH_ARTIKKEL}/"', f.read())

    def test_hvem_som_kan_ha_ask_og_lenker_inn(self):
        """Skatteloven § 10-21 første ledd: privatpersoner bosatt i EØS, ikke bare i Norge."""
        import oversett
        sider = oversett.tekster()["side"]
        for slug, rad in sider.items():
            self.assertNotIn("open only to taxpayers resident in Norway", rad["tekst"], slug)
        for slug in (en.SPAREBANK_ARTIKKEL, en.SHIPPING_ARTIKKEL, "faq"):
            self.assertIn(f'href="/en/{en.GROWTH_ARTIKKEL}/"', sider[slug]["tekst"], slug)


class TestArtiklerEn2212(unittest.TestCase):
    """22.12.2026: seks artikler til på engelsk, og en oversikt på /en/articles/."""

    def test_hver_oversatte_artikkel_har_side_og_hreflang(self):
        for slug, cfg, pub in en.artikler_en():
            side = en.fast_side_en(slug, _data(), DAG)
            self.assertIn('"@type": "Article"', side, slug)
            self.assertIn('<a href="/en/articles/">Articles</a>', side, slug)
            self.assertNotIn("Les også", side, slug)
            self.assertTrue(pub, slug)
            with open(os.path.join(en.ROT, cfg["nb"].strip("/"), "index.html"), encoding="utf-8") as f:
                self.assertIn(f'hreflang="en" href="https://exday.no/en/{slug}/"', f.read(), slug)

    def test_oversikten_og_menyen(self):
        side = en.fast_side_en("articles", _data(), DAG)
        self.assertGreaterEqual(len(en.artikler_en()), 12)
        for slug, _, _ in en.artikler_en():
            self.assertIn(f'href="/en/{slug}/"', side)
        self.assertIn('hreflang="nb" href="https://exday.no/artikler/"', side)
        self.assertIn('href="/en/articles/"', fs._site_nav_html("/en/articles/", "en"))
        with open(os.path.join(en.ROT, "artikler", "index.html"), encoding="utf-8") as f:
            self.assertIn('hreflang="en" href="https://exday.no/en/articles/"', f.read())

    def test_ingen_lenker_til_en_norsk_artikkel_som_finnes_paa_engelsk(self):
        import oversett
        oversatt = {cfg["nb"] for _, cfg, _ in en.artikler_en()}
        for slug, rad in oversett.tekster()["side"].items():
            for nb in oversatt:
                self.assertNotIn(f'href="{nb}', rad["tekst"], slug)

    def test_frekvensblokkene_bygges_paa_engelsk(self):
        side = en.fast_side_en("articles/how-to-read-the-dividend-calendar", _data(), DAG)
        self.assertIn("<th>Median yield</th>", side)
        self.assertIn("of the quarterly payers are cyclical companies", side)
        for ord_ in ("Frekvens", "Kvartalsvis", "betalerne"):
            self.assertNotIn(ord_, side.split("<article", 1)[1].split("</article>", 1)[0])
        # Tallene i den norske er ikke kilde, så en ny kjøring gjør ikke teksten utdatert.
        self.assertIn("<!--FREKV:analyse--><!--/FREKV-->",
                      en.norsk_side_kilde("articles/how-to-read-the-dividend-calendar"))


class TestLikNorsk2112(unittest.TestCase):
    """Designreviewet 21.12.2026, punkt 7: den engelske kalenderen og
    utbyttehistorikken på den engelske aksjesiden har samme oppbygging og
    klasser som de norske."""

    def test_kalenderen_har_den_norske_oppbyggingen(self):
        data = _data()
        dag = datetime.date(2026, 12, 12)
        side = en.kalender_side_en(data, dag, "2026-12-12T17:00:00Z")
        nb = fs.lag_kalender_kropp(fs.kalender_rader(data, dag), dag)
        for biter in ('<div class="space-y-3 max-w-3xl">',
                      'text-sm sm:text-base text-gray-600 dark:text-gray-400 leading-relaxed les',
                      'rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-5 space-y-3',
                      '<h2 id="kal-uke-tittel" class="text-lg font-bold text-gray-900 dark:text-gray-100">',
                      '<h2 id="kal-tittel" class="text-lg font-bold text-gray-900 dark:text-gray-100">',
                      '<ul class="grid gap-3 sm:grid-cols-2 text-sm">', '<li class="kal-uke-rad">'):
            self.assertIn(biter, nb)
            self.assertIn(biter, side)
        self.assertIn('<main class="side-bred py-6 space-y-8', side)
        self.assertNotIn('class="wrap"', side)
        self.assertNotIn("en-kal-uke", side)

    def test_historikken_har_diagram_og_yield(self):
        data = _data()
        a = next(x for x in data if len(x.get("historiske_utbytter") or []) >= 3
                 and fs.har_engelsk_side(x))
        aar = max(h["ar"] for h in a["historiske_utbytter"])
        tekst = fs._historikk_seksjon(a, f"{aar}-12-12", en.EN)
        self.assertIn('<svg viewBox="0 0 420 180"', tekst)
        self.assertIn('aria-label="Dividends per share in ', tekst)
        self.assertNotIn("per aksje", tekst)
        self.assertIn('<table class="data-tabell tall-kolonner"><thead><tr><th>Year</th>'
                      '<th>Dividend</th><th>Yield</th>', tekst)
        self.assertIn('<span class="hist-paagaar">so far this year</span>', tekst)
        rader = tekst.split("<tbody>", 1)[1].count("<tr>")
        self.assertEqual(rader, len(a["historiske_utbytter"]))

    def test_norsk_diagram_er_uendret(self):
        hist = [{"ar": 2024, "utbytte": 1.5, "yield": 3.2}, {"ar": 2025, "utbytte": 2.25, "yield": 4.8}]
        svg = fs._generer_hist_chart(hist, "NOK")
        self.assertIn('aria-label="Historiske utbytter per aksje i NOK"', svg)
        self.assertIn("NOK per aksje</text>", svg)
        self.assertIn("2,25 NOK · 4,8", svg)
        en_svg = fs._generer_hist_chart(hist, "NOK", "en")
        self.assertIn("2.25 NOK · 4.8% yield", en_svg)
        self.assertIn("NOK per share</text>", en_svg)


if __name__ == "__main__":
    unittest.main()
