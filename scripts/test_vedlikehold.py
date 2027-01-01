#!/usr/bin/env python3
"""Tester for vedlikehold.py — klassifisering og oppsummering, uten nett.

Titlene er ekte NewsWeb-titler fra 30.09–09.10.2026. Hvert mønster skal ha et
treff det ble skrevet for, og en tittel det ikke skal treffe.
"""
import datetime
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vedlikehold as v  # noqa: E402

UTC = datetime.timezone.utc


def melding(utsteder, tittel, kategori=1010, dato="2026-10-02T08:00:00Z", mid=1):
    return {"issuerSign": utsteder, "issuerName": f"{utsteder} ASA", "title": tittel,
            "publishedTime": dato, "messageId": mid,
            "category": [{"id": kategori, "category_en": "x"}]}


KATALOG = {"AKVA": ["AKVA"], "AQUA": ["AQUA"], "ELMRA": ["ELMRA"], "AKER": ["AKER"],
           "ODF": ["ODF", "ODFB"], "TORM": ["TORM"], "MULTI": ["MULTI"], "SKUE": ["SKUE"],
           "ROMER": ["ROMER"], "NOHAL": ["NOHAL"]}


class TestUtAvKatalogen(unittest.TestCase):
    def test_anbefalt_bud_er_mulig_ut(self):
        r = v.klassifiser([melding("AKVA", "AKVA group ASA: Agreement between AKVA group and "
                                   "Yanmar on a recommended voluntary cash offer for all "
                                   "shares in AKVA group")], KATALOG)
        self.assertEqual([f["utsteder"] for f in r["ut_mulig"]], ["AKVA"])
        self.assertEqual(r["ut_vedtatt"], [])

    def test_siste_handelsdag_er_avgjort(self):
        r = v.klassifiser([melding("AKER", "Aker BioMarine: Last day of trading")], KATALOG)
        self.assertEqual(len(r["ut_vedtatt"]), 1)

    def test_kjoperen_i_en_fusjon_er_ikke_paa_vei_ut(self):
        # Aker kjøpte Aker BioMarine. Den første versjonen av mønsteret merket
        # Aker selv som avgjort ut.
        r = v.klassifiser([
            melding("AKER", "Aker ASA: Conditions for completion of merger with Aker "
                    "BioMarine satisfied"),
            melding("AKER", "Aker ASA: Merger with Aker BioMarine completed", mid=2)], KATALOG)
        self.assertEqual(r["ut_vedtatt"], [])

    def test_emisjon_er_ikke_et_bud(self):
        r = v.klassifiser([
            melding("TORM", "TORM plc announces secondary public offering of its class A "
                    "common shares by a selling shareholder"),
            melding("AKER", "Mutares announces results of partial repurchase offer for "
                    "outstanding Nordic Bond 2023/2027", mid=2)], KATALOG)
        self.assertEqual(r["ut_mulig"], [])

    def test_b_aksjen_folger_utstederen(self):
        r = v.klassifiser([melding("ODF", "Odfjell SE: Last day of trading")], KATALOG)
        self.assertEqual(r["ut_vedtatt"][0]["tickere"], ["ODF", "ODFB"])


class TestFusjon(unittest.TestCase):
    """Fusjoner som ikke ble fanget før 14.10.2026. Titlene er ekte."""

    def test_klarering_av_fusjonen(self):
        # 689366, 18.12.2026: siste handelsdag sto i meldingen, og ingen gruppe fikk den.
        r = v.klassifiser([melding(
            "MULTI", "The merger between Multiconsult and Rejlers is proceeding following "
            "receipt of all required clearances, including conditional approval")], KATALOG)
        self.assertEqual(len(r["ut_mulig"]), 1)

    def test_fusjon_mellom_likeverdige(self):
        r = v.klassifiser([
            melding("MULTI", "Multiconsult and Rejlers to create a leading pan-Nordic "
                    "multidisciplinary consultancy group through a merger of equals"),
            melding("MULTI", "The nomination committees of Rejlers and Multiconsult present a "
                    "proposal for the board of directors of the combined company", mid=2),
            # Navnet på finansdirektøren er tatt ut av tittelen.
            melding("MULTI", "Multiconsult CFO to step down upon completion of the proposed "
                    "merger with Rejlers", mid=3)], KATALOG)
        self.assertEqual(len(r["ut_mulig"]), 3)

    def test_sammenslaaing_av_sparebanker(self):
        r = v.klassifiser([
            melding("SKUE", "Skue Sparebank og Romerike Sparebank inngår intensjonsavtale om "
                    "sammenslåing"),
            melding("ROMER", "Skue Sparebank og Romerike Sparebank inngår intensjonsavtale om "
                    "sammenslåing", mid=2)], KATALOG)
        self.assertEqual(sorted(f["utsteder"] for f in r["ut_mulig"]), ["ROMER", "SKUE"])

    def test_konsernintern_fusjon_er_ikke_paa_vei_ut(self):
        r = v.klassifiser([
            melding("AKVA", "AKVA group ASA: Completion of intragroup merger with Submerged AS"),
            melding("AKER", "Aker ASA: Internal transfer of shares in Aker BioMarine in "
                    "preparation for completion of merger", mid=2),
            melding("NOHAL", "Nordic Halibut AS – Intra-group merger between Nordic Halibut "
                    "and Thule Marine AS", mid=3)], KATALOG)
        self.assertEqual(r["ut_mulig"], [])
        self.assertEqual(r["ut_vedtatt"], [])


