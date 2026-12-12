# .goodnotes-Format (Schema-Version 24, reverse-engineered)

Stand: ausgewertet aus ca. 15 Beispieldateien. Alles hier ist beobachtet, nicht offiziell.

ZIP mit Protobuf-Strömen ([varint Länge][Nachricht]). Dateien: schema.pb (Feld1=24), document.info.pb (leer),
index.notes/attachments/search.pb ({1:UUID,2:Pfad}), notes/<PAGE> (Seiteninhalt), attachments/<UUID> (PDF-Papier),
index.events.pb (Ereignislog, 9 Records bei Text, 6 leer), thumbnail.jpg (353x499).
## notes/<PAGE>: pro Absatz 2 Records
Header {1 UUID, 2 {1:Replica,2:rand32}, 8 Autor, 9 Zähler (+1 je Absatz), 10:1, 14:5381, 16:24}
Text {12:{1 UUID, 2 leer, 3 RTF, 13 Position, 15 = Header-Feld2, 25:1, 26/27 {2:{2:rand32}}, 28:24}}
**Reihenfolge**: Feld 13 = Logoot-artige Position [{1:Ziffer(0 weggelassen),2:Site rand32}], sortiert lexikographisch nach (Ziffer, Site).
Letzter Absatz ohne abschließendes \ + Newline im RTF. Leere Seite: notes-Datei 0 Byte.
## Textfelder (frei positioniert): Record-Typ 21 mit Position f32 (x,y), Typ 35, Inhalt als Apple-LZ4 ('bv41') Blob in 32.1.2. Nicht dekodiert.
## Events: nach Absatzeingabe zusätzlich Records 105, 104, 102 mit gemeinsamer 64-bit-ID.
## Bilder (aus Bild.goodnotes)
Notes-Records je Bild: Header {1 UUID, 2 {1:6,2:rand32}, 4 Attachment-UUID, 8 Autor, 9 Zähler, 14:5381, 16:24} + Element {1:{1 UUID, 2 rect{1:{f32 x,y},2:{f32 w,h}}, 3 rect (Mittelpunkt-Kopie), 4 Attachment-UUID, 5 {1:{2:rand32}}, 6:1, 15 = Header-Feld2, 18:24}}.
Bild = JPEG in attachments/<UUID>, eingetragen in index.attachments.pb. Events: 3 Records (6, 105, 104) je Bild.
## Farben
RTF \colortbl + \cfN; Fett \b. ## Handschrift: Strokes in Feld 7, Apple-LZ4 'bv41', Inhalt beginnt "btpl" (typed-binary mit Schema-String) – nicht dekodiert.

## Freie Textfelder (aus 2Absaetze_2Textfelder)
Header {..,16:35} + {21:{1 UUID,2:35,3 ident,7,9:1,20:{1:{f32 x,f32 y},3:1},21:{2:{f32 w,f32 h,f32 inf}},32:{1:{2: bv41-Blob, 3: 8 Byte (zufällig angenommen)},2:{w-20,h-6},5 Stil,10 Insets}}}. Blob (LZ4, literal-only reicht) = Protobuf {1:{1:Text,2:{3:{rgba f32},40:Größe f32,...},3:...}}. Events: je Feld ein Paar (105,104) mit gemeinsamer 64-bit-ID.

## Handschrift (Stand: nur teilweise)
Stroke = Record-Feld 7 mit bv41-Blob; entpackt beginnt er mit 'tpl\0' + Schema-String 'vuA(v)A(S(uu))A(S(uuuu))vA(f)' (Typkürzel: v=varint, u=uint, f=float32, A=Array, S=Struct). Danach f32-Paare (x,y) in Seiteneinheiten (z.B. 290.7/188.0). Vorgehen fürs Weiterkommen (nach jvns.ca/Notability): bekannte Striche (Linie, Punkt) als Testdateien aufnehmen, jeweils nur eine Variable ändern, Float-Arrays plotten.
## Methodik
Container entpacken -> Streams als Protobuf dekodieren -> unbekannte Blobs auf bekannte Kompression/Typen testen (hier Apple-LZ4 'bv41' + Protobuf/typed-binary) -> mit leerer Referenzdatei als Vorlage nur eine Variable ändern -> Roundtrip (decodieren -> neu kodieren -> vergleichen).

## Nachtrag (Version 2)
- Textfeld-Blob (32.1.2): Apple `bv41`-LZ4 (reiner Literal-Block + `bv4$` genügt). Entpackt: Runs `{1:{1:Text,2:Stil}}` + feste RUN_TAIL (`1a 29 0a 02 0a 00 12 0b 08 ff*9 01 1a 16 08 ff*9 01 10 ff*9 01`). Stilfelder: 1 durchgestrichen, 2 unterstrichen, 3 Farbe {r,g,b,a f32}, 40 Größe f32 (Std 21), 50 kursiv, 60 fett=-30/normal=-404 (varint), 70 f32 -404.
- Umbrechende Textfelder: `21.3 = {1:32, 2:Breite, 3:32, 4:inf}`.
- Mehrere Seiten: `index.notes.pb` listet alle Notizen; je Seite Events 54 (Seitenobjekt, UUID = Notiz-UUID mit letzter Hexziffer -1), 10, 102 (+105/104).
- Handschrift-Blobs beginnen mit 'tpl\0' + Schema `vuA(v)A(S(uu))A(S(uuuu))vA(f)`, danach f32-(x,y)-Paare. Nicht erzeugt.
- Natives Papier: Events 6 (PDF-Anhang), 2 (Papierobjekt), 3 (Seite->Papier) + 2. Eintrag in index.attachments.pb. Nicht integriert.

