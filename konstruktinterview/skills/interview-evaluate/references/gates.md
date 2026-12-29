# Qualitäts-Gates

Diese Gates laufen auf den **Endartefakten**, nicht nur auf der Codierung, und
sie laufen **pfadunabhängig**: im Standardpfad genauso wie im Ultracode-Pfad, bei
drei Interviews genauso wie bei dreißig. Ein Gate, das nur im aufwendigen Pfad
läuft, schützt die kleinen, ebenso sensiblen Auswertungen nicht.

Beispiele stammen aus dem Übungsfall *Firma M.* (Möbelhersteller, Verlagerung der
Fertigung an einen zweiten Standort).

## Inhalt

1. [Grundsatz](#1-grundsatz)
2. [Zitat-Gate](#2-zitat-gate)
3. [Zähl-Gate](#3-zähl-gate)
4. [Zahl-Text-Kongruenz-Lint](#4-zahl-text-kongruenz-lint)
5. [Anonymisierungs-Lint](#5-anonymisierungs-lint)
6. [Konsistenz-Checks über alle Artefakte](#6-konsistenz-checks-über-alle-artefakte)
7. [Wortlaut-Sperre nach Freigabe](#7-wortlaut-sperre-nach-freigabe)
8. [Die drei Checkpoints](#8-die-drei-checkpoints)
9. [Skript](#9-skript)

---

## 1. Grundsatz

Drei Sätze tragen alle Gates:

1. **Die Arbeitsmappe gewinnt.** Weicht das Ergebnisdokument von ihr ab, wird das
   Dokument korrigiert, nicht die Mappe angepasst. Ausnahme: eine bewusste
   Redaktion am **Wortlaut** eines Zitats, die dann in die Mappe zurückfließt.
   Eine mit `…` markierte **Kürzung** ist keine solche Redaktion und fließt nicht
   zurück; sie zeigt weniger vom Wortlaut, sie ändert ihn nicht.
2. **Prüfen heißt neu berechnen.** Ein Gate, das eine Zahl mit sich selbst
   vergleicht, prüft nichts. Jede Zahl wird aus dem Sheet `Aussagen` neu
   berechnet und dann verglichen.
3. **Die Nachlese meldet, sie schreibt nicht um.** Nach einer menschlichen
   Eingriffsrunde darf der maschinelle Pass Befunde ausweisen und nichts
   umformulieren.

## 2. Zitat-Gate

**Jedes Zitat im Ergebnisdokument muss wortgleich in der Arbeitsmappe auffindbar
sein.** Das Gate läuft gegen das **fertige Dokument**, nicht nur gegen die
Codierung. Genau dort, im Schritt vom Codieren zum Berichten, entsteht Zitatdrift.

**Vier Status je Zitat:**

| Status | Bedeutung | Konsequenz |
|---|---|---|
| `VERIFIED` | zeichengleich in einer `*`-markierten Zeile gefunden | in Ordnung |
| `SMOOTHING_OK` | Abweichung ohne Substitution | zulässig, Konsequenz je nach Art der Abweichung, siehe unten |
| `DRIFT` | im Zitat steht ein inhaltstragendes Wort, das in der Ursprungszeile fehlt: ein Begriff wurde substituiert, paraphrasiert oder harmonisiert. Ebenso: umgestellte oder ergänzte Wörter und eine ohne `…` weggelassene Verneinung | zurück an die Codierung, Wortlaut der Ursprungszeile wiederherstellen |
| `NOT_FOUND` | keine Ursprungszeile zuordenbar | Zitat aus dem Dokument entfernen und protokollieren |

Der Abgleich läuft als Fuzzy-Match mit Ähnlichkeitswert. Die Grenze zwischen
`SMOOTHING_OK` und `DRIFT` zieht **nicht** der Ähnlichkeitswert allein, sondern
der Wortmengenvergleich: Ein Ähnlichkeitswert von 0,94 kann eine harmlose Tilgung
oder eine Ein-Wort-Substitution sein, die den Sinn dreht. Enthält das Zitat ein
inhaltstragendes Wort, das in der Ursprungszeile nicht vorkommt, ist es `DRIFT`.
Reine Tilgungen bleiben `SMOOTHING_OK`. Inhalte in eckigen Klammern zählen dabei
nicht als neue Wörter, sie sind erlaubte Redaktion.

Eine Tilgung lässt Wörter weg und behält die übrige Wortfolge. Umgestellte oder
ergänzte Wörter sind deshalb `DRIFT`, auch wenn alle Begriffe in der
Ursprungszeile stehen: „Die Leitung informiert die Belegschaft“ und „Die
Belegschaft informiert die Leitung“ haben dieselben Wörter. Fällt eine
Verneinung weg („nicht“, „kein“, „nie“), kehrt sich die Aussage um. Das ist
`DRIFT`, solange an dieser Stelle kein `…` steht.

Zahlen vergleicht das Gate mit Vorzeichen, Tausenderpunkt und Einheit. Aus „-10“
wird nie „+10“ oder „10“, aus „1.500“ nie „1,500“, aus „10 %“ nie „10 €“: Das ist
`DRIFT`. Gleichwertig sind Schreibweisen derselben Zahl, etwa „-10 %“ und „minus
10 Prozent“ oder „1.500“ und „1500“.

Das Gate prüft Zitate jeder Länge. Gehört ein typografisches
Anführungszeichen zu keinem erkannten Zitat, etwa weil das Gegenstück fehlt,
meldet das Gate einen blockierenden Fehler, denn der Text dahinter bliebe
ungeprüft.

**Zwei Arten von `SMOOTHING_OK`, mit verschiedener Konsequenz:**

| Art | Beispiel | Konsequenz |
|---|---|---|
| Kürzung | eine mit `…` markierte Auslassung am Anfang, in der Mitte oder am Ende, eine getilgte Wiederholung | bleibt im Ergebnisdokument, **kein Rückfluss**; die Arbeitsmappe behält die vollständige Äußerung |
| Wortlautredaktion | eckige Klammer, Übersetzung, Anonymisierung | **fließt in die Arbeitsmappe zurück**, bevor der Stand geschlossen wird |

Ein kurzer Ausschnitt aus einer langen Äußerung braucht `…` an jeder Stelle, an
der Text fehlt, auch am Anfang und am Ende. Dann sucht das Gate den Ausschnitt
wortgleich in den Codiereinheiten, unabhängig vom Ähnlichkeitswert. Ohne `…`
entscheidet der Ähnlichkeitswert, und ein kurzer Ausschnitt endet als
`NOT_FOUND`. Steht `…` nur an einem Ende und fällt am anderen eine Verneinung
weg, ist das `DRIFT`.

**Zusätzliche harte Prüfungen:**

- [ ] Das Zitat stammt aus einer Zeile mit `*` in der Spalte `Kernaussage`.
- [ ] Der vorangestellte Marker entspricht **exakt** der `Bewertung` dieser Zeile.
      Stehen mehrere Zitate in einem Absatz oder in einer Tabellenzeile, prüft das
      Gate jeden Marker. Ein Zeichen mit nur einem Leerzeichen im Fließtext
      („Lob - „…““) gilt als Gedankenstrich.
- [ ] **Ein Anführungszeichenpaar ist eine Codiereinheit ist eine Person.**
      Zitat-Splicing über zwei Zeilen oder zwei Kennungen ist ein blockierender
      Fehler, auch wenn der zusammengesetzte Satz plausibel klingt.
- [ ] Keine Paraphrase in Anführungszeichen. Formulierungen, die im gesamten
      Korpus nicht vorkommen, sind kein Zitat.
- [ ] Auslassungen innerhalb einer Einheit sind mit `…` markiert, und zwar
      ausschließlich im Ergebnisdokument.
- [ ] Anführungszeichen nach Hausnorm: Zitate in `„…“`, Binnenzitate in `‚…‘`.
      Drei abweichende Formen werden zwar erkannt und geprüft, aber als
      Typografiebefund gemeldet: Guillemets, die **Mischform** (öffnendes `„`,
      schließendes gerades Zeichen) und durchgängig gerade Anführungszeichen,
      auch wenn mehrere Formen in einem Absatz stehen.
      Keine Form bleibt unsichtbar: Ein Zitat, das das Gate nicht sieht,
      passiert es stumm, und genau das wäre ein grün protokolliertes Gate ohne
      Prüfung.
- [ ] Jedes Zitat ist paarig gesetzt und beginnt und endet im selben Absatz.
      Ein Anführungszeichen, das ein Zitat eröffnet und nicht schließt, ist
      blockierend, auch ein gerades. In einer Markdown-Datei zählt der Absatz,
      nicht die Zeile: Das Gate prüft ein über mehrere Zeilen umbrochenes Zitat
      als Ganzes und nennt als Ort „Zeile 12 bis 14“. Überschriften,
      Listenpunkte, Tabellenzeilen und Zitate mit eigenem Marker sind eigene
      Absätze.
- [ ] Die Quellenart der Kennung erlaubt wörtliches Zitieren. Bei Mitschrift,
      Gedächtnisprotokoll oder Diktat ist wörtliches Zitat unzulässig, ohne
      Zwischenweg: Solches Material wird sinngemäß und ohne Anführungszeichen im
      Rahmentext wiedergegeben. Das Zitat-Gate prüft, ob der Text im Material
      **steht**; die Quellenart-Regel prüft, ob dieses Material
      **Wortlautqualität** hat. Beides ist nötig. Fehlt `--key`, steht die Regel
      unter „Nicht geprüft“; fehlt die Quellenart einer zitierten Person, meldet
      das Gate „Zitierfähigkeit nicht geprüft“ mit den betroffenen Kennungen.
- [ ] Kein Zitat trägt Personenkennung, Interviewnummer oder Gruppenangabe, weder
      in den Anführungszeichen noch daneben.

**Angaben neben dem Zitat.** Das Gate prüft auch den Text um das Zitat: denselben
Absatz, die übrigen Zellen der Tabellenzeile und den Spaltenkopf, die Zeile davor
und dahinter, die Überschriften darüber und bei Präsentationen die ganze Folie
samt Notizen und Alternativtexten. Personenkennung und Interviewnummer stehen an
keiner Stelle des Ergebnisdokuments: Im Abschnitt und auf der Folie eines Zitats
sind sie ein Fehler, sonst eine Warnung.

| Text | Ergebnis |
|---|---|
| `„…“ (P01)`, `„…“ (Interview 3 von 6)`, `P01: „…“`, Überschrift „P01 – Arbeitsbedingungen“ über dem Zitat | Fehler: Personenangabe |
| „P01 gehört zur Fertigung.“ in einem Abschnitt ohne Zitat | Warnung: Personenangabe |
| `„…“ (Fertigung)`, `„…“ (3 von 6), Fertigung`, `Stimme aus der Fertigung: „…“`, Überschrift „Fertigung“ über dem Zitat | Fehler: Die Angabe nennt nur die Herkunft |
| „Vor allem in der Fertigung fehlt Information. `„…“`“ | Warnung: Der Rahmentext darf die Gruppe nennen; prüfe, ob er ihr das Zitat zuordnet |
| Überschrift „Fertigung – Arbeitsbedingungen“ über dem Zitat | Warnung: Prüfe, ob der Abschnitt nur diese Gruppe zitiert |
| Textfeld „Fertigung“ oder Notiz „Das Zitat stammt aus der Fertigung“ auf der Folie mit dem Zitat | Warnung: Prüfe, ob die Angabe zum Zitat gehört |
| „Grundlage sind die Interviews P01 bis P06.“ bei sechs Befragten | in Ordnung, der Bereich umfasst alle Befragten |

Heißt eine Kategorie genau wie eine Perspektivgruppe, meldet das Gate statt des
Fehlers eine Warnung.

**Zitat-Registry.** Beim Bauen des Ergebnisdokuments wird je Zitat die Quellzeile
notiert (`Aussagen!<Zeile>`), als Begleitdatei neben dem Dokument. Ohne sie
rekonstruiert das Gate die Zuordnung per Fuzzy-Match, und bei stark redigierten
Zitaten kann der Match auf die falsche Zeile zeigen, ohne dass es auffällt. Mit
`--zitatregistry` prüft das Skript den Match gegen die deklarierte Zeile.

**Gegen das Transkript** prüft dasselbe Gate in der Codierphase: Steht die
geglättete Äußerung im Ausgangsmaterial, oder wurde ein inhaltstragender Begriff
ersetzt? Dafür dient `zitat_roh` als Pflichtfeld, ergänzt um die optionalen
Zeichenoffsets. Beide Richtungen laufen, Codierung gegen Transkript und Dokument
gegen Codierung. Die Richtung gegen das Transkript ist ein
**Agentendurchgang**, kein Skriptlauf: Sie ist in `SKILL.md` Schritt 2 angewiesen
und gilt pfadunabhängig, im Standardpfad wie im Ultracode-Pfad. Bezugsfassung der
Offsets, Pflichtfeld und Statussemantik stehen in `codierung.md` Abschnitt 10.

**Zwei Gutzustände, zwei Alarmzustände.** Die vier Status sind keine Skala von
gut nach schlecht. `VERIFIED` heißt wortgleiche Übernahme; `SMOOTHING_OK` ist der
**erwartete Gutzustand geglätteter Einheiten** und bei automatisch erzeugten
Transkripten der Regelfall, weil praktisch jeder Satz Füllwörter oder Abbrüche
enthält. Die Befunde des Gates sind `DRIFT` und `NOT_FOUND`. Ein Protokoll ohne
`VERIFIED` ist deshalb kein Mangel; eines ohne `DRIFT` und `NOT_FOUND` ist das
Ziel.

## 3. Zähl-Gate

**Jede Zahl im Ergebnisdokument wird aus der Arbeitsmappe neu berechnet und
gegengeprüft. Keine Zahl wird getippt.**

| Prüfung | Regel |
|---|---|
| Zählzeilen | `X von N Personen (a +, b -, c o, d >)` gegen Ebene 3 der Aggregation, distinkte Kennungen je Kategorie und Bewertung |
| Plausibilität | `max(a, b, c, d) ≤ X ≤ N` in jeder Zählzeile |
| Unterthemen | jede `X von N`-Angabe im Management Summary ≤ Personenzahl ihrer Kategorie |
| Gesamtzahl Äußerungen | dokumentweit identisch und gleich der Zeilenzahl in `Aussagen` |
| Äußerungen je Kategorie | eine Äußerungszahl neben einer Kategorie gleich der Zeilenzahl dieser Kategorie in `Aussagen` |
| Stichprobe | N und Gruppengrößen gleich der Registry, Registry gleich dem Pseudonymschlüssel |
| Bezugsgröße | einheitliche Schreibweise `X von N Personen` im ganzen Dokument, nicht „9 Personen“ neben „9 von 14“ neben „(11 von 14 Personen)“ |
| Zähleinheit | jede Zahl deklariert, ob sie Personen oder Äußerungen zählt; Äußerungszahlen nur an den zwei zugelassenen Stellen |
| Prozent | keine Prozentangaben außer solchen, die die Befragten selbst genannt haben |

**Zuordnung der Zählzeile.** Das Gate vergleicht eine Zählzeile nur mit der
Unterkategorie, zu der sie gehört. Es gilt die Nummer davor in derselben Zeile,
sonst die nächste Zeile darüber, die mit einer Nummer beginnt, im selben
Textfeld, derselben Tabellenreihe oder demselben Abschnitt. Vertauschte
Zählzeilen auf einer Karte sind deshalb ein Fehler. Steht die Nummer nicht dort
und nennt die Folie mehrere Unterkategorien, meldet das Gate eine Warnung: Die
Zahl passt zu einer der Kategorien, die Zuordnung ist nicht geprüft.

**Zuordnung der Äußerungszahl.** Das Gate erkennt eine Kategorie an ihrer Nummer,
nicht am Namen allein: eine Unterkategorie an „1.1“, eine Hauptkategorie an
„Hauptkategorie 1“ oder, am Zeilenanfang, an „1.“ mit dem Namen aus der
Arbeitsmappe. Nennt der Satz oder die Tabellenzeile eine Kategorie, vergleicht
das Gate die Zahl mit den Äußerungen dieser Kategorie. Steht dort keine, gilt wie
bei der Zählzeile die nächste Zeile darüber, die mit einer Kategorie beginnt,
danach der Titel. Ohne Kategorie gilt die Gesamtzahl. Nennt der Satz mehrere
Kategorien als Aufzählung, gilt ihre Summe („1.1, 1.2 und 2.1 umfassen …“). Bei
„je 9 Äußerungen“, „jeweils“, „pro Kategorie“ oder „jede der Kategorien 1.1, 1.2
und 2.1“ gilt die Zahl für jede Kategorie einzeln. Bilden die Kategorien keine
Aufzählung, gilt die nächste vor der Zahl. Eine Kategorie in einem eigenen
Teilsatz hinter der Zahl gilt nicht. Lässt der Satz eine zweite Zuordnung zu,
etwa „1.1 ist größer als 1.2 und umfasst 9 Äußerungen“, meldet das Gate eine
Warnung: Nenne Zahl und Kategorie dann in einem eigenen Satz.

| Beispiel (32 Äußerungen, davon neun in 1.1) | Ergebnis |
|---|---|
| „In Kategorie 1.1 wurden 9 Äußerungen codiert.“ | in Ordnung in der Prozessnotiz, Warnung im Ergebnisdokument |
| „In Kategorie 1.1 wurden 32 Äußerungen codiert.“ | Fehler |
| „Auf 1.1 entfallen 9 von 32 Äußerungen.“ | wie das erste Beispiel |
| „Kategorie 1.1 ist die größte, insgesamt liegen 32 Äußerungen vor.“ | in Ordnung |
| „Insgesamt wurden 9 Äußerungen erhoben und 1.1 war besonders häufig.“ | Fehler: Die Gesamtzahl ist 32 |
| „Die 32 Äußerungen in 1.1 zeigen …“ | Fehler: Der Satz schreibt der Kategorie die Gesamtzahl zu |
| „Ein Drittel der 32 Äußerungen entfällt auf 1.1.“ | in Ordnung |
| „32 Äußerungen“ unter der Überschrift „1.1 …“ | Warnung: Kennzeichne die Gesamtzahl, etwa mit „insgesamt“ |

Eine Anzahl ohne das Wort „Äußerungen“, „Aussagen“ oder „Codiereinheiten“
vergleicht das Gate nicht, etwa die 9 in „Von den 32 Äußerungen entfallen 9 auf
1.1“. Prüfe sie von Hand oder schreibe „9 von 32 Äußerungen“.

**Zahlen mit Bewertung.** „3 negative Äußerungen“ und „3 Äußerungen sind negativ“
zählen nur die negativen. Das Gate vergleicht die Zahl deshalb mit den so
bewerteten Äußerungen der Kategorie, ohne Kategorie mit denen der ganzen
Arbeitsmappe. In „1 positive, 3 negative und 2 neutrale Äußerungen“ prüft es jede
Zahl. Ein anderes Beiwort wie „weitere“ wertet es nicht aus und meldet eine
Warnung.

Nennt ein Satz mehrere Zahlen, gilt die Kategorie der vorigen Zahl weiter, bis
der Satz eine andere Kategorie nennt oder von der ganzen Arbeitsmappe spricht,
etwa mit „insgesamt“, „in der Arbeitsmappe“ oder „über alle Kategorien“. Eine
Verneinung gilt nur für ihre eigene Zahl. Nennt der Satz neben ihr eine Bewertung
ohne „nicht“, zählt nur diese: „positiv und nicht negativ“ meint die positiven.

| Beispiel (neun Äußerungen in 1.1, davon drei negativ) | Ergebnis |
|---|---|
| „In 1.1 stehen 3 negative Äußerungen.“ | in Ordnung in der Prozessnotiz, Warnung im Ergebnisdokument |
| „In 1.1 stehen 4 negative Äußerungen.“ | Fehler: Drei Äußerungen sind negativ |
| „In 1.1 sind 4 Äußerungen negativ.“ | wie das zweite Beispiel |
| „In 1.1 sind 9 Äußerungen negativ.“ | Warnung: Neun ist die Zahl aller Äußerungen in 1.1 |
| „1.1 umfasst 9 Äußerungen und ist überwiegend kritisch.“ | wie das erste Beispiel |
| „2 negative Äußerungen in 1.1 betreffen den Zeitplan.“ | Warnung: Das Gate wertet die Einschränkung nicht aus |
| „In 1.1 stehen 4 weitere Äußerungen.“ | Warnung: Die 4 ist nicht gegengeprüft |
| „In 1.1 sind 6 Äußerungen nicht negativ und 3 Äußerungen negativ.“ | wie das erste Beispiel |
| „In 1.1 sind 3 Äußerungen negativ und nicht positiv.“ | wie das erste Beispiel |
| „In 1.1 sind 3 Äußerungen nicht positiv und negativ.“ | Warnung: Der Satz lässt offen, was „nicht“ ausschließt |
| „In 1.1 sind 3 negative Äußerungen und 2 negative Äußerungen in 1.2.“ (1.2: zwei negativ) | wie das erste Beispiel |
| „In 1.1 sind 3 Äußerungen negativ, in der Arbeitsmappe sind 3 Äußerungen negativ.“ | Fehler: Die zweite 3 gilt für alle Kategorien |
| „In 1.1 sind 3 Äußerungen negativ, in 1.2 sind es 2 Äußerungen.“ (1.2: sieben Äußerungen, zwei negativ) | Warnung: Nenne die Bewertung bei jeder Zahl |

**Anteile an Äußerungen.** „3 von 9 Äußerungen“ zählt keine Personen, die 9 muss
deshalb nicht N sein. Das Gate vergleicht die 9 wie jede Äußerungszahl. Die 3
vergleicht es, wenn derselbe Teilsatz eine Bewertung nennt: positiv, negativ oder
kritisch, neutral, Veränderungswunsch. Enthält der Teilsatz ein weiteres Wort, das
die Angabe einschränken kann, oder nennt der Absatz eine Perspektivgruppe, meldet
das Gate eine Warnung, auch wenn die 3 zur Bewertung passt.

| Beispiel (neun Äußerungen in 1.1, davon drei negativ; N = 6) | Ergebnis |
|---|---|
| „In 1.1 sind 3 von 9 Äußerungen negativ.“ | in Ordnung in der Prozessnotiz, Warnung im Ergebnisdokument |
| „In 1.1 sind 4 von 9 Äußerungen negativ.“ | Fehler: Drei Äußerungen sind negativ |
| „Negativ sind in 1.1 4 von 9 Äußerungen.“ | wie das zweite Beispiel |
| „In 1.1 sind 3 von 8 Äußerungen negativ.“ | Fehler: 1.1 hat neun Äußerungen |
| „In 1.1 sind 3 von 9 Äußerungen aus der Fertigung negativ.“ | Warnung: Das Gate zählt nicht je Gruppe |
| „In 1.1 sind 3 von 9 Äußerungen besonders deutlich.“ | Warnung: Die 3 ist nicht gegengeprüft |
| „In 1.1 sind 3 von 9 negativ.“ | Fehler: Ohne Zähleinheit gilt die Angabe für Personen |
| „3 von 4 Unterkategorien sind belegt.“ | Warnung: Beide Zahlen sind nicht gegengeprüft |

**Zahlen in Zitaten zählen nicht mit.** Sagt eine befragte Person „Bei uns sind
3 von 5 Kolleginnen gegangen“, ist das keine Bezugsgröße der Auswertung. Das
Zähl-Gate und der Kongruenz-Lint lassen den Text wörtlicher Zitate deshalb aus;
ob das Zitat stimmt, prüft das Zitat-Gate. Das gilt ab 10 Zeichen, kürzere Texte
in Anführungszeichen prüft das Zähl-Gate wie eigenen Text.

**Zwei deklarierte Ausnahmen von der einheitlichen Bezugsgröße.** Sie sind
legitim und werden als Warnung geführt, nicht als Fehler:

| Ausnahme | Kennzeichen | typischer Ort |
|---|---|---|
| Gruppen-Bezugsgröße | der Nenner entspricht der Größe einer Perspektivgruppe der Registry, **und** der Gruppenname steht im Umfeld der Zahl: in derselben Zeile, im selben Satz, in der Abschnittsüberschrift oder auf derselben Folie, nicht nur in einem Zitat | nach Gruppen aufgeschlüsselte Tabellen der Prozessnotiz |
| Zahlen des früheren Standes | das Wort „Delta“ in der ersten Zeile des Folientitels oder in der Abschnittsüberschrift | Delta-Folie, Delta-Abschnitt der Prozessnotiz |

**Eine Gruppe erklärt nur ihre eigene Zahl.** Stehen die Angaben mehrerer
Gruppen untereinander, prüft das Gate jede Zeile für sich: „Leitung: 2 von 2“
rechtfertigt in der nächsten Zeile kein „Team: 2 von 2“, wenn zum Team drei
Personen gehören. Steht in derselben Zeile oder auf derselben Folie eine Gruppe
anderer Größe näher bei der Zahl, meldet das Gate die unklare Zuordnung als
Warnung.

**„Delta“ im übrigen Text hebt die Prüfung nicht auf**, auch nicht in einem
Zitat, im Kartentext oder in der zweiten Titelzeile mit dem Kategoriennamen. Das
Skript liest den Titel aus dem Titelplatzhalter; ist er leer oder fehlt er, gilt
die oberste Form mit Text als Titel.

Die Delta-Ausnahme hängt **nicht** am Nenner. Eine Neucodierung nach Checkpoint
C1 ordnet alle Einheiten neu zu und ändert damit die Bewertungszahlen, ohne dass
N sich ändert; die alte Zählzeile trägt dann dasselbe N und trotzdem andere
Zahlen. Im Delta-Kontext wird jede Zählzeile als Warnung geführt, gleiches N
eingeschlossen. Die Plausibilitätsprüfung `max(a, b, c, d) ≤ X ≤ N` bleibt auch
dort blockierend: Eine in sich unmögliche Zahl ist kein alter Stand, sondern ein
Rechenfehler.

Ohne diese Ausnahmen widersprächen sich die mitgelieferten Werkzeuge: Die
Gruppentabellen von `aggregate.py --group-by perspektive` nennen zwangsläufig
Gruppengrößen, und eine regelkonforme Delta-Folie nennt zwangsläufig alte Zahlen.

Das Gate ist deshalb wirksam, weil **alle** Übersichtszahlen aus dem Sheet
`Aussagen` exakt reproduzierbar sind. Generieren statt Tippen ist keine
Vorsichtsmaßnahme, sondern die einzige Methode, die zuverlässig stimmt.

## 4. Zahl-Text-Kongruenz-Lint

Der Lint, den fast jeder Prozess vergisst. **Beim mechanischen Zahlenupdate wird
die Ziffer ersetzt und der Satz drumherum nicht mitgelesen.**

Beispielhafter Fehler: Freigegeben war „Nur wenige wollen selbst mitplanen:
**2** von 12, **beide** aus der Fertigung.“ Nach dem Update auf N = 14 steht dort
„**3** von 14, **beide** aus der Fertigung.“ Der Satz ist jetzt falsch, obwohl die
Zahl stimmt.

Der Lint prüft im Umfeld jeder geänderten Ziffer:

| Klasse | Marker |
|---|---|
| Zahlwörter | beide, alle drei, zu zweit, ein einziger, die eine, das Paar |
| Numerus | Singular gegen Plural am Verb und am Substantiv |
| Vollständigkeitsaussagen | „keine Gegenstimme“, „ausnahmslos alle“, „niemand“ |
| Exklusivität | „die einzige Gruppe“, „als einziger“, „nur eine Stimme“ |
| Anteilswörter | „nahezu alle“, „die große Mehrheit“ |

Bei jedem Treffer meldet der Lint die Fundstelle mit Kontext zur menschlichen
Entscheidung. Er formuliert nicht um.

Nach jedem Datenupdate laufen Zähl-Gate und Kongruenz-Lint gemeinsam.

## 5. Anonymisierungs-Lint

Anonymisierung ist ein prüfbarer Lauf über **alle** Artefakte, keine Haltung.
Er läuft über Arbeitsmappe, Ergebnisdokument, Prozessnotiz und jeden Anhang.

**Denylist, blockierend.** Aus dem Pseudonymschlüssel und den Stichprobeninfos
wird eine Liste realer Namen, Orte, Einheiten- und Projektbezeichnungen gebildet.
Ein Grep über alle Artefakte muss **null Treffer** liefern.

In der Arbeitsmappe umfasst der Abgleich **jede Zelle aller vier Sheets**, dazu
Zellkommentare samt Autor, Blattnamen, Kopf- und Fußzeilen, Textfelder, Links und
die Dokumenteigenschaften der Datei (Titel, Autor, zuletzt geändert von, Firma).
Ein Klarname in der Projektzeile des Info-Sheets, in einer Kategorienbezeichnung
oder in einer Codierregel geht mit der Mappe genauso an den Auftraggeber wie
einer in der Spalte `Äußerung`.

Im Ergebnisdokument liest das Skript neben dem Folientext auch, was auf der Folie
nicht zu sehen ist: Vortragsnotizen, Kommentare samt Autor, Alternativtexte,
Objektnamen, Links, Diagrammdaten mit eingebetteter Arbeitsmappe, SmartArt,
Folienmaster, Layouts und Dokumenteigenschaften. In eingebetteten Word-Dateien
liest es auch Text, den die Änderungsverfolgung als gelöscht führt. Über die Vortragsnotizen läuft
zusätzlich die Kandidatenliste. Die Fundstelle nennt Folie und Bereich, etwa
„Folie 3 (Notizen)“, oder den Dateiteil, etwa `ppt/commentAuthors.xml`.

**[A]** Text in Bildern, Bildschirmfotos und eingebetteten Dateien der alten
Formate `.doc`, `.xls` und `.ppt` liest das Skript nicht. Prüfe ihn selbst.

Die Denylist entsteht **in Schritt 1**, zusammen mit dem Pseudonymschlüssel, und
wird beiden Skripten als `--denylist` übergeben. Ohne sie entfällt der
blockierende Abgleich; `build_workbook.py` und `validate_deliverables.py` melden
das dann ausdrücklich als „Denylist-Gate nicht geprüft“, statt still zu passieren.

**Kandidatenliste, zur menschlichen Entscheidung.** Diese Muster sind nicht
automatisch falsch, aber jedes einzelne ist zu prüfen:

| Kandidat | Beispiel | Warum riskant | Empfohlener Umgang |
|---|---|---|---|
| Beschäftigten-, Umsatz- und Standortzahlen | „die 200 Kolleginnen und Kollegen [im anderen Werk]“ | eine Zahl identifiziert den Bereich | generalisieren: „die anderen Beschäftigten“ |
| einmalig besetzte Funktionen | „[die Leitung der Arbeitsvorbereitung] sagt, …“ | eindeutig zuordenbar | Zitat streichen oder Funktion tilgen |
| Handlungszuschreibung im Aktiv an eine identifizierbare Rolle | „dass [ein Mitglied der Geschäftsleitung] das gezeigt hat“ | benennt den Akteur | ins Passiv setzen: „dass das gezeigt wurde“ |
| Possessivpronomen | „meine Abteilung“, „bei uns im Bereich“ | verrät die Rolle der sprechenden Person | Artikel statt Possessivum: „die Abteilung“ |
| Ebenen-Deiktika | „auf unserer Ebene“ | verortet die Person in der Hierarchie | „auf der oberen Führungsebene“ |
| regionsgebundene Instrumente und Projektnamen | | Rückschluss auf die Einheit | generalisieren |
| Gruppenangabe bei kleiner Gruppe | Perspektivgruppe mit weniger als drei Personen | re-identifizierend | Gruppenangabe weglassen |

**Konventionen, einmal festlegen und im Dokument erklären:** eckige Klammern für
Hinzufügungen und Ersetzungen, Auslassungszeichen für Kürzungen im
Ergebnisdokument. Wiederkehrende Ersetzungen wörtlich identisch halten. Die
Ersetzungen fließen in die Arbeitsmappe zurück, die Kürzungen nicht.

**Macht die Anonymisierung ein Zitat unverständlich, wird es gestrichen, nicht
verstümmelt.**

**Retroaktive Bereinigung.** Wird bei einer Systemrevision eine Lücke entdeckt,
werden **alle** bereits codierten Einheiten nachbereinigt, nicht nur die neuen.

**Restrisiko benennen.** Bei kleinen, strukturell erkennbaren Gruppen bleibt ein
Re-Identifikationsrisiko auch ohne Namen. Das gehört als Limitation ins Dokument.

## 6. Konsistenz-Checks über alle Artefakte

Diese Prüfungen fangen die Fehlerklasse, die weder Zitat- noch Zahlenfehler im
engen Sinn ist, und die deshalb regelmäßig unentdeckt bleibt.

**[S]** heißt: `scripts/validate_deliverables.py` prüft den Punkt.
**[A]** heißt: Der Agent prüft ihn selbst; das Skript sieht ihn nicht.
Die Kennzeichnung ist wichtig, weil C3 als „Maschine meldet“ definiert ist. Ein
Punkt, den niemand ausdrücklich übernimmt, fällt sonst zwischen beide.

- [ ] **[S] Gesamtzahlen dokumentweit identisch.** Jede in irgendeinem Artefakt
      genannte Gesamt- oder Kategorienzahl wird gegen die Arbeitsmappe geprüft:
      Rahmenfolie, Trennfolien, Detailfolien, Sheets, Prozessnotiz. Ein alter
      Wert auf einer Trennfolie ist der typische Fund.
- [ ] **[S] Kategoriennamen zwischen Überblick und Detail wörtlich identisch.**
      Zwei Namen für dieselbe Kategorie im selben Dokument sind ein häufiger
      Rest von Umbenennungen.
- [ ] **[S] Umbenennungen sind überall vollzogen.** Ein Glossar mit allen
      verbindlichen Begriffen, früh fixiert, wird über alle Artefakte gelintet
      (`--glossar`). Eine Umbenennung nur im Ergebnisdokument lässt die
      Datenbasis inkonsistent.
- [ ] **[S] Jede Registry gegen die Primärquelle gegengeprüft**, insbesondere die
      Perspektivgruppen-Registry gegen den Pseudonymschlüssel (`--key`). Ohne
      Gegenprüfung driftet sie; bleibt `--key` weg oder fehlt dort die Spalte
      `Perspektivgruppe`, meldet das Protokoll „Registry-Gegenprüfung nicht
      durchgeführt“.
- [ ] **[A] Folientitel und Folieninhalt decken dieselben Kategoriennummern ab.**
      Trägt die Folie ihre Kategorien-IDs als Metadatum, wäre das maschinell
      prüfbar; das Skript prüft es derzeit nicht.
- [ ] **[S] Beide Instanzen der Kategorienüberblicksfolie zeichengleich.**
- [ ] **[A] Version und Stand konsistent** zwischen Dateiname, Sheet `Info` und
      Titelfolie. Dateiname gegen `Info` prüft `build_workbook.py`; die Titelfolie
      liest der Agent.
- [ ] **[S] Keine abgebrochenen Sätze, keine unfertigen Karten.** Eine Karte, die
      mit einem Doppelpunkt endet und die angekündigte Aufzählung nicht bringt,
      ist ein Fund. **[A]** bleibt der optisch abgeschnittene Text, den erst der
      Blick auf die Folie zeigt.
- [ ] **[S] Typografie:** Anführungszeichen paarig, keine doppelten öffnenden
      Anführungszeichen, keine doppelten Leerzeichen, keine Gedankenstriche,
      Binnenzitate in `‚…‘`, Guillemets als Befund. **[A]** bleibt: kein Zitat
      ohne Anführungszeichen im Zitatblock.
- [ ] **[A] Rückfluss vollzogen:** Jede Änderung am Ergebnisdokument, die den
      **Wortlaut** einer Äußerung betrifft, steht in der Arbeitsmappe. Kürzungen
      mit `…` gehören ausdrücklich nicht dazu. Das Skript weist die betroffenen
      Zitate als `SMOOTHING_OK` mit der jeweiligen Konsequenz aus; ob der
      Rückfluss vollzogen wurde, entscheidet der nächste Lauf.

## 7. Wortlaut-Sperre nach Freigabe

**Nach der ersten Freigabe durch den Auftraggeber oder die verantwortlichen
Berater ändert ein Datenupdate ausschließlich:**

- Zahlen,
- Tippfehler,
- nachweislich falsche Tatsachenaussagen.

**Neue Erkenntnisse aus neuem Material kommen als separate, ausgewiesene
Ergänzung, nie als Umformulierung.** Freigegebene Prosa neu zu schreiben, weil
die Datenbasis gewachsen ist, ist der teuerste vermeidbare Fehler des gesamten
Verfahrens: Die Neuformulierung schleppt regelmäßig neue, sachlich riskantere
Behauptungen ein, die nie jemand freigegeben hat, und die ganze Runde muss
zurückgerollt werden.

**Praktische Umsetzung:**

1. Freigegebene Textstände als Referenzdatei ablegen.
2. Bei jedem neuen Stand einen Diff gegen die Referenz mitliefern
   (`validate_deliverables.py --baseline`).
3. Jede Prosaänderung einzeln begründen. Änderungen ohne Begründung sind Fehler,
   nicht Verbesserungen.

## 8. Die drei Checkpoints

| | Wann | Wer | Inhalt |
|---|---|---|---|
| **C1** | nach der Wahl der Berichtsgliederung | **Mensch entscheidet** | Freigabe der Berichtsgliederung. Der Skill legt höchstens drei Varianten vor, jeweils mit Personenabdeckung je Kategorie. Das ist eine Beratungsentscheidung und wird nicht automatisiert. Danach werden alle Einheiten neu codiert, mit dokumentiertem Mapping. |
| **C2** | nach dem ersten vollständigen Ergebnisdokument | **Mensch redigiert** | Redline durch die verantwortlichen Berater. Der Skill liefert das Dokument mit Änderungsmarkierung oder in diff-fähiger Form aus, damit die Redline nachvollziehbar bleibt. |
| **C3** | nach **jeder** Redline | **Maschine meldet** | Nachlese: Typografie, Anführungszeichen-Paarung, abgebrochene Sätze, doppelte Leerzeichen, Zahl-Text-Kongruenz, neue Anonymisierungslücken, neue Zitatabweichungen. Die Nachlese **formuliert nichts um**. |

**Diff-fähige Form einer `.pptx`** ist ein Folientext-Export als Markdown: je
Folie eine Überschrift `## Folie <Nummer>`, darunter die Absätze in
Folienreihenfolge. Diese Datei wird neben der `.pptx` ausgeliefert, dient der
Redline als Vergleichsgrundlage und wird beim nächsten Stand als `--baseline`
wiederverwendet. Die Wortlaut-Sperre vergleicht Absatz gegen Absatz und meldet
beide Richtungen: geänderte und **entfernte** Absätze. Ein neuer Zeilenumbruch
in einem unveränderten Absatz ist keine Änderung.

C3 ist unverzichtbar, weil menschliche Eingriffsrunden eigene Defekte erzeugen,
die danach niemand mehr liest: doppelte öffnende Anführungszeichen, ein Zitat
ohne Anführungszeichen mitten im Block, ein Satz, der mitten im Wort abbricht,
ein neu eingeschleppter Tippfehler.

Nach C3 wird eine **Kennzahlentabelle als Prüfprotokoll** neben dem Dokument
ausgeliefert: Was wurde geprüft, mit welchem Ergebnis, welche Warnungen bleiben
offen.

## 9. Skript

`scripts/validate_deliverables.py` führt die mit **[S]** gekennzeichneten Gates
dieses Dokuments artefaktübergreifend aus. Die mit **[A]** gekennzeichneten
Punkte bleiben beim Agenten; das Skript ersetzt sie nicht. Die workbook-internen
Struktur- und Feldprüfungen laufen in `build_workbook.py` und sind in
`excel-output.md` beschrieben.

### Die beiden Modi

Das Skript kennt zwei Aufrufformen. Die Begriffe stehen so im Prüfprotokoll, in
`--help` und hier:

| Modus | Aufruf | Was läuft |
|---|---|---|
| **Modus A** | nur `--workbook` | die Arbeitsmappe gegen sich selbst: Sheetfolge, Kopfzeilen samt Bezugsgröße in `Auszählung!C1`, Wertebereiche, Dubletten, die aus dem Sheet `Aussagen` neu berechnete Auszählung gegen die geschriebene, Umfang und Pflichtzeilen des Info-Sheets, Registry. Mit `--denylist` zusätzlich der Denylist-Abgleich über die ganze Mappe, mit `--key` die Registry-Gegenprüfung. |
| **Modus B** | `--workbook` plus `--deck` oder `--report` | zusätzlich jede Zahl und jedes Zitat der Endartefakte gegen die Arbeitsmappe. Erst hier greifen Zitat-Gate, Kongruenz-Lint, der Dokumentteil des Zähl-Gates und der Dokumentteil des Konsistenz-Gates. |

**Modus A ist eine Mappenprüfung, keine Vollprüfung.** Ohne Endartefakt haben
die artefaktgebundenen Gates kein Prüfobjekt und liefern zwangsläufig null
Befunde; ein grüner Lauf in Modus A sagt nichts über das Ergebnisdokument. Das
Protokoll führt deshalb am Ende jedes Laufs einen Abschnitt **Nicht geprüft**,
der die ausgefallenen Gates und den fehlenden Eingabeparameter benennt, etwa
„Zitat-Gate: nicht anwendbar ohne --deck oder --report“. Dieselbe Liste steht als
`nicht_geprueft` im JSON-Prüfprotokoll. Der Grundsatz aus Abschnitt 1 gilt auch
für das Protokoll selbst: Ein grün protokolliertes Gate, das nichts geprüft hat,
ist gefährlicher als gar keines.

```bash
python3 scripts/validate_deliverables.py \
  --workbook  "Codierung_P01-P14_260315_v3.xlsx" \
  [--deck     "Auswertung_v4.pptx"] \
  [--report   "Zwischenstand_260315.md"] \
  [--denylist VERTRAULICH_klarnamen.txt] \
  [--key      VERTRAULICH_Pseudonym_Schluessel_260315.md] \
  [--glossar  glossar.json] \
  [--zitatregistry zitatregistry.json] \
  [--baseline "Auswertung_v3_freigegeben.pptx"] \
  [--gate zitat|zaehl|kongruenz|anonym|konsistenz|wortlaut|alle] \
  [--json     pruefprotokoll.json]
```

| Option | Wirkung |
|---|---|
| `--workbook` | Pflicht; die Arbeitsmappe ist die Referenz für alle Vergleiche |
| `--deck`, `--report` | zu prüfende Endartefakte; für `zitat`, `kongruenz` und `wortlaut` ist mindestens eines Pflicht |
| `--denylist` | Klarnamen, Orte, Einheiten; ein Treffer ist blockierend |
| `--key` | Pseudonymschlüssel für Registry-Gegenprüfung und Quellenart-Regel; Format siehe `codierung.md` Abschnitt 2 |
| `--glossar` | verbindliche Begriffe und Kategoriennamen für den Umbenennungs-Lint |
| `--zitatregistry` | beim Bauen notierte Quellzeile je Zitat; prüft den Fuzzy-Match gegen die deklarierte Zeile |
| `--baseline` | freigegebener Stand; aktiviert die Wortlaut-Sperre und meldet jede Prosaänderung außerhalb von Zahlen und Tippfehlern, auch entfernte Absätze |
| `--gate` | einzelnes Gate statt aller, Default `alle` |
| `--json` | maschinenlesbares Prüfprotokoll zusätzlich zum stdout-Bericht |

Ausgabe: je Gate eine Tabelle mit Fundstelle, Status und Ähnlichkeitswert, dazu
die Kennzahlentabelle als Prüfprotokoll. Exit-Code ungleich null, sobald ein
blockierender Verstoß vorliegt (`NOT_FOUND`, `DRIFT`, Zitat-Splicing,
Anführungszeichen ohne zugehöriges Zitat,
Denylist-Treffer, Zahlenabweichung, Zählzeile außerhalb `max(a,b,c,d) ≤ X ≤ N`,
Registry gegen Pseudonymschlüssel). Kandidatenlisten des Anonymisierungs-Lints
und Kongruenz-Treffer sind Warnungen zur menschlichen Entscheidung, kein Abbruch.

**Exit-Code 2 bei Bedienfehlern.** Dazu zählt ausdrücklich ein artefaktgebundenes
Gate ohne Artefakt: `--gate zitat`, `kongruenz` oder `wortlaut` ohne `--deck` und
`--report`, sowie `--gate wortlaut` ohne `--baseline`. Ein grün protokolliertes
Gate, das nichts geprüft hat, ist gefährlicher als gar keines.
