"""Tester for delingsbilder.py (sak 16 i revisjonen, 26.12.2026)."""
import datetime
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import delingsbilder as db  # noqa: E402
import fetch_stocks as fs  # noqa: E402

try:
    from PIL import Image, ImageFont
except ImportError:
    Image = None

I_DAG = datetime.date(2026, 12, 26)
A = {"ticker": "EQNR", "navn": "Equinor ASA", "sektor": "Energi", "frekvens": "Kvartalsvis",
     "pris": 381.9, "utbytte_yield": 4.2, "utbytte_per_aksje": 15.49, "ar_med_utbytte": 20,
     "utbetalingsmaaneder": [2, 5, 8, 11], "historiske_utbytter": [{"ar": 2025, "maaneder": [2, 5, 8, 11]}],
     "utbytte_12m_liste": [{"ex_dato": "2026-05-13", "belop": 3.9}, {"ex_dato": "2026-08-14", "belop": 3.9}]}
MED_EX = dict(A, ex_dato="2027-02-15", annonsert_utland={"ex": "2027-02-15", "belop": 0.39, "valuta": "USD"})


class TestInnhold(unittest.TestCase):
    def test_kommende_ex_dato(self):
        inn = db.innhold(MED_EX, I_DAG)
        self.assertEqual(inn["hoved"], "Ex-dato 15. februar 2027")
        # 15. februar er en mandag, så siste kjøpsdag er fredagen før.
        self.assertEqual(inn["under"].replace("\xa0", " "), "0,39 USD per aksje · Siste dag å kjøpe: 12. februar")
        self.assertEqual([i + 1 for i, x in enumerate(inn["band"]) if x == "ja"], [5, 8])
        self.assertEqual(inn["band"][1], "neste")
        en = db.innhold(MED_EX, I_DAG, "en")
        self.assertEqual((en["hoved"], en["linje"]), ("Ex-dividend 15 February 2027", "EQNR · Energy"))

    def test_et_forslag_staar_som_forslag(self):
        inn = db.innhold(dict(MED_EX, ex_forbehold="2027-01-20"), I_DAG)
        self.assertEqual(inn["hoved"], "Foreslått ex-dato 15. februar 2027")

    def test_uten_ex_dato(self):
        self.assertEqual(db.innhold(A, I_DAG)["hoved"], "Går vanligvis ex i februar, mai, august og november")
        self.assertEqual(db.innhold(dict(A, utbetalingsmaaneder=list(range(1, 13))), I_DAG)["hoved"], "Går ex hver måned")
        # Et løpende mønster er en påstand som ikke holder når utdelingene er stanset.
        for a in (dict(A, arsrate_kilde="pause", utbytte_per_aksje=0), dict(A, hendelse={"type": "avvikling", "dato": "2026-08-05", "melding": "1", "tekst": "x"})):
            self.assertEqual(db.innhold(a, I_DAG)["hoved"], "Se hva selskapet har betalt")
        tom = {"ticker": "ACR", "navn": "Axactor ASA", "sektor": "Finans"}
        inn = db.innhold(tom, I_DAG)
        self.assertEqual((inn["hoved"], inn["band"]), ("Nøkkeltall og rapporter", []))

    def test_dagens_kurs_endrer_ikke_bildet(self):
        self.assertEqual(db.versjon(db.innhold(A, I_DAG)),
                         db.versjon(db.innhold(dict(A, pris=402.5, utbytte_yield=3.9), I_DAG)))
        self.assertNotEqual(db.versjon(db.innhold(A, I_DAG)), db.versjon(db.innhold(MED_EX, I_DAG)))


class TestFiler(unittest.TestCase):
    def setUp(self):
        self.rot = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.rot, ignore_errors=True)

    def test_felles_bilde_naar_aksjen_ikke_har_et_eget(self):
        meta, url = db.bilde_meta(A, self.rot, I_DAG)
        self.assertEqual(url, db.FELLES)
        self.assertNotIn("og:image:alt", meta)

    @unittest.skipUnless(Image, "Pillow mangler")
    def test_tegnes_bare_naar_innholdet_er_nytt(self):
        self.assertEqual(db.lag_bilder([A], self.rot, I_DAG), 0)   # ingen mappe, ingen side
        os.makedirs(os.path.join(self.rot, "aksjer", "EQNR"))
        self.assertEqual(db.lag_bilder([A], self.rot, I_DAG), 1)
        self.assertEqual(db.lag_bilder([dict(A, pris=1.0)], self.rot, I_DAG), 0)
        self.assertEqual(db.lag_bilder([MED_EX], self.rot, I_DAG), 1)
        with Image.open(os.path.join(self.rot, "aksjer", "EQNR", "deling.png")) as b:
            self.assertEqual(b.size, (1200, 630))
            v = b.info["exday"]
        meta, url = db.bilde_meta(MED_EX, self.rot, I_DAG)
        self.assertEqual(url, f"https://exday.no/aksjer/EQNR/deling.png?v={v}")
        self.assertIn('content="Equinor: Ex-dato 15. februar 2027"', meta)

    @unittest.skipUnless(Image, "Pillow mangler")
    def test_alle_navn_faar_plass(self):
        import engelsk
        f = ImageFont.truetype(os.path.join(db.ROT, "scripts", "deling", "Inter-latin.ttf"), 54)
        f.set_variation_by_axes([700])
        with open(os.path.join(db.ROT, "data", "aksjer.json"), encoding="utf-8") as fil:
            aksjer = json.load(fil)["aksjer"]
        for a in aksjer:
            for navn in (fs._kort_selskapsnavn(a["navn"]), engelsk.kort_navn(a)):
                self.assertLessEqual(f.getlength(navn), db.BREDDE - 2 * db.MARG, navn)


if __name__ == "__main__":
    unittest.main()
