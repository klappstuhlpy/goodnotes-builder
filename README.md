<p align="center"><img src="assets/logo.png" alt="goodnotes-builder Logo" width="160"></p>

# goodnotes-builder

Version 0.6.0 · [Changelog](CHANGELOG.md) · Release: `python tools/bump_version.py patch|minor|major`

Erzeugt **`.goodnotes`-Dateien** (GoodNotes-Notizbücher) aus einer kleinen JSON-Beschreibung – mit Papier (Karo, Linien, Punkte, Farbthemen), **editierbaren, verschiebbaren Textfeldern** in mehreren Farben (fett, kursiv, unterstrichen, durchgestrichen, Größen), Tabellen, Bildern und **mehreren Seiten**.

Das Dateiformat ist nicht dokumentiert und wurde **per Reverse Engineering** aus Beispieldateien entschlüsselt. Inoffiziell, nicht mit Time Base Technology (GoodNotes) verbunden.

| Seite 1 | Seite 2 |
|---|---|
| ![Seite 1](plugins/goodnotes-builder/skills/goodnotes-builder/docs/img/lernplan_seite1.png) | ![Seite 2](plugins/goodnotes-builder/skills/goodnotes-builder/docs/img/lernplan_seite2.png) |

*(Näherungsvorschau des Generators; fertige Datei: [`plugins/goodnotes-builder/skills/goodnotes-builder/examples/Lernplan.goodnotes`](plugins/goodnotes-builder/skills/goodnotes-builder/examples/Lernplan.goodnotes). In GoodNotes getestet: Import, mehrere Seiten, Farben, Fett/Kursiv, verschiebbare Textfelder.)*

## Schnellstart

```bash
pip install -r plugins/goodnotes-builder/skills/goodnotes-builder/requirements.txt   # Pillow, reportlab, Hershey-Fonts
# optional: poppler (pdftoppm) für Vorschaubild/Vorschau-Hintergrund; ohne poppler läuft alles, nur ohne diese Bilder
python plugins/goodnotes-builder/skills/goodnotes-builder/scripts/gn_spec.py plugins/goodnotes-builder/skills/goodnotes-builder/examples/lernplan.json Lernplan.goodnotes --preview vorschau.png
```

Dann `Lernplan.goodnotes` in GoodNotes importieren (Datei öffnen / „In GoodNotes öffnen“).
`vorschau_1.png`, `vorschau_2.png` zeigen das Layout vorab; Warnungen (Überlappung, außerhalb der Seite) werden im Terminal ausgegeben.

Minimalbeispiel:

```json
{"title": "Mini", "palette": "forest",
 "paper": {"pattern": "dots", "theme": "yellow"},
 "elements": [
   {"type": "title", "text": "Titel", "sub": "Untertitel"},
   {"type": "text", "text": "Normal, **fett**, *kursiv*, {red|rot} und {#1565c0|**blau fett**}"},
   {"type": "pagebreak"},
   {"type": "table", "rows": [["A", "B"], ["1", "2"]]}
 ]}
```

Die komplette Spec-Referenz steht in [`plugins/goodnotes-builder/skills/goodnotes-builder/docs/SPEC.md`](plugins/goodnotes-builder/skills/goodnotes-builder/docs/SPEC.md).

## Funktionen und Status