class TestAksjepost(unittest.TestCase):
    """Salg av en aksjepost i et selskap i katalogen (12.12.2026). Måsøval sto
    uten hendelse i fem måneder fordi ingen av titlene traff UT_MULIG.
    Titlene er ekte."""

    KAT = {"MAS": ["MAS"], "SALM": ["SALM"], "ITERA": ["ITERA"], "KCC": ["KCC"],
           "ENH": ["ENH"], "POL": ["POL"], "VEND": ["VEND"], "LSG": ["LSG"],
           "AKRBP": ["AKRBP"], "AKER": ["AKER"], "WWI": ["WWI", "WWIB"]}
    NAVN = {"MAS": "Måsøval AS", "SALM": "SalMar ASA", "ITERA": "Itera ASA",
            "KCC": "Klaveness Combination Carriers ASA", "ENH": "SED Energy Holdings Plc",
            "POL": "Polaris Media ASA", "VEND": "Vend Marketplaces ASA",
            "LSG": "Lerøy Seafood Group ASA", "AKRBP": "Aker BP ASA", "AKER": "Aker ASA",
            "WWI": "Wilh. Wilhelmsen Holding ASA", "WWIB": "Wilh. Wilhelmsen Holding ASA"}

    def kl(self, meldinger):
        return v.klassifiser(meldinger, self.KAT, navn=self.NAVN)

    def test_maasoval_og_salmar(self):
        r = self.kl([
            melding("MAS", "Heimstø har inngått avtale om salg av aksjene i Måsøval til SalMar"),
            melding("MAS", "Heimstø has entered into an agreement to sell its shares in "
                    "Måsøval to SalMar", mid=2),
            melding("SALM", "SalMar enters into agreement to acquire 70% of the shares in "
                    "Måsøval", mid=3),
            melding("SALM", "SalMar har inngått avtale om kjøp av 70% av aksjene i Måsøval",
                    mid=4)])
        self.assertEqual(len(r["ut_mulig"]), 4)
        # Meldingene under kjøperen gjelder Måsøval, ikke SalMar.
        self.assertEqual({tuple(f["tickere"]) for f in r["ut_mulig"]}, {("MAS",)})

    def test_kjoper_utenfor_katalogen(self):
        r = self.kl([melding("HEIM", "Heimstø har inngått avtale om salg av aksjene i "
                             "Måsøval til SalMar")])
        self.assertEqual([f["tickere"] for f in r["ut_mulig"]], [["MAS"]])

    def test_b_aksjen_folger_med(self):
        r = self.kl([melding("XYZ", "XYZ enters into agreement to acquire 60% of the "
                             "shares in Wilh. Wilhelmsen Holding")])
        self.assertEqual(r["ut_mulig"][0]["tickere"], ["WWI", "WWIB"])

    def test_salg_og_kjop_som_ikke_er_oppkjop(self):
        r = self.kl([
            melding("ITERA", "Itera ASA: Offer to buy back shares in Itera ASA"),
            melding("KCC", "Block Sale of Existing Shares in Klaveness Combination "
                    "Carriers ASA completed", mid=2),
            melding("ENH", "Contemplated secondary placement of existing shares in SED "
                    "Energy Holdings Plc", mid=3),
            melding("POL", "Polaris Media ASA (POL): Salg av aksjer i Vend Marketplaces ASA",
                    mid=4),
            melding("POL", "Polaris Media ASA (POL): Polaris Media kjøper seg opp til 100 % "
                    "eierandel i Polaris Media Sør", mid=5),
            melding("AKRBP", "Successful sale of existing shares in Aker BP ASA", mid=6),
            melding("AKBM", "Flaggemelding – DNB Bank ASA passerer 10 % eierandel i Aker "
                    "BioMarine ASA", mid=7),
            melding("AKER", "Aker ASA: Internal transfer of shares in Aker BioMarine in "
                    "preparation for completion of merger", mid=8)])
        self.assertEqual(r["ut_mulig"], [])

    def test_kjop_av_selskap_utenfor_katalogen(self):
        r = self.kl([melding("LSG", "Lerøy Seafood Group ASA: Lerøy enters into an agreement "
                             "to acquire 47.7% of the shares in Sjøtroll Havbruk")])
        self.assertEqual(r["ut_mulig"], [])

    def test_lengste_navn_vinner(self):
        # «Aker» er et prefiks av «Aker BP»; tittelen gjelder Aker BP.
        self.assertEqual(v.aksjepost_i(
            "XYZ agrees to acquire all shares in Aker BP ASA",
            v.navneliste(self.KAT, self.NAVN)), "AKRBP")

    def test_uten_navn_som_for(self):
        r = v.klassifiser([melding("MAS", "Heimstø has entered into an agreement to sell its "
                                   "shares in Måsøval to SalMar")], self.KAT)
        self.assertEqual(r["ut_mulig"], [])


