"""
Oppdaterer beskrivelse i aksjer.json fra tickers.json og regenererer alle HTML-sider.
Brukes når tickers.json er endret men man vil unngå full Yahoo Finance-henting.

Kjør: python3 scripts/regenerer_sider.py
"""

import json, os, sys, datetime

ROOT      = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TICKERS_F = os.path.join(ROOT, "data", "tickers.json")
AKSJER_F  = os.path.join(ROOT, "data", "aksjer.json")

# Importer genererings-funksjonene fra fetch_stocks
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch_stocks import (oppdater_rundet_antall_i_sider, generer_aksjesider, generer_sektorsider, generer_topplistesider,
                          generer_sitemap, _last_kurshistorikk_fra_disk,
                          generer_rapportkalender, generer_rapportsider, sett_ask_felter, sett_hendelse, sett_snitt_felter,
                          sett_utenfor_rangering, sett_snitt_fra_aar,
                          sett_payout, sett_saerutbytte, sett_utbyttevaluta, sett_utbetalingsmaaneder,
                          oppdater_app_noscript_liste, oppdater_antall_i_sider,
                          oppdater_aarstall_i_sider, oppdater_forside_uka, oppdater_uke_side, oppdater_bevegelser, oppdater_forside_liste, oppdater_forside_topp, oppdater_sokefiler, oppdater_utbytteskatt,
                          oppdater_bygg_utbytteaar,
                          oppdater_forside_artikler,
                          oppdater_kalender_maaneder, oppdater_frekvensartikkel,
                          oppdater_utbyttekalender,
                          _typiske_utbetalingsmaaneder,
                          lag_beskrivelse, _manuell_del, SEKTOR_DRIVER,
                          _lag_utbyttehistorikk_tekst)

