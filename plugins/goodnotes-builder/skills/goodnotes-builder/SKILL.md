---
name: goodnotes-builder
description: Erzeugt .goodnotes-Dateien (GoodNotes-Notizbuch, 1..n Seiten, A3/A4/A5/Letter) aus einer JSON-Spec - mit Papier (Karo/Linien/Punkte, Farbthemen), Titeln, Überschriften, Info-Boxen, verschiebbaren mehrfarbigen Textfeldern (fett/kursiv/unterstrichen/durchgestrichen), Tabellen, Bildern und mehreren Seiten. Nutzen bei "mach mir eine GoodNotes-Datei / Hefteintrag für GoodNotes".
---
# goodnotes-builder (reverse-engineered, Format Version 24)
Version: 0.6.0

## Schnellstart
1. Spec schreiben (siehe `examples/minimal.json`, `examples/lernplan.json`).
2. `python scripts/gn_spec.py spec.json OUT.goodnotes --preview vorschau.png [--mode editable|card|baked]`
3. Vorschau ansehen (PNG, näherungsweise Layout), Warnungen (Überlappung / außerhalb der Seite / zu lang) beheben, dann `OUT.goodnotes` ausliefern.
Der Selbsttest ("Selbsttest: OK") prüft nur die Dateistruktur, NICHT den GoodNotes-Import. Dem Nutzer immer sagen: Import ist in der App zu testen.

## Modi (global `"mode"` oder `--mode`)
- `editable` (Standard, bevorzugen!): Text als Seitentext (siehe "Wann was?"), sonst in verschiebbaren Textfeldern; Bilder nur für Grafiken und dünne Zierlinien/Akzentstreifen (überlappen nie mit Text). Überschrift = Textfeld + Unterstreichung, Callout = Streifen + Titel-/Textfeld, Tabelle = ein Textfeld je Zelle + Linien.
- `card`: wie editable, aber getönte Karten-Bilder liegen hinter den Textfeldern (Z-Reihenfolge ungetestet).
- `baked`: Text in Bilder gebacken (Pillen, Karten, Tabellenbild) - nur als Fallback.
Einzelne Elemente: `"mode"` am Element (heading: pill|text; callout: bar|card|baked; table: boxes|image).

## Spec
```
{"title":"..","palette":"ocean|forest|sunset|graphite","margin":60,"gap":18,
 "paper":{"pattern":"squares|lines|dots|blank","theme":"white|yellow|dark|midnight|onenote|notability|mint|paper","spacing":14.17} | {"pdf":"eigenes.pdf"},
 "editable":false, "elements":[...]}
```
Elemente fließen von oben nach unten (Cursor). Optional je Element `x`,`y`,`w` (Seiteneinheiten, Seite = 1091.3 x 1543.5; mit `y` wird fest platziert), `gap` danach.
Farben: Namen der Palette (primary, green, red, orange, purple, teal, text, muted) oder `#rrggbb`.
- `title`: {text, sub?, color?, size=48, bar=260} - Titel als Textfeld + Akzentbalken.
- `heading`: {text, color?, size=26, mode?} - Standard: fettes Textfeld + Unterstreichung; `mode:"pill"` = Bild.
- `text`: {text | items[], size=22, color?, h?} - verschiebbares Textfeld (Bullets "• ").
- `callout`: {title?, text, color?, size=21, mode?} - Standard `bar`: Akzentstreifen (Bild) + Titel-/Textfeld (editierbar, ohne Überlappung); `card` = getönte Karte dahinter; `baked` = Bild.
- `table`: {rows[[..]], header=true, color?, size=21, col_widths?[], first_col_bold=true, mode?} - Standard `boxes`: ein Textfeld je Zelle + Linien; `mode:"image"` = PNG.
- `image`: {path (relativ zur Spec), w?} - eigene Bilder/Diagramme (PNG/JPG).
- `row`: {items:[Elemente mit `span`], gap=30} - nebeneinander.
- `spacer`: {h}.
- `pagebreak`: neue Seite (Cursor zurück nach oben). Papier gilt für das ganze Dokument.

