#!/usr/bin/env python3
"""Lädt Bibliotheken und Schriften einmalig ins Repository,
damit die Seite keine Drittanbieter (CDN, Google Fonts) mehr kontaktiert.
Läuft über GitHub Actions (Workflow "Schriften und Bibliotheken selbst hosten")."""
import hashlib
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
LIBS = {
    "chart.umd.min.js": "https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js",
    "papaparse.min.js": "https://cdnjs.cloudflare.com/ajax/libs/PapaParse/5.4.1/papaparse.min.js",
    "xlsx.full.min.js": "https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js",
}
FONTS_CSS = ("https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@600;700;800"
             "&family=Figtree:wght@400;500;600;700&display=swap")
KEEP = {"latin", "latin-ext"}  # Deutsch braucht nur diese Zeichensätze


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def vendor_libs(get=fetch, root=ROOT):
    d = root / "libs"
    d.mkdir(exist_ok=True)
    sums = []
    for name, url in LIBS.items():
        data = get(url)
        if len(data) < 1000:
            raise SystemExit(f"{name}: Antwort zu klein, Abbruch")
        (d / name).write_bytes(data)
        sums.append(f"{hashlib.sha256(data).hexdigest()}  {name}")
    (d / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8")
    return list(LIBS)


def vendor_fonts(get=fetch, root=ROOT):
    css = get(FONTS_CSS).decode("utf-8")
    d = root / "fonts"
    d.mkdir(exist_ok=True)
    blocks = []
    for m in re.finditer(r"/\*\s*([\w-]+)\s*\*/\s*(@font-face\s*\{.*?\})", css, re.S):
        subset, block = m.group(1), m.group(2)
        if subset not in KEEP:
            continue

        def local(mm):
            url = mm.group(1)
            name = hashlib.sha1(url.encode()).hexdigest()[:12] + ".woff2"
            (d / name).write_bytes(get(url))
            return f"url({name})"

        blocks.append(re.sub(r"url\((https://[^)]+?\.woff2)\)", local, block))
    if not blocks:
        raise SystemExit("Keine Schriften gefunden, Abbruch")
    (d / "fonts.css").write_text("\n".join(blocks) + "\n", encoding="utf-8")
    return len(blocks)


if __name__ == "__main__":
    print("Bibliotheken:", ", ".join(vendor_libs()))
    print("Schrift-Blöcke:", vendor_fonts())