class TestHjemland(unittest.TestCase):
    KAT = {**KATALOG, "CADLR": ["CADLR"]}

    def test_redomisilering_fanges(self):
        # Cadeler 21.09.2026 (melding 682824), som første versjon gikk glipp av.
        r = v.klassifiser([melding("CADLR", "Cadeler initiates its redomiciliation from "
                                   "Denmark to the United Kingdom, to be implemented through "
                                   "a share exchange offer by Cadeler plc for all outstanding "
                                   "shares")], self.KAT)
        self.assertEqual([f["utsteder"] for f in r["hjemland"]], ["CADLR"])

    def test_spleis_og_nytt_isin_fanges(self):
        r = v.klassifiser([melding("AKER", "Aker ASA: Reverse share split and new ISIN")],
                          self.KAT)
        self.assertEqual(len(r["hjemland"]), 1)

    def test_vanlig_bud_er_ikke_hjemlandsbytte(self):
        r = v.klassifiser([
            melding("CADLR", "Cadeler A/S – Independent statement related to the voluntary "
                    "offer by Cadeler plc for the shares in Cadeler A/S"),
            melding("TORM", "TORM plc announces secondary public offering of its class A "
                    "common shares by a selling shareholder", mid=2)], self.KAT)
        self.assertEqual(r["hjemland"], [])
        self.assertEqual([f["utsteder"] for f in r["ut_mulig"]], ["CADLR"])