## Papier pro Seite
Pro Papier: Ereignis 6 (Anhang: id, `5`=Größe, `6`=Dokument), Ereignis 2 (Papierobjekt: `2` Papier-UUID, `4` Anhang-UUID, `7` Zeilenabstand in Seiteneinheiten, `9` Name, `12.1` Abstand, `18` Schreibbereich), Seitenobjekt (Ereignis 54) verweist über `3.1` auf die Papier-UUID. Jeder Anhang hat Einträge in `index.attachments.pb`, `index.search.pb` (`3:1`) und `search/<UUID>`. Seiteneinheiten = pt × 1091.3/595.28. Native Geometrie (A4, pt): Karo Abstand 16, erste Linie 15,5; liniert Abstand 17,5, erste Linie 50,0; Linienstärke 0,5; Farbe #d0d2d3.

## Seitenreihenfolge
Die Ordnungsschlüssel (Seitenobjekt, Feld 4.1) werden lexikografisch sortiert: Seite 1 `4N5R-`, Seite 2 `AM~SA`, dann `BM~SA` … Der Schlüssel `O3oBn` der Leervorlage sortiert hinter `AM~SA` und vertauschte die Seiten.

## Handschrift-Striche
Notiz-Paar aus Header `{1 UUID, 2 ident{1:2,2:rand32}, 8 Autor, 9 Zähler, 14:5381, 16:24}` und Datensatz `{7:{1 UUID, 2 bv41-Blob, 4 Farbe{r,g,b,a f32}, 6 '', 7 {1:{1 Zeichenindex, 2 rand32}}, 9 Form|leer, 14:1 wenn gelöscht, 15 ident, 20 '', 21:24}}`. Blob: `"tpl\0"` + u32 Gesamtlänge + Schema `vuA(v)A(S(uu))A(S(uuuu))vA(f)\0` + Little-Endian-Körper: u16 2, f32 Stiftbreite, u32-Anzahl + u16-Befehle (0 Move, 1 Quad), Move-Punkte (x,y), Quad-Segmente (cx,cy,x,y), u16 1, u32 0. Gerade Linie = Form in Feld 9 `{1:Punkt,1:Punkt,5:{2:1},15:Breite}` mit leerem Pfad. Breiten: dünn 2.0787, dick 10.394.

## Seitenformat
Das Papierobjekt (Ereignis 2) enthält die Seitengröße in Seiteneinheiten: Feld `8` = `{1: f32 Breite, 2: f32 Höhe}` (pt x 1091.3/595.28; A4 hochkant 1091.3 x 1543.5, A5 769.14 x 1091.3, A3 1543.5 x 2182.7, A4 quer 1543.5 x 1091.3). Das Papier-PDF hat dieselbe MediaBox. Feld `9` (Name) heißt `<uuid5>_<größe>_<ausrichtung>_2 - White`, Ausrichtung 1 = hoch, 2 = quer. Schreibbereich `18.1` = (44, 58.667)-(Breite-88, Höhe-117.29). Pro Seite wird das Papierobjekt über Feld `3.1` des Seitenobjekts (Ereignis 54) referenziert; eine Datei kann mehrere Formate enthalten.

## Textmarker
Ein Strich wie oben, mit Farbe `{r,g,b,a=0.5}` (Standard 1, 1, 0.21176) und zusätzlichem Feld `5: 1` im Strichdatensatz. Stiftbreiten 12 / 24 / 36 (klein / mittel / groß) stehen im Blob und im `15` der Form. Gerade Marker-Striche sind Formstriche mit leerem Pfad.

## Formen und Pfeile
- **Formstrich** (Strichdatensatz, Feld 9): `{1|3|4: Geometrie, 5: {2: 1}, 15: f32 Breite}` bei leerem Pfad im Blob (Breite steht im Blob). Linie = Feld `1`: **eine** Nachricht mit zwei Punkten `{1: p0, 1: p1}`; Rechteck = Feld `3`: `{1: Mittelpunkt, 2: Größe}`; Ellipse = Feld `4`: `{1: Mittelpunkt, 2: Radien, 3: f32 Drehung}`. (Frühere Fehlerquelle: Punkte getrennt statt in einer Nachricht - GoodNotes zeichnete die Linie dann nicht.)
- **Formobjekt** (Datensatztyp 9, Header-Version 24): `{1 uuid, 2 {1: Ursprung, 2: Größe} (Rahmen), 3 ident, 4 Geometrie wie oben, 5 uuid des Umriss-Strichs, 6 '', 7 Füllfarbe (Stiftfarbe, a=0.1), 15 {2: rand}, 18: 24}`. Ellipsenrahmen sind um ca. 9 Einheiten je Seite größer als der Radius. Wird vom Builder noch nicht erzeugt.
- **Pfeil** (Datensatztyp 22, Header-Version 31): `{1 uuid, 2: 31, 3 ident{1:1,2:rand}, 7 Reihenfolge, 21 (gerade) {1:{1: Start}, 3:{1: Ende}, 5:{2: Mitte}} | 20 (kurvig) {1:{1: Start}, 2: Kontrollpunkt, 2: Kontrollpunkt, 3:{1: Ende}}, 31: 1, 32 {1: f32 Breite, 2 {1: ''}, 3 {1: {r,g,b,a}}}}`. Der Builder erzeugt gerade Pfeile.
