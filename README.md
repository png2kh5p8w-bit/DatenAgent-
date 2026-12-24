# Daten-Agent

Web-App: CSV-, Excel- oder JSON-Daten laden und per Chat analysieren.  
Ein Agent (Google Gemini oder Groq) rechnet **im Browser** nach, zeigt Tabellen und zeichnet Diagramme.

**Daten und API-Key bleiben auf dem Gerät.** Nur Fragen, Spalteninfos und Rechenergebnisse gehen an den KI-Anbieter.

## Demo starten

1. Repository klonen oder Dateien herunterladen
2. Lokal einen statischen Server starten (Service Worker braucht `http://` / `https://`, nicht `file://`):

```bash
# Python
python3 -m http.server 8080

# oder Node
npx --yes serve -p 8080
```

3. Im Browser öffnen: [http://localhost:8080](http://localhost:8080)
4. API-Key unter **Einstellungen** eintragen:
   - [Google AI Studio](https://aistudio.google.com/) (Gemini)
   - [Groq Console](https://console.groq.com/keys) (Groq)
5. **Beispieldaten** laden oder eigene Datei wählen, dann Fragen stellen

### GitHub Pages

Settings → Pages → Source: Deploy from branch → Branch `main`, Ordner `/ (root)`.  
Nach dem Publish die Seiten-URL öffnen (HTTPS).

## Funktionen

- Dateien: CSV, TSV, Excel (`.xlsx`/`.xls`), JSON
- Link laden (öffentliche CSV / Google Sheets)
- Chat mit Tool `run_js` (Web Worker, 10-s-Timeout)
- Diagramme (Chart.js), Tabellen, Bericht als HTML
- Bilder anhängen (Vision, bevorzugt Gemini)
- **PDFs anhängen** (Gemini liest Text, Tabellen und Scans direkt; bis 10 MB pro Datei, 12 MB pro Frage, Groq kann keine PDFs)
- **PDF-Tabelle:** Tabellen aus einem PDF (auch Scans) per Gemini als Datenquelle laden, optional mit Seitenbereich; Typen, Datumsangaben und Artikelnummern werden sauber erkannt
- **Webpreissuche:** im Chat fragen, z. B. „Preissuche Bosch GSR 18V-55, mein Preis 139 €“ oder „Was kostet …?“; Gemini sucht mit der Google-Websuche Angebote bei mehreren Händlern (Preis, Versand, Gesamt, Link), erkennt Ausreißer und nicht lieferbare Angebote und vergleicht optional mit deinem Preis; die Gegenprüfung der Händlerlinks (gleiche Option wie im Preisvergleich) öffnet die Produktseiten der fünf besten Angebote und markiert abweichende Preise als unsicher
- **OpenRouter als dritter Anbieter:** kostenlose Modelle mit Tool-Unterstützung werden automatisch aus der OpenRouter-Modellliste gewählt (Bild-Modelle zuerst, wenn ein Foto angehängt ist); bei Limits oder Ausfall wechselt die Seite automatisch Gemini → Groq → OpenRouter, sofern die Keys gespeichert sind
- **Seitenmenü (☰):** Projekte ansehen, laden und löschen, neues Projekt starten, Suchverlauf der letzten 50 Fragen, Schnellzugriffe
- **Preisvergleich auch ohne eigene Preise:** Produkte aus der Tabelle ohne Preisspalte oder direkt als Liste eintragen; die Seite ermittelt nur den Marktpreis und schlägt einen Preis vor
- **iPhone-optimierte Eingabeleiste:** breites Textfeld, Anhänge und Diktat hinter ＋, runder Sende-Knopf, Enter sendet
- **Preisvergleich:** eigene Produktpreise mit aktuellen Marktpreisen vergleichen (Gemini mit Google-Websuche, Differenz in € und %, Status, Quelle, CSV/Excel-Export)
- Hell/Dunkel, Session in IndexedDB, Offline-Cache (`sw.js`)
- Automatische Fehlerkorrektur und „Nochmal versuchen“
- Code-Beispiele zum Kopieren und als Beispiel-Fragen

## Dateien

| Datei | Inhalt |
|--------|--------|
| `index.html` | App (UI, Logik, Bibliotheken per CDN) |
| `sw.js` | Service Worker (Netzwerk zuerst, Offline-Cache) |
| `README.md` | Diese Anleitung |
| `streamlit_app.py` | Alternative Oberfläche mit Streamlit (`requirements-streamlit.txt`) |
| `LICENSE` | MIT-Lizenz |

Optionale lokale Fallbacks (wenn CDN blockiert): Ordner `libs/` mit  
`chart.umd.min.js`, `papaparse.min.js`, `xlsx.full.min.js`.

## Datenschutz

- Key optional in `localStorage`
- Rohdaten verlassen den Rechner nicht
- An den Anbieter: Frage, Spalten/Typen, erste Zeilen, Daten-Check, Rechenergebnisse
- Preisvergleich: Produktname, Artikelnummer, Preis und URL gehen an Google (Websuche)
- Die Seite lädt Schriften von Google Fonts (IP-Adresse geht an Google); für strenge DSGVO-Vorgaben Schriften selbst hosten
- Bei kostenlosen Tarifen die Bedingungen des Anbieters lesen

## Lizenz

MIT — siehe `LICENSE`

## App installieren (PWA)

Die Seite ist eine installierbare Web-App mit Manifest, eigenem Icon, Offline-Start und Update-Hinweis.

- **iPhone/iPad:** In Safari auf Teilen tippen und dann auf „Zum Home-Bildschirm“.
- **Android/Chrome und Desktop:** Im Menü „App installieren“ wählen oder im Seitenmenü (☰) auf „App installieren“ tippen.
- Verknüpfungen: `?q=Preissuche:%20` füllt die Eingabe vor, `?go=price` öffnet den Preisvergleich.
- Beim ersten Start braucht die Seite Internet, danach öffnet sie sich auch offline. Die KI-Funktionen brauchen immer Internet.
- Dateien für die App: `manifest.webmanifest`, `icons/`, `sw.js`.

## Schriften und Bibliotheken selbst hosten

Die Seite lädt Schriften und Bibliotheken zuerst aus dem eigenen Repository (`fonts/`, `libs/`). Google Fonts werden nicht mehr verwendet. Sind die Ordner noch leer, nutzt die Seite Systemschriften und das CDN als Notlösung.

Einmalig befüllen (läuft auf GitHub, kein Computer nötig):

1. Datei `.github/workflows/vendor-assets.yml` anlegen (Inhalt aus `vendor-assets.workflow.yml`).
2. Im Repository auf **Actions** → **Schriften und Bibliotheken selbst hosten** → **Run workflow**.
3. Nach etwa einer Minute stehen `fonts/` und `libs/` im Repository (mit Prüfsummen in `libs/SHA256SUMS`). Lizenzen: `THIRD_PARTY.md`.
