# Spec-Referenz (`gn_spec.py`)

```
python scripts/gn_spec.py spec.json OUT.goodnotes [--preview vorschau.png] [--export-pdf OUT.pdf] [--mode editable|card|baked]
```

## Wurzel

```json
{"title": "..", "palette": "ocean|forest|sunset|graphite", "margin": 60, "gap": 18,
 "mode": "editable",
 "paper": {"pattern": "squares|lines|dots|blank", "theme": "white|yellow|dark|midnight|onenote|notability|mint|paper", "spacing": 14.17}
        | {"pdf": "eigenes.pdf"},
 "elements": [ ... ]}
```

Elemente fließen von oben nach unten. Jedes Element akzeptiert optional `x`, `y`, `w` (Seiteneinheiten, Seite = 1091.3 × 1543.5; mit `y` wird fest platziert) und `gap` danach.
Farben: Palettennamen (`primary, green, red, orange, purple, teal, text, muted`) oder `#rrggbb`.

## Modi

- `editable` (Standard): Aller Text in verschiebbaren Textfeldern; Bilder nur für Grafiken und dünne Zierlinien.
- `card`: wie `editable`, aber getönte Karten-Bilder hinter den Textfeldern (Z-Reihenfolge ungetestet).
- `baked`: Text in Bilder gebacken (Fallback).

Pro Element überschreibbar: `heading` (`text|pill`), `callout` (`bar|card|baked`), `table` (`boxes|image`).

## Elemente

| Typ | Felder |
|---|---|
| `title` | `text`, `sub?`, `color?`, `size=48`, `bar=260` |
| `heading` | `text`, `color?`, `size=26`, `mode?` |
| `text` | `text` oder `items[]`, `size=22`, `color?`, `h?` |
| `callout` | `title?`, `text`, `color?`, `size=21`, `mode?` |
| `table` | `rows[[..]]`, `header=true`, `color?`, `size=21`, `col_widths?[]`, `first_col_bold=true`, `cell_colors?`, `mode?` |
| `image` | `path` (relativ zur Spec), `w?` |
| `row` | `items[]` (Elemente mit `span`), `gap=30` |
| `spacer` | `h` |
| `pagebreak` | neue Seite; optional `paper` (`{pattern, theme, spacing?, first?}`) für anderes Papier ab dieser Seite |
| `line` | Stiftstrich: `x1,y1,x2,y2` absolut, sonst waagerechte Linie im Fluss; `color`, `width`, `wobble?` |
| `underline` | handgezeichnet wirkende Unterstreichung (`x1,x2,y1` oder Fluss) |
| `pen` | freie Linie: `points[[x,y],..]`, `closed?`, `wobble?` |
| `dot` | Punkt: `x`, `y` |
| `rect` / `ellipse` | Umriss (`w?`, `h`), im Fluss oder mit `x,y`-Platz |
| `hand` | Handschrift aus Text als echte Striche: `text`, `size=40`, `font=rowmans` (auch `futural`, `timesr`, `scripts`, `cursive` …), Standard-Strich `medium` (im `handwritten`-Modus: Text dünn, Überschriften mittel), `wobble?` für leicht unruhige Striche, `smooth=1` (Ecken abrunden, 0 = aus), `color`, `width`, optional `x,y`. Braucht `pip install Hershey-Fonts`. Ä/Ö/Ü = Grundbuchstabe + 2 Punkte, ß = ss |
| `marker` | Textmarker (halbtransparent, Feld 5=1): `x1,y1,x2,y2` oder `points` oder im Fluss; `size`: `small`=12, `medium`=24, `large`=36; `color` (Standard gelb `#ffff36`) |
| `arrow` | `x1,y1,x2,y2`, `head=28` |

`"native": true` an `line`, `rect`, `ellipse`, `arrow` erzeugt die nativen GoodNotes-Formobjekte (Formstrich bzw. Pfeil-Objekt mit Pfeilspitze) statt gezeichneter Pfade. In GoodNotes noch ungetestet; Standard sind Pfade.

