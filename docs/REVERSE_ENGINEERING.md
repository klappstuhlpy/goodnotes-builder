# Reverse Engineering: Methodik, Funde, offene Punkte

## Vorgehen (nach jvns.ca/Notability)
1. Datei entpacken (`.goodnotes` ist ein ZIP).
2. Streams als Protobuf dekodieren (`[varint Länge][Nachricht]`, Schema wird nicht mitgeliefert → generischer Dumper).
3. Unbekannte Blobs auf bekannte Kompression testen (hier Apple-LZ4 `bv41`).
4. **Ein Beispiel pro Variable**: leere Datei vs. Datei mit genau einer Änderung (eine Farbe, ein Bild, eine zweite Seite) und die Differenz lesen.
5. **Roundtrip**: Selbst erzeugte Bytes müssen mit den Originalen übereinstimmen. Die Textfeld-Blobs sind so byte-genau gegen Beispieldateien geprüft.
6. In der App testen – der Selbsttest (`verify`) prüft nur die Struktur.

## Funde
Siehe [FORMAT.md](FORMAT.md). Kurzfassung: Textfelder (Records Typ 21/35) mit Runs für Stil, Seiten als eigene Notizen + Ereignisse (54/10/102), Papier als PDF-Anhang.

## Seitenreihenfolge
Seiten werden über einen String-Sortierschlüssel im Seitenobjekt (Event 54, Feld 4.1) geordnet, lexikographisch. Die erste Seite muss einen kleineren Schlüssel haben als die folgenden (`4N5R-` < `AM~SA` < `BM~SA` …). Ein falscher Schlüssel führte zu vertauschten Seiten (in GoodNotes beobachtet, behoben).

## Offene Punkte
- **8-Byte-Wert (Feld 32.1.3 im Textfeld)**: deterministisch für gleichen Blob, Algorithmus unbekannt. Getestet ohne Treffer: xxh64, xxh3, murmur, md5/sha-Familie, blake2, cityhash, farmhash, FNV, crc, adler. GoodNotes akzeptiert bisher Zufallswerte.
- **Handschrift**: Stroke-Blobs (`tpl\0` + Schema `vuA(v)A(S(uu))A(S(uuuu))vA(f)`, danach f32-(x,y)-Paare). Benötigt Testdateien mit je einer Änderung (Punkt, Linie, Farbe, Stärke).
- **Natives Papier**: Events 6 (PDF-Anhang), 2 (Papierobjekt), 3 (Seite → Papier) und zweiter Eintrag in `index.attachments.pb`; noch nicht integriert.
- Papier pro Seite, Formen, Aufkleber, Verlinkungen.