class TestMarkedOgStans(unittest.TestCase):
    def test_flytting_til_growth_fanges(self):
        r = v.klassifiser([melding("AQUA", "Aqualis ASA: Initiates the process of re-listing "
                                   "to Euronext Growth Oslo", kategori=1104)], KATALOG)
        self.assertEqual([f["utsteder"] for f in r["marked"]], ["AQUA"])

    def test_obligasjonslan_er_ikke_markedsbytte(self):
        r = v.klassifiser([melding("AKER", "Euronext Oslo Børs – Aker ASA - Received "
                                   "application for listing of bonds")], KATALOG)
        self.assertEqual(r["marked"], [])

    def test_borsens_vedtak_om_opptak_fanges(self):
        """Euronexts egne meldinger under selskapets utsteder (4.12.2026). AQUAs
        vedtak om flytting til Growth og CAPTs til Oslo Børs traff ingenting."""
        kat = {**KATALOG, "CAPT": ["CAPT"]}
        r = v.klassifiser([
            melding("AQUA", "Euronext Oslo Børs - Vedtak om opptak til handel - Aqualis ASA",
                    mid=687473),
            melding("AQUA", "Euronext Oslo Børs - Decision on admission to trading - Aqualis ASA",
                    mid=687472),
            melding("CAPT", "Euronext Oslo Børs – Vedtak om opptak til handel – Capital "
                    "Tankers Corp.", mid=686914),
            melding("CAPT", "Euronext Oslo Børs - Received application for admission to "
                    "trading – Capital Tankers Corp.", mid=667966)], kat)
        self.assertEqual(sorted(f["id"] for f in r["marked"]),
                         [667966, 686914, 687472, 687473])

    def test_opptak_som_ikke_er_markedsbytte(self):
        # Obligasjoner, sentralbanksertifikater og selskapets egen emisjon.
        r = v.klassifiser([
            melding("AKER", "Euronext Oslo Børs - DNB BANK ASA - Received application for "
                    "listing of bonds"),
            melding("AKER", "Euronext Oslo Børs - Norges Bank - Received application for "
                    "admission to trading of central bank certificate", mid=2),
            melding("AKER", "Aker ASA: Admission to trading of new shares", mid=3),
            melding("HEDER", "Euronext Oslo Børs - Vedtak om opptak til handel - Heder Bank ASA",
                    mid=4)], KATALOG)
        self.assertEqual(r["marked"], [])
        # Et selskap utenfor katalogen er en ny notering, ikke et markedsbytte.
        self.assertEqual([f["utsteder"] for f in r["nye_noteringer"]], ["HEDER"])

    def test_handelsstans_paa_kategori(self):
        r = v.klassifiser([melding("AKVA", "OSLO BØRS – TRADING SUSPENSION", kategori=1202)],
                          KATALOG)
        self.assertEqual(len(r["handelsstans"]), 1)


class TestInnIKatalogen(unittest.TestCase):
    def test_ny_notering_utenfor_katalogen(self):
        r = v.klassifiser([melding("VLCC", "Volare Shipping Ltd.: First Day of Trading on "
                                   "Euronext Growth Oslo and Publication of Information "
                                   "Document", kategori=1103)], KATALOG)
        self.assertEqual([f["utsteder"] for f in r["nye_noteringer"]], ["VLCC"])

    def test_prospekt_for_nye_aksjer_er_ikke_ny_notering(self):
        # Første kjøring meldte HBC som ny notering; det var en emisjon.
        tittel = "HOFSETH BIOCARE ASA: APPROVAL AND PUBLICATION OF LISTING PROSPECTUS"
        r = v.klassifiser([melding("HBC", tittel, kategori=1103),
                           melding("AKVA", tittel, kategori=1103, mid=2)], KATALOG)
        self.assertEqual(r["nye_noteringer"], [])
        self.assertEqual(r["marked"], [])

    def test_obligasjoner_er_ikke_nye_aksjer(self):
        r = v.klassifiser([
            melding("NPRO", "Euronext Oslo Børs – Norwegian Property ASA - Received "
                    "application for listing of bonds"),
            melding("-", "Euronext Oslo Børs - Norges Bank - Received application for listing "
                    "of central bank certificate", kategori=1207, mid=2)], KATALOG)
        self.assertEqual(r["nye_noteringer"], [])

    def test_utbyttebetaler_utenfor_katalogen(self):
        r = v.klassifiser([
            melding("PPG", "Ex dividend NOK 2.5000 today", kategori=1101, mid=1),
            melding("PPG", "Ex utbytte NOK 2.5000 i dag", kategori=1101, mid=2),
            melding("DVD", "Deep Value Driller AS - EX. DIVIDEND NOK 20.60 TODAY",
                    kategori=1101, mid=3)], KATALOG, euronext_symboler={"PPG"})
        k = {x["utsteder"]: x for x in r["utbytte_utenfor_katalogen"]}
        self.assertEqual(k["PPG"]["antall"], 2)
        self.assertTrue(k["PPG"]["pa_euronext"])
        self.assertFalse(k["DVD"]["pa_euronext"])
        self.assertEqual(r["utbytte_utenfor_katalogen"][0]["utsteder"], "PPG")

    def test_utbytte_fra_egen_aksje_er_ikke_kandidat(self):
        r = v.klassifiser([melding("AKVA", "AKVA: Key information relating to the cash "
                                   "dividend")], KATALOG)
        self.assertEqual(r["utbytte_utenfor_katalogen"], [])

    def test_renteregulering_er_ikke_utbytte(self):
        r = v.klassifiser([melding("SBNOR", "SBNOR - Dividend-linked interest adjustment",
                                   kategori=1105)], KATALOG)
        self.assertEqual(r["utbytte_utenfor_katalogen"], [])

    def test_ukjent_euronext_er_none_ikke_false(self):
        r = v.klassifiser([melding("PPG", "Ex dividend NOK 2.5000 today")], KATALOG)
        self.assertIsNone(r["utbytte_utenfor_katalogen"][0]["pa_euronext"])


