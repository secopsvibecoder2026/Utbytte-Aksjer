"""Skriver menyen fra malen inn i de håndskrevne sidene.

Menyen står i `MENY` og `_site_nav_html()` i fetch_stocks.py. De genererte
sidene får den ved neste datakjøring, og de håndskrevne har hver sin kopi. Kjør
dette etter en endring i malen, i samme commit:

    python scripts/synk_meny.py

`TestSidemeny` i test_fetch_stocks.py feiler når en kopi skiller seg fra malen.
"""
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_stocks as fs  # noqa: E402

ROT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Fra <nav class="site-nav"> til og med skriptet som hører til.
BLOKK_RE = re.compile(
    r'[ \t]*<nav\b[^>]*class="site-nav"[^>]*>.*?</nav>'
    r'(?:\s*<span id="etter-menyen" tabindex="-1"></span>)?'
    r'(?:\s*<script src="/assets/meny\.js" defer></script>)?', re.S)


def sti_for(fil):
    """Adressen til en fil i repoet, og "" for 404.html, som svarer overalt."""
    if os.path.basename(fil) != "index.html":
        return ""
    mappe = os.path.dirname(fil).replace(os.sep, "/")
    return f"/{mappe}/" if mappe else "/"


def haandskrevne_sider():
    """Alle sider med menyen som ikke lages av en generator."""
    filer = subprocess.check_output(["git", "ls-files", "*.html"], cwd=ROT, text=True).split("\n")
    for fil in filer:
        if not fil or fil.startswith(("aksjer/", "en/", "rapportkalender/")):
            continue
        with open(os.path.join(ROT, fil), encoding="utf-8") as f:
            tekst = f.read()
        if BLOKK_RE.search(tekst):
            yield fil, tekst


def main():
    endret = 0
    for fil, tekst in haandskrevne_sider():
        ny = BLOKK_RE.sub(lambda _m: fs._site_nav_html(sti_for(fil)), tekst, count=1)
        if ny != tekst:
            with open(os.path.join(ROT, fil), "w", encoding="utf-8") as f:
                f.write(ny)
            endret += 1
    print(f"Menyen er skrevet inn i {endret} sider.")


if __name__ == "__main__":
    main()
