#!/usr/bin/env python3
"""Prüft die Endartefakte der Auswertung gegen die Arbeitsmappe.

Modus A  nur --workbook: die Arbeitsmappe gegen sich selbst, Auszählung wird
         aus dem Sheet Aussagen neu berechnet und gegen die geschriebenen
         Werte diffiert. Die artefaktgebundenen Gates laufen nicht und werden
         im Protokoll ausdrücklich als nicht geprüft ausgewiesen.
Modus B  --workbook plus --deck oder --report: jede Zahl und jedes Zitat des
         Ergebnisdokuments gegen die Arbeitsmappe.

Die Begriffe sind in references/gates.md Abschnitt 9 und in --help definiert.
Vollständige Gate-Beschreibung: references/gates.md.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _kern as K  # noqa: E402


HILFE = """
Grundsatz: Prüfen heißt neu berechnen. Ein Gate, das eine Zahl mit sich selbst
vergleicht, prüft nichts. Alle Sollwerte entstehen aus dem Sheet Aussagen.

DIE BEIDEN MODI
  Modus A  nur --workbook. Geprüft wird allein die Arbeitsmappe: Sheetfolge,
           Kopfzeilen samt Bezugsgröße, Wertebereiche, Dubletten, die aus dem
           Sheet Aussagen neu berechnete Auszählung gegen die geschriebene,
           Umfang und Pflichtzeilen des Info-Sheets und die Registry. Mit
           --denylist kommt der Denylist-Abgleich über die ganze Arbeitsmappe
           dazu, mit --key die Registry-Gegenprüfung.
           Modus A ist eine Mappenprüfung, keine Vollprüfung: Zitat-,
           Kongruenz- und Wortlaut-Gate haben ohne Endartefakt nichts zu
           prüfen. Das Protokoll führt sie deshalb ausdrücklich als nicht
           geprüft auf.
  Modus B  --workbook plus --deck oder --report. Zusätzlich läuft jede Zahl
           und jedes Zitat des Ergebnisdokuments gegen die Arbeitsmappe. Erst
           hier greifen die artefaktgebundenen Gates.

GATES
  zaehl       Zählzeilen „X von N Personen (a +, b -, c o, d >)“ gegen die
              distinkten Personen je Kategorie und Bewertung; es gilt die
              Unterkategorie, deren Nummer vor der Zählzeile steht; Prüfregel
              max(a, b, c, d) <= X <= N; Unterthemen <= Personenzahl ihrer
              Kategorie; Gesamtzahl der Äußerungen dokumentweit gleich der
              Zeilenzahl im Sheet Aussagen; eine Äußerungszahl neben einer
              Kategorie gleich der Zeilenzahl dieser Kategorie;
              keine Prozentangaben der Auswertung
  zitat       jedes Zitat gegen den *-Pool der Arbeitsmappe, Status
              VERIFIED / SMOOTHING_OK / DRIFT / NOT_FOUND, dazu Herkunft aus
              dem *-Pool, Übereinstimmung des Markers mit der Bewertung,
              Zitat-Splicing, Zitierfähigkeit der Quellenart
  kongruenz   Zahl-Text-Kongruenz: Zahlwörter, Vollständigkeits- und
              Exklusivitätsaussagen im Umfeld einer Zahl
  anonym      Denylist blockierend, Kandidatenliste als Warnung
  konsistenz  Kategoriennamen zwischen Überblick und Detail, beide Instanzen
              der Überblicksfolie, abgebrochene Sätze, Typografie
  wortlaut    Wortlaut-Sperre gegen den freigegebenen Stand (--baseline)
  alle        alle Gates (Default)

ZITATSTATUS
  VERIFIED      zeichengleich in einer *-markierten Zeile gefunden
  SMOOTHING_OK  Abweichung ohne Substitution. Zwei Fälle mit verschiedener
                Folge: eine mit … markierte Kürzung (auch am Anfang oder
                Ende) oder eine reine Tilgung
                bleibt im Ergebnisdokument, die Arbeitsmappe behält die
                vollständige Äußerung; eine Wortlautredaktion (eckige Klammer,
                Übersetzung, Anonymisierung) fließt in die Mappe zurück
  DRIFT         ein inhaltstragendes Wort steht im Zitat, das in der
                Ursprungszeile fehlt (ein Begriff wurde substituiert), Wörter
                sind umgestellt oder ergänzt oder eine Verneinung fehlt ohne …
  NOT_FOUND     keine Ursprungszeile zuordenbar

ANFÜHRUNGSZEICHEN
  Erkannt werden „…“ mit Klammertiefe (ein Binnenzitat zerreißt das äußere
  Zitat nicht), die Mischform „…" mit gerader Schließung, Guillemets »…« und
  ‹…› sowie durchgängig gerade Anführungszeichen, auch wenn mehrere Formen in
  einem Absatz stehen. Hausnorm sind „…“ mit Binnenzitaten in ‚…‘; die drei
  anderen Formen werden geprüft und zusätzlich als Typografiebefund gemeldet.
  Keine Variante bleibt unsichtbar: Ein Zitat, das das Gate nicht sieht, wäre
  ein grün protokolliertes Gate ohne Prüfung. Die Länge des Zitats spielt keine
  Rolle. Ein typografisches Anführungszeichen ohne Gegenstück ist blockierend,
  ebenso ein gerades, das ein Zitat eröffnet und nicht schließt. Zollzeichen
  hinter einer Ziffer sind keine Anführungszeichen.

ZEILENUMBRÜCHE IM BERICHT
  In einer Markdown-Datei gehören aufeinanderfolgende Zeilen zu einem Absatz,
  bis eine Leerzeile, eine Überschrift, ein Listenpunkt, eine Tabellenzeile
  oder ein Zitat mit eigenem Marker folgt. Zitate und Zahlen werden über den
  Zeilenumbruch hinweg geprüft. Der Ort lautet dann „Zeile 12 bis 14“.

DENYLIST
  Textdatei, ein Begriff je Zeile, Zeilen mit # sind Kommentare. Klarnamen,
  Ortsnamen, Einheiten- und Projektbezeichnungen. Ein Treffer ist blockierend.
  Geprüft werden der Bericht, das ganze Ergebnisdokument und die ganze
  Arbeitsmappe. Dazu gehört, was nicht sofort zu sehen ist: Vortragsnotizen,
  Kommentare und ihre Autoren, Alternativtexte, Links, Diagrammdaten,
  Folienmaster, Kopf- und Fußzeilen, Blattnamen und Dokumenteigenschaften.
  Text in Bildern liest das Skript nicht.
  Ohne --denylist meldet das Protokoll „Denylist-Gate nicht geprüft“.

PSEUDONYMSCHLÜSSEL (--key)
  Entweder die JSON-Codiertabelle (Felder personen[].quellenart und
  personen[].perspektivgruppe) oder eine Markdown-Datei mit einer Tabelle,
  deren Kopfzeile die Spalten Kennung, Perspektivgruppe und Quellenart
  benennt (normiertes Format: references/codierung.md Abschnitt 2). Aus ihr
  stammen die Registry-Gegenprüfung und die Zitierfähigkeitsregel: bei
  Mitschrift, Gedächtnisprotokoll und Diktat ist wörtliches Zitieren
  unzulässig. Fehlt --key oder die Spalte Perspektivgruppe, meldet das
  Protokoll „Registry-Gegenprüfung nicht durchgeführt“. Fehlt die Quellenart
  einer zitierten Person, meldet es „Zitierfähigkeit nicht geprüft“.

GLOSSAR (--glossar)
  JSON: {"kategorien": {"1.1": "verbindlicher Name"},
         "verboten": {"alter Begriff": "neuer Begriff"}}

ZITAT-REGISTRY (--zitatregistry)
  JSON: {"zitate": [{"text": "<Zitat wie im Dokument>",
                     "quelle": "Aussagen!12"}]}
  Beim Bauen des Ergebnisdokuments je Zitat notiert. Mit ihr prüft das Gate
  nicht nur, ob ein Zitat irgendwo in der Mappe steht, sondern ob der
  Fuzzy-Match auf dieselbe Zeile zeigt wie die beim Bauen notierte.

BEISPIELE
  python3 validate_deliverables.py --workbook "Codierung_P01-P14_260315_v3.xlsx"

  python3 validate_deliverables.py \\
      --workbook "Codierung_P01-P14_260315_v3.xlsx" \\
      --deck "Auswertung_v4.pptx" \\
      --denylist VERTRAULICH_klarnamen.txt \\
      --key codierung.json --json pruefprotokoll.json

  python3 validate_deliverables.py --workbook mappe.xlsx --deck neu.pptx \\
      --baseline freigegeben.pptx --gate wortlaut

  python3 validate_deliverables.py --workbook mappe.xlsx --deck deck.pptx \\
      --zitatregistry zitatregistry.json --gate zitat

AUSGABE
  Markdown auf stdout, optional ein JSON-Prüfprotokoll. Exit-Code 1, sobald
  ein blockierender Verstoß vorliegt (NOT_FOUND, DRIFT, Zitat außerhalb des
  *-Pools, falscher Marker, Zitat-Splicing, Anführungszeichen ohne
  zugehöriges Zitat, Denylist-Treffer, Zahlenabweichung,
  Zählzeile außerhalb max(a, b, c, d) <= X <= N, Registry gegen
  Pseudonymschlüssel). Kandidatenlisten und Kongruenztreffer sind Warnungen und
  brechen nicht ab. Exit-Code 2 bei Bedien- oder Dateifehlern; dazu zählt ein
  artefaktgebundenes Gate (zitat, kongruenz, wortlaut) ohne --deck oder
  --report sowie --gate wortlaut ohne --baseline.

ZULÄSSIGE ABWEICHUNGEN VON DER BEZUGSGRÖSSE
  Das Zähl-Gate erwartet dokumentweit dieselbe Bezugsgröße N. Zwei Ausnahmen
  sind deklariert und werden als Warnung statt als Fehler geführt: eine
  Bezugsgröße, die der Größe einer im Umfeld genannten Perspektivgruppe
  entspricht („3 von 3“ unter der Überschrift der Gruppe), und Zahlen eines
  früheren Standes in einem Delta-Kontext, erkennbar am Wort „Delta“ in der
  ersten Zeile des Folientitels oder in der Abschnittsüberschrift. Das Wort im
  übrigen Text hebt die Prüfung nicht auf.

ZAHLEN IN ZITATEN
  Zähl-Gate und Kongruenz-Lint lassen den Text wörtlicher Zitate aus (ab 10
  Zeichen; diese Zitate prüft das Zitat-Gate). „3 von 5 Kolleginnen“ im Zitat
  ist keine Bezugsgröße der Auswertung, und ein Gruppenname im Zitat
  rechtfertigt keine abweichende Bezugsgröße.