| Funktion | Status |
|---|---|
| Papier: Karo / Linien / Punkte / leer, 8 Farbthemen, eigenes PDF | funktioniert (als PDF-Hintergrund) |
| Verschiebbare Textfelder mit Mehrfarbigkeit, fett, kursiv, unter-/durchgestrichen, Größen | funktioniert, in GoodNotes bestätigt |
| Mehrere Seiten | funktioniert, in GoodNotes bestätigt |
| Bilder / Grafiken (PNG, JPG) | funktioniert |
| Tabellen | als Textfeld je Zelle + Linien (GoodNotes hat keine echten Tabellen) |
| Getippter Seitentext (RTF-Absätze) | funktioniert (Low-Level-CLI) |
| Handschrift-Striche (Linie, Freihand, Punkt, Rahmen, Ellipse, Pfeil) | in GoodNotes getestet (Pfade, Rahmen, Ellipse, Punkt); gerade Formstriche werden als Pfad ausgegeben |
| Tabellenraster/Unterstreichungen als Stiftstriche (`decor: pen`) | umgesetzt, Vorschau geprüft; in GoodNotes ungetestet |
| Seitenformate A3 / A4 / A5 / Letter, hoch und quer, pro Seite (`paper.size`, `orientation`) | Format entschlüsselt, Test in der App steht aus |
| Textmarker (klein/mittel/groß, beliebige Farbe) | Format entschlüsselt, Test in der App steht aus |
| Native Formen (Linie, Rechteck, Ellipse) und Pfeile (`native: true`) | Format entschlüsselt, Test in der App steht aus; Formobjekt (Füllung) noch nicht erzeugt |
| Handschrift aus Text (Hershey-Strichschrift, Element `hand`) | umgesetzt, Vorschau geprüft; **in GoodNotes noch ungetestet** |
| Papier mit Geometrie der nativen GoodNotes-Papiere (Karo 16 pt, Linien 17,5 pt) | funktioniert (PDF-Hintergrund, pixelgenau verglichen) |
| Verschiedene Papiere pro Seite (`pagebreak.paper`) | in GoodNotes getestet, funktioniert (auch Seitenreihenfolge) |
| Export .goodnotes → PDF (`gn_pdf.py`, `--export-pdf`) | funktioniert für Dateien dieses Builders; Seitentext-Position geschätzt |
| Handschrift: eigene TTF-Schriften, natürliche Variation, pro Element mischbar | umgesetzt, Vorschau geprüft; in GoodNotes ungetestet |
| 8-Byte-Prüfwert im Textfeld | Algorithmus unbekannt, Zufallswert wird akzeptiert |

## Projektstruktur

```
assets/logo.png            Logo (Plugin-Icon: plugins/goodnotes-builder/assets/icon.png)
scripts/gn_spec.py         JSON-Spec -> .goodnotes (Layout, Markup, Vorschau, Selbsttest)
scripts/build_goodnotes.py Low-Level-Builder (Protobuf-Records, LZ4-Blobs, Events, Seiten)
scripts/paper.py           Papier-Generator (A4-PDF)
scripts/build_page.py      älterer Einstiegspunkt (Karten/Boxen-Spec), gn_spec.py bevorzugen
scripts/assets.py          Hilfsfunktionen für Bilder/Zierlinien
template/                  Referenzdaten aus einer leeren GoodNotes-Datei + Ereignisbausteine
examples/                  Beispiel-Specs und fertige Beispieldatei
docs/SPEC.md               Spec-Referenz
docs/FORMAT.md             Dateiformat (Protobuf-Struktur)
docs/REVERSE_ENGINEERING.md Methodik, Funde, offene Fragen
tests/smoke.py             baut alle Beispiele und prüft die Struktur
SKILL.md                   Anleitung, damit Claude (Skills) das Tool direkt benutzen kann
```

## Als Claude-Skill

Das Repo ist zugleich ein Claude-Marketplace (`.claude-plugin/marketplace.json`) mit dem Plugin `goodnotes-builder` (Skill unter `plugins/goodnotes-builder/skills/goodnotes-builder/SKILL.md`). In Claude: Plugins → Marketplace hinzufügen → `klappstuhlpy/goodnotes-builder`, dann das Plugin installieren. Danach z. B. „Mach mir einen Lernplan für die Klausurphase als GoodNotes-Datei“.

## Tests

```bash
python plugins/goodnotes-builder/skills/goodnotes-builder/tests/smoke.py
```

Der Test prüft nur die **Dateistruktur**, nicht den Import in GoodNotes – den muss man in der App prüfen.

## Mitmachen

Besonders hilfreich wären Beispieldateien (leer vs. ein Element) für Handschrift, native Papiere und Formen. Vorgehen siehe [`plugins/goodnotes-builder/skills/goodnotes-builder/docs/REVERSE_ENGINEERING.md`](plugins/goodnotes-builder/skills/goodnotes-builder/docs/REVERSE_ENGINEERING.md).

## Lizenz und Quellen

MIT, siehe [LICENSE](LICENSE). Papierfarben und Größen sind angelehnt an [rekkep/goodnotes_template_generator](https://github.com/rekkep/goodnotes_template_generator) (MIT). Methodik inspiriert von [jvns.ca: Reverse engineering the Notability file format](https://jvns.ca/blog/2018/03/31/reverse-engineering-notability-format/).
