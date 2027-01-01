"""Setningene på aksjesiden på engelsk (26.12.2026).

Nøkkelen er den norske setningen slik den står i o("…") i fetch_stocks.py, og
verdien er den engelske. Reglene for når en setning vises, finnes bare i
fetch_stocks.py, så de to sidene sier alltid det samme (se fs.Sprak).

TestAksjetekster i test_engelsk.py krever at hver norsk setning finnes her, med
de samme feltene. Endrer du en norsk setning, endre den her i samme commit.
Engelsk tekst har ingen tankestreker, og desimaltegnet er punktum.
"""

TEKSTER = {
    "meldt {dato}": "announced {dato}",
    ('<a href="https://newsweb.oslobors.no/message/{melding}" target="_blank" '
     'rel="noopener">børsmeldingen</a>'):
        ('<a href="https://newsweb.oslobors.no/message/{melding}" target="_blank" rel="noopener">the stock '
         'exchange notice</a>'),
    '<p class="hendelse-kilde">Kilde: {x}.</p>': '<p class="hendelse-kilde">Source: {x}.</p>',
    ("var den siste utbetalingen <strong>tilbakebetaling av innbetalt kapital</strong>, ikke utbytte i "
     "skattemessig forstand"):
        "the last payment was <strong>a return of paid-in capital</strong>, not a dividend for tax purposes",
    ("betaler selskapet ut <strong>tilbakebetaling av innbetalt kapital</strong>, ikke utbytte i "
     "skattemessig forstand"):
        "the company pays out <strong>a return of paid-in capital</strong>, not a dividend for tax purposes",
    ("var <strong>om lag {andel}\u00a0% av siste utbetaling tilbakebetaling av innbetalt kapital</strong>, og "
     "resten ordinært utbytte"):
        ("<strong>about {andel}% of the last payment was a return of paid-in capital</strong>, and the rest an "
         "ordinary dividend"),
    ('<div class="delaar-seksjon delaar-noytral"><h2>Utbetalingen er tilbakebetaling av '
     'kapital</h2><p>Ifølge selskapets siste utbyttemelding til Oslo Børs{kilde} {hva}.</p><p>For en '
     'personlig aksjonær i Norge er en slik tilbakebetaling ikke skattepliktig når den utbetales. Den '
     'trekkes i stedet fra inngangsverdien din, slik at gevinsten blir tilsvarende større — og skatten '
     'kommer når du selger. Det gjelder også når tilbakebetalingen overstiger det du betalte for aksjen: '
     'inngangsverdien blir da negativ, og alt kommer med i gevinsten ved salg.</p><p>Klassifiseringen '
     'gjelder hver utbetaling for seg, og et selskap kan veksle mellom utbytte og tilbakebetaling. Den står '
     'i hver utbyttemelding.</p></div>'):
        ("<div class=\"delaar-seksjon delaar-noytral\"><h2>The payment is a return of capital</h2><p>According to "
         "the company's latest dividend notice to Oslo Børs{kilde}, {hva}.</p><p>For a personal shareholder in "
         "Norway, such a return is not taxable when it is paid. It is deducted from your cost basis instead, so "
         "the gain becomes correspondingly larger and the tax comes when you sell. This also applies when the "
         "return exceeds what you paid for the share: the cost basis then becomes negative, and all of it is "
         "included in the gain on sale.</p><p>The classification applies to each payment separately, and a "
         "company can switch between dividends and returns of capital. It is stated in each dividend notice. If "
         "you live outside Norway, check how your country treats it.</p></div>"),
    "{v} kr i {y}": "NOK {v} in {y}",
    " og {ledd}": " and {ledd}",
    "Snittene her inkluderer særutbytte på {liste}. {a} i nøkkeltallene er regnet uten.":
        ("The averages here include special dividends of {liste}. The {a} in the key figures is calculated "
         "without them."),
    " og ": " and ",
    ("Utbetalingene med ex-dato {datoer} mangler i Yahoos utbytteserie og er hentet fra selskapets melding "
     "til Oslo Børs."):
        ("The payments with ex-dividend dates {datoer} are missing from Yahoo's dividend series and are taken "
         "from the company's notice to Oslo Børs."),
    ("Utbetalingen med ex-dato {datoer} mangler i Yahoos utbytteserie og er hentet fra selskapets melding "
     "til Oslo Børs."):
        ("The payment with ex-dividend date {datoer} is missing from Yahoo's dividend series and is taken from "
         "the company's notice to Oslo Børs."),
    ("For utbetalingene med ex-dato {datoer} brukes kronebeløpet selskapet meldte til Oslo Børs. Yahoo "
     "har et annet beløp."):
        ("For the payments with ex-dividend dates {datoer} we use the kroner amount the company announced to "
         "Oslo Børs. Yahoo has a different amount."),
    ("For utbetalingen med ex-dato {datoer} brukes kronebeløpet selskapet meldte til Oslo Børs. Yahoo har "
     "et annet beløp."):
        ("For the payment with ex-dividend date {datoer} we use the kroner amount the company announced to Oslo "
         "Børs. Yahoo has a different amount."),
    "For {antall} av utbetalingene brukes kronebeløpet selskapet meldte til Oslo Børs.":
        "For {antall} of the payments we use the kroner amount the company announced to Oslo Børs.",
    "Utbytte selskapet har oppgitt i dollar, er regnet om til kroner med Norges Banks kurs på ex-datoen.":
        "Dividends the company declared in US dollars are converted to kroner at the Norges Bank rate on the "
        "ex-dividend date.",
    "Siste 12 mnd": "Last 12 months",
    'Snitt <span class="nowrap">{fra}–{til}</span>': 'Average <span class="nowrap">{fra}–{til}</span>',
    "<tr><td>{periode_tekst}</td><td>{belop} kr</td><td>{y}</td></tr>":
        "<tr><td>{periode_tekst}</td><td>NOK {belop}</td><td>{y}</td></tr>",
    "Utbytte i vår historikk fra {avkortet}.": "Dividends in our history from {avkortet}.",
    ("Årene før {snitt_fra_aar} er fra en virksomhet selskapet har solgt, så snitt med dem vises ikke som "
     "yield."):
        ("The years before {snitt_fra_aar} come from a business the company has sold, so averages that include "
         "them are not shown as a yield."),
    ("— betyr at beløpet, eller ett av årene i snittet, er over to ganger dagens kurs. Det er som regel en "
     "engangsutdeling eller et beløp fra før en spleis, og vises ikke som yield."):
        ("— means that the amount, or one of the years in the average, is more than twice today's price. It is "
         "usually a one-off distribution or an amount from before a reverse split, and is not shown as a yield."),
    ("<p>Direkteavkastningen over er {vist}\u00a0%, men selskapet har ikke hatt noe utbytte med ex-dato de siste "
     "12 månedene.</p>"):
        ("<p>The dividend yield above is {vist}%, but the company has had no dividend with an ex-dividend date "
         "in the last 12 months.</p>"),
    ("<p>Direkteavkastningen over er {vist}\u00a0%. Den teller med utbetalingen som er kunngjort, men ennå ikke "
     "har gått ex. Det som er betalt de siste 12 månedene, tilsvarer {betalt}\u00a0% av dagens kurs.</p>"):
        ("<p>The dividend yield above is {vist}%. It includes the payment that has been announced but has not "
         "gone ex yet. What has been paid in the last 12 months corresponds to {betalt}% of today's price.</p>"),
    ("<p>Direkteavkastningen over er {vist}\u00a0% og bygger på {a}. Den eldste av dem har ex-dato rett før "
     "tolvmånedersvinduet, så det som er betalt de siste 12 månedene, er lavere: {betalt}\u00a0% av dagens "
     "kurs.</p>"):
        ("<p>The dividend yield above is {vist}% and builds on {a}. The oldest of them has its ex-dividend date "
         "just before the twelve-month window, so what has been paid in the last 12 months is lower: {betalt}% "
         "of today's price.</p>"),
    ("<p>Direkteavkastningen over er {vist}\u00a0%. Det som faktisk er betalt de siste 12 månedene, tilsvarer "
     "{betalt}\u00a0% av dagens kurs.</p>"):
        ("<p>The dividend yield above is {vist}%. What has actually been paid in the last 12 months corresponds "
         "to {betalt}% of today's price.</p>"),
    ('<div class="betalt-seksjon"><h2>Faktisk betalt utbytte</h2>{forklaring}<div class="tett-ramme"><table '
     'class="betalt-tabell data-tabell tall-kolonner"><thead><tr><th>Periode</th><th>Per '
     'aksje/år</th><th>Yield</th></tr></thead><tbody>{x}</tbody></table></div><p '
     'class="betalt-fotnote">Summert etter ex-dato, inkludert eventuelle ekstraordinære utbytter. Yield '
     'regnet mot dagens kurs. '):
        ("<div class=\"betalt-seksjon\"><h2>Dividends actually paid</h2>{forklaring}<div "
         "class=\"tett-ramme\"><table class=\"betalt-tabell data-tabell "
         "tall-kolonner\"><thead><tr><th>Period</th><th>Per "
         "share/year</th><th>Yield</th></tr></thead><tbody>{x}</tbody></table></div><p "
         "class=\"betalt-fotnote\">Added up by ex-dividend date, including any extraordinary dividends. The yield "
         "is measured against today's price. "),
    "<strong>om lag {andel}\u00a0% av siste utbetaling var ekstraordinært utbytte</strong>":
        "<strong>about {andel}% of the last payment was an extraordinary dividend</strong>",
    ("<strong>{ekstra} {valuta} av siste utbetaling var ekstraordinært utbytte</strong>, og {ordi} {valuta} "
     "ordinært"):
        ("<strong>{valuta} {ekstra} of the last payment was an extraordinary dividend</strong>, and {valuta} "
         "{ordi} ordinary"),
    ("Direkteavkastningen på {y}\u00a0% bygger på det ordinære utbyttet de siste 12 månedene, med "
     "engangsutbyttet holdt utenfor."):
        ("The dividend yield of {y}% builds on the ordinary dividend over the last 12 months, with the one-off "
         "dividend left out."),
    ("Direkteavkastningen på {y}\u00a0% bygger på en periode som inneholder den, så den sier mindre om hva "
     "selskapet betaler til vanlig enn tallet alene antyder."):
        ("The dividend yield of {y}% builds on a period that contains it, so it says less about what the "
         "company normally pays than the number alone suggests."),
    ('<div class="delaar-seksjon delaar-noytral"><h2>Deler av utbyttet var ekstraordinært</h2><p>Ifølge '
     'selskapets børsmelding {hva}.</p><p>Et ekstraordinært utbytte er en engangsutdeling og gjentas ikke '
     'nødvendigvis. {om_yield}</p></div>'):
        ("<div class=\"delaar-seksjon delaar-noytral\"><h2>Part of the dividend was "
         "extraordinary</h2><p>According to the company's stock exchange notice, {hva}.</p><p>An extraordinary "
         "dividend is a one-off distribution and is not necessarily repeated. {om_yield}</p></div>"),
    ("<strong>{ekstraordinaert} {valuta} av den var ekstraordinært utbytte</strong>, og {ordinaert} "
     "{valuta} ordinært"):
        ("<strong>{valuta} {ekstraordinaert} of it was an extraordinary dividend</strong>, and {valuta} "
         "{ordinaert} ordinary"),
    "<strong>hele beløpet var et ekstraordinært utbytte</strong>":
        "<strong>the whole amount was an extraordinary dividend</strong>",
    ('<div class="delaar-seksjon delaar-noytral"><h2>Siste utbetaling var større enn årsraten</h2><p>Siste '
     'enkeltutbetaling på {siste} {valuta} er større enn årsraten vi viser ({upa} {valuta}). Forklaringen '
     'står i selskapets børsmelding: {hva}.</p><p>Et ekstraordinært utbytte er en engangsutdeling og sier '
     'lite om hva selskapet betaler til vanlig, så den kan godt overstige et helt års ordinære utbytte. Den '
     'store enkeltutbetalingen er derfor ikke i seg selv et tegn på at direkteavkastningen på {y}\u00a0% er for '
     'lav.</p></div>'):
        ("<div class=\"delaar-seksjon delaar-noytral\"><h2>The last payment was larger than the annual "
         "rate</h2><p>The last single payment of {valuta} {siste} is larger than the annual rate we show "
         "({valuta} {upa}). The explanation is in the company's stock exchange notice: {hva}.</p><p>An "
         "extraordinary dividend is a one-off distribution and says little about what the company normally "
         "pays, so it can well exceed a whole year of ordinary dividends. The large single payment is therefore "
         "not in itself a sign that the dividend yield of {y}% is too low.</p></div>"),
    ", i én utbetaling": ", in one payment",
    ", fordelt på {antall} utbetalinger": ", spread over {antall} payments",
    ("<p>Det vi vet sikkert, er hva selskapet allerede har betalt: <strong>{belop} {valuta} per aksje "
     "hittil i {ar}</strong>{fordelt}. Målt mot dagens kurs er det {yld}\u00a0%. Det er en måling av året så "
     "langt, ikke et anslag for hele året — vi viser ikke et korrigert årstall, fordi et delår ikke sier "
     "noe om hva resten av året bringer.</p>"):
        ("<p>What we do know is what the company has already paid: <strong>{valuta} {belop} per share so far in "
         "{ar}</strong>{fordelt}. Measured against today's price, that is {yld}%. It measures the year so far "
         "and does not estimate the whole year. We show no corrected annual figure, because part of a year says "
         "nothing about what the rest of it brings.</p>"),
    ("<p>Vi viser ikke et korrigert tall, fordi vi ikke kan utlede det pålitelig — se utbyttehistorikken "
     "under for hva selskapet faktisk har betalt.</p>"):
        ("<p>We show no corrected figure, because we cannot derive it reliably. See the dividend history below "
         "for what the company has actually paid.</p>"),
    ('<div class="delaar-seksjon"><h2>Direkteavkastningen kan være for lav</h2><p>Siste enkeltutbetaling '
     'var <strong>{siste} {valuta}</strong> — mer enn hele årsraten vi viser ({upa} {valuta}). For en '
     '{frek} betaler er det ikke mulig, så tallet er trolig en delsum av et år.</p><p>Det skjer når et '
     'selskap nylig har startet eller trappet opp utbyttet: datakilden oppgir da fjorårets total, og for et '
     'år som ikke var fullt blir den for lav. Den reelle direkteavkastningen er derfor sannsynligvis høyere '
     'enn {y}\u00a0%.</p>'):
        ("<div class=\"delaar-seksjon\"><h2>The dividend yield may be too low</h2><p>The last single payment was "
         "<strong>{valuta} {siste}</strong>, more than the whole annual rate we show ({valuta} {upa}). For a "
         "{frek} payer that is not possible, so the figure is probably a partial sum of a year.</p><p>It "
         "happens when a company has recently started paying a dividend or raised it: the data source then "
         "gives last year's total, and for a year that was not complete it is too low. The real dividend yield "
         "is therefore probably higher than {y}%.</p>"),
    "siste 12 mnd": "last 12 months",
    "siste utbetaling": "last payment",
    "siste {n} utbetalinger": "last {n} payments",
    "kunngjort utbetaling": "announced payment",
    "betalt og kunngjort": "paid and announced",
    "utdelinger på pause": "distributions paused",
    "bare engangsutbytte siste 12 mnd": "only one-off dividends in the last 12 months",
    ", uten engangsutbytte": ", excluding one-off dividends",
    "utbetalt de siste 12 månedene": "paid over the last 12 months",
    "fra ": "from ",
    "den kunngjorte utbetalingen": "the announced payment",
    "utbytte betalt siste 12 måneder pluss den kunngjorte utbetalingen":
        "the dividend paid over the last 12 months plus the announced payment",
    "annualisert utbytte": "the annualised dividend",
    "ordinært utbytte {ledd}, uten engangsutbytte,": "the ordinary dividend {ledd}, excluding one-off dividends",
    "utbytte {ledd}": "the dividend {ledd}",
    "forutsatt at generalforsamlingen godkjenner det": "provided that the general meeting approves it",
    "forutsatt at generalforsamlingen {g} godkjenner det": "provided that the general meeting on {g} approves it",
    "aksjen": "the share",
    ('<div class="delaar-seksjon utdatert-seksjon"><h2>Tallene for denne aksjen er ikke oppdatert</h2><p>Vi '
     'har ikke fått hentet nye tall for {navn} siden {d}. Kurs, direkteavkastning og nøkkeltall på denne '
     'siden er fra den dagen og kan være utdatert. Sjekk kursen hos Oslo Børs eller megleren din før du '
     'bruker tallene.</p></div>'):
        ('<div class="delaar-seksjon utdatert-seksjon"><h2>The figures for this stock are not up to '
         'date</h2><p>We have not been able to fetch new figures for {navn} since {d}. The price, dividend '
         'yield and key figures on this page are from that day and may be out of date. Check the price with '
         'Oslo Børs or your broker before you use the figures.</p></div>'),
    " og {hull}": " and {hull}",
    "Utbyttet er opp fra {fra} til {til} kroner per aksje i {ar_str}":
        "The dividend is up from NOK {fra} to NOK {til} per share in {ar_str}",
    "Utbyttet er ned fra {fra} til {til} kroner per aksje i {ar_str}":
        "The dividend is down from NOK {fra} to NOK {til} per share in {ar_str}",
    "Utbyttet var {fra} kroner per aksje i {forste_ar} og {til} i {siste_ar}":
        "The dividend was NOK {fra} per share in {forste_ar} and NOK {til} in {siste_ar}",
    "{forlop}, men for {hull_tekst} har vi ikke registrert noe utbytte.":
        "{forlop}, but for {hull_tekst} we have not recorded any dividend.",
    ("Utbyttet har steget uten et eneste kutt i {ar_str}, fra {forste_utbytte} til {siste_utbytte} kroner "
     "per aksje."):
        ("The dividend rose without a single cut in {ar_str}, from NOK {forste_utbytte} to NOK {siste_utbytte} "
         "per share."),
    "Utbyttet har vært stabilt eller stigende gjennom hele {ar_str}, uten kutt.":
        "The dividend was stable or rising throughout {ar_str}, without cuts.",
    ("Utbyttet har gått opp fra {forste_utbytte} til {siste_utbytte} kroner per aksje i {ar_str}, men det "
     "er satt ned {kutt} underveis."):
        ("The dividend went up from NOK {forste_utbytte} to NOK {siste_utbytte} per share in {ar_str}, but was "
         "cut {kutt} along the way."),
    ("Utbyttet gikk ned fra {forste_utbytte} kroner per aksje i {forste_ar} til {siste_utbytte} i "
     "{siste_ar}, og det er satt ned {kutt} i perioden."):
        ("The dividend went down from NOK {forste_utbytte} per share in {forste_ar} to NOK {siste_utbytte} in "
         "{siste_ar}, and was cut {kutt} in the period."),
    ("Utbyttet ligger omtrent på samme nivå som i {forste_ar}, men har svingt underveis og er satt ned "
     "{kutt}."):
        ("The dividend is at about the same level as in {forste_ar}, but it has varied along the way and was "
         "cut {kutt}."),
    ("Veksten er kraftig: siste år er {spenn} ganger det første. Så bratte løft holder sjelden samme takt "
     "over tid."):
        ("The growth is steep: the last year is {spenn} times the first. Such a sharp rise rarely keeps the "
         "same pace over time."),
    "Samlet er utbetalingen {spenn}-doblet i perioden.":
        "In all, the payment is {spenn} times what it was at the start of the period.",
    "Nivået har holdt seg jevnt fra år til år.": "The level has been steady from year to year.",
    ("Spennet er stort: høyeste år er {spenn} ganger det laveste, så størrelsen på utbetalingen er lite "
     "forutsigbar fra år til år."):
        ("The range is wide: the highest year is {spenn} times the lowest, so the size of the payment is hard "
         "to predict from year to year."),
    "Høyeste år er {spenn} ganger det laveste — merkbare svingninger, men innenfor et gjenkjennelig spenn.":
        ("The highest year is {spenn} times the lowest. The swings are noticeable, but within a recognisable "
         "range."),
    "For {ned} er det betalt {ned2} kroner per aksje, mot {ned3} kroner for {ned4}.":
        "For {ned}, NOK {ned2} per share has been paid, against NOK {ned3} for {ned4}.",
    "{v} kroner i {y}": "NOK {v} in {y}",
    "Tallene er uten særutbytte, som var {liste}.": "The figures exclude special dividends, which were {liste}.",
    "Dagens yield på {y} ligger over aksjens eget {navn_s} på {s5}.":
        "Today's yield of {y} is above the stock's own {navn_s} of {s5}.",
    "Dagens yield på {y} er lavere enn aksjens eget {navn_s} på {s5}.":
        "Today's yield of {y} is lower than the stock's own {navn_s} of {s5}.",
    "Dagens yield på {y} ligger nær aksjens eget {navn_s} på {s5}.":
        "Today's yield of {y} is close to the stock's own {navn_s} of {s5}.",
    "Neste ex-dato er {ex}. Kjøp innen {kjop_str} for å motta ":
        "The next ex-dividend date is {ex}. Buy by the close on {kjop_str} to receive ",
    "utbyttet på {annonsert_utbytte} NOK": "the dividend of NOK {annonsert_utbytte}",
    "utbytte": "the dividend",
    ("Ex-datoen er {ex}. Aksjen handles uten utbytte fra den dagen, og utbyttet går til dem som eide den "
     "ved børsslutt {kjop_str}."):
        ("The ex-dividend date is {ex}. The shares trade without the dividend from that day, and it goes to "
         "those who owned them at the close on {kjop_str}."),
    "Siste registrerte ex-dato var {ex}.": "The last recorded ex-dividend date was {ex}.",
    "Utbetalingsdato er satt til {bet}.": "The payment date is set to {bet}.",
    "Yielden på {yld} er {diff} prosentpoeng over snittet for {sektor}-sektoren ({snitt_s}).":
        "The yield of {yld} is {diff} percentage points above the average for the {sektor} sector ({snitt_s}).",
    "Yielden på {yld} er {diff} prosentpoeng under snittet for {sektor}-sektoren ({snitt_s}).":
        "The yield of {yld} is {diff} percentage points below the average for the {sektor} sector ({snitt_s}).",
    "Yielden på {yld} er på linje med snittet for {sektor}-sektoren ({snitt_s}).":
        "The yield of {yld} is in line with the average for the {sektor} sector ({snitt_s}).",
    ("Payout ratio på {payout} betyr at selskapet deler ut mer enn det tjener. Det kan ikke vare uten at "
     "inntjeningen tar seg opp"):
        ("A payout ratio of {payout} means that the company pays out more than it earns. That cannot last "
         "unless earnings recover"),
    ("Payout ratio på {payout} betyr at nesten hele inntjeningen deles ut — det gir lite å gå på om "
     "resultatet faller"):
        ("A payout ratio of {payout} means that almost all of the earnings are paid out, which leaves little "
         "margin if the result falls"),
    ("Payout ratio på {payout} er i øvre sjikt, så utbyttet tåler mindre svikt i inntjeningen enn hos en "
     "lavere utdeler"):
        ("A payout ratio of {payout} is at the high end, so the dividend can take less of a fall in earnings "
         "than at a company that pays out less"),
    "Utbyttet er kuttet før — fra {forrige_utbytte} til {etter_utbytte} kroner i {etter_ar}":
        "The dividend has been cut before, from NOK {forrige_utbytte} to NOK {etter_utbytte} in {etter_ar}",
    ("Kort utbyttehistorikk ({ar} år) gir lite grunnlag for å vurdere hvor stabilt utbyttet er over en "
     "konjunktursyklus"):
        ("A short dividend history ({ar} years) gives little basis for judging how stable the dividend is over "
         "an economic cycle"),
    ("Yielden på {yld} er langt over aksjens eget {a} på {snitt}, regnet mot samme kurs. Et utbytte så "
     "langt over det selskapet pleier å betale, er ikke sikkert å holde"):
        ("The yield of {yld} is far above the stock's own {a} of {snitt}, measured against the same price. A "
         "dividend so far above what the company usually pays is not certain to hold"),
    "Utbyttet er oppgitt i {valuta}, så beløpet i norske kroner følger valutakursen":
        "The dividend is declared in {valuta}, so the amount in Norwegian kroner follows the exchange rate",
    "dollar": "US dollars",
    "euro": "euros",
    "danske kroner": "Danish kroner",
    "svenske kroner": "Swedish kronor",
    "sveitsiske franc": "Swiss francs",
    ("Utbetalingene har ikke fulgt et fast mønster, så tidspunkt og størrelse er vanskelige å planlegge "
     "etter"):
        "The payments have not followed a fixed pattern, so the timing and size are hard to plan for",
    ("Yielden avhenger sterkt av inngangskursen: samme utbytte gir {y_lav} på 12-månedershøyden ({hoy} kr) "
     "og {y_hoy} på bunnen ({lav} kr)"):
        ("The yield depends heavily on the entry price: the same dividend gives {y_lav} at the 12-month high "
         "(NOK {hoy}) and {y_hoy} at the low (NOK {lav})"),
    " og {ar}": " and {ar}",
    ", og for {aar_liste} har vi ikke registrert noe utbytte":
        ", and for {aar_liste} we have not recorded any dividend",
    "Rekken strekker seg minst tilbake til {start}, og har dermed overlevd {liste}.":
        "The streak goes back at least to {start}, and has come through {liste}.",
    "Rekken går minst tilbake til {start} og har blant annet stått gjennom {hendelser}.":
        "The streak goes back at least to {start} and has come through {hendelser}, among other things.",
    "Rekken går minst tilbake til {start}.": "The streak goes back at least to {start}.",
    " Fra {fra} til {til} gikk utbyttet ikke ned fra ett år til det neste.":
        " From {fra} to {til} the dividend did not fall from one year to the next.",
    " Fra {fra} til {til} gikk utbyttet aldri ned med mer enn 5\u00a0% fra ett år til det neste.":
        " From {fra} to {til} the dividend never fell by more than 5% from one year to the next.",
    (" Fra {fra} til {til} gikk utbyttet ned ett enkelt år. De andre årene gikk det opp eller sto "
     "stille."):
        " From {fra} to {til} the dividend fell in a single year. In the other years it rose or held.",
    " Lengden betyr ikke at nivået har vært jevnt: utbyttet er satt ned {nedganger} fra {fra} til {til}.":
        " A long streak does not mean a steady level: the dividend was cut {nedganger} from {fra} to {til}.",
    ("{navn} deler i dag ut omtrent hele overskuddet ({payout}). Faller inntjeningen, må selskapet enten "
     "tære på kassen, låne, eller sette ned utbyttet."):
        ("{navn} currently pays out about all of its profit ({payout}). If earnings fall, the company must "
         "draw on cash, borrow or cut the dividend."),
    ('<div class="rekke-seksjon"><h2>Utbytterekken til {ticker}</h2><p>{navn} har betalt utbytte {ar} år på '
     'rad. {gjennom}{jevnhet}</p><p>En lang rekke er ingen garanti, men den sier noe en enkelt yield ikke '
     'gjør: at utbyttet har vært prioritert også i år da det kostet noe å opprettholde det.</p></div>'):
        ("<div class=\"rekke-seksjon\"><h2>{ticker}'s dividend streak</h2><p>{navn} has paid a dividend {ar} "
         "years in a row. {gjennom}{jevnhet}</p><p>A long streak is no guarantee, but it says something a "
         "single yield does not: that the company has given the dividend priority also in years when it cost "
         "something to keep it up.</p></div>"),
    ("{navn} deler i dag ut mer enn selskapet tjener ({payout} av inntjeningen). Det kan finansieres en "
     "stund av oppsparte midler eller salg av eiendeler, men det er ikke et nivå som kan holdes år etter år "
     "uten at inntjeningen tar seg opp."):
        ("{navn} currently pays out more than it earns ({payout} of earnings). That can be financed for a while "
         "from savings or by selling assets, but it is not a level that can be held year after year unless "
         "earnings recover."),
    ("Med en payout ratio på {payout} kan inntjeningen falle rundt {slark} før utbyttet spiser hele "
     "overskuddet. Faller den mer enn det, må selskapet enten tære på kassen, låne, eller sette ned "
     "utbyttet."):
        ("With a payout ratio of {payout}, earnings can fall by about {slark} before the dividend takes up the "
         "whole profit. If they fall by more than that, the company has to draw on its cash, borrow or cut the "
         "dividend."),
    " For {ned} er det betalt {ned2} kroner per aksje, mot {ned3} kroner for {ned4}.":
        " For {ned}, NOK {ned2} per share has been paid, against NOK {ned3} for {ned4}.",
    " Selskapet har satt ned utbyttet før, så terskelen for å gjøre det igjen er neppe høy.":
        " The company has cut the dividend before, so the threshold for doing it again is hardly high.",
    " For {aar_liste} har vi ikke registrert noe utbytte.": " For {aar_liste} we have not recorded any dividend.",
    " Utbyttet er satt ned før, men aldri med mer enn 15\u00a0% fra ett år til det neste.":
        " The dividend has been reduced before, but never by more than 15% from one year to the next.",
    (" Selskapet har ikke kuttet utbyttet i {hele_ar}–{hele_ar2}, noe som taler for at nivået er villet og "
     "ikke tilfeldig."):
        (" The company did not cut the dividend in {hele_ar}–{hele_ar2}, which suggests that the level is "
         "intended and not a coincidence."),
    '<div class="nedtur-seksjon"><h2>Tåler utbyttet en nedtur?</h2><p>{dom}{kontekst}</p></div>':
        ('<div class="nedtur-seksjon"><h2>Can the dividend withstand a '
         'downturn?</h2><p>{dom}{kontekst}</p></div>'),
    " Grovt regnet blir det {upa} kroner per aksje hver gang.": " Roughly, that is NOK {upa} per share each time.",
    "{navn} betaler ut {len} i året, med ex-dato i {mnd}.{per_gang}":
        "{navn} pays out {len} a year, with ex-dividend dates in {mnd}.{per_gang}",
    " blant annet": ", among other months",
    "I {kilde_ar} har ex-datoene til {navn}{blant} ligget i {mnd}.":
        "In {kilde_ar} the ex-dividend dates of {navn} were in {mnd}{blant}.",
    "Ex-datoene til {navn} har de siste årene{blant} ligget i {mnd}.":
        "In recent years the ex-dividend dates of {navn} have been in {mnd}{blant}.",
    "Månedene er ex-datoene i {kilde_ar}": "The months are the ex-dividend dates in {kilde_ar}",
    ", der {meldt} er meldt, men ikke passert ennå": ", where {meldt} has been announced but has not passed yet",
    ("Månedene er ex-datoer utledet av hvilke måneder som går igjen over flere år, ikke av en enkelt "
     "utbetaling."):
        ("The months are ex-dividend dates derived from which months recur over several years, not from a "
         "single payment."),
    ("{innledning} {hvor} Selve pengene kommer som regel én til to uker etter ex-datoen, så en ex-dato sent "
     "i måneden betales ut i den neste."):
        ("{innledning} {hvor} The money itself usually comes one to two weeks after the ex-dividend date, so an "
         "ex-dividend date late in the month is paid in the next."),
    '<div class="utbetalingsaar-seksjon"><h2>Utbyttet gjennom året</h2><p>{tekst}</p></div>':
        '<div class="utbetalingsaar-seksjon"><h2>The dividend through the year</h2><p>{tekst}</p></div>',
    ("{navn} har betalt utbytte {rad} år på rad, altså gjennom både finanskrisen og pandemien — det sier "
     "mer om utbyttepolitikken enn noe enkeltår gjør"):
        ("{navn} has paid a dividend {rad} years in a row, through both the financial crisis and the pandemic. "
         "That says more about the dividend policy than any single year does"),
    "{navn} har betalt utbytte {rad} år på rad, siden {fra}":
        "{navn} has paid a dividend {rad} years in a row, since {fra}",
    ", og hadde år uten utbytte før det": ", and had years without a dividend before that",
    "{navn} har betalt utbytte i {totalt} av årene vi har tall for, men ikke siden {siste}":
        "{navn} has paid a dividend in {totalt} of the years we have figures for, but not since {siste}",
    ("{navn} har betalt utbytte i {totalt} av årene vi har tall for, men rekken er brutt — den nåværende "
     "går tilbake til {fra}"):
        ("{navn} has paid a dividend in {totalt} of the years we have figures for, but the streak was broken, "
         "and the current one goes back to {fra}"),
    ("Med {ar} år med utbytte er historikken hos {navn} fortsatt kort, så utbyttepolitikken er ikke ferdig "
     "prøvd"):
        ("With {ar} years of dividends, the history of {navn} is still short, so the dividend policy has not "
         "been fully tested"),
    ", men det høyeste året i perioden var {topp}": ", but the highest year in the period was {topp}",
    "Utbyttet har vokst {vekst} i året de siste fem årene{topp_ledd}":
        "The dividend has grown {vekst} a year over the last five years{topp_ledd}",
    "Veksten i utbyttet har ligget på {vekst} i året over fem år{topp_ledd}":
        "Growth in the dividend has been {vekst} a year over five years{topp_ledd}",
    "Utbyttet for {periode} var {samlet_endring} lavere enn for {periode2}":
        "The dividend for {periode} was {samlet_endring} lower than for {periode2}",
    "Payout ratio på {payout} lar mesteparten av inntjeningen bli igjen i selskapet":
        "A payout ratio of {payout} leaves most of the earnings in the company",
    ", så det er rom for å øke": ", so there is room to raise the dividend",
    "Payout ratio på {payout} er et nivå som pleier å kunne holdes over tid":
        "A payout ratio of {payout} is a level that can usually be held over time",
    "Utbyttet går ex {frekvens}, i {mnd}": "The dividend goes ex {frekvens}, in {mnd}",
    "I {kilde_ar} har ex-datoene{blant} ligget i {mnd}": "In {kilde_ar} the ex-dividend dates were in {mnd}{blant}",
    "Ex-datoene har de siste årene{blant} ligget i {mnd}":
        "In recent years the ex-dividend dates have been in {mnd}{blant}",
    "Utbyttet utbetales {frekvens}": "The dividend is paid {frekvens}",
    '<div class="risiko-seksjon"><h2>Risiko for utbyttet</h2><ul class="risiko-liste">{punkter}</ul></div>':
        ('<div class="risiko-seksjon"><h2>Risks to the dividend</h2><ul '
         'class="risiko-liste">{punkter}</ul></div>'),
    ("{navn} er en av de mest rutinerte utbyttebetalerne på Oslo Børs med {rad} sammenhengende år med "
     "utbytte."):
        ("{navn} is one of the most established dividend payers on Oslo Børs, with {rad} years of dividends in "
         "a row."),
    "{navn} har betalt utbytte {rad} år på rad.": "{navn} has paid a dividend {rad} years in a row.",
    ("{navn} har betalt utbytte de siste {rad} årene. Medregnet årene før bruddet har selskapet betalt i "
     "{totalt} av årene vi har tall for."):
        ("{navn} has paid a dividend for the last {rad} years. Counting the years before the break, the company "
         "has paid in {totalt} of the years we have figures for."),
    ("{navn} har betalt utbytte de siste {rad} årene, en kortere rekke enn de mest etablerte "
     "utbyttebetalerne på børsen."):
        ("{navn} has paid a dividend for the last {rad} years, a shorter streak than the most established "
         "dividend payers on the exchange."),
    ("Yielden på {yld} er klart over sektorsnittet for {sektor} ({sn}), noe som reflekterer enten høy "
     "utbyttekapasitet eller at markedet priser inn høyere risiko."):
        ("The yield of {yld} is clearly above the sector average for {sektor} ({sn}), which reflects either a "
         "high capacity to pay dividends or that the market prices in higher risk."),
    "Yielden på {yld} er under sektorsnittet for {sektor} ({sn}).":
        "The yield of {yld} is below the sector average for {sektor} ({sn}).",
    "Yielden på {yld} er nær sektorsnittet for {sektor} ({sn}).":
        "The yield of {yld} is close to the sector average for {sektor} ({sn}).",
    "Med en direkteavkastning på {yld} er {ticker} blant de høyest-yielding aksjene på Oslo Børs.":
        "With a dividend yield of {yld}, {ticker} is among the highest-yielding stocks on Oslo Børs.",
    "Utbetalingsgraden på {payout} er lav, noe som gir solid buffer":
        "The payout ratio of {payout} is low, which gives a solid buffer",
    " og rom for utbytteøkninger fremover.": " and room for dividend increases ahead.",
    ("Utbetalingsgraden på {payout} betyr at selskapet deler ut mer enn det tjener, og utbyttet er dermed "
     "sensitivt for inntjeningsfall."):
        ("The payout ratio of {payout} means that the company pays out more than it earns, so the dividend is "
         "sensitive to a fall in earnings."),
    ("Utbetalingsgraden på {payout} er høy — de fleste av overskuddskronene deles ut, og utbyttet er dermed "
     "sensitivt for inntjeningsfall."):
        ("The payout ratio of {payout} is high. Most of the profit is paid out, so the dividend is sensitive to "
         "a fall in earnings."),
    ("Målt fra første til siste hele år har utbyttet vokst med {vekst} per år, men toppen var {topp_belop} "
     "NOK i {topp_ar}, og "):
        ("Measured from the first to the last whole year, the dividend has grown by {vekst} a year, but the "
         "peak was NOK {topp_belop} in {topp_ar}, and "),
    "for {siste_ar} er det betalt {siste_belop} NOK.": "NOK {siste_belop} has been paid for {siste_ar}.",
    "{siste_ar} endte på {siste_belop} NOK.": "{siste_ar} ended at NOK {siste_belop}.",
    ("Utbyttet har vokst med {vekst} per år de siste fem årene, regnet fra et lavt utgangspunkt. Det sier "
     "lite om takten framover."):
        ("The dividend has grown by {vekst} a year over the last five years, measured from a low starting "
         "point. That says little about the pace ahead."),
    ("Utbyttet har vokst med {vekst} per år de siste fem årene, noe som gjør det attraktivt for langsiktige "
     "reinvesteringsstrategier."):
        ("The dividend has grown by {vekst} a year over the last five years, which makes it attractive for "
         "long-term reinvestment strategies."),
    ("Målt fra første til siste hele år har utbyttet falt med {vekst} per år, men for {opp_ar} er det "
     "betalt {opp_belop} NOK, mot {fjor_belop} NOK for {fjor_ar}."):
        ("Measured from the first to the last whole year, the dividend has fallen by {vekst} a year, but for "
         "{opp_ar} NOK {opp_belop} has been paid, against NOK {fjor_belop} for {fjor_ar}."),
    ("Fra {periode} til {periode2} falt utbyttet med {vekst} per år, til sammen {samlet_endring}. Det "
     "krever at investoren setter seg inn i hva som har drevet nedgangen."):
        ("From {periode} to {periode2} the dividend fell by {vekst} a year, {samlet_endring} in all. The "
         "investor needs to look into what has driven the decline."),
    ("Målt fra første til siste hele år har utbyttet falt med {vekst} per år. Det krever at investoren "
     "setter seg inn i hva som har drevet nedgangen."):
        ("Measured from the first to the last whole year, the dividend has fallen by {vekst} a year. The "
         "investor needs to look into what has driven the decline."),
    ('<div class="vurdering-seksjon"><h2>Vurdering som utbytteaksje</h2><p '
     'class="vurdering-tekst">{x}</p></div>'):
        ('<div class="vurdering-seksjon"><h2>Assessment as a dividend stock</h2><p '
         'class="vurdering-tekst">{x}</p></div>'),
    ('<div class="driver-seksjon"><h2>Hva driver utbyttet i {ticker}?</h2><p '
     'class="driver-tekst">{driver_tekst}</p>'):
        ('<div class="driver-seksjon"><h2>What drives the dividend at {ticker}?</h2><p '
         'class="driver-tekst">{driver_tekst}</p>'),
    "Høy risiko": "High risk",
    "Lav risiko": "Low risk",
    "Moderat risiko": "Moderate risk",
    "Syklisk sektor ({sektor}) — utbytte svinger med konjunkturer":
        "Cyclical sector ({sektor}): the dividend moves with the economic cycle",
    "Sektor ({sektor}) har en viss konjunktureksponering":
        "The sector ({sektor}) has some exposure to the economic cycle",
    "Defensiv sektor ({sektor}) — relativt stabile inntekter":
        "Defensive sector ({sektor}): relatively stable income",
    "ingen utbytte siden {siste}": "no dividend since {siste}",
    "sammenhengende siden {fra}": "unbroken since {fra}",
    "Utbytte i {totalt} år, men med brudd — {naa}": "Dividends in {totalt} years, but not in a row: {naa}",
    "Ingen registrert utbyttehistorikk": "No recorded dividend history",
    "Kort utbyttehistorikk ({lengde} år) — begrenset dokumentasjon":
        "Short dividend history ({lengde} years): limited evidence",
    "Moderat utbyttehistorikk ({lengde} år)": "Moderate dividend history ({lengde} years)",
    "Lang utbyttehistorikk ({lengde} år på rad)": "Long dividend history ({lengde} years in a row)",
    "Utbyttet er satt ned før, sist i {kutt}": "The dividend has been cut before, most recently in {kutt}",
    "Svært høy payout ratio ({payout}) — lite buffer ved inntjeningsfall":
        "Very high payout ratio ({payout}): little buffer if earnings fall",
    "Høy payout ratio ({payout}) — begrenset reinvesteringsevne":
        "High payout ratio ({payout}): limited capacity to reinvest",
    "Sunn payout ratio ({payout}) — god buffer": "Healthy payout ratio ({payout}): a good buffer",
    "Lav markedsverdi ({mv} mrd NOK) — økt kursvolatilitet":
        "Small market value (NOK {mv} billion): greater price volatility",
    "Stor markedsverdi ({mv} mrd NOK) — likvid og stabil": "Large market value (NOK {mv} billion): liquid and stable",
    "Svært høy yield ({yld}) — kan indikere markedsskepsis til bærekraft":
        "Very high yield ({yld}): can point to market doubts about whether it will last",
    "Registrert utenfor EØS ({land}) — kan ikke holdes i ASK":
        "Registered outside the EEA ({land}): cannot be held in a share savings account (ASK)",
    "Handles på Euronext Growth og kan først holdes i ASK fra 1. januar 2027":
        "Trades on Euronext Growth and can only be held in a share savings account (ASK) from 1 January 2027",
    "Stabil inntekt": "Stable income",
    "Utbyttevekst": "Dividend growth",
    "Høy yield": "High yield",
    "utbyttet kommer tolv ganger i året, den jevneste profilen som finnes på Oslo Børs":
        "the dividend comes twelve times a year, the most even profile on Oslo Børs",
    "utbyttet kommer fire ganger i året": "the dividend comes four times a year",
    " Holder veksten på +{vekst} per år seg, dobles utbyttet på ca. {doblingsar} år.":
        " If growth holds at +{vekst} a year, the dividend doubles in about {doblingsar} years.",
    (" Historisk vekst +{vekst} per år. En så høy takt sier mest om hvor lavt utbyttet startet, så vi "
     "regner den ikke fram."):
        (" Historical growth +{vekst} a year. Such a high pace says most about how low the dividend started, so "
         "we do not project it."),
    " Historisk vekst +{vekst} per år.": " Historical growth +{vekst} a year.",
    "Passer investorer som vil ha forutsigbar utbytteinntekt uten store overraskelser. ":
        "Suits investors who want a predictable dividend income without big surprises. ",
    "{rad} år med sammenhengende utbetaling i defensiv sektor gir god synlighet fremover.":
        "{rad} years of unbroken payments in a defensive sector give good visibility ahead.",
    "Lang utbyttehistorikk i defensiv sektor gir god synlighet fremover.":
        "A long dividend history in a defensive sector gives good visibility ahead.",
    "Passer investorer med lang horisont som vil at utbyttet skal vokse raskere enn inflasjonen.":
        "Suits investors with a long horizon who want the dividend to grow faster than inflation.",
    ("Passer investorer som prioriterer løpende inntekt fremfor kursvekst. {yld} direkteavkastning er "
     "vesentlig over markedssnittet — "):
        ("Suits investors who put current income ahead of price growth. A dividend yield of {yld} is well above "
         "the market average. "),
    "vurder om utbyttet er bærekraftig på sikt.": "Consider whether the dividend can be sustained.",
    "payout ratio indikerer at utbyttet er håndterbart.":
        "The payout ratio suggests that the dividend is manageable.",
    "vi mangler payout ratio for denne aksjen, så utbyttets dekning er ikke vurdert.":
        "We have no payout ratio for this stock, so the cover for the dividend is not assessed.",
    "Passer investorer som trenger jevn kontantstrøm — {frekvens_forklaring}.":
        "Suits investors who need an even cash flow: {frekvens_forklaring}.",
    '<div class="investor-mal-seksjon"><p class="investor-mal-header">Passer for</p>{rader}</div>':
        '<div class="investor-mal-seksjon"><p class="investor-mal-header">Suits</p>{rader}</div>',
    "Selskapet er registrert {land}, utenfor EØS, og aksjen kan ikke holdes i ASK.":
        ("The company is registered {land}, outside the EEA, and the share cannot be held in a share savings "
         "account (ASK)."),
    ("Aksjen handles på Euronext Growth og kan ikke holdes i ASK i 2026. Fra 1. januar 2027 åpnes ASK for "
     "slike aksjer. Det vedtok Stortinget 14. desember 2026."):
        ("The share trades on Euronext Growth and cannot be held in a share savings account (ASK) in 2026. From "
         "1 January 2027 ASK opens to such shares. The Storting, Norway's parliament, adopted this on 14 "
         "December 2026."),
    ("Selskapet er registrert {land}, utenfor EØS, men ledes fra et EØS-land. ASK krever at selskapet er "
     "skattemessig hjemmehørende i EØS, og det har vi ikke fått bekreftet. Spør banken eller megleren din "
     "før du kjøper aksjen på ASK."):
        ("The company is registered {land}, outside the EEA, but is managed from an EEA country. ASK requires "
         "that the company is resident in the EEA for tax purposes, and we have not had that confirmed. Ask "
         "your bank or broker before you buy the share in an ASK."),
    "handles på Euronext Growth": "trades on Euronext Growth",
    "er notert på Oslo Børs": "is listed on Oslo Børs",
    "Selskapet er registrert {land} og aksjen {marked}, så den kan holdes i ASK.":
        ("The company is registered {land} and the share {marked}, so it can be held in a share savings account "
         "(ASK)."),
    ('<div class="konto-rad"><span class="konto-ok">✓</span><div><strong>Aksjesparekonto '
     '(ASK)</strong><p>{tekst}</p></div></div>'):
        ('<div class="konto-rad"><span class="konto-ok">✓</span><div><strong>Share savings account '
         '(ASK)</strong><p>{tekst}</p></div></div>'),
    ('<div class="konto-rad konto-uavklart"><span '
     'class="konto-usikker">?</span><div><strong>Aksjesparekonto (ASK)</strong><p>{tekst}</p></div></div>'):
        ('<div class="konto-rad konto-uavklart"><span class="konto-usikker">?</span><div><strong>Share savings '
         'account (ASK)</strong><p>{tekst}</p></div></div>'),
    ('<div class="konto-rad konto-ikke"><span class="konto-nei">✗</span><div><strong>Aksjesparekonto '
     '(ASK)</strong><p>{tekst} Bruk aksje- og fondskonto.</p></div></div>'):
        ('<div class="konto-rad konto-ikke"><span class="konto-nei">✗</span><div><strong>Share savings account '
         '(ASK)</strong><p>{tekst} Use an ordinary share account.</p></div></div>'),
    (' På aksje- og fondskonto skattlegges utbyttet hvert år. <a href="/verktoy/utbytteskatt/#{html}">Regn '
     'ut skatten</a>.'):
        (' In an ordinary account the dividend is taxed every year. <a href="/en/tools/dividend-tax/#{html}">'
         'Work out the Norwegian tax</a>.'),
    ('<div class="konto-rad"><span class="konto-ok">✓</span><div><strong>Aksje- og fondskonto og '
     'Zero</strong><p>Ingen begrensning.{skatt}</p></div></div>'):
        ('<div class="konto-rad"><span class="konto-ok">✓</span><div><strong>Ordinary share account and Zero '
         'account</strong><p>No restrictions.{skatt}</p></div></div>'),
    '<div class="kontoer-seksjon"><h2>Hvilke kontoer kan du handle denne aksjen på?</h2>':
        '<div class="kontoer-seksjon"><h2>Which Norwegian accounts can hold this share?</h2>',
    ("Neste ex-dato for {navn} er {ex_str}. For å ha rett på utbyttet må du kjøpe aksjen senest {kjop_str}, "
     "børsdagen før ex-datoen. Kjøper du på ex-datoen eller senere, går utbyttet til den som solgte."):
        ("The next ex-dividend date for {navn} is {ex_str}. To be entitled to the dividend you must buy the "
         "share no later than {kjop_str}, the trading day before the ex-dividend date. If you buy on the "
         "ex-dividend date or later, the dividend goes to the seller."),
    " Utbyttet er foreslått, ikke vedtatt — det utbetales {forbehold_tekst}.":
        " The dividend is proposed, not approved, and will be paid {forbehold_tekst}.",
    ("Ex-dato for {navn} er i dag, {ex_str}. Aksjen handles fra i dag uten rett til utbyttet — du måtte ha "
     "kjøpt senest {kjop_str} for å motta det. Selger du i dag, beholder du likevel utbyttet, fordi retten "
     "ble låst ved forrige børsdags slutt."):
        ("The ex-dividend date for {navn} is today, {ex_str}. From today the share trades without the right to "
         "the dividend, and you had to buy no later than {kjop_str} to receive it. If you sell today, you still "
         "keep the dividend, because the right was locked at the close of the previous trading day."),
    ("Siste registrerte ex-dato for {navn} var {ex_str}. Neste ex-dato er ennå ikke bekreftet. exday.no "
     "oppdateres daglig med nye utbyttedatoer fra Oslo Børs og DNB Markets så snart de er tilgjengelige."):
        ("The last recorded ex-dividend date for {navn} was {ex_str}. The next ex-dividend date has not been "
         "confirmed yet. exday.no is updated daily with new dividend dates from Oslo Børs and DNB Markets as "
         "soon as they are available."),
    "Hva er ex-datoen for {navn} ({ticker})?": "What is the ex-dividend date for {navn} ({ticker})?",
    "fire ganger i året (kvartalsvis)": "four times a year (quarterly)",
    "to ganger i året (halvårlig)": "twice a year (semi-annually)",
    "månedlig — tolv ganger per år": "monthly, twelve times a year",
    "én gang i året": "once a year",
    "Med {rad} år på rad har {ticker} en av de lengste sammenhengende utbytterekkene på Oslo Børs.":
        "With {rad} years in a row, {ticker} has one of the longest unbroken dividend streaks on Oslo Børs.",
    "Selskapet har utbetalt utbytte i {rad} år på rad.": "The company has paid a dividend {rad} years in a row.",
    "Selskapet har betalt utbytte i {totalt} år, men ikke siden {siste}.":
        "The company has paid a dividend in {totalt} years, but not since {siste}.",
    ("Selskapet har betalt utbytte i {totalt} år, men ikke sammenhengende — nåværende rekke går tilbake til "
     "{fra}."):
        ("The company has paid a dividend in {totalt} years, but not in a row. The current streak goes back to "
         "{fra}."),
    "Selskapet har betalt utbytte de siste {rad} årene.": "The company has paid a dividend for the last {rad} years.",
    "{navn} betaler utbytte {freq_tekst}.": "{navn} pays a dividend {freq_tekst}.",
    ("{navn} har ikke betalt utbytte etter {fra}. Selskapet hadde da solgt hele eller deler av "
     "virksomheten, og utbetalingene før det sier lite om hva det betaler framover."):
        ("{navn} has not paid a dividend after {fra}. By then the company had sold all or parts of its "
         "business, and the payments before that say little about what it will pay ahead."),
    "omleggingen": "the reorganisation",
    ("{navn} har ikke betalt ordinært utbytte de siste 12 månedene. Det som er betalt i perioden, kaller "
     "selskapet selv tilleggsutbytte eller ekstraordinært utbytte, så det er ikke regnet som en årlig rate."):
        ("{navn} has not paid an ordinary dividend in the last 12 months. The company itself calls what it paid "
         "in the period an additional or extraordinary dividend, so it is not counted as an annual rate."),
    ("{navn} har satt utdelingene til aksjonærene på pause{meldt}, og det er ikke kunngjort noen ny. Før "
     "pausen betalte selskapet ut {freq_tekst}."):
        ("{navn} has paused its distributions to shareholders{meldt}, and no new one has been announced. Before "
         "the pause the company paid out {freq_tekst}."),
    " Utdelingen som alt er kunngjort, med ex-dato {ex}, står fast.":
        " The distribution already announced, with ex-dividend date {ex}, stands.",
    ("{navn} har utsatt utdelingene til sammenslåingen er gjennomført.{fast} Til nå har selskapet betalt ut "
     "{freq_tekst}."):
        ("{navn} has deferred its distributions until the merger is completed.{fast} Until now the company has "
         "paid out {freq_tekst}."),
    ("{navn} har sagt at selskapet ikke vedtar flere utbytter før fusjonen er gjennomført. Til nå har "
     "selskapet betalt ut {freq_tekst}."):
        ("{navn} has said that it will not approve further dividends before the merger is completed. Until now "
         "the company has paid out {freq_tekst}."),
    "Betaler {navn} utbytte hvert år, og hvor ofte?": "Does {navn} pay a dividend every year, and how often?",
    ("Det er {diff} prosentpoeng over {navn_s}et på {snitt5}. Begge er regnet mot dagens kurs, så "
     "forskjellen betyr at årsraten nå er høyere enn det selskapet i snitt har betalt per år."):
        ("That is {diff} percentage points above the {navn_s} of {snitt5}. Both are measured against today's "
         "price, so the difference means that the annual rate is now higher than what the company has paid a "
         "year on average."),
    ("Det er {diff} prosentpoeng under {navn_s}et på {snitt5}. Begge er regnet mot dagens kurs, så årsraten "
     "nå er lavere enn det selskapet i snitt har betalt per år."):
        ("That is {diff} percentage points below the {navn_s} of {snitt5}. Both are measured against today's "
         "price, so the annual rate is now lower than what the company has paid a year on average."),
    "Det er på linje med {navn_s}et på {snitt5}.": "That is in line with the {navn_s} of {snitt5}.",
    ("Direkteavkastningen (yield) for {ticker} er {yld}, beregnet som {upa} {valuta} i {faq_arsrate_ledd} "
     "per aksje delt på aksjekursen. {snitt_k} Yield endres daglig fordi den er koblet til kursen: stiger "
     "kursen, faller yielden."):
        ("The dividend yield of {ticker} is {yld}, calculated as {valuta} {upa} per share ({faq_arsrate_ledd}) "
         "divided by the share price. {snitt_k} The yield changes daily because it is tied to the price: when "
         "the price rises, the yield falls."),
    "Hva er direkteavkastningen (yield) til {ticker}?": "What is the dividend yield of {ticker}?",
    ("Ifølge siste utbyttemelding fra {navn} til Oslo Børs er utbetalingen tilbakebetaling av innbetalt "
     "kapital, ikke utbytte i skattemessig forstand. For personlige aksjonærer er den ikke skattepliktig "
     "når den utbetales; den reduserer i stedet inngangsverdien, slik at gevinsten — og skatten — blir "
     "tilsvarende høyere når du selger. Det gjelder også om tilbakebetalingen overstiger inngangsverdien, "
     "som da blir negativ. Klassifiseringen gjelder hver utbetaling for seg og står i hver utbyttemelding."):
        ("According to the latest dividend notice from {navn} to Oslo Børs, the payment is a return of paid-in "
         "capital, not a dividend for tax purposes. For personal shareholders in Norway it is not taxable when "
         "it is paid. It reduces the cost basis instead, so the gain, and the tax, is correspondingly higher "
         "when you sell. This also applies if the return exceeds the cost basis, which then becomes negative. "
         "The classification applies to each payment separately and is stated in each dividend notice."),
    "Hva er skatten på utbytte fra {ticker}?": "What is the tax on dividends from {ticker}?",
    ("Ifølge siste utbyttemelding var om lag {kap} av utbetalingen tilbakebetaling av innbetalt kapital, "
     "som ikke beskattes ved utbetaling men reduserer inngangsverdien. Resten beskattes som utbytte. "):
        ("According to the latest dividend notice, about {kap} of the payment was a return of paid-in capital, "
         "which is not taxed when paid but reduces the cost basis. The rest is taxed as a dividend. "),
    ("Eier du aksjen via aksjesparekonto (ASK), utsettes skatten til du tar ut midler, og utbyttet kan "
     "reinvesteres innen kontoen uten skatt underveis."):
        ("If you hold the share in a share savings account (ASK), the tax is deferred until you withdraw money, "
         "and the dividend can be reinvested within the account without tax along the way."),
    ("Selskapet er registrert {land}, som kan trekke kildeskatt på utbyttet. Den kan gi fradrag i norsk "
     "skatt opp til satsen i skatteavtalen, og det som er trukket for mye, må søkes tilbake. "):
        ("The company is registered {land}, which may deduct withholding tax from the dividend. It can be "
         "credited against Norwegian tax up to the rate in the tax treaty, and anything deducted beyond that "
         "must be reclaimed. "),
    ("Utbytte fra {navn} beskattes med 37,84\u00a0% av det som overstiger skjermingsfradraget, for personlige "
     "aksjonærer som eier aksjen på vanlig konto. {delvis}Med en yield på {yld} gir det en nettoyield på "
     "ca. {netto} etter skatt, før skjermingsfradraget. {kildeskatt}{ask_faq}"):
        ("For personal shareholders resident in Norway who hold the share in an ordinary account, dividends "
         "from {navn} are taxed at 37.84% of the amount above the shielding deduction. {delvis}With a yield of "
         "{yld}, that gives a net yield of about {netto} after tax, before the shielding deduction. "
         "{kildeskatt}{ask_faq} If you live outside Norway, see the section on tax for investors outside Norway "
         "on this page."),
    ("En payout ratio under 50\u00a0% betyr at mer enn halvparten av overskuddet beholdes i selskapet. Det gir "
     "{navn} god buffer til å opprettholde — eller øke — utbyttet selv om inntjeningen svinger."):
        ("A payout ratio below 50% means that more than half of the profit is kept in the company. That gives "
         "{navn} a good buffer to maintain, or raise, the dividend even if earnings vary."),
    ("En payout ratio mellom 50 og 80\u00a0% er vanlig for etablerte utbytteaksjer og anses bærekraftig så lenge "
     "inntjeningen er stabil. Sjekk at EPS-trenden er positiv."):
        ("A payout ratio between 50 and 80% is common for established dividend stocks and is considered "
         "sustainable as long as earnings are stable. Check that the trend in earnings per share is positive."),
    ("En payout ratio over 80\u00a0% innebærer at {navn} deler ut en svært stor andel av inntjeningen. Det kan "
     "holdes oppe med sterk kontantstrøm, men er mer sårbart ved svakere kvartaler."):
        ("A payout ratio above 80% means that {navn} pays out a very large share of its earnings. That can be "
         "kept up with a strong cash flow, but is more vulnerable to weaker quarters."),
    ("Payout ratio for {navn} er {payout} — det vil si andelen av inntjeningen per aksje som utbetales som "
     "utbytte. {vurd}"):
        ("The payout ratio for {navn} is {payout}, the share of earnings per share that is paid out as a "
         "dividend. {vurd}"),
    "Er utbyttet fra {navn} bærekraftig?": "Is the dividend from {navn} sustainable?",
    ", hvorav {saer_ar} kroner i særutbytte": ", of which NOK {saer_ar} was a special dividend",
    "Hvert av årene ga {hoy} kroner.": "Each of the years gave NOK {hoy}.",
    "Høyest var {hoy} med {hoy2} kroner{saer_hoy}. I {aar_liste} har vi ikke registrert noe utbytte.":
        "The highest was {hoy} with NOK {hoy2}{saer_hoy}. In {aar_liste} we have not recorded any dividend.",
    "Høyest var {hoy} med {hoy2} kroner{saer_hoy}, lavest {lav} med {lav2} kroner.":
        "The highest was {hoy} with NOK {hoy2}{saer_hoy}, the lowest {lav} with NOK {lav2}.",
    " Hittil i {i_aar} er det betalt {hittil} kroner per aksje.":
        " So far in {i_aar}, NOK {hittil} per share has been paid.",
    " Det siste utbyttet før det har vi registrert i {max}.":
        " The last dividend we have recorded before that was in {max}.",
    ("{navn} betalte ikke utbytte i noen av de hele årene {f_ar}–{s_ar}, regnet etter "
     "ex-dato.{siste_tekst}{hittil_tekst}"):
        ("{navn} paid no dividend in any of the whole years {f_ar}–{s_ar}, counted by ex-dividend "
         "date.{siste_tekst}{hittil_tekst}"),
    ("I de hele årene {f_ar}–{s_ar} betalte {navn} til sammen {total} kroner per aksje, regnet etter "
     "ex-dato. {spenn}{hittil_tekst}"):
        ("In the whole years {f_ar}–{s_ar}, {navn} paid NOK {total} per share in all, counted by ex-dividend "
         "date. {spenn}{hittil_tekst}"),
    "Hva er utbyttehistorikken til {ticker} de siste årene?":
        "What is the dividend history of {ticker} in recent years?",
    '<div class="faq"><h2>Vanlige spørsmål om {ticker}</h2>{items_html}</div>':
        '<div class="faq"><h2>Frequently asked questions about {ticker}</h2>{items_html}</div>',
    "Kurs": "Price",
    "Kurs {dato}": "Price {dato}",
    "52 ukers spenn fra {fra} til {til}": "52-week range from {fra} to {til}",
    "52 uker": "52 weeks",
    " · foreslått": " · proposed",
    "Ikke kjent": "Not known",
    "Yield": "Yield",
    "Utbytte/aksje": "Dividend/share",
    "Ex-dato": "Ex-date",
    "Utbetalingsdato": "Payment date",
    "Neste kvartalsrapport": "Next quarterly report",
    "{snitt} yield": "{snitt} yield",
    "År med utbytte": "Years with a dividend",
    "Payout ratio": "Payout ratio",
    "Markedsverdi": "Market value",
    "{mrd} mrd NOK": "NOK {mrd} billion",
    "{frekvens} før pausen": "{frekvens} before the pause",
    "Sektor": "Sector",
    "Frekvens": "Frequency",
    "Utbytte per aksje": "Dividend per share",
    "Direkteavkastning": "Dividend yield",
    "Utbyttevekst 5 år": "Dividend growth, 5 years",
    "{vekst} p.a.": "{vekst} a year",
    "52-ukers kurs": "52-week range",
    "Nøkkeltall": "Key figures",
    "Verdi": "Value",
    "hittil i år": "so far this year",
    "Historiske utbytter": "Dividend history",
    "Utbytte": "Dividend",
    "År": "Year",
    "usikker": "uncertain",
    "annualisert": "annualised",
    "ingen registrert utbytte": "no recorded dividend",
    "{frekvens} utbytte": "{frekvens} dividend",
    "Utbyttehistorikken kort fortalt": "The dividend history in short",
    "Utbyttedatoer": "Dividend dates",
    "Yield mot sektoren": "Yield against the sector",
    'Alle ex-datoene på Oslo Børs står samlet i <a href="/utbyttekalender/">utbyttekalender {aar}</a>.':
        ('All ex-dividend dates on Oslo Børs are in the <a href="/en/dividend-calendar/">dividend calendar '
         '{aar}</a>.'),
    ' Du kan også <a href="/utbyttekalender/#abonner">få dem i din egen kalender</a>.':
        ' You can also <a href="/en/dividend-calendar/#abonner">get them in your own calendar</a>.',
    "Andre {sektor}-aksjer med utbytte": "Other {sektor} stocks with a dividend",
    "Se alle norske utbytteaksjer, bygg portefølje og spor ex-datoer":
        "See all Norwegian dividend stocks, build a portfolio and track ex-dividend dates",
    "Åpne {ticker} i exday.no →": "Open {ticker} in the exday.no app (in Norwegian) →",
    "Olje- og gasspris påvirker inntjeningen direkte og kan svinge kraftig":
        "Oil and gas prices affect earnings directly and can swing sharply",
    "Energiomstilling og ESG-krav kan presse markedsverdi over tid":
        "The energy transition and ESG requirements can weigh on the market value over time",
    "Aktivitetsnivå i olje- og gassektoren styrer etterspørselen": "Activity in the oil and gas sector drives demand",
    "Prispress fra internasjonale konkurrenter": "Price pressure from international competitors",
    "Syklisk inntjening gjør utbyttet konjunkturavhengig":
        "Cyclical earnings make the dividend dependent on the economic cycle",
    "Fraktrater er svært volatile og kan halveres på kort tid":
        "Freight rates are very volatile and can be halved in a short time",
    "Bunkerspriser (drivstoff) påvirker driftsmarginene direkte":
        "Bunker prices (fuel) affect operating margins directly",
    "Overkapasitet i markedet kan presse ratene ned i lengre perioder":
        "Overcapacity in the market can hold rates down for long periods",
    "Laksepris varierer med globalt tilbud og etterspørsel": "The salmon price varies with global supply and demand",
    "Biologisk risiko (lakselus, sykdom) kan redusere produksjonsvolum":
        "Biological risk (sea lice, disease) can reduce production volume",
    "Eksportrestriksjoner og politisk risiko i nøkkelmarkeder":
        "Export restrictions and political risk in key markets",
    "Rentenivå påvirker netto renteinntekter og utlånsmargin":
        "The interest rate level affects net interest income and the lending margin",
    "Økte kredittap i nedgangstider kan presse resultater": "Higher loan losses in downturns can weigh on results",
    "Regulatoriske kapitalkrav begrenser utbyttekapasitet":
        "Regulatory capital requirements limit the capacity to pay dividends",
    "Renteøkninger øker finansieringskostnader og presser verdivurderinger":
        "Interest rate increases raise financing costs and weigh on property values",
    "Ledighetsgrad og leiepriser varierer med konjunktur": "Vacancy and rents vary with the economic cycle",
    "Refinansiering av gjeld kan være utfordrende i et stramt marked":
        "Refinancing debt can be difficult in a tight market",
    "Strømpris er volatil og avgjørende for inntjening": "The power price is volatile and decisive for earnings",
    "Regulatorisk risiko knyttet til støtteordninger og konsesjoner":
        "Regulatory risk linked to support schemes and licences",
    "Høye investeringsbehov kan begrense utbyttekapasitet":
        "High investment needs can limit the capacity to pay dividends",
    "Råvareprisene er sykliske og konjunkturfølsomme": "Commodity prices are cyclical and sensitive to the economy",
    "Valutaeksponering ved internasjonal omsetning kan påvirke marginer":
        "Currency exposure from international sales can affect margins",
    "Miljøregulering kan øke driftskostnader": "Environmental regulation can raise operating costs",
    "Konjunkturfølsomhet påvirker ordrevolum og marginer":
        "Sensitivity to the economic cycle affects order volume and margins",
    "Råvare- og energikostnader kan variere betydelig": "Raw material and energy costs can vary considerably",
    "Valuta- og eksportrisiko for internasjonale selskaper": "Currency and export risk for international companies",
    "Prispress fra konkurranse kan redusere marginer": "Price pressure from competition can reduce margins",
    "Høye investeringer i infrastruktur binder kapital": "High infrastructure investments tie up capital",
    "Regulatorisk usikkerhet rundt frekvenstillatelser": "Regulatory uncertainty around frequency licences",
    "Konjunkturnedgang reduserer forbrukernes kjøpekraft": "An economic downturn reduces consumers' purchasing power",
    "Priskonkurranse fra netthandel og lavprisaktører": "Price competition from online retail and discount players",
    "Råvarekostnader (emballasje, ingredienser) varierer": "Raw material costs (packaging, ingredients) vary",
    "Regulatorisk godkjenning og patentutløp kan endre inntjeningsbildet":
        "Regulatory approval and patent expiry can change the earnings picture",
    "Prispress fra offentlige innkjøpere": "Price pressure from public purchasers",
    "Høye FoU-kostnader kan begrense utbyttekapasitet":
        "High research and development costs can limit the capacity to pay dividends",
    "Regulerte tariffer begrenser vekstpotensialet": "Regulated tariffs limit the potential for growth",
    "Høye kapitalinvesteringer i nett og infrastruktur": "High capital investment in grids and infrastructure",
    "Politisk risiko knyttet til prissetting og konsesjoner": "Political risk linked to pricing and licences",
    "Rask teknologiutvikling kan gjøre produkter utdaterte": "Rapid technological change can make products outdated",
    "Høy konkurranse fra internasjonale aktører presser marginer":
        "Strong competition from international players squeezes margins",
    "Høye investeringsbehov i utvikling og salg": "High investment needs in development and sales",
    "Prispress og høy konkurranse i digitale medier": "Price pressure and strong competition in digital media",
    "Regulatoriske krav knyttet til personvern og innhold": "Regulatory requirements on privacy and content",
    "Annonseinntekter er konjunkturfølsomme": "Advertising income is sensitive to the economic cycle",
    "Lavere eksport av biler og maskiner gir færre laster": "Lower exports of cars and machinery mean less cargo",
    "Avtalene fornyes til nye rater, som kan være lavere":
        "The contracts are renewed at new rates, which can be lower",
    "Mange nye skip i markedet kan presse ratene": "Many new ships in the market can push rates down",
    "Færre bolig- og bilsalg gir lavere annonsevolum": "Fewer home and car sales mean lower advertising volume",
    "Et svakere arbeidsmarked gir færre stillingsannonser": "A weaker labour market means fewer job advertisements",
    "Konkurranse om annonsørene kan presse prisene": "Competition for advertisers can push prices down",
    "Store skadeår med storm og flom kan presse forsikringsresultatet":
        "Years of heavy storm and flood damage can weigh on the insurance result",
    "Svake finansmarkeder gir lavere avkastning på kundenes og selskapets midler":
        "Weak financial markets give lower returns on the customers' and the company's funds",
    "Solvenskravene begrenser hva som kan deles ut": "Solvency requirements limit what can be paid out",
    "Svakere betalingsevne hos skyldnerne gir lavere innkreving enn beregnet":
        "Weaker ability to pay among debtors means lower collections than expected",
    "Høyere renter gjør det dyrere å finansiere nye porteføljer":
        "Higher interest rates make it more expensive to finance new portfolios",
    "Høy gjeld gjør utbyttet avhengig av lånevilkårene": "High debt makes the dividend dependent on the loan terms",
    "Inntektene faller raskt når kapitalmarkedene er svake": "Income falls quickly when the capital markets are weak",
    "Konkurranse om nøkkelpersoner og kunder": "Competition for key people and customers",
    "Utbyttet følger årets transaksjonsvolum og kan svinge mye":
        "The dividend follows the year's transaction volume and can swing widely",
    "Oljeselskapenes letebudsjetter styrer etterspørselen etter data":
        "The oil companies' exploration budgets drive demand for data",
    "Nye data krever store investeringer før salget er sikret":
        "New data requires large investments before the sale is secured",
    "Fastpriskontrakter kan gi tap om kostnadene øker": "Fixed-price contracts can bring losses if costs rise",
    "Ordreinngangen avhenger av kundenes investeringsbeslutninger":
        "The order intake depends on the customers' investment decisions",
    "Utbyttet avhenger av salg av eierposter og kommer ujevnt":
        "The dividend depends on sales of holdings and comes unevenly",
    "Verdien av eierpostene følger markedene de er i": "The value of the holdings follows the markets they are in",
    "Utsatte eller avlyste vindparker gir færre oppdrag og kan gi ledige skip":
        "Delayed or cancelled wind farms mean fewer assignments and can leave ships idle",
    "Strømpriser, renter og statlig støtte avgjør hvor mange nye parker som bygges":
        "Power prices, interest rates and state support decide how many new farms are built",
    "Nye skip krever store investeringer som binder kontanter":
        "New ships require large investments that tie up cash",
    "Høyere priser på kartong, plast og energi presser marginene til prisene er justert":
        "Higher prices for board, plastic and energy squeeze margins until prices are adjusted",
    "Nye fabrikker binder kontanter før de gir inntekter": "New factories tie up cash before they bring in income",
    "Valutakurser påvirker resultatet og utbyttet målt i kroner":
        "Exchange rates affect the result and the dividend measured in kroner",
    "Utbyttet avhenger av hva de største eierpostene deler ut":
        "The dividend depends on what the largest holdings pay out",
    "Verdien av eierpostene følger markedene og bransjene de er i":
        "The value of the holdings follows the markets and industries they are in",
    "Staten er største eier, og eierstyringen kan påvirke utbyttepolitikken":
        "The state is the largest owner, and its ownership policy can affect the dividend policy",
    "Makroøkonomisk nedgang kan påvirke inntjening og utbyttekapasitet":
        "A macroeconomic downturn can affect earnings and the capacity to pay dividends",
    "Valuta- og renteeksponering kan påvirke resultater":
        "Exposure to currencies and interest rates can affect results",
    "Regulatoriske endringer kan påvirke driftsbetingelser": "Regulatory changes can affect operating conditions",
    ("Rederiet frakter biler, anleggsmaskiner og annen rullende last med rorofartøy på faste linjer mellom "
     "kontinentene. Mye av volumet går på flerårige avtaler med bil- og maskinprodusenter, så nye rater "
     "slår inn gradvis etter hvert som avtalene fornyes. Inntjeningen følger handelen med biler og "
     "maskiner, og drivstoffet betales delvis tilbake gjennom et tillegg som kommer med forsinkelse. Følg "
     "volumene, nye avtaler og hvor mange nye skip som kommer i markedet."):
        ("The shipping company carries cars, construction machinery and other rolling cargo with ro-ro vessels "
         "on fixed routes between the continents. Much of the volume moves under multi-year contracts with car "
         "and machinery makers, so new rates come through gradually as the contracts are renewed. Earnings "
         "follow trade in cars and machinery, and part of the fuel cost is recovered through a surcharge that "
         "comes with a delay. Follow the volumes, new contracts and how many new ships enter the market."),
    ("Inntektene kommer i hovedsak fra annonser på digitale markedsplasser for bil, bolig, jobb og brukte "
     "varer, og fra transaksjoner der markedsplassen tar en andel. Annonsevolumet følger aktiviteten i "
     "bolig-, bil- og arbeidsmarkedet. En ledende markedsplass samler flest kjøpere og selgere, og "
     "kostnadene øker lite når inntektene vokser. Følg annonsevolum, pris per annonse og veksten i "
     "transaksjonsinntektene."):
        ("Income comes mainly from advertisements on digital marketplaces for cars, homes, jobs and second-hand "
         "goods, and from transactions where the marketplace takes a share. The advertising volume follows "
         "activity in the housing, car and labour markets. A leading marketplace gathers the most buyers and "
         "sellers, and costs rise little when income grows. Follow the advertising volume, the price per "
         "advertisement and growth in transaction income."),
    ("Resultatet har to kilder: forsikringsdriften, der premiene skal dekke erstatninger og kostnader, og "
     "avkastningen på pengene selskapet forvalter for kundene. Store skadeår med storm og flom presser "
     "forsikringsresultatet, mens høyere renter gir bedre avkastning på porteføljen. For pensjon og sparing "
     "er det forvaltet kapital og gebyrer som teller. Solvenskravene setter grensen for hva som kan deles "
     "ut, så følg solvensgraden i kvartalsrapportene."):
        ("The result has two sources: the insurance business, where premiums must cover claims and costs, and "
         "the return on the money the company manages for its customers. Years of heavy storm and flood damage "
         "weigh on the insurance result, while higher interest rates give a better return on the portfolio. For "
         "pensions and savings, assets under management and fees are what count. Solvency requirements set the "
         "limit for what can be paid out, so follow the solvency ratio in the quarterly reports."),
    ("Selskapet kjøper porteføljer av misligholdte lån og lever av det som kreves inn over mange år. "
     "Inntjeningen avhenger av hvor mye som betales tilbake sammenlignet med prisen porteføljen ble kjøpt "
     "for, og av rentekostnaden på gjelden som finansierer kjøpene. Høyere renter gjør nye porteføljer "
     "dyrere å finansiere. Følg innkrevingen mot prognosen og hvor høyt belånt selskapet er."):
        ("The company buys portfolios of defaulted loans and lives off what is collected over many years. "
         "Earnings depend on how much is repaid compared with the price the portfolio was bought for, and on "
         "the interest cost of the debt that finances the purchases. Higher interest rates make new portfolios "
         "more expensive to finance. Follow collections against the forecast and how highly leveraged the "
         "company is."),
    ("Inntektene kommer fra aksjemegling, rådgivning ved oppkjøp og børsnoteringer, og tilrettelegging av "
     "emisjoner og obligasjonslån. Aktiviteten følger kapitalmarkedene: i gode markeder er det mange "
     "transaksjoner, i svake faller inntektene raskt. En stor del av kostnadene er bonuser som følger "
     "inntektene, så selskapet kan dele ut mye av overskuddet, men beløpet svinger med markedet."):
        ("Income comes from share brokerage, advice on takeovers and stock exchange listings, and the "
         "arrangement of share issues and bonds. Activity follows the capital markets: in good markets there "
         "are many transactions, and in weak ones income falls quickly. A large part of the costs is bonuses "
         "that follow income, so the company can pay out much of the profit, but the amount swings with the "
         "market."),
    ("Inntektene kommer fra salg av seismiske data og fra innsamling på oppdrag. Data som allerede er "
     "samlet inn, kan selges til flere oljeselskaper over mange år, så inntjeningen følger lete- og "
     "lisensaktiviteten, særlig når myndighetene åpner nye områder. Oljeprisen avgjør hvor mye kundene vil "
     "bruke på leting. Følg salget fra databiblioteket og ordreboken for innsamling."):
        ("Income comes from sales of seismic data and from surveys on assignment. Data already collected can be "
         "sold to several oil companies over many years, so earnings follow exploration and licensing activity, "
         "especially when the authorities open new areas. The oil price decides how much the customers will "
         "spend on exploration. Follow sales from the data library and the order book for surveys."),
    ("Inntektene kommer fra prosjekter og oppdrag for energiselskaper, innen både olje og gass og havvind. "
     "Ordreinngangen gir sikt på inntektene noen kvartaler fram, mens marginen avhenger av hvor godt "
     "prosjektene gjennomføres. Store kontrakter med fast pris kan gi tap om kostnadene løper. Følg "
     "ordrereserven og nye tildelinger."):
        ("Income comes from projects and assignments for energy companies, in both oil and gas and offshore "
         "wind. The order intake gives visibility on income a few quarters ahead, while the margin depends on "
         "how well the projects are carried out. Large fixed-price contracts can bring losses if costs run "
         "over. Follow the order backlog and new awards."),
    ("Selskapet er et investeringsselskap med eierposter i andre selskaper, ikke et driftsselskap. Utbyttet "
     "kommer når en eierpost selges eller selv deler ut, og derfor ujevnt. Følg verdien av eierpostene og "
     "salg av dem."):
        ("The company is an investment company with holdings in other companies, not an operating company. The "
         "dividend comes when a holding is sold or itself pays out, and therefore unevenly. Follow the value of "
         "the holdings and sales of them."),
    ("Inntektene kommer fra skip og tjenester til havvind, enten til å bygge nye vindparker eller til "
     "service på parker som allerede er i drift. Oppdragene med utbygging følger hvor mange parker som får "
     "en investeringsbeslutning, og det avhenger av strømpriser, renter, statlig støtte og byggekostnader. "
     "Service på parker i drift gir jevnere arbeid. Skipene leies ofte ut på kontrakter over flere år, så "
     "ordrereserven gir sikt på inntektene. Følg nye kontrakter, ordrereserven og investeringsbeslutningene "
     "for nye parker."):
        ("Income comes from ships and services for offshore wind, either to build new wind farms or to service "
         "farms already in operation. Construction assignments follow how many farms get an investment "
         "decision, and that depends on power prices, interest rates, state support and building costs. Service "
         "on farms in operation gives steadier work. The ships are often chartered out on contracts over "
         "several years, so the order backlog gives visibility on income. Follow new contracts, the order "
         "backlog and the investment decisions for new farms."),
    ("Inntektene kommer i hovedsak fra emballasje som kundene kjøper løpende, ikke fra store enkeltordrer. "
     "Etterspørselen følger forbruket av mat og drikke, og svinger mindre med konjunkturene enn hos "
     "industriselskaper som lever av ordrer. Marginen avhenger av prisene på kartong, plast og energi, og "
     "av hvor raskt høyere kostnader kan sendes videre til kundene gjennom prisavtalene. Regler for plast "
     "og gjenvinning kan flytte etterspørsel mellom materialer. Følg volumene, råvareprisene og "
     "investeringene i nye fabrikker."):
        ("Income comes mainly from packaging that customers buy continuously, not from large single orders. "
         "Demand follows consumption of food and drink, and swings less with the economy than at industrial "
         "companies that live off orders. The margin depends on the prices of board, plastic and energy, and on "
         "how quickly higher costs can be passed on to customers through the price agreements. Rules on plastic "
         "and recycling can shift demand between materials. Follow the volumes, raw material prices and the "
         "investments in new factories."),
    ("Selskapet eier store poster i andre selskaper, børsnoterte og unoterte, og mye av pengene det deler "
     "ut, kommer fra utbyttene det selv mottar fra dem. Utbyttet følger derfor hva de største eierpostene "
     "betaler og hvordan de går. Følg utbyttene og resultatene i de største postene."):
        ("The company owns large stakes in other companies, listed and unlisted, and much of the money it pays "
         "out comes from the dividends it receives from them. The dividend therefore follows what the largest "
         "holdings pay and how they are doing. Follow the dividends and results of the largest holdings."),
    "Selskapet er i ferd med å bli kjøpt opp": "The company is being acquired",
    "Selskapet skal slås sammen med et annet": "The company is to merge with another",
    "Mulig sammenslåing": "Possible merger",
    "Virksomheten skal avvikles": "The business is to be wound down",
    "Aksjen skal flytte til Euronext Growth": "The shares are moving to Euronext Growth",
    "Selskapet flytter til et annet land": "The company is moving to another country",
    "Selskapet skal overta et annet ved fusjon": "The company is to take over another in a merger",
    "Selskapet har satt utdelingene på pause": "The company has paused its distributions",
    "Utbyttet betales i aksjer i et annet selskap": "The dividend is paid in shares of another company",
    "finanskrisen i 2008": "the financial crisis of 2008",
    "oljeprisfallet i 2014": "the oil price fall of 2014",
    "pandemien i 2020": "the pandemic in 2020",
    "renteoppgangen fra 2022": "the rate rises from 2022",
    "Hva ex-datoen er, og siste dag å kjøpe": "What the ex-dividend date is, and the last day to buy",
    "Hva en payout ratio over 100\u00a0% betyr": "What a payout ratio above 100% means",
    "Slik virker egenkapitalbevis i norske sparebanker":
        "How equity certificates in Norwegian savings banks work",
    "Hvorfor utbyttet fra rederiene svinger så mye": "Why dividends from shipping companies swing so much",
    "Euronext Growth og aksjesparekontoen fra 2027":
        "Euronext Growth and the share savings account from 2027",
    "Les mer": "Read more",
    # Denne uka og kursbevegelser (lag_uke_liste, lag_bevegelser)
    "Fra {fra} til {til}: {ex}, {bet} og {rap} hos de norske utbytteaksjene.":
        "From {fra} to {til}: {ex}, {bet} and {rap} among the Norwegian dividend stocks.",
    "ingen ex-datoer": "no ex-dividend dates",
    "én ex-dato": "one ex-dividend date",
    "{n} ex-datoer": "{n} ex-dividend dates",
    "ingen utbetalinger": "no payments",
    "én utbetaling": "one payment",
    "{n} utbetalinger": "{n} payments",
    "ingen rapporter": "no reports",
    "én rapport": "one report",
    "{n} rapporter": "{n} reports",
    "Tallene er hentet {tid}.": "Figures fetched {tid}.",
    "kjøp senest {dag}": "buy by {dag}",
    "foreslått, ikke vedtatt": "proposed, not approved",
    "Aksje": "Stock",
    "Dato": "Date",
    "Ex-datoer": "Ex-dividend dates",
    "Kjøp senest børsdagen før for å få utbyttet.":
        "Buy by the trading day before at the latest to get the dividend.",
    "Utbetalinger": "Dividend payments",
    "Pengene kommer på kontoen denne dagen.": "The money reaches your account on this day.",
    "Kvartalsrapporter": "Quarterly reports",
    "Utbyttet meldes som regel sammen med rapporten.":
        "The dividend is usually announced with the report.",
    'Hele året står i <a href="/utbyttekalender/" class="text-green-700 dark:text-green-400 '
    'underline">utbyttekalenderen</a>.':
        'The whole year is in the <a href="/en/dividend-calendar/" class="text-green-700 '
        'dark:text-green-400 underline">dividend calendar</a>.',
    "Kursene er ikke hentet ennå. Prøv igjen etter børsåpning.":
        "The prices have not been fetched yet. Try again after the market opens.",
    "Endring": "Change",
    "Endring fra forrige sluttkurs, {naar}.": "Change from the previous close, {naar}.",
    "Stiger": "Rising",
    "Uendret": "Unchanged",
    "Faller": "Falling",
    "Steg mest": "Biggest gainers",
    "Falt mest": "Biggest losers",
    "Alle bevegelser": "All movements",

    # Topplistene og rapportkalenderen (2026-12-26)
    "Hva en høy yield faktisk betyr":
        "What a high yield actually means",
    "Direkteavkastning er utbytte delt på kurs. Tallet stiger derfor like gjerne fordi kursen "
    "faller som fordi utbyttet øker, og en aksje som skiller seg kraftig fra medianen på Oslo "
    "Børs ({median}) er først og fremst et spørsmål: hva er det markedet priser inn som du ennå "
    "ikke har sett?":
        "The dividend yield is the dividend divided by the share price. The figure therefore rises "
        "just as easily because the price falls as because the dividend grows, and a stock far away "
        "from the median on Oslo Børs ({median}) is first of all a question: what is the market "
        "pricing in that you have not seen yet?",
    "Av de {n} aksjene på denne listen deler {over100} ut mer enn de tjener, og for {ukjent} "
    "viser vi ingen payout ratio, fordi selskapet gikk med underskudd, tjente nesten ingenting "
    "eller mangler inntjeningstall. Til sammen er det {svake} av {n} der utbetalingsgraden ikke "
    "bekrefter at utbyttet er bærekraftig.":
        "Of the {n} stocks on this list, {over100} pay out more than they earn, and for {ukjent} we "
        "show no payout ratio, because the company made a loss, earned next to nothing or has no "
        "earnings figure. In total that is {svake} of {n} where the payout ratio does not confirm "
        "that the dividend is sustainable.",
    "Alle {n} aksjene på listen har kjent utbetalingsgrad under 100\u00a0%, noe som er uvanlig for en "
    "høy-yield-liste.":
        "All {n} stocks on the list have a known payout ratio below 100%, which is unusual for a "
        "high-yield list.",
    "Av dem har {lange} betalt utbytte i ti år eller mer. Kort historikk er ikke i seg selv et "
    "faresignal, men det betyr at selskapet ikke er sett gjennom en nedtur ennå.":
        "Of them, {lange} have paid a dividend for ten years or more. A short history is not a "
        "warning in itself, but it means the company has not been seen through a downturn yet.",
    "Vær særlig oppmerksom på engangsutbetalinger. Et selskap som selger virksomheten sin og "
    "deler ut pengene, får en yield som ser spektakulær ut i tolv måneder og deretter forsvinner."
    " Kjennetegnet er at ett år stikker kraftig opp i utbyttehistorikken mens de andre ligger "
    "flatt.":
        "Watch especially for one-off payments. A company that sells its business and pays out the "
        "money gets a yield that looks spectacular for twelve months and then disappears. The sign is"
        " a single year that stands far above the others in the dividend history while the rest are "
        "flat.",
    'Hvorfor nettsteder viser ulik yield for den samme aksjen, og hvordan exday.no regner: <a '
    'href="{url}">hva er direkteavkastning?</a>':
        'Why websites show different yields for the same stock, and how exday.no calculates it: <a '
        'href="{url}">what is dividend yield?</a>',
    "Slik leser du utbyttevekst":
        "How to read dividend growth",
    "Tallet er årlig gjennomsnittlig vekst (CAGR) i utbetalt utbytte over fem hele år. Det måler "
    "hvor raskt utbetalingen har økt. Det sier ikke hvor mye du får i dag, og ikke om veksten kan"
    " fortsette.":
        "The figure is the compound annual growth rate (CAGR) of the dividend paid over five whole "
        "years. It measures how fast the payout has grown. It does not say how much you get today, "
        "and not whether the growth can continue.",
    "Den viktigste fellen er utgangspunktet. Et selskap som kuttet utbyttet kraftig for fem år "
    "siden og siden har hentet seg inn, får en enorm CAGR uten å ha gjort annet enn å komme "
    "tilbake dit det var. Sjekk derfor alltid hele utbyttehistorikken, ikke bare vekstprosenten: "
    "en jevn stigning er noe helt annet enn en V-formet gjenoppretting.":
        "The main trap is the starting point. A company that cut its dividend hard five years ago and"
        " has since recovered gets a huge growth rate without doing anything but getting back to "
        "where it was. So always look at the whole dividend history, not only the percentage: a "
        "steady rise is very different from a V-shaped recovery.",
    "Legg også merke til at høy vekst og høy yield sjelden opptrer sammen. Et selskap som "
    "allerede deler ut det meste av overskuddet, har lite igjen å øke med. Medianen i dagens "
    "yield på denne listen er {liste}, mot {median} for børsen samlet. Det er prisen for veksten.":
        "Note also that high growth and a high yield rarely come together. A company that already "
        "pays out most of its profit has little left to raise with. The median yield on this list "
        "today is {liste}, against {median} for the whole exchange. That is the price of the growth.",
    "For en langsiktig portefølje er det ofte vekstlisten som betyr mest. En aksje som gir 3\u00a0% i "
    "dag og øker utbyttet 10\u00a0% i året, passerer en aksje som gir 7\u00a0% og står stille. Det tar bare"
    " tid.":
        "For a long-term portfolio the growth list often matters most. A stock that yields 3% today "
        "and raises its dividend by 10% a year will pass a stock that yields 7% and stands still. It "
        "only takes time.",
    "Hvorfor konsistens er verdt å måle":
        "Why consistency is worth measuring",
    "Denne listen teller hvor mange år på rad selskapet har betalt utbytte. Ett år uten utbytte "
    "nullstiller rekken, også for et selskap med lang historikk ellers. Det er det enkleste målet"
    " på om et selskap prioriterer utbyttet gjennom både gode og dårlige år, og for en "
    "utbytteinvestor er det ofte mer relevant enn nivået på yielden akkurat nå.":
        "This list counts how many years in a row the company has paid a dividend. One year without a"
        " dividend resets the streak, even for a company with a long history otherwise. It is the "
        "simplest measure of whether a company puts the dividend first in both good years and bad, "
        "and for a dividend investor it is often more relevant than the level of the yield right now.",
    "Et selskap som har betalt utbytte tjue år på rad, har gjort det gjennom finanskrisen, "
    "oljeprisfallet i 2014–2016 og pandemien. Derfor står noen kjente utbyttenavn lavere enn man "
    "skulle tro: flere holdt igjen utbyttet i 2009 eller 2020. Det er ingen garanti for at det "
    "fortsetter, men det sier noe om hvordan styret prioriterer når det strammer seg til.":
        "A company that has paid a dividend twenty years in a row has done it through the financial "
        "crisis, the oil price fall of 2014–2016 and the pandemic. That is why some well-known "
        "dividend names rank lower than you might expect: several held back the dividend in 2009 or "
        "2020. It is no guarantee that it will continue, but it says something about what the board "
        "puts first when times get harder.",
    "Legg merke til konsentrasjonen: {antall} av de {n} aksjene her hører til {sektor}. Det er "
    "ikke tilfeldig. Forretningsmodeller med jevn og forutsigbar inntjening tåler et fast "
    "utbytte, mens sykliske selskaper må justere. Bygger du portefølje ut fra denne listen alene,"
    " blir du derfor lite spredt.":
        "Note the concentration: {antall} of the {n} stocks here belong to {sektor}. That is no "
        "coincidence. Business models with steady, predictable earnings can carry a fixed dividend, "
        "while cyclical companies have to adjust. If you build a portfolio from this list alone, it "
        "will be poorly spread.",
    "Merk også at konsistens og høy yield er to forskjellige ting. {under} av de {n} aksjene her "
    "gir under børsmedianen på {median}. Du betaler for forutsigbarheten.":
        "Note also that consistency and a high yield are two different things. {under} of the {n} "
        "stocks here yield less than the exchange median of {median}. You pay for the predictability.",
    "Hva lav payout ratio forteller":
        "What a low payout ratio tells you",
    "Payout ratio er utbytte delt på resultat per aksje. Lav utbetalingsgrad betyr at selskapet "
    "beholder mesteparten av overskuddet, og at det har rom til å opprettholde utbyttet selv om "
    "inntjeningen faller.":
        "The payout ratio is the dividend divided by earnings per share. A low ratio means that the "
        "company keeps most of its profit, and that it has room to hold the dividend even if earnings"
        " fall.",
    "Et selskap som deler ut 30\u00a0% av overskuddet, kan halvere inntjeningen og fortsatt betale det"
    " samme. Et som deler ut 95\u00a0%, har ingen slik buffer. Det er hele poenget med å se på tallet.":
        "A company that pays out 30% of its profit can see its earnings halve and still pay the same."
        " One that pays out 95% has no such buffer. That is the whole point of looking at the figure.",
    "Listen inneholder bare selskaper med kjent payout ratio mellom 0 og 100\u00a0%. Selskaper med "
    "underskudd eller uten inntjeningstall er holdt utenfor med vilje. Et blankt felt betyr "
    "ukjent, ikke lavt.":
        "The list only includes companies with a known payout ratio between 0 and 100%. Companies "
        "with a loss or without an earnings figure are left out on purpose. A blank field means "
        "unknown, not low.",
    "Baksiden er at lav payout og høy yield sjelden følges ad. Skal du bruke listen praktisk, se "
    "den sammen med dagens yield: en aksje med lav utbetalingsgrad og yield nær børsmedianen på "
    "{median} er som regel et mer holdbart utgangspunkt enn toppen av høy-yield-listen.":
        "The downside is that a low payout and a high yield rarely go together. To use the list in "
        "practice, read it together with the yield now: a stock with a low payout ratio and a yield "
        "near the exchange median of {median} is usually a sounder starting point than the top of the"
        " high-yield list.",
    "Aksjer":
        "Stocks",
    "Listen i tall":
        "The list in figures",
    "Se yield, ex-dato og nøkkeltall for alle aksjer":
        "See yield, ex-dividend date and key figures for every stock",
    '<a href="/">Åpne exday.no →</a>':
        '<a href="/en/">Open exday.no →</a>',
    "Andre topplister":
        "Other top lists",
    "{antall} av dem ({andel}) faller i {maaneder}, og {travleste} alene har {n}.":
        "{antall} of them ({andel}) fall in {maaneder}, and {travleste} alone has {n}.",
    "Alle faller i {maaned}.":
        "All of them fall in {maaned}.",
    "Den største enkeltgruppen den måneden er {sektor} med {n} rapporter.":
        "The largest single group that month is {sektor}, with {n} reports.",
    "Rapportsesongen akkurat nå":
        "The reporting season right now",
    "Vi kjenner {antall} rapportdatoer for {selskaper} selskaper på {markedsplass}. {spredning} "
    "Rapportsesongen på Oslo Børs er kort og tett: børsen går fra nesten ingen meldinger til over"
    " hundre på noen uker, og så stille igjen.":
        "We know {antall} report dates for {selskaper} companies on {markedsplass}. {spredning} The "
        "reporting season on Oslo Børs is short and busy: the exchange goes from almost no releases "
        "to over a hundred within a few weeks, and then quiet again.",
    "Hvorfor rapportdatoen betyr mer enn ex-datoen":
        "Why the report date matters more than the ex-dividend date",
    "Et selskap annonserer sjelden utbyttet sitt alene. Beløpet, ex-datoen og utbetalingsdatoen "
    "kommer som regel i samme melding som kvartals- eller årsresultatet. Derfor er rapportdatoen "
    "den datoen som forteller deg noe om <em>framtiden</em>, mens ex-datoen bare bekrefter noe "
    "som allerede er bestemt.":
        "A company rarely announces its dividend on its own. The amount, the ex-dividend date and the"
        " payment date usually come in the same release as the quarterly or annual results. That "
        "makes the report date the one that tells you something about the <em>future</em>, while the "
        "ex-dividend date only confirms something already decided.",
    'Forskjellen i dekning viser det tydelig: {betaler} selskaper i oversikten betaler utbytte, '
    'men bare {ex} har en bekreftet ex-dato akkurat nå. Resten venter på rapporten under. Vil du '
    'vite når neste utbytte sannsynligvis blir kjent, er det denne siden du skal følge, og ikke '
    '<a href="/utbyttekalender/">utbyttekalenderen</a>.':
        'The difference in coverage shows it clearly: {betaler} companies we follow pay a dividend, '
        'but only {ex} have a confirmed ex-dividend date right now. The rest are waiting for the '
        'report below. To know when the next dividend is likely to be announced, this is the page to '
        'follow, and not the <a href="/en/dividend-calendar/">dividend calendar</a>.',
    "Hva du bør se etter":
        "What to look for",
    'For en utbytteinvestor er det tre ting i en kvartalsrapport som avgjør om utbyttet holder: '
    'kontantstrømmen fra driften, gjeldsgraden, og hva selskapet selv sier om utbyttepolitikken. '
    'Et resultat som faller, er ikke i seg selv et faresignal, for mange norske selskaper betaler'
    ' gjennom svake år. Men et selskap som betaler mer enn det tjener over tid, må enten låne '
    'eller kutte. <a href="/artikler/hva-er-payout-ratio/">Payout ratio</a> er det raskeste målet'
    ' på hvor nær den grensen et selskap ligger.':
        'For a dividend investor, three things in a quarterly report decide whether the dividend '
        'holds: cash flow from operations, the level of debt, and what the company itself says about '
        'its dividend policy. Falling earnings are not a warning in themselves, since many Norwegian '
        'companies pay through weak years. But a company that pays out more than it earns over time '
        'has to borrow or cut. The <a href="/en/articles/what-is-payout-ratio/">payout ratio</a> is '
        'the quickest measure of how close a company is to that line.',
    "Hva er en rapportkalender?":
        "What is a report calendar?",
    "En rapportkalender viser når selskapene på Oslo Børs legger fram kvartals- og årsresultater."
    " Datoene kommer fra selskapenes egne finanskalendere, som meldes til børsen i forkant.":
        "A report calendar shows when the companies on Oslo Børs publish their quarterly and annual "
        "results. The dates come from the companies' own financial calendars, which they announce to "
        "the exchange in advance.",
    "Når kommer kvartalsrapportene på Oslo Børs?":
        "When do companies on Oslo Børs report?",
    "Rapportsesongen er kort og tett. Fjerdekvartals- og årsresultatene kommer i februar, "
    "førstekvartal i april og mai, andrekvartal i juli og august, og tredjekvartal i oktober og "
    "november. Utenfor disse periodene er det svært få rapporter.":
        "The reporting season is short and busy. Fourth-quarter and annual results come in February, "
        "the first quarter in April and May, the second quarter in July and August, and the third "
        "quarter in October and November. Outside these periods there are very few reports.",
    "Hvorfor er rapportdatoen viktig for utbytte?":
        "Why does the report date matter for dividends?",
    "Fordi utbyttet som regel annonseres i samme melding som resultatet. Beløp, ex-dato og "
    "utbetalingsdato blir kjent der. Rapportdatoen forteller deg derfor når neste utbytte "
    "sannsynligvis blir bestemt, mens ex-datoen bare bekrefter noe som allerede er vedtatt.":
        "Because the dividend is usually announced in the same release as the results. The amount, "
        "the ex-dividend date and the payment date become known there. The report date therefore "
        "tells you when the next dividend is likely to be decided, while the ex-dividend date only "
        "confirms something already approved.",
    "Er datoene bekreftet?":
        "Are the dates confirmed?",
    "Datoene er hentet fra selskapenes annonserte finanskalendere og er de samme som meldes til "
    "Oslo Børs. Selskapene kan likevel flytte en dato, og gjør det av og til. Er datoen kritisk "
    "for deg, bekreft mot selskapets egen investorside.":
        "The dates are taken from the companies' announced financial calendars and are the same as "
        "those reported to Oslo Børs. Companies can still move a date, and sometimes do. If the date "
        "matters to you, check it on the company's own investor page.",
    "Betyr en svak kvartalsrapport at utbyttet kuttes?":
        "Does a weak quarterly report mean the dividend will be cut?",
    "Ikke nødvendigvis. Mange norske selskaper betaler utbytte gjennom svake år, og et enkelt "
    "kvartal sier lite alene. Det som avgjør, er om selskapet over tid betaler mer enn det "
    "tjener, og hva det selv sier om utbyttepolitikken.":
        "Not necessarily. Many Norwegian companies pay a dividend through weak years, and a single "
        "quarter says little on its own. What matters is whether the company pays out more than it "
        "earns over time, and what it says itself about its dividend policy.",
    "Hvor ofte oppdateres rapportkalenderen?":
        "How often is the report calendar updated?",
    "Siden bygges på nytt hver gang datasettet oppdateres, flere ganger daglig på børsdager. Nye "
    "rapportdatoer kommer inn så snart selskapet har meldt dem.":
        "The page is rebuilt every time the data is updated, several times each trading day. New "
        "report dates appear as soon as the company has announced them.",
    "Rapporter i {maaned}":
        "Reports in {maaned}",
    "Rapport":
        "Report",
    "Kommende rapporter":
        "Upcoming reports",
    "Selskaper":
        "Companies",
    "Måneder":
        "Months",
    "Rapportkalenderen i tall":
        "The report calendar in figures",
    "Rapportkalender {aar}: kvartalsrapporter på Oslo Børs":
        "Report calendar {aar}: quarterly reports on Oslo Børs",
    "Når legger selskapene fram tall? Alle kjente rapportdatoer for norske aksjer, måned for "
    "måned, med direkteavkastning og ex-dato ved siden av. Oppdateres daglig på børsdager.":
        "When do the companies publish their figures? Every known report date for Norwegian stocks, "
        "month by month, with the dividend yield and ex-dividend date alongside. Updated every "
        "trading day.",
    "Hopp til måned":
        "Jump to a month",
    "Vanlige spørsmål om rapportkalenderen":
        "Common questions about the report calendar",
    "Se yield, utbyttehistorikk og nøkkeltall for hver aksje":
        "See yield, dividend history and key figures for each stock",
    "Alle {n} selskaper med oppsummert rapport":
        "All {n} companies with a report summary",
    "Nylig framlagt, med oppsummering":
        "Recently published, with a summary",
    "Resultatet, nøkkeltallene og utbyttet fra rapporten, skrevet ut fra selskapets egen "
    "børsmelding.":
        "The results, the key figures and the dividend from the report, written from the company's "
        "own stock exchange notice.",
}