"""

GATES = ("zaehl", "zitat", "kongruenz", "anonym", "konsistenz", "wortlaut", "alle")

RE_ZAEHLZEILE = re.compile(
    r"(\d+)\s+von\s+(\d+)\s*(Personen)?\s*\(\s*(\d+)\s*\+\s*,\s*(\d+)\s*-\s*,"
    r"\s*(\d+)\s*o\s*,\s*(\d+)\s*>\s*\)")
RE_VON = re.compile(r"(\d+)\s+von\s+(\d+)")
RE_SATZENDE = re.compile(r"[.!?](?:\s+|$)")
RE_KATNUMMER = re.compile(r"\b\d+\.\d{1,2}\b")
# Zeile, die mit der Nummer einer Unterkategorie beginnt, auch hinter
# Aufzählungszeichen, Tabellenstrich oder Überschriftenmarke.
RE_KATZEILE = re.compile(r"^[\W_]*(?:(?:Unter)?kategorie\s+)?(\d+\.\d{1,2})\b(?!\.\d)",
                         re.IGNORECASE)
RE_ZITAT_GUILLEMET = re.compile(r"»([^»«]+)«|‹([^‹›]+)›")
# Ein gerades Zeichen direkt hinter einem Wort oder Satzzeichen schließt ein
# Zitat oder steht für Zoll, wenn ein Leer- oder Satzzeichen folgt. Es eröffnet
# dann keines.
RE_ZITAT_GERADE = re.compile(
    r"(?:(?<![\w.,;!?)\]])\"|\"(?![\s.,;:!?)\]]|$))([^\"]{10,})\"")
RE_DELTA = re.compile(r"\bdelta\b", re.IGNORECASE)
# Punkte gelten nur als Tausendertrennung. Die Gliederungsnummer in
# „3. Aussagen im Überblick“ oder „1.1 Aussagen zum Stand“ ist keine Anzahl.
ZAHL = r"\d{1,3}(?:\.\d{3})+|\d+"
# Bewertung als Beiwort: „negative“, „positive und neutrale“, „negativ bewertete“.
# Nur Kleinschreibung zählt, „3 Negative Äußerungen“ ist eine Überschrift.
BEIWORT = r"(?:positiv|negativ|kritisch|neutral)(?:e[mnrs]?)?"
BEWERTUNG_DAVOR = (
    rf"(?-i:(?:(?:codierten?|als)\s+)*{BEIWORT}"
    r"(?:(?:\s*[,/]\s*|\s+(?:und|oder|sowie|bis|als)\s+|\s+)"
    rf"(?:{BEIWORT}|(?:codiert|bewertet|eingestuft)en?)(?=[\s,/]))*)")
# Die 3 in „3 negative, 2 neutrale und 1 positive Äußerung“ zählt ebenfalls.
RE_EINHEITEN = re.compile(
    rf"(?<![\d.])({ZAHL})(?:\s*(?:codierten?\s+)?(?:Äußerungen|Aussagen|Codiereinheiten)"
    rf"|\s+{BEWERTUNG_DAVOR}(?:\s+(?:Äußerung(?:en)?|Aussagen?|Codiereinheit(?:en)?)\b"
    rf"|(?=(?:(?:\s*,|\s+(?:und|sowie|oder))\s+(?:{ZAHL})\s+{BEWERTUNG_DAVOR})+"
    r"\s+(?:Äußerung|Aussage|Codiereinheit))))", re.IGNORECASE)
RE_EINHEITENWORT = re.compile("Äußerung|Aussage|Codiereinheit", re.IGNORECASE)
RE_ZAHLENAUFZAEHLUNG = re.compile(r"\s*,\s*|\s+(?:und|sowie|oder)\s+", re.IGNORECASE)
# „9 weitere Äußerungen“ und „9 der Äußerungen“: Anzahl, die das Gate nicht
# vergleicht. „6 nennen Äußerungen“ und „2026 keine Äußerungen“ sind keine.
RE_NICHT_VERGLICHEN = re.compile(
    rf"(?<![\w.])(?:{ZAHL})\s+(?-i:"
    r"(?:der|aller|von\s+(?:den|allen))\s+(?:[a-zäöüß]+en\s+){0,3}"
    r"|(?:(?!(?:ohne|k?eine|ihre|seine|unsere|diese|jene|alle|viele|einige|mehrere"
    r"|manche|welche|solche|beide)\s)(?:[a-zäöüß]+(?:e|sch|iv|ig|lich|al)|nicht|eher"
    r"|besonders|sehr|direkt|überwiegend)\s+){1,4}"
    r")(?:Äußerungen|Aussagen|Codiereinheiten)\b", re.IGNORECASE)
# „9 von “, „9 von den “ oder „9 der “ direkt vor einer Äußerungszahl
RE_ANTEIL = re.compile(
    rf"(?<![\w.])({ZAHL})\s+(?:von|aus|der)\s+"
    r"(?:(?:den|insgesamt|allen)\s+)*$", re.IGNORECASE)
# Wort direkt vor der Zahl, das sie als Gesamtzahl kennzeichnen kann:
# „ein Drittel der 32“, „von den 32“, „die 32“
RE_VOR_GESAMTZAHL = re.compile(
    r"\b(?:(?P<genitiv>der|aller|sämtlicher)|(?P<artikel>die|alle|sämtliche)"
    r"|von|aus|den|allen|sämtlichen)\s+(?P<insgesamt>insgesamt\s+)?$", re.IGNORECASE)
# „besteht aus 32 Äußerungen“ und „eine Anzahl von 32 Äußerungen“ nennen keinen Anteil.
RE_ANZAHL_VON = re.compile(
    r"\b(?:besteh\w+|(?:An)?zahl|Summe|Umfang|Menge)\s+(?:von|aus)\s+"
    r"(?:(?:den|insgesamt)\s+)*$", re.IGNORECASE)
# „3 von 4 Unterkategorien“: Angabe, die weder Personen noch alle Äußerungen
# einer Kategorie zählt. Ein Verb darf nicht dazwischenstehen: „3 von 6 nennen
# Themen“ zählt Personen.
RE_ANDERE_EINHEIT = re.compile(
    r"[^\S\n]+(?:zitierfähig\w*[^\S\n]+"
    r"(?:Äußerungen|Aussagen|Codiereinheiten)|Einheiten|Kernaussagen|Zitaten?"
    r"|(?:Unter|Haupt|Ober)?kategorien|(?:Unter)?themen|(?:Leit)?fragen|Folien"
    r"|Handlungsfeldern?|Empfehlungen)\b", re.IGNORECASE)
KATEGORIEWORT = r"(?:(?:Unter|Haupt|Ober)?kategorien?\s+)?"
# Wort, das eine Zahl auf jede genannte Kategorie einzeln bezieht: „je 9“,
# „jeweils“, „pro Kategorie“, „jede der Kategorien“, „sowohl in 1.1 als auch“.
# „pro Welle“, „je Person“ und „jede befragte Person“ teilen anders auf. Im
# geprüften Text steht „¤“ für die Zahl und „§“ für eine Kategorie.
RE_JE_KATEGORIE = re.compile(
    r"\b(?:(?i:je)(?!\s+nach\b)(?:\s+[a-zäöüß.]+){0,2}\s+¤"
    r"|(?i:jeweils)\b(?!\s+(?:\d|[A-ZÄÖÜ]))"
    r"|(?i:je|pro)\s+(?:[a-zäöüß]+\s+)?(?i:(?:unter|haupt|ober)?kategorie)"
    r"|(?i:jede[rns]?)\b(?!(?:\s+(?:der|dieser|von|zwei|drei|vier|fünf"
    r"|[a-zäöüß]+e[mnrs]?))*\s+(?!(?:Unter|Haupt|Ober)?[Kk]ategorie)[A-ZÄÖÜ])"
    rf"|(?i:sowohl(?:\s+(?:auf|in|bei|unter|zu|für|aus))?"
    rf"(?:\s+(?:die|der|den))?\s+{KATEGORIEWORT}§))")
# Bewertungen im Klartext mit ihrem Zeichen in der Arbeitsmappe
BEWERTUNGSWORT = {"+": "positiv", "-": "negativ|kritisch", "o": "neutral",
                  ">": "(?:Veränderungs)?w[uü]nsch"}
RE_BEWERTUNGSWORT = re.compile(
    r"\b(?:" + "|".join(f"({wort})" for wort in BEWERTUNGSWORT.values())
    + r")(?:e[mnrs]?)?\b", re.IGNORECASE)
RE_VERNEINUNG = re.compile(r"\b(?:nicht|kein\w*|weder|ohne)\b", re.IGNORECASE)
# Komma in „nicht negativ, sondern neutral“ und „nicht negativ, aber auch nicht
# positiv“: Beide Hälften gehören zur selben Zahl.
RE_GEGENSATZ = re.compile(
    r",(?=\s*(?:sondern|aber|jedoch|nicht)(?:\s+(?:auch|eher|nur|nicht))*\s+"
    + RE_BEWERTUNGSWORT.pattern + r"(?:\s+(?:bewertet|codiert|eingestuft))?"
    r"\s*(?:[.,;:!?)|\n–—-]|$|(?:und|sowie|aber|während)\b))", re.IGNORECASE)
# „in der Arbeitsmappe“, „über alle Kategorien“: Angabe zu allen Äußerungen
RE_ARBEITSMAPPE = re.compile(
    r"\b(?:in\s+(?:der|dieser)\s+(?:(?:gesamten|ganzen)\s+)?(?:Arbeitsm|M)appe"
    r"|im\s+(?:(?:gesamten|ganzen)\s+)?(?:Material|Datensatz|Korpus"
    r"|(?:Sheet|Blatt|Tabellenblatt)\s+[„»\"]?Aussagen)"
    r"|(?:in|über)\s+alle[n]?\s+(?:(?:Unter|Haupt|Ober)?kategorien|Interviews"
    r"|Gesprächen?|Personen))\b", re.IGNORECASE)
RE_BEWERTUNGSKOMMA = re.compile(
    rf"{RE_BEWERTUNGSWORT.pattern}\s*,(?=\s*{RE_BEWERTUNGSWORT.pattern}"
    r"\s*(?:,|und\b|oder\b|sowie\b))", re.IGNORECASE)
# Wörter, die „In 1.1 sind 3 von 9 Äußerungen negativ“ nicht weiter einschränken.
# Jedes andere Wort kann es: „nur in der Frühschicht“, „mehr als 3 von 9“.
OHNE_EINSCHRAENKUNG = frozenset(
    "in bei unter zu auf mit die der den von ist sind war waren wurde wurden gilt "
    "gelten als es gibt gab stehen steht liegen liegt finden findet sich entfallen "
    "entfällt umfassen umfasst zählen zählt haben hat einem "
    "enthält enthalten ein eine einen und oder sowie bis je jeweils insgesamt damit "
    "dabei zudem außerdem aber auch noch sondern jedoch dagegen hingegen bewertet "
    "codiert kategorie kategorien unterkategorie unterkategorien hauptkategorie "
    "hauptkategorien".split())
RE_JE_AM_ENDE = re.compile(r"\b(?:je|jeweils)\s+$", re.IGNORECASE)
# „9 Äußerungen entfallen auf 1.1 und auf 1.2 entfallen 7“: Text zwischen einer
# Kategorie und der nächsten Zahl, zu der sie gehört
RE_VOR_ZAHL = re.compile(
    r"\s*(?::|mit|(?:sind|[a-zäöüß]+(?:en|t))(?:\s+(?:es|sich))?)?"
    r"\s*(?:(?:je|jeweils)\s+)?")
RE_ZUSAMMEN = re.compile(r"\b(?:zusammen|gemeinsam|beide)\b", re.IGNORECASE)
# „9 Äußerungen auf 1.1“: Text zwischen der Zahl und der Kategorie dahinter
RE_DIREKT_DAHINTER = re.compile(
    r"\s*(?:(?:stehen|liegen|finden\s+sich|entfallen)\s+)?"
    rf"(?:auf|in|bei|unter|zu|für)\s+(?:(?:die|der|den)\s+)?{KATEGORIEWORT}",
    re.IGNORECASE)
# „Alle 32 Äußerungen liegen in 1.1“, nicht „… betreffen vor allem 1.1“
RE_ZUORDNUNG = re.compile(
    r"\s*(?:liegen|stehen|sind|wurden|fallen|entfallen|gehören|betreffen|stammen"
    r"|kommen|finden\s+sich|verteilen\s+sich)(?:\s+(?:alle|ausschließlich|nur|allein))?"
    rf"(?:\s+(?:auf|in|unter|zu|aus))?\s+(?:(?:die|der|den)\s+)?{KATEGORIEWORT}",
    re.IGNORECASE)
RE_AUFZAEHLUNG = re.compile(
    r"\s*(?:\([^()\n]*\)\s*)?"
    r"(?:[,/&+]|,?\s*(?:und(?:\s+auch)?|sowie|oder|plus|(?:als|wie)\s+auch)"
    r"(?:\s+(?:auf|in|bei|unter|zu|für|aus|von))?(?:\s+(?:die|der|den|dem))?)"
    rf"\s*{KATEGORIEWORT}", re.IGNORECASE)
# „1.1 und 1.2, die … gehören, umfassen“: Einschub hinter einer Kategorie
RE_RELATIVSATZ = re.compile(
    r"\s*,\s*(?:(?:in|bei|zu|unter)\s+)?(?:die|der|denen|deren|welche[rn]?)\b[^,;]*,",
    re.IGNORECASE)
# „Insgesamt wurden 32 Äußerungen erhoben und 1.1 war besonders häufig“: Die
# Kategorie steht in einem eigenen Teilsatz. Ein Verb im Singular gehört nie zu
# „32 Äußerungen“, ein Verb direkt hinter der Kategorie nur am Satzende.
RE_TEILSATZGRENZE = re.compile(
    r"[,;:(|\n]|\s[–—-]\s|\b(?:und|sowie|aber|doch|denn)\b", re.IGNORECASE)
RE_VERB_SINGULAR = re.compile(
    r"\b(?:ist|war|wird|wurde|hat|hatte|liegt|lag|steht|stand|kommt|kam|bleibt|blieb"
    r"|umfasst|enthält|bildet|zeigt|folgt|führt|dominiert|überwiegt|sticht)\b")
RE_VERB_NACH_KATEGORIE = re.compile(
    r"(?!\w*ge\w+t\b|(?:nicht|meist|selbst|fast|oft|erst|mit|seit|zuletzt|insgesamt)\b)"
    r"(?:[a-zäöüß]{2,}t\b|(?:sind|waren|[a-zäöüß]{2,}en)\s+\S)")
RE_THEMA = re.compile(
    r"\s*(?:(?:auf|in|bei|unter|zu|für|mit)\s+)?(?:(?:die|der|den)\s+)?"
    rf"{KATEGORIEWORT}", re.IGNORECASE)
# „… und insgesamt liegen 32 Äußerungen vor“: Aussage über alle Äußerungen
RE_GESAMTAUSSAGE = re.compile(
    r"\s*(?:(?:es|insgesamt|erhoben|erfasst|codiert|ausgewertet|gezählt)\s+)+"
    r"(?:wurden|gibt|gab|liegen|lagen|sind|waren|haben)\b", re.IGNORECASE)
RE_BEREICH = re.compile(rf"\s*(?:bis|–|-)\s*{KATEGORIEWORT}", re.IGNORECASE)
# „Hauptkategorien 1 und 2“; in „Kategorie 1 und 5 Personen“ zählt die 5 Personen.
HAUPTNUMMER = r"\d+\b(?![.,]\d)(?!\s+(?:von\s+\d|\w*" \
    r"(?:person|äußerung|aussage|einheit|interview|zitat|prozent)))"
RE_HAUPTKATEGORIE = re.compile(
    rf"\b(?:Haupt|Ober)?kategorien?\s+({HAUPTNUMMER}"
    rf"(?:\s*(?:,|und|sowie|oder|bis|–|-|/|&)\s*{HAUPTNUMMER})*)", re.IGNORECASE)
# Unterkategorie im Text, nicht der Anfang eines Datums wie „1.1.2026“
RE_UNTERKATEGORIE = re.compile(r"(?<!\d\.)\b\d+\.\d{1,2}\b(?!\.\d)")
# „1. Name“ oder „| 1 | Name“ am Zeilenanfang; der Name entscheidet
RE_ZEILENNUMMER = re.compile(r"^[^\w\n]*(\d+)(?=\.?[\s|])", re.MULTILINE)
RE_ZEILENKOPF = re.compile(rf"[\W_]*{KATEGORIEWORT}", re.IGNORECASE)
RE_GLIEDERUNG = re.compile(r"[\W_]*\d+(?:\.\d{1,2})?\.\s+")
# Fundorte einer Kategorie im selben Satz wie die Äußerungszahl
IM_SATZ = ("davor", "dahinter")
RE_KENNUNG_IM_TEXT = re.compile(r"\bP\d{2}\b")
# „P01“, „Interview 3“, „Interview 3 von 6“, „3. Interview“ und „Person Nr. 4“
# neben einem Zitat, nicht „Interview 45 Minuten“, „Interview 12. März“ und „von
# den Befragten 3 von 6“
RE_PERSONENANGABE = re.compile(
    r"\bP(?:\d|[ .-]?\d{2,3})\b"
    r"|\b\d{1,3}\. ?(?:Interview|Gespräch|Person|Befragte[rn]?|Teilnehmer(?:in)?)\b"
    r"|\b(?!Befragten \d+ von\b)(?:Interview(?:nummer|te[rn]?)?|Gespräch|Person"
    r"|Befragte[rn]?|(?:Teilnehmer|(?:Interview|Gesprächs)partner)(?:in)?)"
    r"[ -]?(?:(?:Nr\.|Nummer|#) ?)?"
    r"\d{1,3}\b(?![.,:]\d|\. ?(?:Jan|Feb|März|Apr|Mai|Jun|Jul|Aug|Sep|Okt|Nov|Dez)"
    r"| ?(?:%|(?:Min|Std|Stunden|Tage|Wochen|Monate|Jahre|Uhr|[Mm]al\b|Seiten|Fragen"
    r"|Prozent|Personen)))(?: von \d+\b)?")
# „1. Gespräch mit dem Betriebsrat führen“ am Anfang einer Zeile, Zelle oder
# Aufzählung; das Wort dahinter entscheidet
RE_LISTENPUNKT_GESPRAECH = re.compile(
    r"((?:^|[|:;])(?:[^\w|:;]|_)*)\d{1,3}\."
    r"(?= ?(?:Interview|Gespräch|Person|Befragte[rn]?|Teilnehmer(?:in)?) ([^\W\d_]+))")
RE_PERSONENBEREICH = re.compile(
    r"\b(?:P|(?:Interviews?|Personen) )0*(\d{1,3}) ?(?:bis|[–—-]) ?P?0*(\d{1,3})(?!\d)")
# Personenzahl am Anfang einer Klammer oder Zeile: „(3 von 6)“, „(3 von 6,
# Fertigung)“ und „3 von 6 Personen“, nicht „3 von 3 aus der Fertigung“
RE_PERSONENZAHL = re.compile(
    r"(?m)(?:[(\[]\s*|^(?:[^\S\n]|[*_–-])*)"
    r"\d+ von \d+(?:\s(?:Personen|Befragten|Interviews))?"
    r"(?=\s*(?:[,;:.()\[\]/|*_–-]|$))")
# Klammern direkt hinter oder vor einem Zitat
RE_KLAMMERN_DAHINTER = re.compile(r"[^\w(\[]*(?:[(\[][^()\[\]]*[)\]][^\w(\[]*)+")
RE_KLAMMERN_DAVOR = re.compile(r"(?:[(\[][^()\[\]]*[)\]][^\w(\[]*)+$")
# Wörter, die neben einem Gruppennamen nur die Herkunft eines Zitats angeben:
# „aus der Fertigung“, „Stimme aus der Fertigung“, „so die Fertigung“
HERKUNFTSWORT = frozenset(
    "o aus der die das dem den des ein eine einer eines einem einen vom von im in bei "
    "beim so laut und oder sowie auch dazu hierzu sich es heißt gruppe perspektivgruppe "
    "perspektive sicht stimme stimmen zitat zitate ton original äußerung äußerungen "
    "aussage aussagen einschätzung einschätzungen beispiel person personen interview "
    "interviews gespräch befragte befragter befragten teilnehmende teilnehmenden "
    "mitarbeiter mitarbeiterin mitarbeitende mitarbeitenden beschäftigte beschäftigter "
    "beschäftigten kollege kollegin kollegen mitglied bereich abteilung team quelle "
    "herkunft sagt sagte sagen sagten meint meinte meinen berichtet berichtete berichten "
    "erklärt erklärte erklären betont betonte betonen beschreibt beschrieb beschreiben "
    "schildert schilderte schildern formuliert formulierte formulieren äußert äußerte "
    "äußern kritisiert kritisierte kritisieren nennt nannte nennen fordert forderte "
    "fordern wünscht wünschte wünschen".split())
# Bewertungsmarker vor einem Zitat, etwa „+  „…“.
RE_ZITATMARKER = re.compile(r"^\s*([+\-o>])\s{1,3}(?=[„\"»‹])")
# Dasselbe am Ende des Texts vor einem Zitat, auch fett oder in eigener Zelle.
RE_MARKER_DAVOR = re.compile(r"(?:^|(?<=[\s|]))[*_]{0,3}([+\-–−o>])[*_]{0,3}"
                             r"([^\S\n]*)[*_]{0,3}$")
RE_MARKER_ZELLE = re.compile(r"(?:^|\|)\s*[*_]{0,3}([+o>])[*_]{0,3}"
                             r"\s*\|\s*[*_]{0,3}$")
# Kurzer Begriff in geraden Zeichen; das Zitat-Gate prüft ihn nicht.
RE_BEGRIFF_GERADE = re.compile(r"\"[^\"\s](?:[^\"]{0,7}[^\"\s])?\"")
# Gerades Zeichen vor einem Wort, das nicht hinter Wort oder Satzzeichen steht.
RE_OEFFNUNG_GERADE = re.compile(r"(?<![\w.,;!?)\]])\"(?=\s*[\w\[(…‚'*_])")

# Aufbau einer Markdown-Datei: Zeilen, die nie zu einem Absatz mit der nächsten
# gehören (Überschrift, Tabellenzeile, Trennlinie, Codezaun), Listenpunkte und
# Zitatblöcke.
RE_MD_UEBERSCHRIFT = re.compile(r"^ {0,3}#{1,6}\s")
RE_MD_EINZELZEILE = re.compile(
    r"^\s*(?:#{1,6}\s|\||```|~~~|(?:-\s*){3,}$|(?:\*\s*){3,}$|(?:_\s*){3,}$)")
RE_MD_TABELLENKOPF = re.compile(r"^\s*\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)*\|?\s*$")
RE_MD_LISTENPUNKT = re.compile(r"^\s*(?:[-*+•]|(\d{1,9})[.)])\s+")
RE_MD_ZITATBLOCK = re.compile(r"^\s*(?:>\s?)+")
# Kürzere Texte in Anführungszeichen sind Begriffe, keine Zitate. Das
# Zitat-Gate prüft sie nicht, das Zähl-Gate liest sie als eigenen Text.
ZITAT_MINDESTLAENGE = 10

ZAHLWOERTER = [
    "beide", "beiden", "alle drei", "alle vier", "zu zweit", "zu dritt",
    "ein einziger", "eine einzige", "die eine", "das paar", "einzelne stimmen",
    "eine stimme", "als einziger", "als einzige", "die einzige", "der einzige",
    "keine gegenstimme", "ausnahmslos alle", "niemand", "nahezu alle",
    "die große mehrheit", "nur eine stimme",
]

KANDIDATEN_ANONYM = [
    ("meine abteilung", "Possessivpronomen verrät die Rolle der sprechenden Person"),
    ("meiner abteilung", "Possessivpronomen verrät die Rolle der sprechenden Person"),
    ("bei uns im", "Possessivkonstruktion verortet die sprechende Person"),
    ("auf unserer ebene", "Ebenen-Deiktikon verortet die Person in der Hierarchie"),
    ("in meinem bereich", "Possessivpronomen verrät die Rolle der sprechenden Person"),
    ("unsere abteilung", "Possessivpronomen verrät die Rolle der sprechenden Person"),
]


# ---------------------------------------------------------------------------
# Textstellen aus den Artefakten
# ---------------------------------------------------------------------------

def zitate_mit_tiefe(text: str) -> list[tuple[int, str, bool]]:
    """Extrahiert Zitate in ``„…“`` mit Klammertiefe.

    Liefert je Fund ``(start, inhalt, mischform)``.

    Verbindlich ist die Konvention aus ``codierung.md``: Binnenzitate stehen in
    einfachen Anführungszeichen ``‚…‘``. Altbestände setzen sie in ``„…“``;
    deshalb zählt dieser Scanner die öffnenden Zeichen und schließt das Zitat
    erst bei Tiefe null. Ein Binnenzitat bleibt so Teil des äußeren Zitats,
    statt es zu zerreißen.

    **Mischform.** Bei offener Tiefe schließt auch ein gerades Anführungszeichen
    das Zitat. Ohne diese Regel bliebe ein Zitat der Form ``„Text"`` für das
    Zitat-Gate unsichtbar: Der Tiefenscanner fände keinen Span, die
    Guillemet-Regex griffe nicht, und die Rückfallregex für gerade
    Anführungszeichen braucht zwei gerade Zeichen. Ein erfundenes oder
    gedriftetes Zitat passierte das Gate stumm. Das Flag ``mischform`` trägt den
    Fund als Typografiebefund weiter; geprüft wird er wie jedes andere Zitat.
    """
    ergebnis: list[tuple[int, str, bool]] = []
    tiefe = 0
    start = None
    mischform = False
    for index, zeichen in enumerate(text):
        if zeichen == "„":
            if tiefe == 0:
                start = index + 1
                mischform = False
            tiefe += 1
        elif zeichen in "“”\"" and tiefe > 0:
            if zeichen == "\"":
                mischform = True
            tiefe -= 1
            if tiefe == 0 and start is not None:
                inhalt = text[start:index]
                if inhalt:
                    ergebnis.append((start, inhalt, mischform))
                start = None
    return ergebnis


def zitatspannen(text: str) -> list[tuple[int, str, str]]:
    """Liefert ``(start, inhalt, art)`` für Zitate aller vier Anführungsarten.

    Gerade Anführungszeichen zählen auch dann, wenn der Absatz andere Zitate
    enthält. Zeichen, die schon zu einem gefundenen Zitat gehören, etwa die
    gerade Schließung einer Mischform, eröffnen kein weiteres.
    """
    spannen = [(start, inhalt, "mischform" if misch else "deutsch")
               for start, inhalt, misch in zitate_mit_tiefe(text)]
    for treffer in RE_ZITAT_GUILLEMET.finditer(text):
        gruppe = 1 if treffer.group(1) is not None else 2
        spannen.append((treffer.start(gruppe), treffer.group(gruppe), "guillemet"))
    zeichen = list(text)
    for start, inhalt, _ in spannen:
        for index in range(start, start + len(inhalt) + 1):
            if zeichen[index] == "\"":
                zeichen[index] = "\0"
    for treffer in RE_ZITAT_GERADE.finditer("".join(zeichen)):
        start, ende = treffer.span(1)
        spannen.append((start, text[start:ende], "gerade"))
    return sorted(spannen, key=lambda eintrag: eintrag[0])


def ungepruefte_anfuehrung(text: str) -> str | None:
    """Liefert den Text ab dem ersten Anführungszeichen, das zu keinem Zitat gehört.

    Ohne Gegenstück oder in einer fremden Form (``«…»``, ``“…”``) entsteht keine
    Zitatspanne, das Zitat bliebe ungeprüft. Zeichen direkt nach einer Ziffer
    gelten als Zollzeichen. Ein gerades Zeichen zählt nur, wenn es ein Zitat
    eröffnet und nicht zu einem kurzen Begriff wie ``"Zusage"`` gehört.
    """
    belegt = set()
    for start, inhalt, _ in zitatspannen(text):
        belegt.update(range(start - 1, start + len(inhalt) + 1))
    for treffer in RE_BEGRIFF_GERADE.finditer(text):
        belegt.update((treffer.start(), treffer.end() - 1))
    offen = [treffer.start()
             for muster in (r"[„»«‹›]|(?<!\d)[“”]", RE_OEFFNUNG_GERADE)
             for treffer in re.finditer(muster, text)
             if treffer.start() not in belegt]
    return text[min(offen):] if offen else None


def ohne_zitate(text: str, mindestlaenge: int = 0) -> str:
    """Blendet Zitate aller Anführungsarten aus, für Prüfungen außerhalb von Zitaten.

    Mit ``mindestlaenge`` bleiben kürzere Texte in Anführungszeichen stehen.
    Die Positionen im Text ändern sich nicht.

    Ausgeblendet wird über die Fundstelle, nicht über den Text: Ein kurzer
    Zitatinhalt, der zufällig auch außerhalb des Zitats vorkommt, würde sonst
    dort ebenfalls verschwinden und einen Befund verdecken.
    """
    zeichen = list(text)
    for start, inhalt, _ in zitatspannen(text):
        if len(inhalt.strip()) < mindestlaenge:
            continue
        for index in range(start, start + len(inhalt)):
            zeichen[index] = " "
    return "".join(zeichen)


class Stelle:
    """Ein Absatz eines Artefakts samt Form- und Seitenkontext.

    ``titel`` ist die erste Zeile des Folientitels beziehungsweise die letzte
    vorangehende Überschrift. ``davor`` enthält die Zeilen, die in derselben
    Form, Tabellenreihe oder demselben Abschnitt vor dem Absatz stehen.
    """

    def __init__(self, artefakt, seite, ort, absatz, form_text, seite_text,
                 letzter_der_form=False, titel="", davor=()):
        self.artefakt = artefakt
        self.seite = seite
        self.ort = ort
        self.absatz = absatz
        self.form_text = form_text
        self.seite_text = seite_text
        self.letzter_der_form = letzter_der_form
        self.titel = titel
        self.davor = list(davor)


def _formtexte_aus_shape(shape, sammler):
    """Sammelt je Form ein Paar aus Vorspann und Absatzliste.

    Läuft rekursiv über Gruppen und Tabellen. Der Vorspann einer Tabellenzelle
    sind die Zeilen der Zellen links von ihr, sonst ist er leer.
    """
    try:
        from pptx.enum.shapes import MSO_SHAPE_TYPE
        ist_gruppe = shape.shape_type == MSO_SHAPE_TYPE.GROUP
    except Exception:
        ist_gruppe = False
    if ist_gruppe:
        for unterform in shape.shapes:
            _formtexte_aus_shape(unterform, sammler)
        return
    if getattr(shape, "has_table", False):
        for reihe in shape.table.rows:
            vorspann: list[str] = []
            for zelle in reihe.cells:
                absaetze = [p.text for p in zelle.text_frame.paragraphs]
                if any(a.strip() for a in absaetze):
                    sammler.append((list(vorspann), absaetze))
                    vorspann += "\n".join(absaetze).splitlines()
        return
    if getattr(shape, "has_text_frame", False):
        absaetze = [p.text for p in shape.text_frame.paragraphs]
        if any(a.strip() for a in absaetze):
            sammler.append(([], absaetze))


def _erste_zeile(shape) -> str:
    """Erste nicht leere Textzeile einer Form."""
    formen: list[tuple[list[str], list[str]]] = []
    _formtexte_aus_shape(shape, formen)
    for _, absaetze in formen:
        for zeile in "\n".join(absaetze).splitlines():
            if zeile.strip():
                return zeile.strip()
    return ""


def _folientitel(folie) -> str:
    """Erste Zeile des Folientitels.

    Inhaltsfolien setzen den Titel als freies Textfeld (``pptx-output.md``
    Abschnitt 1). Ohne gefüllten Titelplatzhalter gilt deshalb die oberste
    Form mit Text, Datum, Fußzeile und Foliennummer ausgenommen. Die weiteren
    Zeilen des Titelblocks zählen nicht: Dort stehen Kategorienname und
    Zählzeile.
    """
    from pptx.enum.shapes import PP_PLACEHOLDER
    rahmen = (PP_PLACEHOLDER.DATE, PP_PLACEHOLDER.FOOTER,
              PP_PLACEHOLDER.SLIDE_NUMBER)
    platzhalter = folie.shapes.title
    if platzhalter is not None and _erste_zeile(platzhalter):
        return _erste_zeile(platzhalter)
    formen = [s for s in folie.shapes
              if s.top is not None and _erste_zeile(s)
              and not (s.is_placeholder and s.placeholder_format.type in rahmen)]
    if not formen:
        return ""
    return _erste_zeile(min(formen, key=lambda s: (s.top, s.left or 0)))


def stellen_aus_pptx(pfad: str, artefakt: str = "Deck") -> list[Stelle]:
    """Extrahiert alle Folientexte, inklusive Gruppen und Tabellenzellen."""
    try:
        from pptx import Presentation
    except ImportError:
        raise K.KernFehler(
            "Das Paket python-pptx fehlt. Installation: pip install python-pptx")
    if not os.path.isfile(pfad):
        raise K.KernFehler(f"Ergebnisdokument nicht gefunden: {pfad}")
    praesentation = Presentation(pfad)
    stellen: list[Stelle] = []
    for nummer, folie in enumerate(praesentation.slides, start=1):
        formen: list[tuple[list[str], list[str]]] = []
        for shape in folie.shapes:
            _formtexte_aus_shape(shape, formen)
        seite_text = "\n".join("\n".join(f) for _, f in formen)
        titel = _folientitel(folie)
        for vorspann, absaetze in formen:
            form_text = "\n".join(absaetze)
            echte = [i for i, a in enumerate(absaetze) if a.strip()]
            letzter = echte[-1] if echte else None
            for index, absatz in enumerate(absaetze):
                if not absatz.strip():
                    continue
                davor = vorspann + "\n".join(absaetze[:index]).splitlines()
                stellen.append(Stelle(artefakt, nummer, f"Folie {nummer}",
                                      absatz, form_text, seite_text,
                                      index == letzter, titel, davor))
    return stellen


NOTIZEN = "Notizen"
# Teile einer Präsentation, auf die mehrere Folien verweisen
GETEILTE_TEILE = ("ppt/slides/", "ppt/slideLayouts/", "ppt/slideMasters/",
                  "ppt/notesMasters/", "ppt/theme/")
TEILE_DER_FOLIE = (("ppt/notesSlides/", NOTIZEN), ("ppt/comments", "Kommentar"),
                   ("ppt/charts/", "Diagramm"), ("ppt/diagrams/", "SmartArt"),
                   ("ppt/embeddings/", "eingebettete Datei"))


def verborgene_texte_aus_pptx(pfad: str) -> list[tuple[str, str]]:
    """Liefert die Texte einer Präsentation, die nicht im Folientext stehen.

    Vortragsnotizen, Kommentare, Alternativtexte, Links, Diagrammdaten,
    Folienmaster und Dokumenteigenschaften gehen mit der Datei an den
    Auftraggeber. Nur das Anonymisierungs-Gate liest sie: Sie gehören nicht zum
    Text der Auswertung, den die übrigen Gates prüfen.
    """
    from pptx import Presentation
    folien: dict[str, int] = {}
    folientext: dict[str, str] = {}
    for nummer, folie in enumerate(Presentation(pfad).slides, start=1):
        formen: list[tuple[list[str], list[str]]] = []
        for shape in folie.shapes:
            _formtexte_aus_shape(shape, formen)
        offen = [folie.part]
        while offen:
            teil = offen.pop()
            name = str(teil.partname).lstrip("/")
            if name in folien or teil is not folie.part \
                    and name.startswith(GETEILTE_TEILE):
                continue
            folien[name] = nummer
            offen += [r.target_part for r in teil.rels.values()
                      if not r.is_external]
        folientext[str(folie.part.partname).lstrip("/")] = "\n".join(
            K.normtext("\n".join(absaetze)) for _, absaetze in formen)
    stellen: list[tuple[str, str]] = []
    for teil, art, text in K.texte_des_pakets(pfad):
        if not art and K.normtext(text) in folientext.get(teil, ""):
            continue
        if art.startswith("Dokumenteigenschaft") and teil not in folien:
            stellen.append((art, text))
        elif teil in folien:
            bereich = next((name for anfang, name in TEILE_DER_FOLIE
                            if teil.startswith(anfang)), "")
            zusatz = ", ".join(filter(None, (bereich, art))) or "weiterer Text"
            stellen.append((f"Folie {folien[teil]} ({zusatz})", text))
        else:
            stellen.append((f"{teil} ({art})" if art else teil, text))
    return list(dict.fromkeys(stellen))


def _tabellenzeilen(zeilen: list[str]) -> set[int]:
    """Indizes der Zeilen von Tabellen, auch ohne Strich am Zeilenanfang."""
    ergebnis: set[int] = set()
    for index, zeile in enumerate(zeilen):
        if index and "|" in zeile and "|" in zeilen[index - 1] \
                and RE_MD_TABELLENKOPF.match(zeile):
            ergebnis.add(index - 1)
            while index < len(zeilen) and "|" in zeilen[index]:
                ergebnis.add(index)
                index += 1
    return ergebnis


def _setzt_absatz_fort(absatz: list[str], zeile: str) -> bool:
    """Prüft, ob eine Markdown-Zeile den Absatz fortsetzt."""
    if zeile.lstrip().startswith(">"):
        if not absatz[0].lstrip().startswith(">"):
            return False
        if RE_ZITATMARKER.match(zeile):
            # Ein neues Zitat, solange das vorige nicht offen ist.
            return ungepruefte_anfuehrung("\n".join(absatz)) is not None
        zeile = RE_MD_ZITATBLOCK.sub("", zeile)
    if RE_ZITATMARKER.match(zeile):
        return False
    punkt = RE_MD_LISTENPUNKT.match(zeile)
    if punkt is None:
        return True
    if punkt.group(1) in (None, "1"):
        return False
    # „14. Juni“ am Zeilenanfang ist nur in einer nummerierten Liste ein
    # neuer Punkt, und dort nur ohne Einrückung unter den Text des Punkts.
    voriger = RE_MD_LISTENPUNKT.match(absatz[0])
    return not (voriger and voriger.group(1)
                and len(zeile) - len(zeile.lstrip()) < len(voriger.group(0)))


def _markdown_absaetze(text: str) -> list[tuple[int, list[str]]]:
    """Liefert je Absatz die Nummer der ersten Zeile und die Zeilen.

    Ein Zeilenumbruch im Fließtext beendet in Markdown keinen Absatz. Ein über
    zwei Zeilen umbrochenes Zitat bliebe sonst ungeprüft. Überschriften,
    Listenpunkte, Tabellenzeilen und Zitate mit Marker sind eigene Absätze.
    """
    zeilen = text.splitlines()
    tabelle = _tabellenzeilen(zeilen)
    absaetze: list[tuple[int, list[str]]] = []
    offen = False
    for index, zeile in enumerate(zeilen):
        if not RE_MD_ZITATBLOCK.sub("", zeile).strip():
            offen = False
        elif index in tabelle or RE_MD_EINZELZEILE.match(zeile):
            absaetze.append((index + 1, [zeile]))
            offen = False
        elif offen and _setzt_absatz_fort(absaetze[-1][1], zeile):
            absatz = absaetze[-1][1]
            absatz[-1] = absatz[-1].rstrip()
            if absatz[0].lstrip().startswith(">"):
                zeile = RE_MD_ZITATBLOCK.sub("", zeile)
            absatz.append(zeile.strip())
        else:
            absaetze.append((index + 1, [zeile]))
            offen = True
    return absaetze


def stellen_aus_markdown(pfad: str, artefakt: str = "Bericht") -> list[Stelle]:
    """Zerlegt eine Markdown-Datei in Absätze; jeder Absatz ist eine Stelle.

    Die Zeilen eines Absatzes bleiben durch ``\\n`` getrennt. Der Formkontext
    eines Absatzes ist seine letzte vorangehende Überschrift. Nur so erkennen
    die Gates, zu welchem Abschnitt eine Tabellenzeile gehört, etwa die
    Gruppenüberschrift über einer nach Perspektivgruppen aufgeschlüsselten
    Tabelle oder die Überschrift eines Delta-Abschnitts.
    """
    if not os.path.isfile(pfad):
        raise K.KernFehler(f"Bericht nicht gefunden: {pfad}")
    with open(pfad, encoding="utf-8") as datei:
        text = datei.read()
    stellen = []
    ueberschrift = ""
    abschnitt: list[str] = []
    for nummer, zeilen in _markdown_absaetze(text):
        absatz = "\n".join(zeilen)
        if RE_MD_UEBERSCHRIFT.match(absatz):
            ueberschrift = absatz.strip()
            abschnitt = []
        ort = f"Zeile {nummer}"
        if len(zeilen) > 1:
            ort += f" bis {nummer + len(zeilen) - 1}"
        form_text = f"{ueberschrift}\n{absatz}" if ueberschrift else absatz
        stellen.append(Stelle(artefakt, 0, ort, absatz,
                              form_text, text, False, ueberschrift,
                              abschnitt))
        abschnitt.extend(zeilen)
    return stellen


# ---------------------------------------------------------------------------
# Kontext aus der Arbeitsmappe
# ---------------------------------------------------------------------------

def _namensmuster(katsys: list[dict]) -> dict[str, re.Pattern]:
    """Muster je Unter- und Hauptkategorie für den Namen hinter der Nummer."""
    namen = {k["nummer"].split(".")[0]: "" for k in katsys}
    namen.update({k["nummer"]: str(k["bezeichnung"] or "") for k in katsys})
    return {nummer: re.compile(
        r"\.?[\s|*_:–-]+" + r"\s+".join(map(re.escape, name.split())) + r"(?!\w)"
        if name.strip() else r"(?!)", re.IGNORECASE) for nummer, name in namen.items()}


def baue_kontext(pfad: str) -> dict:
    """Berechnet alle Sollwerte aus der Arbeitsmappe neu."""
    mappe = K.lade_arbeitsmappe(pfad)
    zeilen = mappe["zeilen"]
    unter = [k for k in mappe["katsys"] if k["ebene"] == "unter"]
    unter.sort(key=lambda k: K.kat_sortkey(k["nummer"]))
    nummern = [k["nummer"] for k in unter]
    n_personen = mappe["n_personen"] or len({z["kennung"] for z in zeilen})

    pool = []
    for zeile in zeilen:
        text = str(zeile["aeusserung"] or "")
        pool.append({
            "excel_zeile": zeile["excel_zeile"],
            "kennung": zeile["kennung"],
            "kategorie": zeile["kategorie"],
            "bewertung": zeile["bewertung"],
            "stern": str(zeile["kernaussage"] or "").strip() == "*",
            "text": text,
            "norm": K.normtext(text),
            "norm_ohne_klammern": K.normtext(K.ohne_klammern(text)),
            "kern": K.nur_wortkern(text),
            "kern_ohne_klammern": K.nur_wortkern(K.ohne_klammern(text)),
        })

    return {
        "mappe": mappe,
        "zeilen": zeilen,
        "pool": pool,
        "kategorien": nummern,
        "bezeichnungen": {k["nummer"]: str(k["bezeichnung"] or "") for k in unter},
        "namen": _namensmuster(mappe["katsys"]),
        "n": n_personen,
        "einheiten": len(zeilen),
        "ebene1": K.personen_je_kategorie(zeilen, nummern),
        "ebene2": K.aeusserungen_je_bewertung(zeilen, nummern),
        "ebene3": K.personen_je_bewertung(zeilen, nummern),
        "registry": mappe["registry"],
    }


# ---------------------------------------------------------------------------
# Modus A: Gates auf der Arbeitsmappe
# ---------------------------------------------------------------------------

def gate_arbeitsmappe(kontext: dict) -> list[K.Befund]:
    befunde: list[K.Befund] = []
    mappe = kontext["mappe"]
    zeilen = kontext["zeilen"]
    kategorien = kontext["kategorien"]
    n_personen = kontext["n"]

    def fehler(ort, text, detail=""):
        befunde.append(K.Befund("mappe", "fehler", ort, text, detail))

    def warnung(ort, text, detail=""):
        befunde.append(K.Befund("mappe", "warnung", ort, text, detail))

    if mappe["sheets"] != list(K.SHEETS):
        fehler("Workbook", "Die vier Sheets fehlen oder stehen in falscher Reihenfolge.",
               f"Gefunden: {mappe['sheets']}")
    if mappe["formelzellen"]:
        fehler("Workbook", "Die Mappe enthält Formelzellen.",
               ", ".join(mappe["formelzellen"][:10]))

    # Kopfzeilen, darunter die Bezugsgröße im Kopf der Personenspalte
    kopf_auszaehlung = list(K.HEADER_AUSZAEHLUNG_FIX)
    kopf_auszaehlung[2] = f"Personen (n von {n_personen})"
    for blatt, feld, soll in (
            ("Aussagen", "header_aussagen", K.HEADER_AUSSAGEN),
            ("Kategoriensystem", "header_katsys", K.HEADER_KATSYS),
            ("Auszählung", "header_auszaehlung", kopf_auszaehlung)):
        # Ein fehlendes Sheet meldet bereits die Sheetfolge.
        for spalte, (ist, erwartet) in enumerate(zip(mappe.get(feld) or [], soll)):
            if ist != erwartet:
                fehler(f"{blatt}!{'ABCDEFGH'[spalte]}1", "Kopfzelle weicht ab.",
                       f"Blatt {ist!r}, erwartet {erwartet!r}")

    # Domaenen
    for zeile in zeilen:
        ort = f"Aussagen!{zeile['excel_zeile']}"
        if not str(zeile["aeusserung"] or "").strip():
            fehler(ort, "Spalte Äußerung ist leer.")
        if zeile["bewertung"] not in K.BEWERTUNGEN:
            fehler(ort, f"Bewertung {zeile['bewertung']!r} liegt außerhalb von + - o >.")
        if str(zeile["kernaussage"] or "") not in ("", "*"):
            fehler(ort, f"Spalte Kernaussage enthält {zeile['kernaussage']!r} "
                        "statt '*' oder leer.")
        if not K.RE_KENNUNG.match(str(zeile["kennung"] or "")):
            fehler(ort, f"Kennung {zeile['kennung']!r} verletzt das Format Pnn.")
        if zeile["kategorie"] not in kategorien:
            fehler(ort, f"Kategorie {zeile['kategorie']!r} steht nicht im "
                        "Kategoriensystem.")

    # Dubletten
    gesehen: dict[str, int] = {}
    for zeile in zeilen:
        schluessel = K.normtext(str(zeile["aeusserung"] or ""))
        if schluessel in gesehen:
            fehler(f"Aussagen!{zeile['excel_zeile']}",
                   f"Dublette: derselbe Äußerungstext steht in Zeile {gesehen[schluessel]}.")
        else:
            gesehen[schluessel] = zeile["excel_zeile"]

    # Auszählung neu berechnen und diffen
    berechnet = K.auszaehlung_berechnen(
        zeilen,
        [{"nummer": k["nummer"], "ebene": k["ebene"], "bezeichnung": k["bezeichnung"]}
         for k in mappe["katsys"]],
        n_personen)
    geschrieben = mappe["auszaehlung"]
    if len(berechnet) != len(geschrieben):
        fehler("Auszählung",
               f"Das Blatt hat {len(geschrieben)} Zeilen, berechnet sind {len(berechnet)}.")
    nach_kategorie = {str(z["kategorie"]): z for z in geschrieben}
    for soll in berechnet:
        ist = nach_kategorie.get(soll["kategorie"])
        if ist is None:
            fehler("Auszählung", f"Zeile für {soll['kategorie']} fehlt.")
            continue
        ort = f"Auszählung!{ist['excel_zeile']}"
        if str(ist["personen_text"] or "") != soll["personen_text"]:
            fehler(ort, "Personenzählung weicht ab.",
                   f"Blatt {ist['personen_text']!r}, berechnet {soll['personen_text']!r}")
        for spalte in ("+", "-", "o", ">", "gesamt"):
            if ist[spalte] != soll[spalte]:
                fehler(ort, f"Spalte {spalte} weicht ab.",
                       f"Blatt {ist[spalte]!r}, berechnet {soll[spalte]!r}")
        if str(ist["bezeichnung"] or "") != str(soll["bezeichnung"] or ""):
            fehler(ort, "Bezeichnung weicht vom Kategoriensystem ab.",
                   f"Blatt {ist['bezeichnung']!r}, System {soll['bezeichnung']!r}")

    # Info
    umfang = K.info_wert(mappe["info"], "Umfang")
    if len(zeilen) not in K.zahlen_im_umfang(mappe["info"]):
        fehler("Info!Umfang", "Die Zeile nennt nicht die berechnete "
                              f"Einheitenzahl {len(zeilen)}.", f"Gefunden: {umfang!r}")
    for label, _ in mappe["info"]:
        treffer = K.RE_GRUPPENZEILE.match(str(label or ""))
        gruppe = mappe["registry"].get(treffer.group(1)) if treffer else None
        if gruppe is not None and int(treffer.group(2)) != len(gruppe):
            fehler("Info", f"Die Zeile der Gruppe '{treffer.group(1)}' nennt "
                           f"{treffer.group(2)} Interviews, aufgeführt sind "
                           f"{len(gruppe)} Kennungen.")
    if not K.info_wert(mappe["info"], "Kernaussagen"):
        fehler("Info", "Die Legende der *-Spalte fehlt. Ohne die Zeile "
                       "'Kernaussagen:' ist die Spalte für Dritte nicht "
                       "interpretierbar.")
    if not K.info_wert(mappe["info"], "Wichtiger Hinweis zur Anonymisierung"):
        fehler("Info", "Der Anonymisierungshinweis fehlt.")
    if not mappe["registry"]:
        fehler("Info", "Die Perspektivgruppen-Registry fehlt.")
    else:
        alle = [k for liste in mappe["registry"].values() for k in liste]
        if len(set(alle)) != len(alle):
            fehler("Info", "Die Registry ist nicht partitionierend.")
        if len(alle) != n_personen:
            fehler("Info", f"Die Registry führt {len(alle)} Kennungen, N ist {n_personen}.")
        unbekannt = sorted({z["kennung"] for z in zeilen} - set(alle))
        if unbekannt:
            fehler("Aussagen", "Kennungen ohne Eintrag in der Registry: "
                   + ", ".join(unbekannt))

    quote = K.sternquote(zeilen)
    if not 0.15 <= quote <= 0.30:
        warnung("Aussagen", f"Die *-Quote liegt bei {quote:.1%}, "
                            "Zielkorridor 15 bis 30 Prozent.")
    return befunde


# ---------------------------------------------------------------------------
# Zähl-Gate
# ---------------------------------------------------------------------------

def _kategorien_im_umfeld(stelle: Stelle, bekannte) -> list[str]:
    """Kategoriennummern im Absatz, sonst in der Form, sonst auf der Folie."""
    for text in (stelle.absatz, stelle.form_text, stelle.seite_text):
        treffer = [t for t in RE_KATNUMMER.findall(text) if t in bekannte]
        if treffer:
            # Reihenfolge erhalten, Dubletten entfernen
            gesehen = []
            for t in treffer:
                if t not in gesehen:
                    gesehen.append(t)
            return gesehen
    return []


def _kategorien_der_zaehlzeile(stelle: Stelle, vorspann: str,
                               bekannte) -> tuple[list[str], bool]:
    """Kategorien, zu denen eine Zählzeile gehört, und ob das eindeutig ist.

    Eine Karte des Kategorienüberblicks enthält mehrere Unterkategorien, je mit
    eigener Zählzeile. ``vorspann`` ist der Text des Absatzes vor der
    Zählzeile. Es gilt die Nummer davor in derselben Zeile,
    sonst die nächste vorangehende Zeile, die mit einer Nummer beginnt. Erst
    ohne solche Zeile zählen die Nummern im weiteren Umfeld.
    """
    # Der Platzhalter hält die letzte Zeile, auch wenn sie noch leer ist.
    zeilen = stelle.davor + (vorspann + "\0").splitlines()
    zeilen[-1] = zeilen[-1][:-1]
    fruehere = list(RE_ZAEHLZEILE.finditer(zeilen[-1]))
    if fruehere:
        schnitt = fruehere[-1].end()
        zeilen[-1:] = [zeilen[-1][:schnitt], zeilen[-1][schnitt:]]
    for abstand, zeile in enumerate(reversed(zeilen)):
        treffer = RE_KATZEILE.match(zeile)
        if treffer and treffer.group(1) in bekannte:
            return [treffer.group(1)], True
        if abstand == 0:
            nummern = [t for t in RE_KATNUMMER.findall(zeile) if t in bekannte]
            if nummern:
                nummern = list(dict.fromkeys(nummern))
                return nummern, len(nummern) == 1
    nummern = _kategorien_im_umfeld(stelle, bekannte)
    return nummern, len(nummern) == 1


def _satzkontext(absatz: str, treffer) -> tuple[str, str, str]:
    """Zeile einer Zahl und der Satzteil in den Zeilen davor und danach.

    Ein Absatz einer Markdown-Datei kann ein umbrochener Satz sein oder aus
    Zeilen mit je eigener Angabe bestehen. Zeilen mit einer eigenen Zahl und
    Zeilen hinter einem Satzende gehören deshalb nicht zum Kontext. Steht vor
    der Zahl eine Rubrik wie „Gesamt:“, beginnt der Kontext mit ihrer Zeile.
    """
    anfang = absatz.rfind("\n", 0, treffer.start()) + 1
    schluss = absatz.find("\n", treffer.end())
    schluss = len(absatz) if schluss < 0 else schluss
    zeile = absatz[anfang:schluss]
    vorn = absatz[anfang:treffer.start()]
    hinten = absatz[treffer.end():schluss]
    davor: list[str] = []
    danach: list[str] = []
    if ":" not in vorn and not RE_SATZENDE.search(vorn) \
            and not RE_KATZEILE.match(zeile):
        for nachbar in reversed(absatz[:anfang].splitlines()):
            if RE_VON.search(nachbar):
                break
            teile = RE_SATZENDE.split(nachbar)
            davor.insert(0, teile[-1])
            if len(teile) > 1:
                break
    folgezeilen = absatz[schluss:].splitlines()[1:]
    if folgezeilen and not hinten.strip():
        # Endet die Zeile mit der Zahl, setzt nur ein klein geschriebenes Wort
        # oder die Zähleinheit den Satz sicher fort.
        if not re.match(r"[a-zäöü(]|Personen\b", folgezeilen[0]):
            folgezeilen = []
    if not RE_SATZENDE.search(hinten):
        for nachbar in folgezeilen:
            if ":" in nachbar or RE_VON.search(nachbar) or RE_KATZEILE.match(nachbar):
                break
            teile = RE_SATZENDE.split(nachbar)
            danach.append(teile[0])
            if len(teile) > 1:
                break
    return zeile, "\n".join(davor), "\n".join(danach)


def _delta_kontext(stelle: Stelle) -> bool:
    """Erkennt eine als Delta gekennzeichnete Folie oder einen Delta-Abschnitt.

    Kennzeichen ist das Wort „Delta“ im Folientitel beziehungsweise in der
    Abschnittsüberschrift der Prozessnotiz (Regel Delta-Folie in
    ``pptx-output.md`` Abschnitt 2). Dort sind Zahlen des früheren Standes
    zwangsläufig und werden nicht gegen die Arbeitsmappe geprüft. Das Wort im
    übrigen Text zählt nicht: Sonst nähme ein Zitat oder ein Kategorienname
    die ganze Folie vom Zähl-Gate aus.
    """
    return bool(RE_DELTA.search(stelle.titel))


def _genannte_gruppen(text: str, gruppen: dict) -> set[str]:
    """Perspektivgruppen, deren Name im Text steht; der längere Name geht vor."""
    namen = {K.normtext(name).casefold(): name for name in gruppen}
    if not namen:
        return set()
    muster = "|".join(re.escape(n) for n in sorted(namen, key=len, reverse=True))
    return {namen[t] for t in re.findall(muster, K.normtext(text).casefold())}


def _naechste_gruppen(zeile: str, vorn: int,
                      gruppen: dict) -> set[str]:
    """Gruppen, die in der Zeile am nächsten bei der Zahl stehen.

    Die Zahlen teilen die Zeile in Abschnitte. Beginnt sie mit einem
    Gruppennamen („Leitung: 2 von 2, Team: 3 von 3“), gehört zu jeder Zahl der
    Abschnitt davor, sonst der Abschnitt danach („2 von 2 aus der Leitung“).
    """
    grenzen = [t.span() for t in RE_VON.finditer(zeile)]
    index = sum(1 for start, _ in grenzen if start < vorn)
    kanten = [0, *(k for paar in grenzen for k in paar), len(zeile)]
    abschnitte = [_genannte_gruppen(zeile[a:b], gruppen)
                  for a, b in zip(kanten[::2], kanten[1::2])]
    davor = list(reversed(abschnitte[:index + 1]))
    danach = abschnitte[index + 1:]
    if not abschnitte[0]:
        davor, danach = danach, davor
    folge = davor[:1] + danach[:1] + davor[1:] + danach[1:]
    return next((namen for namen in folge if namen), set())


def _gruppen_bezugsgroesse(stelle: Stelle, absatz: str, treffer, gruppen: dict,
                           nenner: int) -> tuple[str | None, str]:
    """Name der Perspektivgruppe, deren Größe der Nenner ist, und ein Hinweis.

    Eine nach Perspektivgruppen aufgeschlüsselte Tabelle nennt zwangsläufig die
    Gruppengröße als Bezugsgröße („3 von 3"). Das ist keine abweichende
    Bezugsgröße, sondern eine deklarierte: Der Nenner entspricht einer
    Gruppengröße der Registry und der Gruppenname steht im Umfeld der Zahl,
    also im Titel, in derselben Zeile, im selben Satz oder auf der Folie.

    Steht näher bei der Zahl eine Gruppe anderer Größe, ist die Zuordnung
    unklar; der Hinweis nennt dann diese Gruppe. ``absatz`` ist der Text der
    Stelle ohne Zitate: Ein Gruppenname, den eine befragte Person nennt,
    erklärt keine Bezugsgröße.
    """
    passend = {name for name, kennungen in gruppen.items()
               if len(kennungen) == nenner}

    def genannt(text: str) -> set[str]:
        return _genannte_gruppen(ohne_zitate(text, ZITAT_MINDESTLAENGE), gruppen)

    def name_aus(namen: set[str]) -> str:
        return next(name for name in gruppen if name in namen)

    if not passend:
        return None, ""
    zeile, davor, danach = _satzkontext(absatz, treffer)
    vorn = treffer.start() - (absatz.rfind("\n", 0, treffer.start()) + 1)
    im_titel = genannt(stelle.titel)
    nah = _naechste_gruppen(zeile, vorn, gruppen) \
        or _genannte_gruppen(davor, gruppen) or _genannte_gruppen(danach, gruppen)
    if passend & nah:
        return name_aus(passend & nah), ""
    if passend & im_titel and not nah & im_titel:
        return name_aus(passend & im_titel), ""
    weiter = passend & (im_titel | _genannte_gruppen(zeile, gruppen))
    if stelle.seite:
        weiter |= passend & (genannt(stelle.form_text) | genannt(stelle.seite_text))
    if not weiter:
        return None, ""
    if not nah:
        return name_aus(weiter), ""
    andere = name_aus(nah)
    return name_aus(weiter), (
        f"Näher bei der Zahl steht die Perspektivgruppe {andere!r} mit "
        f"{len(gruppen[andere])} Personen. Prüfe die Zuordnung.")


def _genannte_kategorien(text: str, namen: dict) -> list[tuple[str, int, int]]:
    """Unter- und Hauptkategorien im Text mit Anfang und Ende ihrer Nennung.

    Steht der Name hinter der Nummer, gehört er zur Nennung. „1. Name“ am
    Zeilenanfang nennt die Hauptkategorie nur mit ihrem Namen aus der
    Arbeitsmappe. „1.1 bis 2.1“ nennt auch die Kategorien dazwischen.
    """
    spannen = [t.span() for t in RE_UNTERKATEGORIE.finditer(text)]
    spannen += [(t.start(1) + z.start(), t.start(1) + z.end())
                for t in RE_HAUPTKATEGORIE.finditer(text)
                for z in re.finditer(r"\d+", t.group(1))]
    spannen += [t.span(1) for t in RE_ZEILENNUMMER.finditer(text)
                if t.group(1) in namen and namen[t.group(1)].match(text, t.end(1))]
    funde = []
    for anfang, ende in sorted(set(spannen)):
        nummer = text[anfang:ende]
        if nummer in namen:
            name = namen[nummer].match(text, ende)
            funde.append((nummer, anfang, name.end() if name else ende))
    ergebnis = funde[:1]
    for vorher, fund in zip(funde, funde[1:]):
        if RE_BEREICH.fullmatch(text[vorher[2]:fund[1]]):
            folge = sorted((k for k in namen if ("." in k) == ("." in fund[0])),
                           key=K.kat_sortkey)
            if vorher[0] in folge:
                ergebnis += [(k, *fund[1:]) for k in folge[
                    folge.index(vorher[0]) + 1:folge.index(fund[0])]]
        ergebnis.append(fund)
    return ergebnis


def _genaueste(funde: list) -> list[str]:
    """Nummern ohne Dopplung und ohne die Hauptkategorie einer genannten Unterkategorie.

    „In Kategorie 1 hat 1.1 9 Äußerungen“ meint nur die Unterkategorie.
    """
    genannt = list(dict.fromkeys(fund[0] for fund in funde))
    return [k for k in genannt if not any(a.startswith(f"{k}.") for a in genannt)]


def _bloecke(text: str, funde: list) -> list[list]:
    """Teilt Kategorien in Aufzählungen: „1.1, 1.2 und 2.1“ gehört zusammen.

    In „1.1 ist die kleinste, 2.1 umfasst …“ steht jede Kategorie für sich.
    """
    ergebnis: list[list] = []
    for fund in funde:
        vorher = ergebnis[-1][-1] if ergebnis else None
        luecke = text[vorher[2]:fund[1]] if vorher else ""
        if vorher and (vorher[1] == fund[1] or RE_BEREICH.fullmatch(luecke)
                       or RE_AUFZAEHLUNG.fullmatch(luecke)):
            ergebnis[-1].append(fund)
        else:
            ergebnis.append([fund])
    return ergebnis


def _kategorien_am_anfang(text: str, namen: dict) -> list[str]:
    """Kategorien, mit denen ein Text beginnt: „1.1 Name“ oder „1.1 und 1.2“."""
    funde = _genannte_kategorien(text, namen)
    if not funde or not RE_ZEILENKOPF.fullmatch(text[:funde[0][1]]):
        return []
    return _genaueste(_bloecke(text, funde)[0])


def _ohne_einschub(text: str, namen: dict) -> str:
    """Ersetzt Relativsätze hinter einer Kategorie durch Leerzeichen."""
    for _, _, ende in _genannte_kategorien(text, namen):
        einschub = RE_RELATIVSATZ.match(text, ende)
        if einschub:
            text = text[:ende] + " " * len(einschub.group(0)) + text[einschub.end():]
    return text


def _kategorien_davor(text: str, namen: dict) -> tuple[list, list, bool]:
    """Kategorien vor einer Äußerungszahl: Aufzählung, übrige Blöcke, eindeutig.

    Es gilt die letzte Aufzählung vor der Zahl. Nennt derselbe Teilsatz weitere
    Kategorien („1.1 ist größer als 1.2 und umfasst …“), ist sie nicht eindeutig.
    """
    funde = _genannte_kategorien(text, namen)
    # „1.1 ist die größte in Kategorie 1 und umfasst …“ meint 1.1.
    funde = [f for f in funde if not any(
        g[0].startswith(f"{f[0]}.")
        and not re.search(r"[,;:]", text[min(f[2], g[2]):max(f[1], g[1])])
        for g in funde)]
    bloecke = _bloecke(text, funde)
    if not bloecke:
        return [], [], True
    if len(bloecke) > 1 and len(bloecke[-1]) == 1 \
            and RE_ZUSAMMEN.search(text[funde[-1][2]:]):
        return funde, [], True
    teilsatz = max(text.rfind(z, 0, bloecke[-1][0][1]) for z in ",;:")
    grenze = max(text.rfind(z, 0, bloecke[-1][0][1]) for z in ";:")
    andere = [b for b in bloecke[:-1] if b[0][1] > grenze]
    return bloecke[-1], andere, not any(b[-1][2] > teilsatz for b in andere)


def _im_eigenen_teilsatz(danach: str, block: list) -> bool:
    """Prüft, ob Kategorien hinter einer Zahl einen eigenen Teilsatz beginnen.

    „9 Äußerungen, alle in 1.1“ beschreibt die Zahl, „32 Äußerungen, 1.1 war
    besonders häufig“ nicht.
    """
    davor = danach[:block[0][1]]
    grenzen = list(RE_TEILSATZGRENZE.finditer(davor))
    if not grenzen:
        return False
    auftakt = davor[grenzen[-1].end():]
    rest = re.sub(r"^\s*(?:\([^()]*\)|„[^“]*“)", "", danach[block[-1][2]:])
    rest = RE_TEILSATZGRENZE.split(re.split(r"[.)]", rest)[0])[0].strip()
    return bool(RE_VERB_SINGULAR.search(auftakt) or RE_VERB_SINGULAR.search(rest)
                or RE_THEMA.fullmatch(auftakt) and RE_VERB_NACH_KATEGORIE.match(rest))


def _zahlen_im_satz(satz: str) -> list[tuple[int, int]]:
    """Anfang und Ende jeder Äußerungszahl.

    „3 negative, 2 neutrale und 1 positive Äußerung“ zählt als eine Angabe:
    Die Kategorie davor oder dahinter gilt für alle drei Zahlen. Wiederholt sich
    eine Bewertung, beginnt eine neue Angabe.
    """
    zahlen: list[tuple[int, int]] = []
    genannt: set[str] = set()
    for treffer in RE_EINHEITEN.finditer(satz):
        zeichen = _bewertungen(treffer.group(0))
        if genannt and zeichen and not genannt & zeichen \
                and RE_ZAHLENAUFZAEHLUNG.fullmatch(
                    satz[zahlen[-1][1]:treffer.start()]):
            zahlen[-1] = zahlen[-1][0], treffer.end()
            genannt |= zeichen
        else:
            zahlen.append(treffer.span())
            genannt = zeichen
    return zahlen


def _kategorien_im_satz(satz: str, position: int,
                        namen: dict) -> tuple[list, str, str, list, bool]:
    """Kategorien der Äußerungszahl an ``position``.

    Rückgabe: Kategorien, ihre Stellung zur Zahl (``davor`` oder ``dahinter``),
    der Text dazwischen, andere mögliche Kategorien und ob die Zuordnung
    eindeutig ist.

    Die Äußerungszahlen teilen den Satz in Abschnitte. Eine Kategorie mit
    Präposition direkt hinter der Zahl geht vor („9 Äußerungen in 1.1“), dann
    gilt der Abschnitt vor der Zahl, dann der dahinter. Eine Kategorie, die
    schon zur vorigen Zahl gehört, zählt für die nächste nicht mehr. Steht die
    Kategorie in einem eigenen Teilsatz, beschreibt sie die Zahl nicht und ist
    höchstens eine andere mögliche Kategorie.
    """
    zahlen = _zahlen_im_satz(satz)
    funde, stellung, zwischen, andere, eindeutig = [], "", "", [], True
    frei = 0
    for i, (anfang, ende) in enumerate(zahlen):
        naechste = zahlen[i + 1][0] if i + 1 < len(zahlen) else len(satz)
        davor, danach = _ohne_einschub(satz[frei:anfang], namen), satz[ende:naechste]
        vorn, andere, eindeutig = _kategorien_davor(davor, namen)
        bloecke = _bloecke(danach, _genannte_kategorien(danach, namen))
        hinten = bloecke[0] if bloecke else []
        if len(hinten) > 1 and naechste < len(satz) \
                and RE_VOR_ZAHL.fullmatch(danach[hinten[-1][2]:]):
            # Die nächste Zahl beginnt bei der letzten eigenen Präposition.
            hinten = hinten[:max((k for k in range(1, len(hinten)) if re.search(
                r"\b(?:auf|in|bei|unter|zu|für)\b",
                danach[hinten[k - 1][2]:hinten[k][1]])), default=len(hinten) - 1)]
        elif hinten and not vorn and naechste < len(satz) \
                and RE_TEILSATZGRENZE.search(danach[:hinten[0][1]]) \
                and RE_VOR_ZAHL.fullmatch(danach[hinten[-1][2]:]):
            # „…, 3 negative Äußerungen, aber in 1.2 stehen 7 Äußerungen“
            hinten, bloecke = [], []
        frei = ende
        direkt = hinten and RE_DIREKT_DAHINTER.fullmatch(danach[:hinten[0][1]]) \
            and not any(fund[0].startswith(f"{hinten[0][0]}.") for fund in vorn)
        grenze = RE_TEILSATZGRENZE.search(danach)
        teilsatz = re.split(r"[,;]", davor)[-1] \
            + danach[:grenze.start() if grenze else len(danach)]
        # „In der Arbeitsmappe sind 11 Äußerungen negativ, in 1.1 nur 3 Äußerungen“
        alle = bool(grenze and hinten and grenze.start() < hinten[0][1]
                    and RE_ARBEITSMAPPE.search(teilsatz))
        if vorn and not direkt and RE_GESAMTAUSSAGE.match(
                RE_TEILSATZGRENZE.split(davor[vorn[-1][2]:])[-1]):
            funde, stellung, zwischen, andere, eindeutig = [], "", "", [vorn], True
        elif hinten and not direkt and not vorn \
                and (alle or _im_eigenen_teilsatz(danach, hinten)):
            funde, stellung, zwischen, eindeutig = [], "", "", True
            andere = [] if alle or "gesamt" in teilsatz.casefold() else [hinten]
        elif hinten and (direkt or not vorn):
            funde, stellung, zwischen = hinten, "dahinter", danach[:hinten[0][1]]
            andere = bloecke[1:] if naechste == len(satz) else []
            eindeutig = True
            frei = ende + hinten[-1][2]
        else:
            funde, stellung = vorn, "davor" if vorn else ""
            zwischen = davor[vorn[-1][2]:] if vorn else ""
        if anfang <= position < ende:
            break
    return (_genaueste(funde), stellung, zwischen,
            [_genaueste(block) for block in andere], eindeutig)


def _satz_der_zahl(absatz: str, treffer) -> tuple[str, int]:
    """Satz einer Äußerungszahl und die Position der Zahl darin."""
    zeile, davor, danach = _satzkontext(absatz, treffer)
    anfang = absatz.rfind("\n", 0, treffer.start()) + 1
    vorn = absatz[anfang:treffer.start()]
    # Der Punkt in „1. Name“ beendet keinen Satz.
    gliederung = RE_GLIEDERUNG.match(vorn)
    saetze = RE_SATZENDE.split(vorn[gliederung.end() if gliederung else 0:])
    if len(saetze) > 1:
        vorn = saetze[-1]
    hinten = RE_SATZENDE.split(absatz[treffer.end():anfang + len(zeile)])[0]
    vorn = f"{davor}\n{vorn}"
    return f"{vorn}{treffer.group(0)}{hinten}\n{danach}", len(vorn)


def _teilsatz(satz: str, position: int, namen: dict) -> str:
    """Teilsatz der Äußerungszahl an ``position``.

    In der Rückgabe steht „¤“ für die Zahl, „§“ für jede Kategorie, „¶“ für eine
    weitere Äußerungszahl, die den Teilsatz am Anfang oder Ende begrenzt, und „·“
    für das Komma in „nicht negativ, sondern neutral“.

    Kommas in einer Aufzählung von Kategorien, in einer Klammer und um einen
    Relativsatz trennen ihn nicht: In „Jede der Kategorien 1.1, 1.2 und 2.1
    umfasst 9 Äußerungen“ gehört „jede“ zur Zahl. Eine zweite Äußerungszahl
    trennt ihn: In „18 Äußerungen in 1.1 und 2.1 und je 7 Äußerungen in 1.2 und
    2.2“ gehört „je“ nur zur 7.
    """
    def ersetze(muster: str, anfang: int, ende: int, zeichen: str = " ") -> None:
        nonlocal satz
        if not anfang <= position < ende:
            satz = satz[:anfang] + re.sub(muster, zeichen, satz[anfang:ende]) \
                + satz[ende:]

    zahlen = _zahlen_im_satz(satz)
    funde = _genannte_kategorien(satz, namen)
    for klammer in re.finditer(r"\([^()]*\)", satz):
        ersetze(r"[,;]", *klammer.span())
    for vorher, fund in zip(funde, funde[1:]):
        if RE_AUFZAEHLUNG.fullmatch(satz[vorher[2]:fund[1]]):
            ersetze(r"[,;]", vorher[2], fund[1])
    for _, anfang, ende in funde:
        einschub = RE_RELATIVSATZ.match(satz, ende)
        if einschub:
            ersetze(r"(?s).", *einschub.span())
        ersetze(r"(?s).", anfang, ende, "§")
    # „positiv, negativ und neutral“
    satz = RE_BEWERTUNGSKOMMA.sub(lambda t: t.group(0).replace(",", " "), satz)
    satz = RE_GEGENSATZ.sub("·", satz)
    davor, danach, frei = satz[:position], "", 0
    for i, (anfang, ende) in enumerate(zahlen):
        if anfang <= position < ende:
            davor = "¶" * bool(frei) + satz[frei:anfang]
            danach = satz[ende:]
            if i + 1 < len(zahlen):
                # „je“ direkt vor der nächsten Zahl gehört zu ihr.
                danach = RE_JE_AM_ENDE.sub("", satz[ende:zahlen[i + 1][0]]) + "¶"
            break
        frei = ende
    return re.split(r"[,;]", davor)[-1] + "¤" + re.split(r"[,;]", danach)[0]


def _angabe(teilsatz: str) -> tuple[str, str, str]:
    """Text im Teilsatz, der zur Äußerungszahl „¤“ selbst gehört.

    Rückgabe: der Text vor der Zahl, der dahinter und dessen erstes Satzglied.
    In „¶ nicht negativ und ¤ positiv“ gehört „nicht negativ“ zur vorigen Zahl:
    Davor gilt der Text hinter dem letzten Trenner, in einer Tabellenzeile der
    hinter der vorigen Zelle. Fehlt ein Trenner, gilt er nur, wenn hinter der
    Zahl keine Bewertung steht.
    """
    vorn, _, hinten = teilsatz.partition("¤")
    hinten = hinten.split("|")[0]
    if hinten.endswith("¶"):
        # Ab dem letzten „und“ oder Gedankenstrich gehört der Text zur nächsten Zahl.
        hinten = RE_ANTEIL.sub("", hinten[:-1])
        trenner = list(re.finditer(r"\b(?:und|sowie|aber)\b|\s[–—-]\s", hinten))
        hinten = hinten[:trenner[-1].start()] if trenner else hinten
    dahinter = re.split(r"\b(?:und|sowie|aber)\b(?=.*\d)|\d", hinten)[0]
    if "¶" not in vorn:
        return vorn, hinten, dahinter
    vorn = vorn[vorn.rindex("¶") + 1:]
    if "|" in vorn:
        return vorn.partition("|")[2], hinten, dahinter
    teile = re.split(r"\b(?:und|sowie|aber|doch|sondern|während)\b|[(/\n]|\s[–—-]\s",
                     vorn)
    return (teile[-1] if len(teile) > 1 or not _bewertungen(dahinter) else "",
            hinten, dahinter)


def _angabe_zur_bewertung(teilsatz: str) -> tuple[str, str, str]:
    """Wie ``_angabe``, aber ohne die Tabellenzellen vor einer bewerteten Zahl.

    In „1 Äußerung nicht negativ | ¤ negativ“ gilt die Verneinung nur für die
    vorige Zelle.
    """
    vorn, hinten, dahinter = _angabe(teilsatz)
    return vorn.rpartition("|")[2] if _bewertungen(dahinter) else vorn, hinten, dahinter


def _bewertungen(text: str) -> set[str]:
    """Zeichen der Bewertungen, die der Text im Klartext nennt."""
    return {zeichen for fund in RE_BEWERTUNGSWORT.finditer(text)
            for zeichen, wort in zip(BEWERTUNGSWORT, fund.groups()) if wort}


def _lesarten_der_verneinung(text: str) -> tuple[list[set[str]], bool]:
    """Bewertungen, die eine Angabe mit Verneinung meinen kann, und ob das sicher ist.

    „nicht negativ“ zählt alle anderen Bewertungen, „positiv und nicht negativ“ nur
    die positive. „nicht positiv und negativ“ kann beides verneinen oder nur
    „positiv“. „negativ und nicht belegt“ schränkt „negativ“ weiter ein. Ohne
    Bewertung ist die Liste leer.
    """
    bejaht, verneint, offen, nicht = set(), set(), set(), False
    glieder = re.split(r"\b(und|sowie|oder|noch|aber|jedoch|sondern)\b|·", text)
    for wort, glied in zip([None, *glieder[1::2]], glieder[::2]):
        zeichen = _bewertungen(glied)
        if RE_VERNEINUNG.search(glied) or nicht and wort in ("oder", "noch"):
            verneint, nicht = verneint | zeichen, True
        elif nicht and wort in ("und", "sowie"):
            offen |= zeichen
        elif zeichen:
            bejaht, nicht = bejaht | zeichen, False
    if not bejaht | verneint | offen:
        return [], True
    alle_anderen = set(BEWERTUNGSWORT) - verneint - offen
    if offen:
        return [lesart for lesart in (bejaht | offen, bejaht or alle_anderen)
                if lesart], False
    return [bejaht or alle_anderen], bool(verneint)


def _ganzzahl(text: str) -> int:
    """Zahl ohne ihre Tausenderpunkte."""
    return int(text.replace(".", ""))


def _bezug_der_einheitenzahl(stelle: Stelle, absatz: str, treffer,
                             namen: dict, gesamt: int, bewertet: bool = False
                             ) -> tuple[list, str, str, list, bool]:
    """Kategorien, die eine Äußerungszahl beschreibt.

    Rückgabe wie bei ``_kategorien_im_satz``; der Fundort ist ``davor`` oder
    ``dahinter`` im selben Satz, ``satz`` für die Kategorie der vorigen Zahl,
    ``zeile``, ``titel`` oder leer. Ohne Kategorie im Satz gilt die nächste
    Zeile darüber, die mit einer Kategorie beginnt, sonst der Titel. Spricht der
    Teilsatz von der ganzen Arbeitsmappe, gilt keine Kategorie.
    """
    satz, position = _satz_der_zahl(absatz, treffer)
    im_satz = _kategorien_im_satz(satz, position, namen)
    andere = im_satz[3]
    davor, dahinter, _ = _angabe(_teilsatz(satz, position, namen))
    # In „In 1.1 sind 3 negative Äußerungen und 10 positive Äußerungen in 1.2“ gilt
    # die 1.2 nur für die letzte Zahl der Aufzählung …
    schluss = position + len(treffer.group(0))
    erste, letzte = next(zahl for zahl in _zahlen_im_satz(satz)
                         if zahl[0] <= position < zahl[1])
    if schluss < letzte and im_satz[1] == "dahinter":
        einheit = RE_EINHEITENWORT.search(treffer.group(0))
        allein = _bezug_der_einheitenzahl(
            stelle, absatz[:treffer.end()] + " Äußerungen" * (not einheit),
            treffer, namen, gesamt, bewertet)
        eigener = allein[1] == "davor" or RE_ARBEITSMAPPE.search(davor)
        if eigener and einheit and allein[0] != im_satz[0]:
            return allein if erste == position else (
                *allein[:3], [*allein[3], im_satz[0]], True)
        if allein[0] and allein[0] != im_satz[0]:
            return *im_satz[:3], [*andere, allein[0]], True
    # … und in „In 1.1 sind 3 negative Äußerungen und 4 positive Äußerungen in der
    # Arbeitsmappe“ gehört nur die letzte Zahl zur ganzen Arbeitsmappe.
    arbeitsmappe = bool(RE_ARBEITSMAPPE.search(f"{davor}¤{dahinter}")) \
        and "§" not in davor + dahinter or erste < position and schluss == letzte \
        and bool(re.match(rf"(?:\s+(?:sind|\w+en))?\s*{RE_ARBEITSMAPPE.pattern}",
                          satz[schluss:], re.IGNORECASE))
    if im_satz[0] and not arbeitsmappe:
        return im_satz
    # „In 1.1 sind 3 von 9 Äußerungen negativ und 1 von 9 Äußerungen positiv“:
    # Die zweite 9 zählt dieselben Äußerungen wie die erste.
    if arbeitsmappe:
        andere = [*andere, im_satz[0]] if im_satz[0] else andere
    elif _ganzzahl(treffer.group(1)) != gesamt and RE_ANTEIL.search(satz[:position]):
        for vorige in reversed(list(RE_EINHEITEN.finditer(satz[:position]))):
            if vorige.group(1) != treffer.group(1):
                break
            bezug = _kategorien_im_satz(satz, vorige.start(), namen)
            if bezug[0]:
                return bezug
    # „In 1.1 sind 3 Äußerungen negativ und 2 Äußerungen neutral“: Auch die zweite
    # bewertete Zahl gehört zu 1.1, solange der Satz nicht zur Gesamtzahl wechselt.
    # Hinter einem Semikolon ist 1.1 nur eine andere mögliche Kategorie.
    elif bewertet:
        frei, semikolon = position, False
        for anfang, ende in reversed(_zahlen_im_satz(satz)):
            if ende > position:
                continue
            arbeitsmappe = bool(RE_ARBEITSMAPPE.search(satz[ende:frei]))
            if arbeitsmappe or "gesamt" in satz[ende:frei].casefold():
                break
            semikolon = semikolon or ";" in satz[ende:frei]
            bezug = _kategorien_im_satz(satz, anfang, namen)
            if bezug[0] and semikolon:
                andere = [*andere, bezug[0]]
                break
            if bezug[0]:
                return bezug[0], "satz", "", [], True
            frei = anfang
        else:
            arbeitsmappe = bool(RE_ARBEITSMAPPE.search(satz[:frei]))
    anfang = absatz.rfind("\n", 0, treffer.start()) + 1
    zeilen = stelle.davor + absatz[:anfang].splitlines()
    for i in reversed(range(len(zeilen))):
        # Nummer und Name können in zwei Tabellenzellen stehen.
        kategorien = _kategorien_am_anfang("\n".join(zeilen[i:i + 2]), namen)
        if kategorien:
            fundort = "zeile"
            break
    else:
        kategorien = _genaueste(_genannte_kategorien(stelle.titel, namen))
        if len(kategorien) != 1:
            kategorien = _kategorien_am_anfang(stelle.titel, namen)
        fundort = "titel" if kategorien else ""
    if arbeitsmappe:
        # „In der Arbeitsmappe sind 3 Äußerungen negativ“ unter der Überschrift 1.1
        return [], "", "", [*andere, kategorien] if kategorien else andere, True
    return kategorien, fundort, "", andere, True


def _rolle_der_gesamtzahl(vorspann: str, dahinter: str, fundort: str,
                          zwischen: str, kategorien: list[str], namen: dict) -> str:
    """Sagt, worauf sich eine Zahl bezieht, die der Gesamtzahl entspricht.

    ``gesamt``: Der Satz nennt sie als Gesamtzahl („ein Drittel der 32
    Äußerungen“). ``kategorie``: Er schreibt sie der Kategorie zu („die 32
    Äußerungen in 1.1“). ``unklar``: Beides ist möglich.
    """
    wort = RE_VOR_GESAMTZAHL.search(vorspann)
    if fundort not in IM_SATZ:
        return "gesamt" if wort and not wort["artikel"] else "unklar"
    if re.search(r"[,;]", zwischen) and not zwischen.rstrip().endswith(":"):
        return "gesamt" if wort else "unklar"
    direkt = fundort == "dahinter" and RE_DIREKT_DAHINTER.fullmatch(zwischen)
    if fundort == "dahinter" and not direkt and any(
            fund[0] not in kategorien
            for fund in _genannte_kategorien(dahinter, namen)):
        return "gesamt" if wort else "unklar"
    zugeordnet = bool(direkt) or fundort == "davor"
    if not wort:
        return "kategorie"
    if wort["artikel"]:
        zugeordnet = zugeordnet or bool(RE_ZUORDNUNG.fullmatch(zwischen))
    elif not RE_ANZAHL_VON.search(vorspann):
        if wort["genitiv"] and direkt and not wort["insgesamt"]:
            return "unklar"
        zugeordnet = bool(direkt) and not wort["insgesamt"]
    return "kategorie" if zugeordnet else "gesamt"


def _aeusserungen(ebene2: dict, kategorien, zeichen=("gesamt",)) -> int:
    """Äußerungen mit diesen Bewertungen, ohne Kategorie in der ganzen Mappe.

    Eine Hauptkategorie zählt ihre Unterkategorien mit.
    """
    return sum(werte[z] for nummer, werte in ebene2.items() for z in zeichen
               if not kategorien or any(f"{nummer}.".startswith(f"{k}.")
                                        for k in kategorien))


def _weitere_angaben(stelle: Stelle, absatz: str, teilsatz: str,
                     kontext: dict) -> bool:
    """Prüft, ob etwas die Zahl neben Kategorie und Bewertung weiter eingrenzt.

    Das ist ein Wort im Teilsatz, das nicht in ``OHNE_EINSCHRAENKUNG`` steht („3
    von ¤ aus der Frühschicht“), oder eine Perspektivgruppe im Absatz.
    """
    vorn, hinten = teilsatz.partition("¤")[0], _angabe(teilsatz)[1]
    for name in kontext["namen"].values():
        vorn = re.sub(f"(?<=§)(?:{name.pattern})", " ", vorn, flags=re.IGNORECASE)
    text = f"{RE_ANTEIL.sub(' ', vorn)}¤{hinten}"
    for muster in RE_ARBEITSMAPPE, RE_VERNEINUNG, RE_BEWERTUNGSWORT:
        text = muster.sub(" ", text)
    return any(wort.casefold() not in OHNE_EINSCHRAENKUNG
               for wort in re.findall(r"\w+", text)) or bool(
        _genannte_gruppen(f"{stelle.titel}\n{absatz}", kontext["registry"] or {}))


def _bewertung_des_anteils(stelle: Stelle, absatz: str, teilsatz: str,
                           kontext: dict) -> tuple[set[str], bool]:
    """Bewertungen, die eine Angabe wie „3 von 9 Äußerungen“ zählt.

    Es gelten die Wörter hinter der Angabe, sonst die davor: „3 von ¤ negativ
    und 1 von ¤ positiv“, „Negativ sind 3 von ¤“. Eine verneinte Bewertung zählt
    nicht. Der zweite Wert ist falsch, sobald weitere Angaben die Zahl eingrenzen
    können.
    """
    vorn, hinten, dahinter = _angabe_zur_bewertung(teilsatz)
    if RE_VERNEINUNG.search(vorn + dahinter) or RE_VERNEINUNG.search(hinten) \
            and not _bewertungen(dahinter):
        return set(), False
    # „Positiv und negativ sind 4 von ¤“, aber „1.1 ist negativ und umfasst ¤“
    direkt = re.split(r"\b(?:und|sowie|aber)\b", vorn)[-1]
    zeichen = _bewertungen(dahinter) or _bewertungen(direkt) and _bewertungen(vorn)
    return zeichen, _bewertungen(direkt + dahinter) <= zeichen \
        and not _weitere_angaben(stelle, absatz, teilsatz, kontext)


def _unvollstaendig(stelle: Stelle, gefunden: str) -> K.Befund:
    """Warnung zu „3 von 9 Äußerungen aus der Fertigung sind negativ“."""
    return K.Befund(
        "zaehl", "warnung", stelle.ort,
        f"{gefunden!r} ist nicht vollständig gegengeprüft.",
        "Die Zahl passt zum Sheet Aussagen. Der Absatz enthält aber weitere "
        "Angaben, etwa eine Gruppe, die das Gate dabei nicht auswertet. Prüfe die "
        "Zahl von Hand oder nenne Zahl, Kategorie und Bewertung in einem eigenen "
        "Satz.")


def _pruefe_anteil(stelle: Stelle, absatz: str, treffer, kategorien: list[str],
                   kontext: dict, titel: list[str] = (),
                   zaehlt: tuple = ("gesamt",)) -> K.Befund | None:
    """Prüft die 3 in „3 von 9 Äußerungen“, wenn die 9 schon geprüft ist.

    Die 9 zählt die Äußerungen in ``kategorien``, ohne Kategorie die in der
    ganzen Arbeitsmappe. Dann kann die 3 auch zu ``titel`` gehören, der
    Kategorie der Überschrift. Nennt der Teilsatz eine Bewertung, vergleicht das
    Gate die 3 mit deren Äußerungen. Zählt schon die 9 nur bewertete Äußerungen
    (``zaehlt``), bleibt die 3 offen.
    """
    anteil = RE_ANTEIL.search(absatz[:treffer.start()])
    if not anteil:
        return None
    x, n = _ganzzahl(anteil.group(1)), _ganzzahl(treffer.group(1))
    gefunden = " ".join(absatz[anteil.start():treffer.end()].split())
    if x > n:
        # „Fassung 2026 der 32 Äußerungen“ nennt keinen Anteil.
        return K.Befund(
            "zaehl", "fehler", stelle.ort,
            f"{gefunden!r} nennt mehr Äußerungen, als es gibt."
        ) if re.search(r"\svon\s", anteil.group(0), re.IGNORECASE) else None

    teilsatz = _teilsatz(*_satz_der_zahl(absatz, treffer), kontext["namen"])
    zeichen, eindeutig = _bewertung_des_anteils(stelle, absatz, teilsatz, kontext) \
        if zaehlt == ("gesamt",) else (set(), False)
    ebene2 = kontext["ebene2"]
    # „je 3 von 9 Äußerungen in 1.1 und 2.1“ gilt für jede Kategorie einzeln.
    einzeln = len(kategorien) > 1 and n != _aeusserungen(ebene2, kategorien)
    soll = [_aeusserungen(ebene2, auswahl, zeichen)
            for auswahl in ([[k] for k in kategorien] if einzeln else [kategorien])]
    if zeichen and set(soll) == {x} or \
            titel and x == _aeusserungen(ebene2, titel, zeichen or zaehlt):
        if zeichen and not eindeutig:
            return _unvollstaendig(stelle, gefunden)
        return K.Befund(
            "zaehl", "warnung", stelle.ort,
            f"{gefunden!r} zählt einen Teil der Äußerungen.",
            "Das Ergebnisdokument nennt Äußerungen nur als Gesamtzahl. Befunde "
            "stehen als 'X von N Personen'.") if stelle.artefakt == "Deck" else None
    if not zeichen:
        return K.Befund(
            "zaehl", "warnung", stelle.ort,
            f"Die {anteil.group(1)} in {gefunden!r} ist nicht gegengeprüft.",
            "Das Gate vergleicht sie nur, wenn derselbe Teilsatz eine Bewertung "
            "nennt (positiv, negativ, neutral, Veränderungswunsch). Prüfe sie "
            "von Hand.")
    return K.Befund(
        "zaehl", "fehler" if eindeutig else "warnung",
        stelle.ort,
        f"{gefunden!r} passt nicht zu den Bewertungen im Sheet Aussagen.",
        f"Mit {' oder '.join(z for z in BEWERTUNGSWORT if z in zeichen)} bewertet: "
        + ("je Kategorie " if einzeln else "") + ", ".join(map(str, soll))
        + (f" in {', '.join(kategorien)}." if kategorien else " insgesamt."))


def _bewertung_der_vorigen_zahl(davor: str, kontext: dict) -> set[str]:
    """Zeichen der Bewertung bei der letzten Äußerungszahl in ``davor``."""
    zahlen = list(RE_EINHEITEN.finditer(davor))
    if not zahlen:
        return set()
    vorn, _, dahinter = _angabe_zur_bewertung(
        _teilsatz(davor, zahlen[-1].start(), kontext["namen"]))
    return _bewertungen(zahlen[-1].group(0)) or (
        set() if RE_VERNEINUNG.search(vorn + dahinter)
        else _bewertungen(dahinter) or _bewertungen(vorn))


def _pruefe_einheitenzahl(stelle: Stelle, absatz: str, treffer,
                          kontext: dict) -> K.Befund | None:
    """Prüft eine Äußerungszahl gegen die Arbeitsmappe.

    „3 negative Äußerungen“ zählt nur die negativen. Steht die Bewertung nicht
    direkt dabei („In 1.1 sind 3 Äußerungen negativ“, „1.1 umfasst 9 Äußerungen
    und ist kritisch“), kann die Zahl alle Äußerungen meinen oder nur die so
    bewerteten.
    """
    direkt = _bewertungen(treffer.group(0))
    if direkt:
        return _vergleiche_einheitenzahl(stelle, absatz, treffer, kontext, direkt)
    alle = _vergleiche_einheitenzahl(stelle, absatz, treffer, kontext)
    satz, position = _satz_der_zahl(absatz, treffer)
    teilsatz = _teilsatz(satz, position, kontext["namen"])
    if RE_ANTEIL.search(absatz[:treffer.start()]):
        return alle
    zeichen, eindeutig = _bewertung_des_anteils(stelle, absatz, teilsatz, kontext)
    davor, _, dahinter = _angabe_zur_bewertung(teilsatz)
    gefunden = " ".join(treffer.group(0).split())
    if not zeichen and RE_VERNEINUNG.search(davor + dahinter):
        lesarten, sicher = _lesarten_der_verneinung(f"{davor}¤{dahinter}")
        if not lesarten and _bewertungen(teilsatz):
            # „3 Äußerungen sind negativ und 6 Äußerungen nicht“
            lesarten = [set(BEWERTUNGSWORT) - _bewertungen(teilsatz)]
        if not sicher and alle and alle.blockierend:
            befunde = [_vergleiche_einheitenzahl(stelle, absatz, treffer, kontext, z)
                       for z in lesarten]
            return befunde[0] if all(b and b.blockierend for b in befunde) \
                else K.Befund(
                    "zaehl", "warnung", stelle.ort,
                    f"{gefunden!r} ist nicht vollständig gegengeprüft.",
                    "Der Satz lässt offen, was die Verneinung ausschließt. Nenne "
                    "die gezählten Bewertungen ohne „nicht“.")
        zeichen = lesarten[0] if lesarten else set()
        # In „Keine der 9 Äußerungen ist positiv“ zählt die 9 alle Äußerungen.
        eindeutig = "kein" not in davor.casefold() and not _weitere_angaben(
            stelle, absatz, teilsatz, kontext)
    if not zeichen:
        # „In 1.1 sind 3 Äußerungen negativ, in 1.2 sind es 2 Äußerungen“
        if alle and alle.blockierend:
            zeichen = _bewertung_der_vorigen_zahl(satz[:position], kontext)
        bewertet = zeichen and _vergleiche_einheitenzahl(
            stelle, absatz, treffer, kontext, zeichen)
        if not zeichen or bewertet and bewertet.blockierend:
            return alle
        return bewertet or K.Befund(
            "zaehl", "warnung", stelle.ort,
            f"{gefunden!r} passt nur zu der Bewertung, die bei der vorigen Zahl steht.",
            f"{alle.text} Nenne die Bewertung bei jeder Zahl.")
    bewertet = _vergleiche_einheitenzahl(stelle, absatz, treffer, kontext, zeichen)
    if not (bewertet and bewertet.blockierend) or alle and alle.blockierend:
        return bewertet
    if not eindeutig:
        return alle
    return K.Befund(
        "zaehl", "warnung", stelle.ort,
        f"{gefunden!r} zählt alle Äußerungen, nicht nur die so bewerteten.",
        f"{bewertet.text} Trenne die Gesamtzahl und die Bewertung im Satz.")


def _vergleiche_einheitenzahl(stelle: Stelle, absatz: str, treffer, kontext: dict,
                              bewertungen=()) -> K.Befund | None:
    """Vergleicht eine Äußerungszahl mit der Gesamtzahl oder der ihrer Kategorie.

    Mit ``bewertungen`` zählen nur die Äußerungen mit diesen Zeichen.
    """
    zaehlt = tuple(z for z in BEWERTUNGSWORT if z in bewertungen) or ("gesamt",)
    gesamt = _aeusserungen(kontext["ebene2"], [], zaehlt) if bewertungen \
        else kontext["einheiten"]
    zahl = _ganzzahl(treffer.group(1))
    gefunden = " ".join(treffer.group(0).split())
    namen = kontext["namen"]
    kategorien, fundort, zwischen, andere, eindeutig = _bezug_der_einheitenzahl(
        stelle, absatz, treffer, namen, gesamt, bool(bewertungen))
    art = f"mit „{'“ oder „'.join(zaehlt)}“ bewertete Äußerungen" if bewertungen \
        else "Äußerungen"
    teilsatz = _teilsatz(*_satz_der_zahl(absatz, treffer), namen)

    def befund(schwere, text, detail=""):
        return K.Befund("zaehl", schwere, stelle.ort, text, detail)

    def anzahl(kategorie: str) -> int:
        return _aeusserungen(kontext["ebene2"], [kategorie], zaehlt)

    def eingegrenzt() -> bool:
        """Sagt, ob der Satz die bewerteten Äußerungen weiter eingrenzt."""
        return bool(bewertungen) and _weitere_angaben(
            stelle, absatz, teilsatz, kontext)

    if not kategorien and zahl != gesamt:
        for block in andere:
            if zahl == sum(map(anzahl, block)):
                return befund(
                    "warnung", f"{gefunden!r} passt zu Kategorie {', '.join(block)}, "
                               "der Satz schreibt die Zahl ihr aber nicht zu.",
                    f"Im Sheet Aussagen stehen insgesamt {gesamt} {art}. Prüfe "
                    "die Zahl oder nenne sie direkt bei ihrer Kategorie.")
    im_deck = befund(
        "warnung",
        f"{gefunden!r} zählt {'bewertete ' * bool(bewertungen)}Äußerungen"
        f"{' einer Kategorie' * bool(kategorien)}.",
        "Das Ergebnisdokument nennt Äußerungen nur als Gesamtzahl. Befunde "
        "stehen als 'X von N Personen'.") if stelle.artefakt == "Deck" else None
    if not kategorien and zahl == gesamt:
        return _pruefe_anteil(
            stelle, absatz, treffer, [], kontext, zaehlt=zaehlt
        ) or (im_deck if bewertungen else None)
    if not kategorien:
        return befund(
            "warnung" if zahl < gesamt and eingegrenzt() else "fehler",
            f"Die genannte Zahl {gefunden!r} entspricht nicht der "
            f"Zeilenzahl im Sheet Aussagen ({gesamt}{f' {art}' * bool(bewertungen)}).",
            "Zählt sie die Äußerungen einer Kategorie, nenne deren Nummer.")

    je_kategorie = [anzahl(kategorie) for kategorie in kategorien]
    aufzaehlung = ", ".join(kategorien)
    vorspann = absatz[:treffer.start()]
    vor_zahl, _, nach_zahl = teilsatz.partition("¤")
    einzeln = len(kategorien) > 1 and bool(RE_JE_KATEGORIE.search(
        f"{RE_ANTEIL.sub('', vor_zahl)}¤{nach_zahl}"))
    if einzeln:
        soll = set(je_kategorie) if len(set(je_kategorie)) == 1 else set()
        soll_text = "je Kategorie " + ", ".join(map(str, je_kategorie)) + f" {art}"
    else:
        soll = {sum(je_kategorie)}
        soll_text = "zusammen " * (len(kategorien) > 1) \
            + f"{sum(je_kategorie)} {art}"
    anteil = RE_ANTEIL.search(vorspann)
    eingeschraenkt = False
    if anteil and zahl == gesamt and fundort in IM_SATZ:
        zahl = _ganzzahl(anteil.group(1))
        gefunden = " ".join(absatz[anteil.start():treffer.end()].split())
        # „In 1.1 sind 3 von 32 Äußerungen negativ“
        zeichen, nur_bewertung = _bewertung_des_anteils(
            stelle, absatz, teilsatz, kontext) if not bewertungen else (set(), True)
        if zeichen:
            bewertet = [_aeusserungen(kontext["ebene2"], [k], zeichen)
                        for k in kategorien] if einzeln else [
                _aeusserungen(kontext["ebene2"], kategorien, zeichen)]
            soll_text += ", davon passend bewertet " + ", ".join(map(str, bewertet))
            bewertet = set(bewertet) if len(set(bewertet)) == 1 else set()
            soll = bewertet if nur_bewertung else soll | bewertet
            eingeschraenkt = not nur_bewertung
            if eingeschraenkt and zahl not in soll and zahl < max(bewertet, default=0):
                return befund(
                    "warnung", f"{gefunden!r} passt nicht zu den Bewertungen im "
                               f"Sheet Aussagen. Kategorie {aufzaehlung} hat "
                               f"{soll_text}.",
                    "Der Absatz schränkt die Angabe weiter ein, etwa auf eine "
                    "Gruppe. Prüfe sie von Hand.")
    elif zahl == gesamt and zahl not in soll:
        rolle = _rolle_der_gesamtzahl(
            vorspann, RE_SATZENDE.split(absatz[treffer.end():])[0], fundort,
            zwischen, kategorien, namen)
        if rolle == "gesamt" or rolle == "unklar" and "gesamt" in teilsatz.casefold():
            return _pruefe_anteil(
                stelle, absatz, treffer, [], kontext, kategorien, zaehlt)
        if rolle == "unklar":
            return befund(
                "warnung",
                f"{gefunden!r} ist die Gesamtzahl, steht aber bei Kategorie "
                f"{aufzaehlung} ({soll_text}).",
                "Kennzeichne die Gesamtzahl, etwa mit „insgesamt“.")
    alle = sorted(_genaueste([(k,) for block in [*andere, kategorien] for k in block]),
                  key=K.kat_sortkey)
    if andere and (zahl in soll and not eindeutig or zahl not in soll and zahl in (
            sum(map(anzahl, block)) for block in [*andere, alle])):
        return befund(
            "warnung", f"Der Satz nennt neben {gefunden!r} mehrere Kategorien "
                       f"({', '.join(alle)}), die Zuordnung ist unklar.",
            "Zugeordnet hat das Gate die Zahl zu Kategorie "
            f"{aufzaehlung} ({soll_text}). Prüfe sie oder nenne Zahl und "
            "Kategorie in einem eigenen Satz.")
    if zahl not in soll:
        # „In 1.1 sind 3 Äußerungen negativ, in den übrigen Kategorien sind
        # 8 Äußerungen negativ“: Die 8 zählt nicht sicher zu 1.1.
        grenze = gesamt if fundort == "satz" else max(soll, default=0)
        return befund(
            "warnung" if zahl < grenze and eingegrenzt() else "fehler",
            f"Die genannte Zahl {gefunden!r} passt nicht zu Kategorie "
            f"{aufzaehlung} ({soll_text}).",
            "Gilt die Zahl für jede Kategorie einzeln, schreibe „je "
            f"{gefunden}“." if zahl in je_kategorie and len(kategorien) > 1
            and not einzeln else
            f"Im Sheet Aussagen stehen insgesamt {gesamt} {art}."
            + " Ist die Gesamtzahl gemeint, schreibe „von insgesamt "
              f"{gesamt} Äußerungen“." * (zahl == gesamt and not bewertungen))
    if eingeschraenkt or bewertungen and _genannte_gruppen(
            f"{stelle.titel}\n{absatz}", kontext["registry"] or {}):
        return _unvollstaendig(stelle, gefunden)
    # Bei „9 von 32 Äußerungen in 1.1“ ist die 9 schon verglichen.
    if not (anteil and _ganzzahl(treffer.group(1)) == gesamt and fundort in IM_SATZ):
        teil = _pruefe_anteil(
            stelle, absatz, treffer, kategorien, kontext, zaehlt=zaehlt)
        if teil:
            return teil
    return im_deck


def _in_kopfdaten(absatz: str, treffer) -> bool:
    """Erkennt zwei Zeilen mit Kopfdaten: „Stand: 5“ und „Aussagen: 23“."""
    return "\n" in treffer.group(0) and \
        bool(re.match(r"\s*[:\d]", absatz[treffer.end():]))


def gate_zaehl(stellen: list[Stelle], kontext: dict) -> list[K.Befund]:
    """Vergleicht die Zahlen der Artefakte mit der Arbeitsmappe.

    Zahlen in wörtlichen Zitaten beschreiben die Erfahrung der Befragten, nicht
    die Auswertung. Sie bleiben außen vor; ob das Zitat stimmt, prüft das
    Zitat-Gate.
    """
    befunde: list[K.Befund] = []
    bekannte = set(kontext["kategorien"])
    n_personen = kontext["n"]
    ebene1 = kontext["ebene1"]
    ebene3 = kontext["ebene3"]
    gruppen = kontext["registry"] or {}

    for stelle in stellen:
        absatz = ohne_zitate(stelle.absatz, ZITAT_MINDESTLAENGE)
        verbraucht = []
        delta = _delta_kontext(stelle)

        for treffer in RE_ZAEHLZEILE.finditer(absatz):
            verbraucht.append(treffer.span())
            x, n = int(treffer.group(1)), int(treffer.group(2))
            hat_personen = bool(treffer.group(3))
            a, b, c, d = (int(treffer.group(i)) for i in (4, 5, 6, 7))
            ist = {"personen": x, "+": a, "-": b, "o": c, ">": d}
            gefunden = " ".join(treffer.group(0).split())
            gruppe, hinweis = (
                _gruppen_bezugsgroesse(stelle, absatz, treffer, gruppen, n)
                if n != n_personen else (None, ""))

            # Delta-Kontext nimmt die Zählzeile unabhängig vom Nenner aus. Eine
            # Neucodierung ändert die Bewertungszahlen, ohne N zu ändern; die
            # alte Zählzeile einer Delta-Folie ist dann trotz gleichem N nicht
            # gegen die aktuelle Mappe zu prüfen (gates.md Abschnitt 3). Die
            # Plausibilitätsprüfung max(a, b, c, d) <= X <= N bleibt davor.
            if gruppe or delta:
                if not K.zaehlzeile_plausibel(ist, n):
                    befunde.append(K.Befund(
                        "zaehl", "fehler", stelle.ort,
                        "Die Zählzeile verletzt max(a, b, c, d) <= X <= N.", gefunden))
                elif gruppe:
                    befunde.append(K.Befund(
                        "zaehl", "warnung", stelle.ort,
                        f"Zählzeile mit der Bezugsgröße der Perspektivgruppe "
                        f"{gruppe!r}; sie wird nicht gegen die Gesamtstichprobe geprüft.",
                        f"{gefunden}. {hinweis}" if hinweis else gefunden))
                else:
                    befunde.append(K.Befund(
                        "zaehl", "warnung", stelle.ort,
                        "Zählzeile eines früheren Standes im Delta-Kontext; sie wird "
                        "nicht gegen die Arbeitsmappe geprüft.", gefunden))
                continue

            if not hat_personen:
                befunde.append(K.Befund(
                    "zaehl", "warnung", stelle.ort,
                    "Die Zählzeile nennt die Zähleinheit nicht.",
                    f"Format ist 'X von N Personen (a +, b -, c o, d >)': {gefunden!r}"))
            if n != n_personen:
                befunde.append(K.Befund(
                    "zaehl", "fehler", stelle.ort,
                    f"Die Zählzeile nennt N = {n}, die Arbeitsmappe {n_personen}.",
                    gefunden))
            if not K.zaehlzeile_plausibel(ist, max(n, n_personen)):
                befunde.append(K.Befund(
                    "zaehl", "fehler", stelle.ort,
                    "Die Zählzeile verletzt max(a, b, c, d) <= X <= N.", gefunden))

            kandidaten, eindeutig = _kategorien_der_zaehlzeile(
                stelle, absatz[:treffer.start()], bekannte)
            passend = [k for k in kandidaten
                       if all(ebene3[k][s] == ist[s]
                              for s in ("personen", "+", "-", "o", ">"))]
            if passend:
                if not eindeutig:
                    befunde.append(K.Befund(
                        "zaehl", "warnung", stelle.ort,
                        f"Die Zählzeile passt zu {', '.join(passend)}, die Zuordnung "
                        "ist aber nicht eindeutig.",
                        f"Im Umfeld stehen {', '.join(kandidaten)}. Setze die "
                        "Nummer der Unterkategorie in dasselbe Textfeld direkt "
                        f"über die Zählzeile: {gefunden!r}"))
                continue
            if not kandidaten:
                befunde.append(K.Befund(
                    "zaehl", "warnung", stelle.ort,
                    "Zu dieser Zählzeile ließ sich keine Kategoriennummer "
                    "zuordnen; sie wurde nicht gegengeprüft.", gefunden))
                continue
            erwartet = "; ".join(
                f"{k}: " + K.zaehlzeile(ebene3[k], n_personen) for k in kandidaten)
            befunde.append(K.Befund(
                "zaehl", "fehler", stelle.ort,
                f"Zählzeile stimmt nicht mit der Arbeitsmappe überein: {gefunden!r}.",
                f"Berechnet für {erwartet}"))

        for treffer in RE_VON.finditer(absatz):
            if any(start <= treffer.start() < ende for start, ende in verbraucht):
                continue
            x, n = int(treffer.group(1)), int(treffer.group(2))
            gefunden = " ".join(treffer.group(0).split())
            einheiten = RE_EINHEITEN.match(absatz, treffer.start(2))
            if einheiten and not _in_kopfdaten(absatz, einheiten):
                # „3 von 9 Äußerungen in 1.1“ prüft _pruefe_einheitenzahl.
                continue
            andere = RE_ANDERE_EINHEIT.match(absatz, treffer.end())
            if andere:
                befunde.append(K.Befund(
                    "zaehl", "warnung", stelle.ort,
                    f"{(gefunden + andere.group(0))!r} zählt keine Personen und "
                    "ist nicht gegengeprüft.", "Prüfe beide Zahlen von Hand."))
                continue
            if n != n_personen:
                gruppe, hinweis = _gruppen_bezugsgroesse(
                    stelle, absatz, treffer, gruppen, n)
                if gruppe:
                    if x > n:
                        befunde.append(K.Befund(
                            "zaehl", "fehler", stelle.ort,
                            f"{gefunden!r} nennt mehr Personen als die "
                            f"Perspektivgruppe {gruppe!r} umfasst."))
                    elif hinweis:
                        befunde.append(K.Befund(
                            "zaehl", "warnung", stelle.ort,
                            f"Die Bezugsgröße {gefunden!r} passt zur "
                            f"Perspektivgruppe {gruppe!r}, die Zuordnung ist aber "
                            "nicht eindeutig.", hinweis))
                    continue
                if delta:
                    befunde.append(K.Befund(
                        "zaehl", "warnung", stelle.ort,
                        f"Bezugsgröße {gefunden!r} eines früheren Standes im "
                        "Delta-Kontext; sie wird nicht gegen die Arbeitsmappe geprüft."))
                    continue
                befunde.append(K.Befund(
                    "zaehl", "fehler", stelle.ort,
                    f"Bezugsgröße {gefunden!r} weicht von N = {n_personen} ab.",
                    "Im ganzen Dokument gilt dieselbe Bezugsgröße. Zulässige "
                    "Ausnahmen: die Größe einer im Umfeld genannten "
                    "Perspektivgruppe und Zahlen in einem Delta-Abschnitt. Zählt "
                    f"die Angabe Äußerungen, schreibe „{gefunden} Äußerungen“."))
                continue
            if x > n:
                befunde.append(K.Befund(
                    "zaehl", "fehler", stelle.ort,
                    f"{gefunden!r} nennt mehr Personen als die Stichprobe umfasst."))
                continue
            # Es gilt die Nummer derselben Zeile, sonst die im selben Satz.
            treffer_kat = next(filter(None, (
                [t for t in RE_KATNUMMER.findall(teil) if t in bekannte]
                for teil in _satzkontext(absatz, treffer))), [])
            if len(treffer_kat) == 1:
                kategorie = treffer_kat[0]
                if x > ebene1[kategorie]:
                    befunde.append(K.Befund(
                        "zaehl", "fehler", stelle.ort,
                        f"{gefunden!r} übersteigt die Personenzahl der Kategorie "
                        f"{kategorie} ({ebene1[kategorie]} von {n_personen}).",
                        "Ein Unterthema kann nicht mehr Personen umfassen als "
                        "seine Kategorie."))

        for treffer in RE_EINHEITEN.finditer(absatz):
            roh = treffer.group(1).replace(".", "")
            if not roh.isdigit():
                continue
            if _in_kopfdaten(absatz, treffer):
                continue
            befund = _pruefe_einheitenzahl(stelle, absatz, treffer, kontext)
            if befund and befund.blockierend and delta:
                gefunden = " ".join(treffer.group(0).split())
                befund = K.Befund(
                    "zaehl", "warnung", stelle.ort,
                    f"Die Zahl {gefunden!r} stammt aus einem früheren "
                    "Stand und steht im Delta-Kontext; sie wird nicht gegen die "
                    "Arbeitsmappe geprüft.")
            if befund:
                befunde.append(befund)

        for treffer in RE_NICHT_VERGLICHEN.finditer(absatz):
            if not RE_EINHEITEN.match(absatz, treffer.start()):
                befunde.append(K.Befund(
                    "zaehl", "warnung", stelle.ort,
                    f"{' '.join(treffer.group(0).split())!r} ist nicht gegengeprüft.",
                    "Das Gate vergleicht nur Zahlen direkt vor „Äußerungen“ oder vor "
                    "einer Bewertung wie „negative Äußerungen“. Prüfe die Zahl von "
                    "Hand."))

        ausserhalb = ohne_zitate(stelle.absatz)
        if re.search(r"\d\s*(%|Prozent)", ausserhalb):
            befunde.append(K.Befund(
                "zaehl", "warnung", stelle.ort,
                "Prozentangabe außerhalb eines Zitats.",
                "Befunde werden ausschließlich in Rohwerten X von N ausgewiesen. "
                "Zulässig sind nur Prozentzahlen, die die Befragten selbst nennen."))
    return befunde


# ---------------------------------------------------------------------------
# Zitat-Gate
# ---------------------------------------------------------------------------

def _bester_treffer(zitat_norm: str, zitat_kern: str, eintraege):
    """Sucht die ähnlichste Zeile; liefert Eintrag und Ähnlichkeitswert."""
    bester, bestwert = None, 0.0
    for eintrag in eintraege:
        wert = max(K.aehnlichkeit(zitat_norm, eintrag["norm"]),
                   K.aehnlichkeit(zitat_kern, eintrag["kern"]),
                   K.aehnlichkeit(zitat_kern, eintrag["kern_ohne_klammern"]))
        if wert > bestwert:
            bester, bestwert = eintrag, wert
    return bester, bestwert


def _neue_inhaltswoerter(zitat: str, eintrag) -> list[str]:
    """Inhaltstragende Wörter des Zitats, die in der Ursprungszeile fehlen.

    Klammerinhalte des Zitats bleiben außen vor: eckige Klammern sind erlaubte
    Redaktion (generalisierte Rollen- und Kontextangaben) und keine
    Substitution. Bleibt nach diesem Abzug ein neues inhaltstragendes Wort
    übrig, wurde ein Begriff ersetzt und nicht bloß getilgt.
    """
    neu = K.inhaltswoerter(K.ohne_klammern(zitat)) - K.inhaltswoerter(eintrag["text"])
    return sorted(neu)


def _teile_in_folge(teile: list[str], eintrag) -> bool:
    """Prüft, ob alle Teilstücke zusammenhängend und in Reihenfolge vorkommen."""
    teile = [t for t in map(K.nur_wortkern, teile) if t]
    if not teile:
        return False
    for basis in (eintrag["kern"], eintrag["kern_ohne_klammern"]):
        # Leerzeichen halten die Wortgrenzen: „ein Problem“ steht nicht in
        # „kein Problem“.
        basis = f" {basis} "
        position = 0
        for teil in teile:
            gefunden = basis.find(f" {teil} ", position)
            if gefunden < 0:
                break
            position = gefunden + len(teil) + 1
        else:
            return True
    return False


def _ist_kuerzung(zitat: str, eintrag) -> bool:
    """Prüft, ob das Zitat eine mit Auslassungszeichen gekürzte Fassung ist.

    Jedes durch ``…`` getrennte Teilstück muss in der Ursprungszeile
    zusammenhängend und in derselben Reihenfolge vorkommen. Steht ``…`` nur am
    Anfang oder Ende, gibt es ein einziges Teilstück. Solche Kürzungen leben nur
    im Ergebnisdokument; die Arbeitsmappe behält die vollständige Äußerung.
    Ob ``…`` auch dort steht, wo eine Verneinung wegfällt, prüft ``_status``.
    """
    teile = re.split(r"…|\.\.\.", zitat)
    return len(teile) > 1 and _teile_in_folge(teile, eintrag)


def _ist_klammerredaktion(zitat: str, eintrag) -> bool:
    """Prüft, ob ein mit ``…`` gekürztes Zitat nur an Klammern abweicht.

    Eine eckige Klammer ergänzt oder ersetzt Wörter sichtbar. Das Zitat muss
    trotzdem überwiegend aus Wortlaut bestehen.
    """
    teile = re.split(r"(\[[^\]]*\])|…|\.\.\.", zitat)
    aussen, innen = teile[::2], [t for t in teile[1::2] if t]
    if not innen or not re.search(r"…|\.\.\.", zitat):
        return False
    worte_aussen, worte_innen = (len(K.nur_wortkern(" ".join(liste)).split())
                                 for liste in (aussen, innen))
    return worte_aussen >= worte_innen and _teile_in_folge(aussen, eintrag)


def _ursprung_der_kuerzung(zitat: str, marker: str | None, pool):
    """Sucht die Zeile, aus der ein mit ``…`` oder ``[…]`` bearbeitetes Zitat stammt.

    Ein kurzer Ausschnitt ähnelt seiner langen Ursprungszeile nur wenig, der
    Ähnlichkeitswert kann deshalb auf eine fremde Zeile zeigen. Steht der
    Ausschnitt in mehreren Zeilen, gehen Zeilen vor, denen keine Verneinung
    fehlt, danach markierte Zeilen und Zeilen mit der Bewertung des Markers.
    """
    zeilen = [e for e in pool
              if _ist_kuerzung(zitat, e) or _ist_klammerredaktion(zitat, e)]
    kern = K.nur_wortkern(zitat)
    return max(zeilen, default=None,
               key=lambda e: (not _geaenderte_wortfolge(zitat, e),
                              e["stern"], e["bewertung"] == marker,
                              K.aehnlichkeit(kern, e["kern"])))


def _wortfolge_passt(zitat: str, basis: str, verneinungen: bool) -> bool:
    """Prüft, ob das Zitat die Wortfolge der Ursprungszeile behält.

    Das Zitat darf Wörter weglassen, aber keine umstellen oder ergänzen.
    Klammerinhalte des Zitats sind erlaubte Redaktion und dürfen fehlen.
    Mit ``verneinungen`` gilt zusätzlich: Eine weggelassene Verneinung braucht
    an dieser Stelle ein ``…``. Eine Wiederholung derselben Verneinung direkt
    daneben („kein, kein“) zählt nicht als Auslassung.
    """
    worte = basis.split()
    enden = {0}
    markiert = False

    def weiter(wort: str | None) -> set[int]:
        neu = set()
        for ende in enden:
            davor = worte[ende - 1] if ende else None
            for index in range(ende, len(worte)):
                if worte[index] == wort:
                    neu.add(index + 1)
                if (verneinungen and not markiert
                        and worte[index] in K.VERNEINUNGEN
                        and worte[index] not in (davor, wort)):
                    break
            else:
                if wort is None:
                    neu.add(len(worte))
        return neu

    for teil in re.split(r"(\[[^\]]*\]|…|\.\.\.)", zitat):
        if "…" in teil or "..." in teil:
            markiert = True
        for wort in K.nur_wortkern(teil).split():
            if teil.startswith("["):
                enden |= weiter(wort)
            else:
                enden = weiter(wort)
                markiert = False
    return bool(weiter(None))


def _geaenderte_wortfolge(zitat: str, eintrag) -> str:
    """Benennt eine Abweichung, die über das Weglassen von Wörtern hinausgeht.

    Der Vergleich der Wortmengen reicht dafür nicht: „Die Leitung informiert die
    Belegschaft“ und „Die Belegschaft informiert die Leitung“ haben dieselben
    Wörter.
    """
    basen = (eintrag["kern"], eintrag["kern_ohne_klammern"])
    if not any(_wortfolge_passt(zitat, basis, False) for basis in basen):
        return "wortfolge"
    if not any(_wortfolge_passt(zitat, basis, True) for basis in basen):
        return "verneinung"
    return ""


def _drift_hinweis(zitat: str, eintrag, abweichung: str) -> str:
    """Benennt, was am Wortlaut geändert ist und was zu tun ist."""
    if abweichung == "wortfolge":
        return ("Wörter sind umgestellt oder ergänzt. Wortfolge der "
                "Ursprungszeile wiederherstellen.")
    if abweichung == "verneinung":
        return ("Eine Verneinung der Ursprungszeile fehlt. Verneinung "
                "wiederherstellen oder die Auslassung mit … markieren.")
    return ("Ersetzt wurde: " + ", ".join(_neue_inhaltswoerter(zitat, eintrag))
            + ". Originalbegriff wiederherstellen.")


def _status(zitat: str, eintrag, wert: float) -> tuple[str, str]:
    """Liefert Status und Art der Abweichung.

    Die Art unterscheidet die beiden Fälle, die bisher denselben Rat bekamen:
    ``kuerzung`` bleibt im Ergebnisdokument und fließt nicht zurück,
    ``redaktion`` betrifft den Wortlaut und muss in die Arbeitsmappe
    zurückgeschrieben werden. Bei ``DRIFT`` nennt die Art, was sich geändert
    hat: ``substitution``, ``wortfolge`` oder ``verneinung``.
    """
    if eintrag is None:
        return "NOT_FOUND", ""
    zitat_kern = K.nur_wortkern(zitat)
    if K.normtext(zitat) == eintrag["norm"]:
        return "VERIFIED", ""
    if zitat_kern in (eintrag["kern"], eintrag["kern_ohne_klammern"]):
        return "VERIFIED", ""
    if K.nur_wortkern(K.ohne_klammern(zitat)) == eintrag["kern_ohne_klammern"]:
        return "SMOOTHING_OK", "redaktion"
    kuerzung = _ist_kuerzung(zitat, eintrag)
    if kuerzung or _ist_klammerredaktion(zitat, eintrag):
        abweichung = _geaenderte_wortfolge(zitat, eintrag)
        if abweichung:
            return "DRIFT", abweichung
        return "SMOOTHING_OK", "kuerzung" if kuerzung else "redaktion"
    if wert >= 0.75:
        if _neue_inhaltswoerter(zitat, eintrag):
            return "DRIFT", "substitution"
        abweichung = _geaenderte_wortfolge(zitat, eintrag)
        if abweichung:
            return "DRIFT", abweichung
        return "SMOOTHING_OK", "tilgung"
    return "NOT_FOUND", ""


def _enthält(eintrag, wortfolge: str) -> bool:
    """Prüft, ob eine Wortfolge zusammenhängend in einer Codiereinheit steht."""
    nadel = f" {wortfolge} "
    return (nadel in f" {eintrag['kern']} "
            or nadel in f" {eintrag['kern_ohne_klammern']} ")


def _splicing(zitat: str, pool) -> tuple:
    """Erkennt aus zwei Codiereinheiten zusammengesetzte Zitate.

    Ein Zitat gilt als gesplict, wenn es sich an einer Stelle so teilen lässt,
    dass beide Hälften als zusammenhängende Wortfolge in zwei verschiedenen
    Codiereinheiten stehen. Ein Anführungszeichenpaar ist eine Codiereinheit
    ist eine Person.

    An der Nahtstelle stehen häufig ein bis zwei eingeschobene Fugenwörter
    („und", „aber", „dann"). Der Schnitt überspringt deshalb bis zu zwei Wörter,
    sonst bliebe ein zusammengesetztes Zitat mit Bindewort ohne Diagnose.
    """
    worte = K.nur_wortkern(zitat).split()
    if len(worte) < 10:
        return None
    for schnitt in range(5, len(worte) - 4):
        vorn = " ".join(worte[:schnitt])
        a = next((e for e in pool if _enthält(e, vorn)), None)
        if a is None:
            continue
        for fuge in (0, 1, 2):
            if schnitt + fuge > len(worte) - 4:
                break
            hinten = " ".join(worte[schnitt + fuge:])
            b = next((e for e in pool
                      if e["excel_zeile"] != a["excel_zeile"] and _enthält(e, hinten)),
                     None)
            if b is not None:
                return (a, b)
    return None


def _registry_quelle(registry: dict, zitat: str):
    """Sucht den Registry-Eintrag zu einem Zitat; vergleicht über den Wortkern."""
    kern = K.nur_wortkern(zitat)
    for eintrag in registry.get("zitate", []):
        if K.nur_wortkern(str(eintrag.get("text", ""))) == kern:
            return eintrag.get("quelle")
    return None


def _zitatmarker(absatz: str) -> list[tuple[str, int, int] | None]:
    """Liefert je Zitat aus ``zitatspannen`` den Marker und den Abstand dahinter.

    Der Abstand steht als Anfang und Ende im Text. In „Lob - „…““ ist das
    Zeichen ein Gedankenstrich. Ein Marker steht deshalb am Zeilenanfang, hinter
    ``:``, ``;`` oder ``|``, direkt hinter einem Zitat mit Marker oder vor zwei
    Leerzeichen, wie es das Zitatformat vorschreibt.
    """
    ergebnis: list[tuple[str, int, int] | None] = []
    ende, folge = 0, False
    for start, inhalt, _ in zitatspannen(absatz):
        davor = absatz[ende:max(ende, start - 1)]
        fund = None
        zelle = RE_MARKER_ZELLE.search(davor)
        treffer = RE_MARKER_DAVOR.search(davor)
        if zelle:
            fund = (zelle.group(1), start - 1, start - 1)
        elif treffer:
            zeichen = "-" if treffer.group(1) in "–−" else treffer.group(1)
            vorher = davor[:treffer.start()]
            zeile = absatz[:ende + treffer.start()].rpartition("\n")[2]
            ohne_worte = re.compile(r"[\W\d_]*").fullmatch
            if len(treffer.group(2)) >= 2 or treffer.group(1) not in "–−" and (
                    ohne_worte(zeile) or folge and ohne_worte(vorher)
                    or vorher.rstrip().endswith((":", ";", "|"))):
                fund = (zeichen, ende + treffer.start(2), ende + treffer.end(2))
        ergebnis.append(fund)
        folge = fund is not None
        ende = max(ende, start + len(inhalt) + 1)
    return ergebnis


def _zitate_der_stelle(stelle: Stelle):
    """Liefert (Zitattext, Marker oder None, Anführungsart).

    Vier Anführungsarten werden erkannt, auch gemischt in einem Absatz: die
    Hausnorm ``„…“`` mit Klammertiefe, die Mischform ``„…"`` mit gerader
    Schließung, Guillemets ``»…«`` und ``‹…›`` sowie durchgängig gerade
    Anführungszeichen. Keine Variante bleibt unsichtbar; die drei letzten
    werden zusätzlich als Typografiebefund gemeldet.
    """
    absatz = stelle.absatz
    return [(" ".join(inhalt.split()), marker and marker[0], art)
            for (_, inhalt, art), marker
            in zip(zitatspannen(absatz), _zitatmarker(absatz))]


def _gruppenmuster(gruppen: dict) -> list[tuple[re.Pattern, str]]:
    """Suchmuster je Perspektivgruppe, der längere Name zuerst.

    „Vertrieb“ steht auch für die Gruppe „Verwaltung und Vertrieb“,
    „Fertigungsmitarbeiter“ für „Fertigung“.
    """
    namen = {teil: gruppe for gruppe in gruppen
             for teil in re.split(r" (?:und|&) | ?[/,] ?", K.normtext(gruppe)) if teil}
    namen.update({K.normtext(gruppe): gruppe for gruppe in gruppen})
    endung = (r"(?:s|es|n|en|s?-?(?:mitarbeit|beschäftigt|kolleg|team|bereich"
              r"|abteilung|ebene)\w*)?")
    return [(re.compile(rf"(?<!\w){re.escape(name)}{endung}(?!\w)",
                        re.IGNORECASE if len(name) > 3 else 0), gruppe)
            for name, gruppe in sorted(namen.items(), key=lambda e: -len(e[0]))]


def _ohne_hervorhebung(text: str) -> str:
    """Entfernt die Unterstriche in „_P01_“, nicht die in Dateinamen."""
    return re.sub(r"(?<![^\W_])_+|_+(?![^\W_])", " ", K.normtext(text))


def _personenangaben(text: str, n: int) -> list[str]:
    """Personenkennungen und Interviewnummern im Text.

    „P01 bis P14“ nennt keine einzelne Person, wenn es alle Befragten umfasst,
    und „1. Gespräch mit dem Betriebsrat führen“ ist ein Listenpunkt.
    """
    text = " ".join(RE_LISTENPUNKT_GESPRAECH.sub(
        lambda t: t[0] if t[2].casefold() in HERKUNFTSWORT else t[1] + " ",
        _ohne_hervorhebung(zeile)) for zeile in text.splitlines())
    text = RE_PERSONENBEREICH.sub(
        lambda t: " " if int(t[2]) - int(t[1]) + 1 >= n else t[0], text)
    return list(dict.fromkeys(t[0] for t in RE_PERSONENANGABE.finditer(text)))


def _herkunft(text: str, muster, n: int) -> tuple[list[str], bool]:
    """Perspektivgruppen im Text und ob er nur die Herkunft eines Zitats angibt.

    „aus der Fertigung“ und „Fertigung, P01“ geben nur die Herkunft an, „Die
    Fertigung trägt den Umzug“ sagt mehr.
    """
    rest = _ohne_hervorhebung(text)
    personen = _personenangaben(text, n)
    for person in personen:
        rest = rest.replace(person, " ")
    gruppen: list[str] = []
    for ausdruck, gruppe in muster:
        rest, anzahl = ausdruck.subn(" ", rest)
        if anzahl and gruppe not in gruppen:
            gruppen.append(gruppe)
    return gruppen, bool(personen or gruppen) and not re.search(r"\d", rest) and all(
        wort in HERKUNFTSWORT for wort in re.findall(r"[^\W\d_]+", rest.casefold()))


def _hat_text(text: str) -> bool:
    """Prüft, ob außer Satzzeichen und Bewertungsmarkern etwas dasteht."""
    return bool(re.search(r"\w", re.sub(r"\bo\b|_", "", text)))


def _spaltenkopf(davor: list[str], zeile: str) -> str:
    """Kopfzelle der Tabellenspalte, in der der Text hinter ``zeile`` steht."""
    trenner = max((i for i, z in enumerate(davor)
                   if "|" in z and RE_MD_TABELLENKOPF.match(z)), default=0)
    if not trenner or not all("|" in z for z in davor[trenner:]):
        return ""
    kopf = davor[trenner - 1].strip().removeprefix("|").split("|")
    spalte = zeile.lstrip().removeprefix("|").count("|")
    return kopf[spalte] if spalte < len(kopf) else ""


def _angaben_am_zitat(text: str, dahinter: bool) -> list[str]:
    """Teile des Texts vor oder hinter einem Zitat, die sich auf es beziehen können.

    Der erste Eintrag ist der Satz direkt am Zitat. Dazu kommen die Angaben in
    den Klammern am Zitat, die übrigen Sätze und Zellen und die Zeile daneben.
    """
    zeilen = [zeile for zeile in text.split("\n") if _hat_text(zeile)]
    if not zeilen:
        return []
    zeile = zeilen[0 if dahinter else -1]
    zellen = [zelle for zelle in zeile.split("|") if _hat_text(zelle)]
    zelle = zellen[0 if dahinter else -1]
    treffer = RE_KLAMMERN_DAHINTER.match(zelle) if dahinter \
        else RE_KLAMMERN_DAVOR.search(zelle)
    klammern = treffer.group() if treffer else ""
    rest = zelle[treffer.end():] if treffer and dahinter \
        else zelle[:treffer.start()] if treffer else ""

    def saetze(text):
        return [satz for satz in re.split(r"[.!?](?:\s+|$)", text) if _hat_text(satz)]

    return [saetze(zelle)[0 if dahinter else -1], *re.split(r"[(\[)\],;/]", klammern),
            *saetze(zelle), *saetze(rest), *(zellen if "|" in zeile else ()),
            *(zeilen[:2] if dahinter else zeilen[-2:])]


def _ueberschriften(stellen: list[Stelle]) -> list[list[int]]:
    """Liefert je Stelle eines Berichts die Überschriften über ihr als Index.

    Eine Überschrift gilt bis zur nächsten derselben oder einer höheren Ebene
    und steht auch über sich selbst. Für Folien ist die Liste leer.
    """
    ketten: list[list[int]] = []
    kette: list[tuple[int, int]] = []
    for index, stelle in enumerate(stellen):
        if stelle.seite or not stelle.titel:
            kette = []
        elif RE_MD_UEBERSCHRIFT.match(stelle.absatz):
            ebene = len(re.match(r"\s*(#+)", stelle.absatz)[1])
            kette = [e for e in kette if e[0] < ebene] + [(ebene, index)]
        ketten.append([i for _, i in kette])
    return ketten


def _herkunft_der_zitate(stellen: list[Stelle], kontext: dict,
                         verborgen: list[tuple[str, str]]) -> list[K.Befund]:
    """Meldet Personen und Perspektivgruppen, die neben einem Zitat stehen.

    Der Text innerhalb der Anführungszeichen allein genügt nicht: „…“ (P01) und
    „…“ (Fertigung) ordnen das Zitat ebenso zu. Eine Personenangabe steht in
    keinem Ergebnisdokument; auf der Folie und im Abschnitt eines Zitats ist sie
    ein Fehler, sonst eine Warnung. Eine Perspektivgruppe darf der Rahmentext
    nennen; ein Fehler ist sie nur, wenn die Angabe am Zitat, die Zeile davor
    oder dahinter oder eine Überschrift darüber nichts anderes aussagt. Nennt
    der Satz am Zitat die Gruppe in anderem Zusammenhang, entscheidet ein Mensch.
    """
    n = kontext["n"]
    muster = _gruppenmuster(kontext["registry"] or {})
    # Heißt eine Kategorie wie eine Gruppe, ist die Überschrift mehrdeutig.
    mehrdeutig = {K.normtext(str(k["bezeichnung"] or "")).casefold()
                  for k in kontext["mappe"]["katsys"]}
    befunde: list[K.Befund] = []
    gemeldet: set[tuple] = set()

    def spannen(text):
        return [(start - 1, start + len(inhalt) + 1)
                for start, inhalt, _ in zitatspannen(text)
                if len(" ".join(inhalt.split())) >= ZITAT_MINDESTLAENGE]

    def melde(ort, seite, text, eindeutig):
        gruppen, nur = _herkunft(text, muster, n)
        if len(gruppen) > 1 and len(gruppen) == len(kontext["registry"]) \
                and "|" not in text:
            return  # Alle Gruppen in einer Aufzählung ordnen das Zitat keiner zu.
        for gruppe in gruppen:
            sicher = nur and eindeutig \
                and K.normtext(gruppe).casefold() not in mehrdeutig
            if (ort, gruppe, True) in gemeldet or (ort, gruppe, sicher) in gemeldet:
                continue
            gemeldet.update({(ort, gruppe, sicher), (seite, gruppe)})
            befunde.append(K.Befund(
                "zitat", "fehler" if sicher else "warnung", ort,
                f"Neben dem Zitat steht die Perspektivgruppe {gruppe!r}.",
                ("Zitate stehen ohne Angabe der Gruppe. Entferne sie. Fundstelle: "
                 if sicher else "Gibt sie an, von wem das Zitat stammt, entferne "
                 "sie. Fundstelle: ") + " ".join(text.split())[:80]))

    def melde_beginn(stelle, text):
        """Warnt bei „Fertigung – Arbeitsbedingungen“ in der Zeile am Zitat."""
        for teil in re.split(r"[:|–—]| - ", text):
            if _herkunft(teil, muster, n)[1]:
                melde(stelle.ort, stelle.seite, teil, False)

    def ohne_beiwerk(text):
        """Ersetzt Kategorien, Nummerierung und Personenzahl durch Leerzeichen.

        Es bleiben gleich viele Zeichen, damit die Grenzen der Zitate stimmen.
        „3. Interview“ ist keine Nummerierung.
        """
        for _, anfang, ende in _genannte_kategorien(text, kontext["namen"]):
            text = text[:anfang] + " " * (ende - anfang) + text[ende:]
        text = RE_PERSONENZAHL.sub(lambda t: re.sub(r"[^\s(\[]", " ", t[0]), text)
        return re.sub(
            r"(?m)^((?:[^\S\n]|[>|#*_•+–-])*)(\d+(?:\.\d+)*[.)]?)(?=\s)",
            lambda t: t[0] if RE_PERSONENANGABE.match(text, t.start(2))
            else t[1] + " " * len(t[2]), text)

    ketten = _ueberschriften(stellen)
    seiten = set()
    # Überschriften, unter denen ein Zitat steht, und die Abschnitte der Zitate
    mit_zitat: set[int] = set()
    abschnitte: set[int | None] = set()
    for stelle, kette in zip(stellen, ketten):
        if spannen(stelle.absatz):
            if stelle.seite:
                seiten.add(stelle.seite)
            else:
                mit_zitat.update(kette)
                abschnitte.add(kette[-1] if kette else None)
    for index, (stelle, kette) in enumerate(zip(stellen, ketten)):
        zitate = spannen(stelle.absatz)
        aussen = ohne_zitate(stelle.absatz, ZITAT_MINDESTLAENGE)
        # Ein kurzer Text in Anführungszeichen kann Begriff oder Zitat sein.
        kurz = not zitate and bool(zitatspannen(stelle.absatz))
        am_zitat = stelle.seite in seiten if stelle.seite \
            else index in mit_zitat if index in kette \
            else (kette[-1] if kette else None) in abschnitte
        for person in _personenangaben(aussen, n):
            befunde.append(K.Befund(
                "zitat", "fehler" if am_zitat else "warnung", stelle.ort,
                (f"Neben dem Zitat steht die Personenangabe {person!r}."
                 if zitate or kurz
                 else f"{'Die Folie' if stelle.seite else 'Der Abschnitt'} nennt "
                 f"die Personenangabe {person!r}"
                 + (" und ein Zitat." if am_zitat else ".")),
                "Zitate und Befunde stehen im Ergebnisdokument ohne Personenkennung "
                "und Interviewnummer. Entferne die Angabe."))
        aussen = ohne_beiwerk(aussen)
        davor = "\n".join(stelle.davor)
        vorige = spannen(davor)
        davor = ohne_beiwerk(ohne_zitate(davor, ZITAT_MINDESTLAENGE))
        if not zitate:
            if not vorige:
                continue
            dahinter, _, weiter = davor[vorige[-1][1]:].partition("\n")
            if not _hat_text(weiter) and not _herkunft(aussen, muster, n)[1]:
                melde_beginn(stelle, aussen)
            elif not _hat_text(weiter):
                # „**Fertigung**“ und „Fertigung:“ leiten eher den nächsten Teil
                # ein; weiterer Text hinter dem Zitat trennt die Angabe davon.
                kopf = re.fullmatch(r"\s*(\*\*|__).*\1:?\s*|.*:\s*", aussen, re.DOTALL)
                melde(stelle.ort, stelle.seite, aussen, not kopf and not _hat_text(
                    re.sub(r"[(\[][^()\[\]]*[)\]]", " ", dahinter)))
            continue
        for titel in [stellen[i].absatz for i in kette] or [stelle.titel]:
            titel = ohne_beiwerk(titel)
            if _herkunft(titel, muster, n)[1]:
                melde(stelle.ort, stelle.seite, titel, True)
            else:
                melde_beginn(stelle, titel)
        grenzen = [0, *(g for spanne in zitate for g in spanne), len(aussen)]
        for index in range(0, len(grenzen), 2):
            zwischen = aussen[grenzen[index]:grenzen[index + 1]]
            for dahinter in (True, False):
                if index == 0 and dahinter or index == len(grenzen) - 2 and not dahinter:
                    continue
                satz, *teile = _angaben_am_zitat(zwischen, dahinter) or [""]
                for teil in (*(t for t in teile if _herkunft(t, muster, n)[1]), satz):
                    melde(stelle.ort, stelle.seite, teil, True)
        for anfang, _ in zitate if "|" in aussen else ():
            kopf = _spaltenkopf(stelle.davor, aussen[:anfang])
            if _herkunft(kopf, muster, n)[1]:
                melde(stelle.ort, stelle.seite, kopf, True)
        if not _hat_text(aussen[:zitate[0][0]]):
            # Die Zeile über dem Zitat: „Fertigung“ oder „Die Fertigung sagt:“
            zeilen = list(davor)
            for anfang, ende in vorige:
                zeilen[anfang:ende] = "\0" * (ende - anfang)
            zeile = next((z for z in reversed("".join(zeilen).split("\n"))
                          if "\0" not in z and _hat_text(z)), "")
            if zeile.rstrip(" *_").endswith(":") or _herkunft(zeile, muster, n)[1]:
                melde(stelle.ort, stelle.seite, zeile, True)
            else:
                melde_beginn(stelle, zeile)
    # Weitere Zeilen und Textfelder neben dem Zitat: Ob sie zum Zitat gehören,
    # zeigt erst die Folie.
    for stelle in stellen:
        if stelle.seite not in seiten or spannen(stelle.absatz):
            continue
        for text in (stelle.absatz, *stelle.absatz.splitlines()):
            text = ohne_beiwerk(text)
            gruppen, nur = _herkunft(text, muster, n)
            if nur and not all((stelle.seite, g) in gemeldet for g in gruppen):
                melde(stelle.ort, stelle.seite, text, False)
    for ort, text in verborgen:
        folie = re.match(r"Folie (\d+) \(", ort)
        am_zitat = bool(folie) and int(folie.group(1)) in seiten
        for person in _personenangaben(text, n):
            befunde.append(K.Befund(
                "zitat", "fehler" if am_zitat else "warnung", ort,
                f"Der Text nennt die Personenangabe {person!r}.",
                "Er geht mit der Datei an den Auftraggeber"
                + (" und die Folie enthält ein Zitat" if am_zitat else "")
                + ". Entferne die Angabe."))
        for satz in re.split(r"[.!?]\s+|\n", text) if am_zitat else ():
            if _herkunft(satz, muster, n)[1] or re.search(
                    r"\b(?:zitat|o-ton)", satz, re.IGNORECASE):
                melde(ort, None, satz, False)
    return befunde


def gate_zitat(stellen: list[Stelle], kontext: dict,
               quellenarten: dict | None,
               zitatregistry: dict | None = None,
               verborgen: list[tuple[str, str]] = ()) -> list[K.Befund]:
    """Gleicht jedes Zitat mit der Arbeitsmappe ab und prüft Marker und Herkunft.

    ``verborgen`` sind die Texte der Präsentation außerhalb der Folien, siehe
    ``verborgene_texte_aus_pptx``.
    """
    befunde = _herkunft_der_zitate(stellen, kontext, verborgen)
    pool_alle = kontext["pool"]
    pool_stern = [e for e in pool_alle if e["stern"]]
    gruppennamen = [n for n in (kontext["registry"] or {}) if len(n) > 3]
    protokoll = []
    ohne_quellenart: list[str] = []

    for stelle in stellen:
        ungeprueft = ungepruefte_anfuehrung(stelle.absatz)
        if ungeprueft is not None:
            befunde.append(K.Befund(
                "zitat", "fehler", stelle.ort,
                "Ein Anführungszeichen gehört zu keinem erkannten Zitat, der "
                "Text dahinter ist nicht geprüft.",
                f"Setze Zitate paarig in „…“. Fundstelle: {ungeprueft[:60]}"))
        for zitat, marker, art in _zitate_der_stelle(stelle):
            if len(zitat) < ZITAT_MINDESTLAENGE:
                continue
            kurz = zitat if len(zitat) <= 60 else zitat[:57] + "..."
            zitat_norm = K.normtext(zitat)
            zitat_kern = K.nur_wortkern(zitat)

            treffer_stern, wert_stern = _bester_treffer(zitat_norm, zitat_kern,
                                                        pool_stern)
            treffer_alle, wert_alle = _bester_treffer(zitat_norm, zitat_kern,
                                                      pool_alle)
            if treffer_alle is not None and wert_alle > wert_stern + 0.001:
                bester, wert, aus_pool = treffer_alle, wert_alle, False
            else:
                bester, wert, aus_pool = treffer_stern, wert_stern, True
            status, abweichung = _status(zitat, bester, wert)
            if status != "VERIFIED":
                ursprung = _ursprung_der_kuerzung(zitat, marker, pool_alle)
                if ursprung is not None:
                    bester, aus_pool = ursprung, True
                    _, wert = _bester_treffer(zitat_norm, zitat_kern, [ursprung])
                    status, abweichung = _status(zitat, bester, wert)
            if bester is not None and not bester["stern"]:
                aus_pool = False

            zuordenbar = bester is not None and status != "NOT_FOUND"
            protokoll.append({
                "ort": stelle.ort, "zitat": zitat, "status": status,
                "abweichung": abweichung,
                "aehnlichkeit": round(wert, 3),
                "quelle": (f"Aussagen!{bester['excel_zeile']}" if zuordenbar else None),
                "kennung": bester["kennung"] if zuordenbar else None,
                "im_sternpool": bool(zuordenbar and bester["stern"]),
                "marker": marker,
                "bewertung": bester["bewertung"] if zuordenbar else None,
            })

            if art == "gerade":
                befunde.append(K.Befund(
                    "zitat", "warnung", stelle.ort,
                    "Das Zitat steht in geraden Anführungszeichen.",
                    "Verwende die deutschen typografischen Zeichen „…“."))
            elif art == "mischform":
                befunde.append(K.Befund(
                    "zitat", "warnung", stelle.ort,
                    "Das Zitat ist in der Mischform „…\" gesetzt: deutsches "
                    "öffnendes, gerades schließendes Anführungszeichen.",
                    "Hausnorm ist das schließende Zeichen “ (U+201C). Das Zitat "
                    "wurde trotzdem geprüft; korrigiere die Typografie, damit "
                    "die Paarigkeitsprüfung nicht zusätzlich anschlägt."))
            elif art == "guillemet":
                befunde.append(K.Befund(
                    "zitat", "warnung", stelle.ort,
                    "Das Zitat steht in Guillemets.",
                    "Hausnorm sind die deutschen typografischen Zeichen „…“, "
                    "Binnenzitate in ‚…‘."))

            if status == "NOT_FOUND":
                befunde.append(K.Befund(
                    "zitat", "fehler", stelle.ort,
                    f"NOT_FOUND: „{kurz}“ ist in der Arbeitsmappe nicht auffindbar.",
                    f"bester Wert {wert:.2f}. Zitat entfernen und protokollieren."))
            elif status == "DRIFT":
                befunde.append(K.Befund(
                    "zitat", "fehler", stelle.ort,
                    f"DRIFT: „{kurz}“ weicht von der Ursprungszeile ab.",
                    f"Aussagen!{bester['excel_zeile']}, Wert {wert:.2f}. "
                    + _drift_hinweis(zitat, bester, abweichung)))
            elif status == "SMOOTHING_OK":
                if abweichung in ("kuerzung", "tilgung"):
                    hinweis = ("Gekürzt, ohne den Wortlaut zu ändern. Die "
                               "Arbeitsmappe behält die vollständige Äußerung; "
                               "die Kürzung lebt nur im Ergebnisdokument. Kein "
                               "Rückfluss nötig.")
                else:
                    hinweis = ("Der Wortlaut ist redigiert. Redaktion in die "
                               "Arbeitsmappe zurückschreiben.")
                befunde.append(K.Befund(
                    "zitat", "warnung", stelle.ort,
                    f"SMOOTHING_OK: „{kurz}“ weicht von der Ursprungszeile ab.",
                    f"Aussagen!{bester['excel_zeile']}, Wert {wert:.2f}. " + hinweis))

            if zitatregistry is not None and zuordenbar:
                deklariert = _registry_quelle(zitatregistry, zitat)
                gefunden_quelle = f"Aussagen!{bester['excel_zeile']}"
                if deklariert is None:
                    befunde.append(K.Befund(
                        "zitat", "warnung", stelle.ort,
                        f"Für „{kurz}“ steht kein Eintrag in der Zitat-Registry.",
                        "Jedes Zitat des Ergebnisdokuments trägt dort seine "
                        "Quellzeile."))
                elif str(deklariert).strip() != gefunden_quelle:
                    befunde.append(K.Befund(
                        "zitat", "fehler", stelle.ort,
                        f"Die Zitat-Registry nennt für „{kurz}“ die Quelle "
                        f"{deklariert!r}, gefunden wurde {gefunden_quelle}.",
                        "Der Fuzzy-Match zeigt auf eine andere Zeile als die "
                        "beim Bauen notierte. Zuordnung klären."))

            if bester is not None and not aus_pool and status != "NOT_FOUND":
                befunde.append(K.Befund(
                    "zitat", "fehler", stelle.ort,
                    f"„{kurz}“ stammt aus einer Zeile ohne *-Markierung.",
                    f"Aussagen!{bester['excel_zeile']}. Ohne Markierung kein Zitat."))

            if marker and bester is not None and status != "NOT_FOUND" and \
                    marker != bester["bewertung"]:
                befunde.append(K.Befund(
                    "zitat", "fehler", stelle.ort,
                    f"Der Marker {marker!r} entspricht nicht der Bewertung "
                    f"{bester['bewertung']!r} der zitierten Zeile.",
                    f"Aussagen!{bester['excel_zeile']}"))

            if status in ("DRIFT", "NOT_FOUND"):
                paar = _splicing(zitat, pool_alle)
                if paar:
                    befunde.append(K.Befund(
                        "zitat", "fehler", stelle.ort,
                        "Zitat-Splicing: der Text setzt sich aus zwei "
                        "Codiereinheiten zusammen.",
                        f"Aussagen!{paar[0]['excel_zeile']} ({paar[0]['kennung']}) "
                        f"und Aussagen!{paar[1]['excel_zeile']} ({paar[1]['kennung']}). "
                        "Ein Anführungszeichenpaar ist eine Codiereinheit ist eine Person."))

            if RE_KENNUNG_IM_TEXT.search(zitat):
                befunde.append(K.Befund(
                    "zitat", "fehler", stelle.ort,
                    f"Das Zitat trägt eine Personenkennung: „{kurz}“."))
            for name in gruppennamen:
                if name.casefold() in zitat.casefold():
                    befunde.append(K.Befund(
                        "zitat", "fehler", stelle.ort,
                        f"Das Zitat nennt die Perspektivgruppe {name!r}."))

            if not 30 <= len(zitat) <= 400:
                befunde.append(K.Befund(
                    "zitat", "warnung", stelle.ort,
                    f"Zitatlänge {len(zitat)} Zeichen liegt außerhalb von 30 bis 400."))

            if quellenarten is not None and zuordenbar:
                art = quellenarten.get(bester["kennung"])
                if not art:
                    ohne_quellenart.append(bester["kennung"])
                elif art != "transkript":
                    befunde.append(K.Befund(
                        "zitat", "fehler", stelle.ort,
                        f"Die Quellenart {art!r} der Kennung {bester['kennung']} "
                        "erlaubt kein wörtliches Zitat.",
                        "Nur sinngemäß und ohne Anführungszeichen im Rahmentext "
                        "wiedergeben; eine Kennzeichnung heilt die fehlende "
                        "Wortlautqualität nicht."))
    if ohne_quellenart:
        befunde.append(K.Befund(
            "zitat", "warnung", "Pseudonymschlüssel",
            "Zitierfähigkeit nicht geprüft: Die Quellenart fehlt bei "
            + ", ".join(sorted(set(ohne_quellenart))) + ".",
            f"Betroffene Zitate: {len(ohne_quellenart)}. Trage je Kennung "
            "transkript, mitschrift, protokoll oder diktat ein; wörtlich "
            "zitierfähig ist nur das Transkript."))
    kontext["zitatprotokoll"] = protokoll
    return befunde


# ---------------------------------------------------------------------------
# Konsistenz-, Kongruenz- und Anonymisierungs-Gates
# ---------------------------------------------------------------------------

def gate_konsistenz(stellen: list[Stelle], kontext: dict,
                    glossar: dict | None) -> list[K.Befund]:
    befunde: list[K.Befund] = []
    bezeichnungen = kontext["bezeichnungen"]
    bekannte = set(bezeichnungen)

    muster = re.compile(r"^\s*(\d+\.\d{1,2})\.?[\s:]+(.{2,80})$")
    gefundene_namen: dict[str, dict[str, list[str]]] = {}
    zeilen = [(stelle, zeile) for stelle in stellen
              for zeile in stelle.absatz.split("\n")]
    for stelle, zeile in zeilen:
        treffer = muster.match(zeile.strip())
        if not treffer or treffer.group(1) not in bekannte:
            continue
        nummer = treffer.group(1)
        name = treffer.group(2).strip()
        name = re.sub(r"\s*[→>]\s*\d+\s+von\s+\d+.*$", "", name).strip()
        name = re.sub(r"\s*\(\s*\d+\s*\+.*$", "", name).strip()
        name = name.rstrip(" .:")
        if not name or RE_VON.search(name):
            continue
        gefundene_namen.setdefault(nummer, {}).setdefault(name, []).append(stelle.ort)

    for nummer, varianten in gefundene_namen.items():
        soll = bezeichnungen[nummer].strip()
        for name, orte in varianten.items():
            if K.normtext(name).casefold() != K.normtext(soll).casefold():
                befunde.append(K.Befund(
                    "konsistenz", "warnung", ", ".join(sorted(set(orte))),
                    f"Kategorie {nummer} heißt hier {name!r}, in der Arbeitsmappe "
                    f"{soll!r}.",
                    "Kategoriennamen sind in allen Artefakten wörtlich identisch."))
        if len(varianten) > 1:
            befunde.append(K.Befund(
                "konsistenz", "fehler", ", ".join(sorted(
                    {o for orte in varianten.values() for o in orte})),
                f"Kategorie {nummer} trägt im Dokument mehrere Namen: "
                + " / ".join(sorted(varianten))))

    # Beide Instanzen der Kategorienüberblicksfolie
    seiten: dict[int, str] = {}
    for stelle in stellen:
        if stelle.seite:
            seiten[stelle.seite] = stelle.seite_text
    schwelle = max(2, len(bekannte) // 2)
    ueberblick = {nummer: text for nummer, text in seiten.items()
                  if len({t for t in RE_KATNUMMER.findall(text) if t in bekannte})
                  >= schwelle}
    if len(ueberblick) >= 2:
        nummern = sorted(ueberblick)
        referenz = K.normtext(ueberblick[nummern[0]])
        for nummer in nummern[1:]:
            if K.normtext(ueberblick[nummer]) != referenz:
                befunde.append(K.Befund(
                    "konsistenz", "warnung", f"Folie {nummern[0]} und Folie {nummer}",
                    "Die beiden Instanzen der Kategorienüberblicksfolie sind nicht "
                    "zeichengleich."))

    # Abgebrochene Saetze und Typografie
    for stelle in stellen:
        text = stelle.absatz.rstrip()
        absaetze_der_form = [a for a in stelle.form_text.splitlines() if a.strip()]
        if stelle.letzter_der_form and text.endswith(":") and \
                (len(absaetze_der_form) >= 2 or len(text) > 45):
            # Eine allein stehende kurze Rubrik wie „Stimmen aus den
            # Interviews:" ist regelkonform und wird nicht gemeldet.
            befunde.append(K.Befund(
                "konsistenz", "warnung", stelle.ort,
                "Abgebrochene Karte: der letzte Absatz endet mit einem "
                "Doppelpunkt, die angekündigte Aufzählung fehlt.",
                text[-70:]))
        elif stelle.letzter_der_form and text.endswith((",", ";", "und", "oder")):
            befunde.append(K.Befund(
                "konsistenz", "warnung", stelle.ort,
                "Der letzte Absatz der Form endet mitten im Satz.", text[-70:]))
        if "„„" in text or "““" in text:
            befunde.append(K.Befund("konsistenz", "warnung", stelle.ort,
                                    "Doppeltes Anführungszeichen."))
        if text.count("„") != text.count("“") + text.count("”"):
            befunde.append(K.Befund(
                "konsistenz", "warnung", stelle.ort,
                "Anführungszeichen sind nicht paarig gesetzt.", text[:70]))
        if text.count("»") != text.count("«") or text.count("‹") != text.count("›"):
            befunde.append(K.Befund(
                "konsistenz", "warnung", stelle.ort,
                "Guillemets sind nicht paarig gesetzt.", text[:70]))
        if text.count("‚") != text.count("‘"):
            befunde.append(K.Befund(
                "konsistenz", "warnung", stelle.ort,
                "Einfache Anführungszeichen sind nicht paarig gesetzt.",
                "Binnenzitate stehen in ‚…‘. " + text[:70]))
        # Das Zitatformat schreibt zwei Leerzeichen hinter dem Marker vor.
        ohne_marker = text
        for _, von, bis in reversed([m for m in _zitatmarker(text) if m]):
            if bis - von in (2, 3):
                ohne_marker = f"{ohne_marker[:von]} {ohne_marker[bis:]}"
        ohne_marker = RE_ZITATMARKER.sub("", ohne_marker)
        if "  " in ohne_marker:
            befunde.append(K.Befund("konsistenz", "warnung", stelle.ort,
                                    "Doppeltes Leerzeichen.", text[:70]))
        if K.RE_GEDANKENSTRICH.search(text):
            befunde.append(K.Befund(
                "konsistenz", "warnung", stelle.ort,
                "Gedankenstrich im Text. Spannen werden als „X bis Y“ geschrieben.",
                text[:70]))

    if glossar:
        for alt, neu in (glossar.get("verboten") or {}).items():
            for stelle in stellen:
                if K.normtext(alt).casefold() in K.normtext(stelle.absatz).casefold():
                    befunde.append(K.Befund(
                        "konsistenz", "warnung", stelle.ort,
                        f"Der Begriff {alt!r} sollte laut Glossar {neu!r} heißen."))
        for nummer, name in (glossar.get("kategorien") or {}).items():
            soll = bezeichnungen.get(K.norm_kat(nummer))
            if soll and K.normtext(soll) != K.normtext(name):
                befunde.append(K.Befund(
                    "konsistenz", "warnung", "Arbeitsmappe",
                    f"Glossar und Arbeitsmappe benennen Kategorie {nummer} "
                    f"verschieden: {name!r} gegen {soll!r}."))
    return befunde


def gate_kongruenz(stellen: list[Stelle], kontext: dict) -> list[K.Befund]:
    befunde: list[K.Befund] = []
    n_personen = kontext["n"]
    for stelle in stellen:
        # Zitate ändern sich bei einem Datenupdate nicht.
        absatz = ohne_zitate(stelle.absatz, ZITAT_MINDESTLAENGE)
        unten = K.normtext(absatz).casefold()
        zahlen = list(RE_VON.finditer(absatz))
        if not zahlen:
            continue
        for wort in ZAHLWOERTER:
            if wort in unten:
                befunde.append(K.Befund(
                    "kongruenz", "warnung", stelle.ort,
                    f"Zahlwort {wort!r} steht neben einer Zahlenangabe.",
                    "Nach einem Datenupdate wird die Ziffer ersetzt und der Satz "
                    f"drumherum nicht mitgelesen: {K.normtext(stelle.absatz)[:110]!r}"))
        for treffer in zahlen:
            x, n = int(treffer.group(1)), int(treffer.group(2))
            if n != n_personen:
                continue
            unten = K.normtext(" ".join(_satzkontext(absatz, treffer))).casefold()
            if ("nahezu alle" in unten or "große mehrheit" in unten) and x < 0.75 * n:
                befunde.append(K.Befund(
                    "kongruenz", "warnung", stelle.ort,
                    f"Mengenwort und Rohwert passen nicht zusammen: {x} von {n}.",
                    "„nahezu alle“ und „die große Mehrheit“ setzen mindestens drei "
                    "Viertel von N voraus."))
            if ("ausnahmslos alle" in unten or "keine gegenstimme" in unten) and x < n:
                befunde.append(K.Befund(
                    "kongruenz", "warnung", stelle.ort,
                    f"Vollständigkeitsaussage neben {x} von {n}.",
                    "Prüfe, ob die Aussage nach dem Datenupdate noch stimmt."))
    return befunde


def gate_anonym(stellen: list[Stelle], kontext: dict, denylist: list[str],
                verborgen: list[tuple[str, str]] = ()) -> list[K.Befund]:
    """Gleicht alle Texte mit der Denylist ab und meldet weitere Kandidaten.

    ``verborgen`` sind die Texte der Präsentation außerhalb der Folien, siehe
    ``verborgene_texte_aus_pptx``.
    """
    befunde: list[K.Befund] = []
    dokument = [(s.ort, s.absatz) for s in stellen]
    for ort, text in [*dokument, *verborgen, *kontext["mappe"]["textstellen"]]:
        for begriff in K.denylist_treffer(text, denylist):
            befunde.append(K.Befund(
                "anonym", "fehler", ort, f"Denylist-Treffer: {begriff!r}.",
                text[:110]))
    # Die Muster der Kandidatenliste beschreiben gesprochene Sprache. Sie laufen
    # deshalb nur über Endartefakte samt Notizen, Äußerungen und Ankerbeispiele.
    quellen = dokument + [(ort, text) for ort, text in verborgen
                          if ort.endswith(f"({NOTIZEN})")]
    quellen += [(f"Aussagen!{z['excel_zeile']}", str(z["aeusserung"] or ""))
                for z in kontext["zeilen"]]
    quellen += [(f"Kategoriensystem!{k['excel_zeile']}", str(k["ankerbeispiel"] or ""))
                for k in kontext["mappe"]["katsys"]]
    for ort, text in quellen:
        unten = K.normtext(text).casefold()
        for kandidat, grund in KANDIDATEN_ANONYM:
            if kandidat in unten:
                befunde.append(K.Befund(
                    "anonym", "warnung", ort,
                    f"Kandidat für Re-Identifikation: {kandidat!r}.",
                    f"{grund}. Zur menschlichen Entscheidung."))
    # Der Lint läuft über alle Artefakte, also auch über die Äußerungen und
    # Ankerbeispiele der Arbeitsmappe. Eine identifizierende Beschäftigtenzahl
    # dort bleibt sonst unentdeckt, bis sie zitiert wird.
    for ort, text in quellen:
        for treffer in re.finditer(r"\b(\d{2,5})\s+(Kolleg\w*|Beschäftigt\w*|"
                                   r"Mitarbeiter\w*)", text):
            befunde.append(K.Befund(
                "anonym", "warnung", ort,
                f"Beschäftigtenzahl {treffer.group(0)!r} kann den Bereich "
                "identifizieren.", "Generalisieren, etwa „die anderen Beschäftigten“."))
    return befunde


def gate_registry(kontext: dict, key_pfad, schluesselgruppen) -> list[K.Befund]:
    """Prüft die Perspektivgruppen-Registry gegen den Pseudonymschlüssel.

    Die Registry ist eine abgeleitete Struktur. Ohne Gegenprüfung gegen die
    Primärquelle driftet sie, und der Bericht weist Gruppengrößen aus, die
    niemand mehr gegen den Schlüssel gehalten hat. Bleibt die Gegenprüfung aus,
    sagt das Protokoll das ausdrücklich, statt still zu passieren.
    """
    befunde: list[K.Befund] = []
    if not key_pfad:
        return [K.Befund(
            "konsistenz", "warnung", "Aufruf",
            "Registry-Gegenprüfung nicht durchgeführt.",
            "Ohne --key fehlt die Primärquelle. Die Perspektivgruppen-Registry "
            "des Info-Sheets wurde gegen nichts gehalten.")]
    if not schluesselgruppen:
        return [K.Befund(
            "konsistenz", "warnung", os.path.basename(str(key_pfad)),
            "Registry-Gegenprüfung nicht durchgeführt.",
            "Der Pseudonymschlüssel liefert keine Gruppenzuordnung. Normiere die "
            "Tabelle mit einer Spalte 'Perspektivgruppe' (siehe codierung.md "
            "Abschnitt 2).")]
    if not kontext["registry"]:
        return [K.Befund(
            "konsistenz", "fehler", "Info",
            "Die Perspektivgruppen-Registry fehlt, der Pseudonymschlüssel führt "
            "aber Gruppen.")]
    for name, kennungen in schluesselgruppen.items():
        registry = kontext["registry"].get(name)
        if registry is None:
            befunde.append(K.Befund(
                "konsistenz", "fehler", "Info",
                f"Die Gruppe {name!r} des Pseudonymschlüssels fehlt in der Registry."))
        elif sorted(registry) != sorted(kennungen):
            befunde.append(K.Befund(
                "konsistenz", "fehler", "Info",
                f"Die Gruppe {name!r} weicht vom Pseudonymschlüssel ab.",
                f"Registry {sorted(registry)}, Schlüssel {sorted(kennungen)}"))
    for name in kontext["registry"]:
        if name not in schluesselgruppen:
            befunde.append(K.Befund(
                "konsistenz", "fehler", "Info",
                f"Die Gruppe {name!r} der Registry steht nicht im Pseudonymschlüssel."))
    return befunde


def gate_wortlaut(stellen: list[Stelle], baseline: list[Stelle]) -> list[K.Befund]:
    """Meldet jede Prosaänderung gegenüber dem freigegebenen Stand.

    Ein Absatz gilt als unverändert, wenn er im Ganzen übereinstimmt. Sonst
    vergleicht das Gate seine Zeilen: Ein Folientext-Export kann die Absätze
    einer Folie ohne Leerzeile untereinander führen.
    """
    befunde: list[K.Befund] = []

    def geruest(text: str) -> str:
        return re.sub(r"\d+", "#", K.normtext(text))

    def fassungen(liste: list[Stelle]) -> list[tuple[Stelle, str]]:
        return [(stelle, text) for stelle in liste
                for text in dict.fromkeys(
                    [stelle.absatz, *stelle.absatz.split("\n")])]

    def geaenderte_zeilen(liste: list[Stelle],
                          texte: set[str]) -> list[tuple[Stelle, str]]:
        return [(stelle, zeile) for stelle in liste
                if K.normtext(stelle.absatz) not in texte
                for zeile in stelle.absatz.split("\n")
                if K.normtext(zeile) not in texte]

    alt: dict = {}
    for stelle, text in fassungen(baseline):
        alt.setdefault((stelle.seite, geruest(text)), []).append(text)
        alt.setdefault((None, geruest(text)), []).append(text)
    baseline_texte = {K.normtext(text) for _, text in fassungen(baseline)}

    for stelle, zeile in geaenderte_zeilen(stellen, baseline_texte):
        gerippe = geruest(zeile)
        vorher = alt.get((stelle.seite, gerippe)) or alt.get((None, gerippe))
        if vorher:
            befunde.append(K.Befund(
                "wortlaut", "warnung", stelle.ort,
                "Nur Zahlen geändert, Satz im Übrigen unverändert.",
                f"vorher: {vorher[0][:90]!r}"))
        else:
            befunde.append(K.Befund(
                "wortlaut", "warnung", stelle.ort,
                "Prosaänderung gegenüber dem freigegebenen Stand.",
                f"{zeile[:110]!r}. Nach der Freigabe ändert ein "
                "Datenupdate nur Zahlen, Tippfehler und falsche Tatsachen."))

    # Gegenrichtung: Das Entfernen eines freigegebenen Absatzes ist ebenfalls
    # eine Prosaänderung und bleibt sonst unbemerkt.
    jetzt_texte = {K.normtext(text) for _, text in fassungen(stellen)}
    jetzt_geruest = {geruest(text) for _, text in fassungen(stellen)}
    for stelle, zeile in geaenderte_zeilen(baseline, jetzt_texte):
        if geruest(zeile) in jetzt_geruest:
            continue
        befunde.append(K.Befund(
            "wortlaut", "warnung", stelle.ort,
            "Absatz gegenüber dem freigegebenen Stand entfernt.",
            f"{zeile[:110]!r}. Auch das Streichen freigegebener Aussagen "
            "ist eine Prosaänderung und wird einzeln begründet."))
    return befunde


# ---------------------------------------------------------------------------
# Hilfsdateien
# ---------------------------------------------------------------------------

def lade_denylist(pfad):
    if not pfad:
        return []
    if not os.path.isfile(pfad):
        raise K.KernFehler(f"Denylist nicht gefunden: {pfad}")
    begriffe = []
    # utf-8-sig entfernt die Kennung (BOM), die Windows-Editoren voranstellen.
    # Mit ihr träfe der erste Begriff der Liste nie.
    with open(pfad, encoding="utf-8-sig") as datei:
        for zeile in datei:
            zeile = zeile.strip()
            if zeile and not zeile.startswith("#"):
                begriffe.append(zeile)
    return begriffe


QUELLENARTEN = ("transkript", "mitschrift", "protokoll", "diktat")


def _tabellenfelder(zeile: str) -> list[str] | None:
    """Zerlegt eine Markdown-Tabellenzeile; liefert None, wenn es keine ist."""
    if "|" not in zeile:
        return None
    return [feld.strip() for feld in zeile.strip().strip("|").split("|")]


def lade_schluessel(pfad):
    """Liest Quellenart und Perspektivgruppe je Kennung aus JSON oder Markdown.

    Markdown: eine Tabelle, deren Kopfzeile die Spalten `Kennung`,
    `Perspektivgruppe` und `Quellenart` benennt. Das normierte Format steht in
    references/codierung.md Abschnitt 2. Ohne Spalte `Perspektivgruppe` bleibt
    die Gruppenzuordnung leer; der Aufrufer meldet dann ausdrücklich, dass die
    Registry-Gegenprüfung nicht durchgeführt wurde.
    """
    if not pfad:
        return None, None
    if not os.path.isfile(pfad):
        raise K.KernFehler(f"Pseudonymschlüssel nicht gefunden: {pfad}")
    quellenarten: dict[str, str] = {}
    gruppen: dict[str, list[str]] = {}
    if pfad.lower().endswith(".json"):
        with open(pfad, encoding="utf-8") as datei:
            daten = json.load(datei)
        for eintrag in daten.get("personen", []):
            if eintrag.get("quellenart"):
                quellenarten[eintrag["kennung"]] = eintrag["quellenart"]
            if eintrag.get("perspektivgruppe"):
                gruppen.setdefault(eintrag["perspektivgruppe"], []).append(
                    eintrag["kennung"])
        return quellenarten, gruppen

    with open(pfad, encoding="utf-8") as datei:
        zeilen = datei.readlines()

    spalten: dict[str, int] | None = None
    for zeile in zeilen:
        felder = _tabellenfelder(zeile)
        if felder is None:
            continue
        unten = [feld.casefold() for feld in felder]
        if spalten is None:
            if "kennung" in unten:
                spalten = {name: unten.index(name)
                           for name in ("kennung", "perspektivgruppe", "quellenart")
                           if name in unten}
            continue
        if all(set(feld) <= set("-: ") for feld in felder):
            continue                       # Trennzeile unter der Kopfzeile
        index = spalten.get("kennung")
        if index is None or index >= len(felder):
            continue
        if not K.RE_KENNUNG.match(felder[index]):
            continue
        kennung = felder[index]
        index = spalten.get("quellenart")
        if index is not None and index < len(felder):
            art = felder[index].casefold()
            for erlaubt in QUELLENARTEN:
                if erlaubt in art:
                    quellenarten[kennung] = erlaubt
                    break
        index = spalten.get("perspektivgruppe")
        if index is not None and index < len(felder) and felder[index]:
            gruppen.setdefault(felder[index], []).append(kennung)

    if not quellenarten and not gruppen:
        # Altbestand ohne normierte Tabelle: nur die Quellenart je Zeile lesen.
        for zeile in zeilen:
            kennungen = RE_KENNUNG_IM_TEXT.findall(zeile)
            if len(kennungen) != 1:
                continue
            unten = zeile.casefold()
            for art in QUELLENARTEN:
                if art in unten:
                    quellenarten[kennungen[0]] = art
                    break
    return quellenarten, gruppen


def lade_json(pfad, bezeichnung="Datei"):
    if not pfad:
        return None
    if not os.path.isfile(pfad):
        raise K.KernFehler(f"{bezeichnung} nicht gefunden: {pfad}")
    with open(pfad, encoding="utf-8") as datei:
        return json.load(datei)


def stellen_laden(pfad, artefakt):
    if pfad.lower().endswith((".pptx", ".potx")):
        return stellen_aus_pptx(pfad, artefakt)
    return stellen_aus_markdown(pfad, artefakt)


# ---------------------------------------------------------------------------
# Hauptprogramm
# ---------------------------------------------------------------------------

def nicht_geprueft(args, stellen, baseline, aktiv) -> list[str]:
    """Listet die Gates, die dieser Lauf mangels Eingabe nicht geprüft hat.

    Ein grün protokolliertes Gate, das nichts geprüft hat, ist gefährlicher als
    gar keines. In Modus A trifft das die artefaktgebundenen Gates: Ohne
    Ergebnisdokument haben sie kein Prüfobjekt und liefern zwangsläufig null
    Befunde. Der Bericht muss das benennen, sonst liest sich ein grüner Lauf in
    Modus A wie eine Vollprüfung.
    """
    offen: list[str] = []
    laeuft = lambda name: name in aktiv or args.gate == "alle"  # noqa: E731

    if not stellen:
        if laeuft("zitat"):
            offen.append("Zitat-Gate: nicht anwendbar ohne --deck oder --report. "
                         "Kein Zitat des Ergebnisdokuments wurde gegen den "
                         "*-Pool gehalten.")
        if laeuft("kongruenz"):
            offen.append("Kongruenz-Lint: nicht anwendbar ohne --deck oder "
                         "--report. Zahl-Text-Kongruenz wird nur im Fließtext "
                         "der Endartefakte geprüft.")
        if laeuft("zaehl"):
            offen.append("Zähl-Gate, Dokumentteil: nicht anwendbar ohne --deck "
                         "oder --report. Geprüft wurde allein die Auszählung "
                         "der Arbeitsmappe, keine Zählzeile eines Dokuments.")
        if laeuft("konsistenz"):
            offen.append("Konsistenz-Gate, Dokumentteil: nicht anwendbar ohne "
                         "--deck oder --report. Kategoriennamen, "
                         "Überblicksfolien, abgebrochene Sätze und Typografie "
                         "leben im Ergebnisdokument.")
    if laeuft("wortlaut") and not baseline:
        offen.append("Wortlaut-Sperre: nicht anwendbar ohne --baseline. "
                     "Prosaänderungen gegenüber dem freigegebenen Stand wurden "
                     "nicht verglichen.")
    if laeuft("anonym") and not args.denylist:
        offen.append("Denylist-Abgleich: nicht geprüft ohne --denylist. Der "
                     "blockierende Teil des Anonymisierungs-Gates entfällt.")
    if laeuft("konsistenz") and not args.key:
        offen.append("Registry-Gegenprüfung: nicht geprüft ohne --key.")
    if laeuft("zitat") and stellen and not args.key:
        offen.append("Quellenart-Regel: nicht geprüft ohne --key. Ob die "
                     "Zitate aus einem Transkript stammen, ist offen.")
    if laeuft("konsistenz") and not args.glossar:
        offen.append("Umbenennungs-Lint: nicht geprüft ohne --glossar.")
    if laeuft("zitat") and stellen and not args.zitatregistry:
        offen.append("Zitat-Registry: nicht geprüft ohne --zitatregistry. Der "
                     "Fuzzy-Match wurde gegen keine deklarierte Quellzeile "
                     "gehalten.")
    return offen


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="validate_deliverables.py",
        description="Prüft die Endartefakte gegen die Arbeitsmappe.",
        epilog=HILFE,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--workbook", required=True,
                        help="Arbeitsmappe .xlsx; sie ist die Referenz für alle "
                             "Vergleiche (Pflicht)")
    parser.add_argument("--deck", default=None, help="Ergebnisdokument .pptx")
    parser.add_argument("--report", default=None,
                        help="weiteres Textartefakt, etwa die Prozessnotiz .md")
    parser.add_argument("--denylist", default=None,
                        help="Klarnamen, Orte, Einheiten; ein Treffer ist blockierend")
    parser.add_argument("--key", default=None,
                        help="Pseudonymschlüssel .md oder die JSON-Codiertabelle; "
                             "liefert Quellenart und Gruppenzuordnung")
    parser.add_argument("--glossar", default=None,
                        help="JSON mit verbindlichen Begriffen und Kategoriennamen")
    parser.add_argument("--zitatregistry", default=None,
                        help="JSON mit der beim Bauen notierten Quellzeile je Zitat; "
                             "prüft den Fuzzy-Match gegen die deklarierte Zeile")
    parser.add_argument("--baseline", default=None,
                        help="freigegebener Stand; aktiviert die Wortlaut-Sperre")
    parser.add_argument("--gate", default="alle", choices=GATES,
                        help="einzelnes Gate statt aller (Default: alle)")
    parser.add_argument("--json", dest="json_pfad", default=None,
                        help="Dateipfad für das maschinenlesbare Prüfprotokoll")
    args = parser.parse_args(argv)

    # Artefaktgebundene Gates ohne Endartefakt liefen bisher still mit null
    # Befunden durch. Ein grün protokolliertes Gate, das nichts geprüft hat, ist
    # gefährlicher als gar keines.
    if args.gate in ("zitat", "kongruenz", "wortlaut") and not (args.deck or args.report):
        sys.stderr.write(
            f"FEHLER: Das Gate {args.gate!r} prüft ein Endartefakt gegen die "
            "Arbeitsmappe und braucht deshalb --deck oder --report.\n")
        return 2
    if args.gate == "wortlaut" and not args.baseline:
        sys.stderr.write(
            "FEHLER: Das Gate 'wortlaut' vergleicht gegen den freigegebenen "
            "Stand und braucht deshalb --baseline.\n")
        return 2

    try:
        kontext = baue_kontext(args.workbook)
        denylist = lade_denylist(args.denylist)
        quellenarten, schluesselgruppen = lade_schluessel(args.key)
        glossar = lade_json(args.glossar, "Glossar")
        zitatregistry = lade_json(args.zitatregistry, "Zitat-Registry")
        stellen: list[Stelle] = []
        if args.deck:
            stellen += stellen_laden(args.deck, "Deck")
        if args.report:
            stellen += stellen_laden(args.report, "Bericht")
        verborgen = [stelle for pfad in (args.deck, args.report)
                     if pfad and pfad.lower().endswith((".pptx", ".potx"))
                     for stelle in verborgene_texte_aus_pptx(pfad)]
        baseline = stellen_laden(args.baseline, "Baseline") if args.baseline else None
    except (K.KernFehler, json.JSONDecodeError) as fehler:
        sys.stderr.write(f"FEHLER: {fehler}\n")
        return 2

    modus = "A (nur Arbeitsmappe)" if not stellen else "B (Endartefakte gegen Arbeitsmappe)"
    aktiv = GATES if args.gate == "alle" else (args.gate,)
    befunde: list[K.Befund] = []

    if args.gate in ("alle", "zaehl", "konsistenz"):
        befunde += gate_arbeitsmappe(kontext)
    if stellen:
        if "zaehl" in aktiv or args.gate == "alle":
            befunde += gate_zaehl(stellen, kontext)
        if "zitat" in aktiv or args.gate == "alle":
            befunde += gate_zitat(stellen, kontext, quellenarten, zitatregistry,
                                  verborgen)
        if "konsistenz" in aktiv or args.gate == "alle":
            befunde += gate_konsistenz(stellen, kontext, glossar)
        if "kongruenz" in aktiv or args.gate == "alle":
            befunde += gate_kongruenz(stellen, kontext)
    if "anonym" in aktiv or args.gate == "alle":
        if denylist:
            befunde += gate_anonym(stellen, kontext, denylist, verborgen)
        else:
            befunde += gate_anonym(stellen, kontext, [], verborgen)
            befunde.append(K.Befund(
                "anonym", "warnung", "Aufruf",
                "Denylist-Gate nicht geprüft.",
                "Ohne --denylist läuft der blockierende Abgleich gegen Klarnamen, "
                "Orte und Einheitenbezeichnungen nicht. Lege die Denylist aus dem "
                "Pseudonymschlüssel an und übergib sie."))
    if baseline and ("wortlaut" in aktiv or args.gate == "alle"):
        befunde += gate_wortlaut(stellen, baseline)

    if "konsistenz" in aktiv or args.gate == "alle":
        befunde += gate_registry(kontext, args.key, schluesselgruppen)

    fehlerzahl = sum(1 for b in befunde if b.blockierend)
    warnzahl = len(befunde) - fehlerzahl

    print("# Prüfprotokoll\n")
    print(f"- Modus: {modus}")
    print(f"- Arbeitsmappe: `{os.path.basename(args.workbook)}`")
    if args.deck:
        print(f"- Ergebnisdokument: `{os.path.basename(args.deck)}`")
    if args.report:
        print(f"- Bericht: `{os.path.basename(args.report)}`")
    print(f"- Gate: {args.gate}")
    print(f"- Datenbasis: {kontext['einheiten']} Codiereinheiten, "
          f"N = {kontext['n']}, {len(kontext['kategorien'])} Unterkategorien")
    print(f"- Zitatpool: {sum(1 for e in kontext['pool'] if e['stern'])} "
          f"von {kontext['einheiten']} Einheiten mit *\n")

    print(K.bericht_markdown("Befunde", befunde))

    protokoll = kontext.get("zitatprotokoll") or []
    if protokoll:
        print("## Zitat-Gate im Einzelnen\n")
        print("| Ort | Status | Abweichung | Wert | Quelle | im *-Pool | Marker "
              "| Bewertung |")
        print("|---|---|---|---:|---|---|---|---|")
        for eintrag in protokoll:
            print(f"| {eintrag['ort']} | {eintrag['status']} | "
                  f"{eintrag['abweichung'] or 'keine'} | "
                  f"{eintrag['aehnlichkeit']:.2f} | {eintrag['quelle'] or 'keine'} | "
                  f"{'ja' if eintrag['im_sternpool'] else 'nein'} | "
                  f"{eintrag['marker'] or 'ohne'} | {eintrag['bewertung'] or 'ohne'} |")
        print()

    print("## Kennzahlen\n")
    print("| Kennzahl | Wert |")
    print("|---|---:|")
    print(f"| geprüfte Textstellen | {len(stellen)} |")
    print(f"| geprüfte Zitate | {len(protokoll)} |")
    print(f"| blockierende Verstöße | {fehlerzahl} |")
    print(f"| Warnungen | {warnzahl} |")
    print()

    offen = nicht_geprueft(args, stellen, baseline, aktiv)
    print("## Nicht geprüft\n")
    if offen:
        for eintrag in offen:
            print(f"- {eintrag}")
        print("\nEin grünes Ergebnis deckt nur, was oben tatsächlich lief.")
    else:
        print("- nichts; alle aktiven Gates hatten ihr Prüfobjekt.")
    print()
    print(f"Ergebnis: {K.bilanz(fehlerzahl, warnzahl)}.")

    if args.json_pfad:
        ausgabe = {
            "workbook": args.workbook, "deck": args.deck, "report": args.report,
            "modus": modus, "gate": args.gate,
            "einheiten": kontext["einheiten"], "n_personen": kontext["n"],
            "befunde": [b.als_dict() for b in befunde],
            "zitate": protokoll,
            "nicht_geprueft": offen,
            "blockierend": fehlerzahl, "warnungen": warnzahl,
        }
        try:
            with open(args.json_pfad, "w", encoding="utf-8") as datei:
                json.dump(ausgabe, datei, ensure_ascii=False, indent=2)
        except OSError as fehler:
            sys.stderr.write(f"FEHLER: Prüfprotokoll nicht schreibbar: {fehler}\n")
            return 2

    return 1 if fehlerzahl else 0


if __name__ == "__main__":
    raise SystemExit(main())