class TestRapporterUtenOppsummering(unittest.TestCase):
    """Falske treff i «Kvartalsrapporter uten oppsummering» 4.12.2026. Titlene er ekte."""
    NAVN = {"SPOL": "SpareBank 1 Østlandet", "GSF": "Grieg Seafood ASA",
            "OTEC": "Otello Corporation ASA", "NORAM": "NorAm Drilling AS",
            "DNB": "DNB Bank ASA", "VAR": "Vår Energi ASA", "TEL": "Telenor ASA"}

    def _ko(self, rapportmeldinger=(), hendelser=(), titler=None, med_navn=False):
        ekstra = {"navn": self.NAVN} if med_navn else {}
        return v.rapporter_uten_oppsummering(list(rapportmeldinger), list(hendelser), {},
                                             "2026-10-21", "2026-12-04", {}, titler or {},
                                             **ekstra)

    @staticmethod
    def _hendelse(ticker, dato, mid):
        return {"ticker": ticker, "dato": dato, "type": "rapport",
                "url": f"https://newsweb.oslobors.no/message/{mid}"}

    def test_feil_melding_via_rapportdatoen(self):
        hendelser = [self._hendelse("SPOL", "2026-11-04", 685280),
                     self._hendelse("GSF", "2026-11-12", 686255)]
        titler = {"685280": "Reminder: Presentation of 3rd quarter 2026 accounts",
                  "686255": "Grieg Seafood ASA: Q3 2026 extended trading update"}
        self.assertEqual(self._ko(hendelser=hendelser, titler=titler), [])

    def test_annet_selskap_og_presentasjon_via_tittelen(self):
        rader = [{"tickere": ["OTEC"], "dato": "2026-11-13", "id": 686525,
                  "tittel": "Bemobi 3Q 26 Reporting"},
                 {"tickere": ["NORAM"], "dato": "2026-11-25", "id": 687417,
                  "tittel": "NorAm Drilling AS - Third Quarter 2026 Results Presentation"}]
        self.assertEqual(self._ko(rader, med_navn=True), [])

    def test_ekte_rapporter_beholdes(self):
        hendelser = [self._hendelse("DNB", "2026-10-21", 684467),
                     self._hendelse("TEL", "2026-10-22", 684500)]
        titler = {"684467": "Solid results across operations in the Nordics",
                  "684500": "Steady Q3 performance"}
        rader = [{"tickere": ["VAR"], "dato": "2026-10-28", "id": 684900,
                  "tittel": "Vår Energi: Third quarter 2026 results"},
                 {"tickere": ["NORAM"], "dato": "2026-11-24", "id": 687324,
                  "tittel": "NorAm Drilling AS - Third Quarter 2026 Results"}]
        r = self._ko(rader, hendelser, titler)
        self.assertEqual(r, self._ko(rader, hendelser, titler, med_navn=True))
        self.assertEqual(sorted(x["ticker"] for x in r), ["DNB", "NORAM", "TEL", "VAR"])


class TestPerioder(unittest.TestCase):
    def test_deles_i_biter_paa_tre_dager(self):
        d = datetime.date
        self.assertEqual(v.perioder(d(2026, 10, 1), d(2026, 10, 7)),
                         [(d(2026, 10, 1), d(2026, 10, 3)), (d(2026, 10, 4), d(2026, 10, 6)),
                          (d(2026, 10, 7), d(2026, 10, 7))])


class TestKjoringer(unittest.TestCase):
    def test_kansellert_er_ikke_feil(self):
        p = v.oppsummer_kjoringer([
            {"name": "Oppdater kurspriser", "conclusion": "cancelled", "id": 1,
             "created_at": "2026-10-09T08:00:00Z"},
            {"name": "Oppdater kurspriser", "conclusion": "success", "id": 2,
             "created_at": "2026-10-09T08:15:00Z"},
            {"name": "Tester", "conclusion": "failure", "id": 3,
             "created_at": "2026-10-09T09:00:00Z"}])
        self.assertEqual(p["Oppdater kurspriser"]["feilet"], [])
        self.assertEqual(p["Oppdater kurspriser"]["utfall"], {"cancelled": 1, "success": 1})
        self.assertEqual(p["Oppdater kurspriser"]["siste"]["id"], 2)
        self.assertEqual([f["id"] for f in p["Tester"]["feilet"]], [3])


