"""Esporta in PDF un deck Slides generato da analisi.genera_slides o analisi.genera_slides_tecnica.

Uso (dalla radice): python3 -m analisi.esporta_pdf <cartella_deck> <file.pdf>
La cartella contiene project/deck.json, project/deck.css e project/slides/*.html.
Richiede Google Chrome (modalità headless) e, per i caratteri Oswald e Public Sans, la rete.
Le texture di sfondo dell'artifact non sono nel repository: restano i colori pieni e i loghi in assets/brand.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
# immagini dell'artifact che hanno un equivalente nel repository
LOGHI = {
    "0aa31abc3c5c6416ce88e9db1f260c7f": RADICE / "assets/brand/cerbero-emblema.png",
    "040ce73ea2c401e52246000a475ad10e": RADICE / "assets/brand/cerbero-figura.png",
}


def costruisci(cartella: Path) -> str:
    deck = json.loads((cartella / "project/deck.json").read_text())
    css = (cartella / "project/deck.css").read_text()
    pagine = []
    for id_ in deck["order"]:
        h = (cartella / "project/slides" / f"{id_}.html").read_text()

        def sost(m):
            logo = LOGHI.get(m.group(1))
            return f'src="{logo.as_uri()}"' if logo else 'src="data:," style="display:none"'

        pagine.append(re.sub(r'src="/_blob/([0-9a-f]+)"', sost, h))
    font = ("https://fonts.googleapis.com/css2?family=Oswald:wght@400;500;600;700"
            "&family=Public+Sans:wght@400;500;600;700&display=swap")
    return (f'<!DOCTYPE html><html lang="it"><head><meta charset="utf-8"><link rel="stylesheet" href="{font}">'
            f'<style>{css}\n@page{{size:1920px 1080px;margin:0}}html,body{{margin:0;padding:0}}'
            'aside{display:none}section{position:relative;width:1920px;height:1080px;box-sizing:border-box;overflow:hidden;page-break-after:always;break-after:page}'
            '</style></head><body>' + "\n".join(pagine) + '</body></html>')


def main(cartella: Path, pdf: Path) -> None:
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "deck.html"
        f.write_text(costruisci(cartella))
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                        "--virtual-time-budget=20000", f"--print-to-pdf={pdf}", f.as_uri()],
                       check=True, capture_output=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]).resolve())