def main():
    with open(TICKERS_F, encoding="utf-8") as f:
        ticker_data = json.load(f)
        beskrivelser      = {t["ticker"]: t.get("beskrivelse", "") for t in ticker_data}
        beskrivelse_fakta = {t["ticker"]: t.get("beskrivelse_fakta", "") for t in ticker_data}
        ask_egnet_map     = {t["ticker"]: t.get("ask_egnet", True) for t in ticker_data}
        inkorp_map        = {t["ticker"]: t.get("inkorporeringsland", "Norge") for t in ticker_data}
        navn_map          = {t["ticker"]: t.get("navn", "") for t in ticker_data}
        sektor_map        = {t["ticker"]: t.get("sektor", "") for t in ticker_data}
        frekvens_map      = {t["ticker"]: t["frekvens"] for t in ticker_data if t.get("frekvens")}
        hendelse_map      = {t["ticker"]: t.get("hendelse") for t in ticker_data}
        rangering_map     = {t["ticker"]: t.get("utenfor_rangering") for t in ticker_data}
        valuta_map        = {t["ticker"]: t.get("utbyttevaluta") for t in ticker_data}
        snitt_fra_map     = {t["ticker"]: t.get("snitt_fra_aar") for t in ticker_data}

    with open(AKSJER_F, encoding="utf-8") as f:
        data = json.load(f)

    oppdatert = 0
    for a in data["aksjer"]:
        # Navn og sektor er manuelt vedlikeholdt i tickers.json, men ble ikke
        # synket hit. Retter man en feilregistrert ticker — AFG sto som
        # «Arendals Fossekompani ASA» i sektor Fornybar energi, men er AF
        # Gruppen ASA i Industri — slo rettelsen ikke gjennom før neste fulle
        # fetch_stocks.py-kjøring. Beskrivelsen under bygges dessuten av
        # sektoren, så den må være riktig før lag_beskrivelse() kalles.
        nytt_navn   = navn_map.get(a["ticker"])
        ny_sektor   = sektor_map.get(a["ticker"])
        if nytt_navn and nytt_navn != a.get("navn"):
            print(f"  {a['ticker']}: navn «{a.get('navn')}» → «{nytt_navn}»")
            a["navn"] = nytt_navn
            oppdatert += 1
        if ny_sektor and ny_sektor != a.get("sektor"):
            print(f"  {a['ticker']}: sektor «{a.get('sektor')}» → «{ny_sektor}»")
            a["sektor"] = ny_sektor
            oppdatert += 1
        # Frekvens kan overstyres manuelt når Yahoos utbytteserie er mangelfull.
        ny_frekvens = frekvens_map.get(a["ticker"])
        if ny_frekvens and ny_frekvens != a.get("frekvens"):
            print(f"  {a['ticker']}: frekvens «{a.get('frekvens')}» → «{ny_frekvens}»")
            a["frekvens"] = ny_frekvens
            oppdatert += 1

        # Snittet er avledet av utbytte_per_ar og kursen, og må stå før
        # beskrivelsen og historikkteksten under, som begge siterer det.
        sett_snitt_felter(a)
        sett_payout(a)

        # Teksten i tickers.json er en mal der kun innledningsavsnittet er
        # manuelt forfattet — utbytteprofil- og driver-avsnittene bygges på
        # nytt her, akkurat som i fetch_stocks.py sin hent_aksje(). Kopierer
        # vi råteksten fra tickers.json rett inn uten dette, fryser både
        # årstellingen (DNB gikk fra 21 til 20 år, Orkla 27 til 26 på 89
        # aksjer) og nøkkeltall som yield/payout/historisk høyest-lavest til
        # hva de var da tickers.json sist ble skrevet.
        ny_besk = lag_beskrivelse(
            {"ticker": a["ticker"], "navn": a["navn"], "sektor": a["sektor"],
             "bors": a["bors"], "beskrivelse": beskrivelser.get(a["ticker"], "")},
            a,
        )
        if ny_besk and ny_besk != a.get("beskrivelse", ""):
            a["beskrivelse"] = ny_besk
            oppdatert += 1

        # Innledningen alene — den er det eneste redaksjonelle avsnittet, og
        # «Om selskapet» rendrer den ved siden av Yahoos faktasammendrag.
        # Uten denne linjen forsvinner feltet ved første regenerering.
        ny_intro = _manuell_del(beskrivelser.get(a["ticker"], ""),
                                SEKTOR_DRIVER.get(a.get("sektor") or "", ""))
        if ny_intro != a.get("beskrivelse_intro", ""):
            a["beskrivelse_intro"] = ny_intro
            oppdatert += 1
        ny_fakta = beskrivelse_fakta.get(a["ticker"], "")
        if ny_fakta and ny_fakta != a.get("beskrivelse_fakta", ""):
            a["beskrivelse_fakta"] = ny_fakta
            oppdatert += 1
        sett_ask_felter(a, ask_egnet_map.get(a["ticker"], True),
                        inkorp_map.get(a["ticker"], "Norge"))
        sett_hendelse(a, hendelse_map.get(a["ticker"]))
        sett_utenfor_rangering(a, rangering_map.get(a["ticker"]))
        sett_snitt_fra_aar(a, snitt_fra_map.get(a["ticker"]))
        sett_utbyttevaluta(a, valuta_map.get(a["ticker"]))
        sett_saerutbytte(a)
        # Bygges på nytt fra tallene, som beskrivelsen over — appen leser feltet
        # fra aksjer.json og ville ellers vist en frosset tekst.
        a["utbyttehistorikk_tekst"] = _lag_utbyttehistorikk_tekst(a)
        # Utbetalingsmånedene er utledet av historikken, ikke hentet. De må
        # derfor bygges på nytt her også, ellers fryser de mellom fulle
        # Yahoo-kjøringer. Månedene selv (per år) kommer fra fetch_stocks.py.
        sett_utbetalingsmaaneder(a)
        # Rydd bort den utdaterte AI-teksten som feltet erstatter.
        a.pop("ai_oppsummering", None)
        a.pop("ai_oppsummering_dato", None)

    with open(AKSJER_F, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"aksjer.json oppdatert: {oppdatert} beskrivelser endret")

    today  = datetime.date.today().isoformat()
    aksjer = data["aksjer"]

    # Bunnteksten skal vise når *dataene* ble hentet, ikke når sidene ble
    # bygget. Dette scriptet regenererer nettopp uten å hente, så de to kan
    # ligge dager fra hverandre — og det er da datoen betyr noe.
    # Må settes på modulen: standard_footer() leser fetch_stocks sin globale.
    import fetch_stocks
    fetch_stocks.DATA_SIST_OPPDATERT = data.get("sist_oppdatert", "")

    # Kurshistorikken ligger i data/kurs/{TICKER}.json, ikke i aksjer.json.
    # Sidegenereringen tegner kursgrafen som SVG og trenger dataene i minnet —
    # uten dette ville alle aksjesider blitt regenerert uten graf.
    # Lastes etter at aksjer.json er skrevet over, så feltet ikke havner der.
    kurs_dir = os.path.join(ROOT, "data", "kurs")
    for a in aksjer:
        a["kurs_historikk"] = _last_kurshistorikk_fra_disk(a["ticker"], kurs_dir)
    med_graf = sum(1 for a in aksjer if a["kurs_historikk"])
    print(f"Kurshistorikk lastet for {med_graf}/{len(aksjer)} aksjer")

    generer_aksjesider(aksjer, ROOT)
    print("Aksjesider regenerert")
    generer_rapportsider(aksjer, ROOT)

    generer_sektorsider(aksjer, ROOT)
    print("Sektorsider regenerert")

    generer_topplistesider(aksjer, ROOT)
    generer_rapportkalender(aksjer, ROOT)
    print("Topplistesider regenerert")

    oppdater_app_noscript_liste(aksjer, ROOT)

    # Tellingene i de håndskrevne sidene fylles fra samme datasett, så de
    # ikke må rettes for hånd hver gang en ticker går ut.
    oppdater_antall_i_sider(aksjer, ROOT)
    oppdater_rundet_antall_i_sider(aksjer, ROOT)
    oppdater_aarstall_i_sider(ROOT)
    oppdater_forside_uka(aksjer, ROOT)
    oppdater_uke_side(aksjer, ROOT)
    oppdater_bevegelser(aksjer, ROOT)
    oppdater_forside_liste(aksjer, ROOT)
    oppdater_forside_topp(aksjer, ROOT, osebx=data.get("osebx_historikk"))
    oppdater_sokefiler(aksjer, ROOT)
    oppdater_utbytteskatt(aksjer, ROOT)
    oppdater_bygg_utbytteaar(aksjer, ROOT)
    oppdater_forside_artikler(ROOT)
    oppdater_kalender_maaneder(aksjer, ROOT)
    oppdater_utbyttekalender(aksjer, ROOT)
    oppdater_frekvensartikkel(aksjer, ROOT)
    import engelsk
    engelsk.generer_engelske_sider(aksjer, ROOT, today)

    # Sist: lastmod hasher sidene, så markørene må være fylt først.
    generer_sitemap(aksjer, ROOT, today)
    print("Sitemap oppdatert")

    print("\nFerdig!")

if __name__ == "__main__":
    main()
