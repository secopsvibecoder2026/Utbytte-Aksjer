/* Samtykke – exday.no
   Samtykket samles inn av Googles samtykkeverktøy (Personvern og meldinger i
   AdSense), som lastes sammen med AdSense-skriptet og sender valget videre til
   Consent Mode v2. Standardverdien «denied» settes i <head> på hver side.

   Fram til 15.11.2026 viste denne filen et eget banner. Med Googles melding i
   tillegg fikk besøkende to, så banneret er fjernet. Filen er beholdt fordi
   alle sidene og malene laster den.

   Det som er igjen:
   - den gamle nøkkelen «cookie_consent» slettes, siden den ikke styrer noe;
   - et element med data-samtykke-endre åpner Googles melding på nytt, slik
     at besøkende kan endre eller trekke tilbake samtykket;
   - Google Analytics lastes herfra, når siden er ferdig (lastMaalekode()). */
(function () {
  'use strict';

  try {
    localStorage.removeItem('cookie_consent');
  } catch (e) {
    // localStorage kan være sperret; da er det heller ingenting å rydde.
  }

  // Målekoden er rundt 200 kB og låste siden i omtrent 200 ms mens den åpnet
  // seg (målt med Lighthouse mobil 26.12.2026). Den trengs ikke for å vise
  // noe, så den venter til siden er lastet og leseren har fått begynt. Alt som
  // er lagt i dataLayer i <head>, også samtykkestandarden, blir med. Et besøk
  // som varer kortere enn dette, telles ikke.
  var MAALEKODE = 'https://www.googletagmanager.com/gtag/js?id=G-X6C9PERKMB';
  var VENT_MS = 2000;

  function lastMaalekode() {
    // Sider datajobben ikke har skrevet på nytt ennå, har skriptet i <head>.
    if (document.querySelector('script[src*="googletagmanager.com/gtag/js"]')) return;
    if (!window.dataLayer) return;
    var s = document.createElement('script');
    s.async = true;
    s.src = MAALEKODE;
    document.head.appendChild(s);
  }
  function etterLasting() { setTimeout(lastMaalekode, VENT_MS); }
  if (document.readyState === 'complete') etterLasting();
  else window.addEventListener('load', etterLasting, { once: true });

  function aapneSamtykke() {
    window.googlefc = window.googlefc || {};
    window.googlefc.callbackQueue = window.googlefc.callbackQueue || [];
    window.googlefc.callbackQueue.push({
      CONSENT_API_READY: function () {
        window.googlefc.showRevocationMessage();
      },
    });
  }

  document.addEventListener('click', function (e) {
    var el = e.target && e.target.closest && e.target.closest('[data-samtykke-endre]');
    if (!el) return;
    e.preventDefault();
    aapneSamtykke();
  });

  window.aapneSamtykke = aapneSamtykke;
})();