class TestFerskhet(unittest.TestCase):
    def test_fredagens_tall_er_ikke_gamle_paa_lordag(self):
        naa = datetime.datetime(2026, 10, 10, 9, 0, tzinfo=UTC)   # lørdag
        f = v.ferskhet("2026-10-09T20:32:31Z", naa, v.DATAJOBB_TIDER)
        self.assertFalse(f["gammel"])
        self.assertEqual(f["timer"], 12.5)

    def test_uteblitt_kjoring_flagges(self):
        # Onsdag 14:00: 07:00-kjøringen skulle vært ferdig for lengst.
        naa = datetime.datetime(2026, 10, 7, 14, 0, tzinfo=UTC)
        self.assertTrue(v.ferskhet("2026-10-06T16:40:00Z", naa, v.DATAJOBB_TIDER)["gammel"])

    def test_slakk_for_forsinket_kjoring(self):
        # 10:41-kjøringen er ennå innenfor de tre timene GitHub kan forsinke den.
        naa = datetime.datetime(2026, 10, 7, 12, 0, tzinfo=UTC)
        self.assertFalse(v.ferskhet("2026-10-07T07:50:00Z", naa, v.DATAJOBB_TIDER)["gammel"])


class TestPlanlagteTider(unittest.TestCase):
    def test_leser_tidene_fra_workflowene(self):
        self.assertEqual(v.DATAJOBB_TIDER, [(7, 41), (10, 41), (13, 41), (16, 41)])
        self.assertEqual(len(v.PRISJOBB_TIDER), 37)
        self.assertEqual(v.PRISJOBB_TIDER[0], (8, 7))
        self.assertEqual(v.PRISJOBB_TIDER[-1], (17, 7))

    def test_ingen_planlagte_kjoringer_paa_hel_eller_kvartertime(self):
        # GitHub forsinker og dropper mest ved starten av timen. Flytter noen
        # en kjøring tilbake dit, skal det være et bevisst valg.
        for t, m in v.DATAJOBB_TIDER + v.PRISJOBB_TIDER:
            self.assertNotIn(m, (0, 15, 30, 45), f"{t:02d}:{m:02d}")

    def test_cron_lesing(self):
        self.assertEqual(v.planlagte_tider('- cron: "0,30 8-9 * * 1-5"'),
                         [(8, 0), (8, 30), (9, 0), (9, 30)])
        self.assertEqual(v.planlagte_tider('- cron: "*/15 8 * * 1-5"'), [])
        self.assertEqual(v.planlagte_tider("ingen cron her"), [])

    def test_uten_tidsstempel_ingen_pastand(self):
        f = v.ferskhet(None, datetime.datetime(2026, 10, 7, tzinfo=UTC), v.DATAJOBB_TIDER)
        self.assertIsNone(f["gammel"])


class TestEtterslep(unittest.TestCase):
    def test_nettstedet_bak_repoet(self):
        self.assertEqual(v.etterslep("2026-10-09T20:32:31Z", "2026-10-09T16:32:31Z"), 4.0)

    def test_nettstedet_foran_er_null(self):
        # Klonen kan være eldre enn siste deploy; det er ikke et etterslep.
        self.assertEqual(v.etterslep("2026-10-09T16:00:00Z", "2026-10-09T20:00:00Z"), 0.0)

    def test_manglende_tid_er_ukjent(self):
        self.assertIsNone(v.etterslep("2026-10-09T16:00:00Z", None))


class TestTekst(unittest.TestCase):
    def test_uten_nett_rapport_kan_skrives(self):
        r = v.kjor(3, uten_nett=True,
                   naa=datetime.datetime(2026, 10, 10, 9, 0, tzinfo=UTC))
        self.assertNotIn("newsweb", r)
        self.assertIn("== Data", v.som_tekst(r))

    def test_newsweb_som_feilet_sies_rett_ut(self):
        r = v.kjor(3, uten_nett=True,
                   naa=datetime.datetime(2026, 10, 10, 9, 0, tzinfo=UTC))
        r["newsweb"] = None
        self.assertIn("ingenting er avgjort", v.som_tekst(r))


if __name__ == "__main__":
    unittest.main()