## Mini-Markup in allen Texten
`**fett**`, `*kursiv*`, `__unterstrichen__`, `~~durchgestrichen~~`, `{red|farbiger Text}` (Palettenname oder `#hex`, kombinierbar: `{red|**fett rot**}`), `\` maskiert. Zeilenumbruch = echtes `\n` im JSON-String (NICHT `\\n`).
Struktur-Tipp A4: Titel -> 2 Callouts nebeneinander -> Heading + Grafik -> Tabelle -> Kritik-Callout; Text kurz halten (Schrift 21-24).

## Weitere Werkzeuge
- `scripts/gn_pdf.py IN.goodnotes OUT.pdf` bzw. `gn_spec.py ... --export-pdf OUT.pdf`: PDF-Export (Papier + Striche + Text). Handschrift: `hand_font` (Hershey oder .ttf), `hand_natural`, `hand_slant`, pro Element `handwritten` (siehe docs/SPEC.md).
- `scripts/paper.py OUT.pdf --pattern squares --theme yellow --spacing 14.17`: nur Papier (A4-PDF).
- `scripts/build_goodnotes.py`: Low-Level-CLI: `OUT --title T [--pdf p.pdf] [--text paragraphs.json] [--boxes boxes.json] [--images images.json]`. `--text` = getippte, editierbare RTF-Absätze mit Farbe/Fett: `{"runs":[{"t":"..","color":"#b71c1c","b":true}],"style":"h|s|p|b"}` (h=34pt fett, s=Zwischenüberschrift, p=normal, b=Bullet, "" = Leerzeile). Nur dort geht Fett/gemischte Farbe im selben Absatz; Textfelder haben genau einen Stil.
- Papier ist ein PDF-Hintergrund (nicht editierbar, wird in GoodNotes als Papier behandelt).

## Wann was? (Regeln für Claude)
- **Standard: Text als getippter Seitentext (`"text_layout":"flow"`, Voreinstellung).** `title`, `heading`, `text`, `callout` ohne `x`/`y`/`w` werden zu normalen Absätzen der Seite (Stile h/s/p/Bullet; nur Fett und Farbe, kein Kursiv/Unterstrichen). Sie fließen oben auf der Seite; Callouts = Zwischenüberschrift + Text, ohne Balken. Farbe nur, wenn am Element `color` bzw. `{farbe|..}` gesetzt ist.
- **Textfelder nur, wenn nötig:** Tabellenzellen, Text neben/in Bildern, `row`, fest platzierte Elemente (`x`/`y`/`w`), und jeder Text, der nach dem ersten Nicht-Text-Element (Tabelle, Bild, Zeichnung) derselben Seite kommt. Mit `"mode":"box"` am Element oder `"text_layout":"boxes"` im Wurzelobjekt erzwingt man Textfelder wie früher.
- Aufbau pro Seite: erst der ganze Text, dann Tabellen/Bilder darunter. Der Seitentext beginnt immer oben; die Position danach wird geschätzt (Höhenschätzung, in der App prüfen).
- **Gezeichnet (Stiftstriche)** werden Tabellenraster, Überschrift-Unterstreichungen, Callout-Balken und alles, was eine Zeichnung ist (Rahmen, Pfeile, Kreise, Skizzen): per `pen`/`line`/`rect`/`ellipse`/`arrow`/`underline`. Tabellen haben standardmäßig ein von Hand gezogenes Raster (`"lines":"pen"`); `"decor":"image"` im Spec-Wurzelobjekt schaltet auf Bildbalken zurück.
- **Handschrift-Text** (`"handwritten": true` im Wurzelobjekt oder Element `hand`) **nur, wenn der Nutzer ausdrücklich ein handgeschriebenes Handout/Hefteintrag o. Ä. verlangt.** Sonst nie.
- Bilder nur für Grafiken/Diagramme, nicht für Text.
- **Hervorheben** wichtiger Begriffe mit `marker` (halbtransparent, `y` auf der Textzeile). Seitenformate (A3/A4/A5, quer) über `paper.size`/`orientation`; Seitengrößen nie raten, die Elemente passen sich an die Seitengröße an.

## Grenzen (ehrlich kommunizieren)
- Nicht möglich/noch offen: echte Tabellen (Ersatz: Zellfelder). Papier: eigene PDFs mit der Geometrie der nativen GoodNotes-Papiere (Karo 16 pt, Linien 17,5 pt, pixelgenau verglichen), pro Seite wählbar über `pagebreak.paper`.
- Element `hand`: Text → Strichschrift (Hershey, `pip install Hershey-Fonts`), in der App noch ungetestet.
- Stiftstriche (`line`, `pen`, `dot`, `rect`, `ellipse`, `arrow`, `underline`) sind Handschriftobjekte; ihr Blob ('tpl') ist byte-genau gegen 9 Referenzstriche reproduziert.
- Im Format entschlüsselt (byte-genau gegen Referenzdateien): Textfeld-Runs (Farbe, Größe, fett, kursiv, unter-/durchgestrichen), Mehrseiten-Events.
- NICHT in der App getestet: Seitentext-Fluss mit nachfolgender Tabelle (Position unter dem Text ist geschätzt), Mehrseiten-Import, Stiftstriche und Papier pro Seite (synthetisierte Ereignisse), Seitenreihenfolge-Fix, umbrechende Textfelder, die 8-Byte-Kennung im Textfeld (Zufallswert, Algorithmus unbekannt), Z-Reihenfolge bei `card`. Der Selbsttest prüft nur die Struktur. Nutzer testet in der App und meldet Fehler.
Format: FORMAT.md.

## Versionierung (für Claude: bei jeder Änderung am Repo)
SemVer, Quelle `VERSION` im Repo-Wurzelverzeichnis. Jede Änderung: Eintrag unter `[Unreleased]` in `CHANGELOG.md` (Keep a Changelog: Added/Changed/Fixed/Removed), vor dem Push `python tools/bump_version.py patch|minor|major` (Fix / neue Funktion / Bruch), dann committen. `python scripts/gn_spec.py --version` zeigt die Version.