Stiftelemente sind echte GoodNotes-Handschriftobjekte (radierbar, auswählbar). `width`: `thin` (2.0787), `medium` (5.2), `thick` (10.394) oder Zahl. `color`: Palettenname oder `#rrggbb`. Absolute Elemente (`x1`, `x`, `points`) verbrauchen keinen Platz im Fluss. Papiergeometrie: Karo 16 pt, Linien 17,5 pt (wie die nativen GoodNotes-Papiere).

## Seitenformat (Papier)
`paper` (Wurzel oder `pagebreak.paper`) akzeptiert `size`: `a3` / `a4` / `a5` / `letter` oder `[Breite_pt, Höhe_pt]` und `orientation`: `portrait` / `landscape`. Fehlt die Angabe, gilt die der vorigen Seite (Start: A4 hochkant). Beispiel: `{"type":"pagebreak","paper":{"pattern":"lines","size":"a4","orientation":"landscape"}}`.

## Handschrift erweitern
| Feld | Wirkung |
|---|---|
| Wurzel `hand_font` | Standardschrift für alle Handschrift: Hershey-Name (`rowmans`, `scripts`, `cursive` …) oder Pfad zu einer `.ttf`/`.otf` (Mittellinie wird per Skelettierung aus den Glyphen gewonnen, am besten mit dünnen Handschrift-Schriften; Elemente können `font` überschreiben) |
| Wurzel/Element `hand_natural` / `natural` (0..1) | Variation pro Buchstabe (Größe, Grundlinie, Drehung, Abstand), damit es nicht gesetzt wirkt |
| Wurzel/Element `hand_slant` / `slant` | zusätzliche Schräglage (0.2 ≈ 11°) |
| Element `"handwritten": true/false` an `title`, `heading`, `text`, `callout`, `table` | Handschrift nur für dieses Element (überschreibt das Wurzelfeld); der Rest bleibt getippt. Ein handschriftliches Element beendet den Seitentext-Fluss wie jedes Nicht-Text-Element |

## Export als PDF
`python scripts/gn_pdf.py IN.goodnotes OUT.pdf` oder `gn_spec.py spec.json OUT.goodnotes --export-pdf OUT.pdf`. Liest die .goodnotes-Datei und zeichnet jede Seite auf ihr Papier-PDF: Stiftstriche, Formen, Textmarker, Pfeile, Textfelder, Bilder, getippter Seitentext. Zuverlässig für Dateien dieses Builders; bei fremden GoodNotes-Dateien werden unbekannte Records übersprungen (Warnung), der getippte Seitentext wird geschätzt positioniert. Braucht `pypdf`.

## Zeichnen und Handschrift (Wurzelfelder)
| Feld | Wirkung |
|---|---|
| `"decor": "pen"` (Standard) / `"image"` | Tabellenraster, Unterstreichungen und Balken als Stiftstriche (`pen`) oder als Bilder |
| `"handwritten": true` | Titel, Überschriften, Texte, Callouts und Tabellenzellen als Handschrift-Striche (Strichschrift, kein editierbarer Text). Nur auf ausdrücklichen Wunsch verwenden |
| Tabelle `"lines": "image"` | einzelne Tabelle mit Bildlinien statt Stiftraster |

## Mini-Markup in allen Texten

`**fett**`, `*kursiv*`, `__unterstrichen__`, `~~durchgestrichen~~`, `{red|farbiger Text}` (Palettenname oder `#hex`, kombinierbar: `{red|**fett rot**}`), `\` maskiert Zeichen.
Zeilenumbruch = `\n` im JSON-String.

## Layout-Hinweise

- GoodNotes setzt die Schrift etwas breiter als die Vorschau; der Generator plant mit Reserve. Spalten in Tabellen eher großzügig wählen (`col_widths`).
- Textgröße 21–24 ist für A4 gut lesbar.
- Das Papier gilt für das ganze Dokument.

## Low-Level-CLI

```
python3 scripts/build_goodnotes.py OUT --title T [--pdf papier.pdf] [--text absaetze.json] [--boxes boxes.json] [--images images.json] [--pages pages.json]
```

`--pages`: `[{"boxes": [..], "images": [..], "text": [..]}, ...]`. Box-JSON: `"runs"` (`t`, `color`, `bold`, `italic`, `underline`, `strike`, `size`) oder `"text"`.
