# Bedienung von PAGER

## Startseite (Seitenleiste → Start)

- Zeigt alle Workflows als Kacheln, gruppiert nach **Kategorie** (Überschrift in Großbuchstaben).
  Die Kachel zeigt Symbol, Name, Beschreibung, Anzahl Schritte/Fragen und ggf. „💬 Agent-Fenster“.
- **Klick auf eine Kachel** startet den Workflow (die Kachel „wächst“ zur Seite auf).
- **Rechtsklick** → „▶ Starten“ oder „✎ Bearbeiten“.
- Ohne eigene Workflows erscheint „Noch keine Workflows“ mit **＋ Ersten Workflow anlegen** und
  **Importieren …**.
- Woher Workflows kommen: mitgelieferte Beispiele (abschaltbar), eigener Ordner, geteilte Ordner aus
  **Einstellungen → Ablage**. Beim Zurückkehren zur Startseite wird neu eingelesen.
- Fehlerhafte Workflow-Dateien werden oben als Warnung gemeldet.
- Mitgeliefertes Beispiel: **„Agent-Direktkontakt (Test)“** – zum Ausprobieren eines Agent-Fensters
  (im Demo-Modus simuliert `/werkzeug` eine Freigabe, `/frage` eine Rückfrage).

## Workflow ausführen (Assistent)

1. Kachel anklicken. Oben stehen Titel und „Schritt X von Y“, links ein Schrittzähler (bei schmalem
   Fenster ausgeblendet – dann zeigen Fortschrittsbalken und „Schritt X von Y“ den Stand).
2. Fragen beantworten. **Pflichtfelder sind mit * markiert**; „Weiter →“ prüft sie.
   - Dateien per Drag & Drop in das Feld ziehen oder „Durchsuchen …“.
   - **PDFs mit mehr als 100 Seiten** zerlegt beim Start ein Hilfs-Agent in einer eigenen Sitzung
     vollständig in Markdown-Teile (je 20 Seiten), bevor der eigentliche Auftrag startet – siehe
     „Lauf und Ergebnis“.
   - Das **Mausrad** blättert immer die Seite; Zahlen-, Datums- und Auswahlfelder ändern sich dabei nicht
     (Werte per Tastatur, Pfeilen im Feld oder Klick ändern).
   - Zahlen im deutschen Format (`12.000,5`), Einheiten werden angezeigt.
   - Fragen/Schritte mit Bedingung erscheinen erst, wenn die Bedingung erfüllt ist.
3. **Agent-Fenster-Schritte**: Dort schreibt man direkt mit dem Agenten (siehe unten). Je nach
   Workflow geht es erst weiter, wenn der Agent geantwortet hat. In Copilot Chat lässt sich der
   Schritt überspringen.
4. **Überprüfen & starten** („Alles bereit?“): alle Angaben je Schritt, **✎** springt zum Schritt.
   „Übergabe: …“ zeigt den Modus. Im Entwicklermodus gibt es **▸ Prompt-Vorschau anzeigen**.
5. Der letzte Knopf heißt je nach Lage **▶ Start** (Agent/Demo), **📋 Prompt erstellen** (Copilot Chat)
   oder **✓ Abschließen** (Workflow ohne abschließenden Auftrag). „← Start“ verlässt den Assistenten.

### Agent-Fenster im Workflow

- Zeigt den Output des Agenten: Antworttext, Gedanken (grau/kursiv), Werkzeugaufrufe, Plan,
  Systemhinweise – je nach Workflow-Einstellung „Anzeige“.
- Eingabefeld unten, **Strg+Enter** (macOS ⌘+Enter) sendet, „Senden ➤“.
- **Rückfragen** des Agenten (Auswahlfragen) erscheinen als hellblaues Formular: `↑`/`↓` wählen,
  `Leertaste` ankreuzen, `Enter` antwortet; „Überspringen“ oder „Abbrechen“ möglich; bei Auswahlfragen
  gibt es ein Feld „Eigene Antwort“.
- **Freigaben** (nur wenn die Freigabe-Regel nachfragt) erscheinen gelb mit den Optionen des Agenten.
- Modus- und Modellwahl, falls der Agent sie anbietet. **↻ Neu verbinden** bei Verbindungsverlust,
  **Anmelden …** bei fehlender Anmeldung. Im Entwicklermodus **{ } Rohdaten** (ACP-Nachrichten, lila).
- Alle Agent-Fenster eines Laufs und der abschließende Auftrag teilen sich **eine Sitzung** – der
  Agent kennt das bisherige Gespräch. Meldet der Agent dabei eine Korrektur als Lesson, erscheint
  „💡 Lesson-Entwurf erfasst …“.

## Übergabe an Copilot Chat (Modus „Copilot Chat“)

Seite „Übergabe an Copilot Chat“ in drei Schritten:
1. **Prompt ist in der Zwischenablage** – Zeichenzahl und eingebettete Dateien; **📋 Erneut kopieren**,
   ggf. **📂 Unterlagen-Ordner öffnen** (für Dateien, die nicht eingebettet werden konnten, z. B. Bilder).
2. **In Copilot Chat einfügen und absenden** – **↗ Copilot Chat öffnen** öffnet die Chat-Adresse.
3. **Antwort hier einfügen** – Antwort in Copilot kopieren, mit Strg+V oder **📥 Aus Zwischenablage
   einfügen** einfügen, dann **Ergebnis übernehmen →**.
- **Später fortsetzen** lässt den Lauf im Verlauf als „📋 Wartet auf Antwort“ stehen; Doppelklick
  dort öffnet die Übergabe erneut und kopiert den Prompt wieder.
- **✎ Angaben anpassen** führt zurück in den Assistenten.

## Lauf und Ergebnis (Modus „KI-Agent über ACP“, Demo, Copilot CLI)

- Während der Agent arbeitet: Status, Laufzeit, Arbeitsschritte (z. B. „Datei lesen“), offene
  Freigaben/Rückfragen oben auf der Seite; **■ Abbrechen**.
- **Große PDFs (mehr als 100 Seiten):** Zuerst erscheint „Große PDF wird zerlegt: … (N Seiten, M Teile)“.
  Ein Hilfs-Agent mit eigenem Kontext überträgt die PDF ohne Auslassungen in Markdown-Dateien
  (`eingaben/<frage>/<name>_teile/teil_01_seiten_001-020.md` …, Seitenbeginn als `<!-- Seite N -->`,
  Tabellen als Markdown, Abbildungen beschrieben). Danach bekommt der Haupt-Agent die Prompt-Vorlage
  und die Liste dieser Teile (statt der gekürzten PDF) mit der Anweisung, alle Teile vollständig zu lesen.
  Schreibt der Hilfs-Agent einen Teil nicht, ergänzt PAGER ihn aus dem maschinell extrahierten Text
  (Hinweis „… hat PAGER aus dem extrahierten Text ergänzt“). Im Demo-Modus wird das simuliert, bei
  „Copilot CLI – Einzelaufruf“ erstellt PAGER die Teile direkt aus dem Text. Gilt nur für PDFs, die im
  Workflow hochgeladen werden (nicht für feste Dateien) und nicht für Copilot Chat.
- **Dateinamen der Ergebnisse:** Alle Dateien, die PAGER zurückgibt, heißen
  `<Workflow>_<Datum>_ATLai.<endung>`, z. B. `Lieferantenbewertung_2026-12-01_ATLai.pdf` (Datum des Laufs,
  Leerzeichen → „-“, Sonderzeichen entfernt). Mehrere Dateien gleicher Endung: `…_ATLai_2.pdf` usw.
  PAGER benennt die Dateien des Agenten nach dem Lauf entsprechend um; auch **Markdown speichern …**
  und **PDF exportieren …** schlagen diesen Namen vor.
- Ergebnis: Antwort als formatierter Text **oder** (Rückgabe „Nur Dateien“) die Dateien des Agenten
  als Coverflow zum Öffnen und Speichern (**Öffnen**, **Speichern unter …**, **Alle speichern …**).
  Solange der Agent arbeitet, zeigt „Nur Dateien“ das drehende ATLAS-AI-Logo und „Der Agent arbeitet
  an deinen Dateien …“.
- **>_ CLI** (nur im Entwicklermodus, lila, unter „Der Agent arbeitet an deinen Dateien …“): öffnet die
  **rohe Ausgabe** der arbeitenden Agenten, **je Agent ein eigenes Fenster** (z. B. „CLI – Hilfs-Agent ·
  handbuch.pdf“ für das Zerlegen einer großen PDF und „CLI – Agent · Claude Code“ für den Auftrag).
  Der Verlauf ab Laufbeginn wird nachgeliefert; Agenten, die erst danach starten, öffnen ihr Fenster
  selbst. Bei ACP stehen dort die JSON-RPC-Nachrichten (`→` an den Agenten, `←` vom Agenten,
  `!` Fehlerausgabe), bei der Copilot CLI der Textstrom des Prozesses. Oben rechts **Zeilenumbruch**
  und **Kopieren**; „● arbeitet“ bzw. „beendet“ zeigt den Zustand. Die Fenster bleiben nach dem Lauf
  offen, schließen sich beim nächsten Lauf und wenn der Entwicklermodus ausgeschaltet wird.
  Im Text-Modus stehen erstellte Dateien unter der Antwort.
- Aktionen: **📂 Arbeitsordner**, **✎ Angaben anpassen** (gleicher Workflow, Antworten vorausgefüllt),
  **Markdown speichern …**, **PDF exportieren …**, **Neuer Durchlauf**.
- Workflows ohne abschließenden Auftrag zeigen nach „Abschließen“ die Dateien des Agenten bzw. die
  Angaben und Gesprächsverläufe.

## Chat (Seitenleiste → Chat)

Freier Chat mit dem KI-Agenten im Stil der Claude-Desktop-App.
- Voraussetzung: **Einstellungen → Verbindung zur KI → Übergabe = „KI-Agent über ACP“** (oder Demo-Modus).
  Sonst zeigt die Seite „Der Chat braucht einen KI-Agenten“ mit **⚙️ Zu den Einstellungen**.
- Beim Öffnen verbindet PAGER sich schon mit dem Agenten; der Status steht oben rechts
  (gelb = verbindet, grün = bereit, blau = antwortet, rot = Fehler).
- Leerer Chat: „Wie kann ich helfen?“ mit Vorschlägen (z. B. „Was kann PAGER alles?“).
- **Eingabe:** Enter sendet, Umschalt+Enter = neue Zeile. Das Feld wächst bis 8 Zeilen.
- **Anhänge:** **+** im Eingabefeld oder Dateien auf das Fenster ziehen. Angehängte Dateien
  erscheinen als Chips (✕ entfernt) und werden beim Senden nach `anhaenge/` im Chat-Ordner kopiert;
  der Agent liest sie von dort.
- Während der Agent antwortet, wird der Senden-Knopf zum **■ Stopp**.
- **Rückfragen** und **Freigaben** erscheinen direkt über dem Eingabefeld (Bedienung wie im Agent-Fenster).
- Antworten des Agenten: Markdown (Überschriften, Listen, Tabellen, Code), darüber kleine
  Arbeitsschritte (⚙ … ✓). **⧉ Kopieren** unter jeder Antwort kopiert sie als Markdown.
- **✎ Neuer Chat** beginnt neu (neue Sitzung, neuer Ordner). **↻ Neu verbinden** / **Anmelden …**
  erscheinen bei Verbindungsproblemen.
- Der Agent im Chat kennt PAGER über diesen Skill und nutzt – falls aktiv – Lessons Learned.
- **Chat-Verlauf:** **☰** links neben „Chat“ blendet die Liste früherer Chats ein/aus (bei breitem
  Fenster automatisch sichtbar). Neueste oben, mit Titel (erste Nachricht) und Zeit („Heute, 14:05“).
  - **Suchen** im Feld „Chats durchsuchen …“ (Titel und Inhalt).
  - **Klick** öffnet den Chat: Alle Nachrichten erscheinen wieder, oben steht der Titel. Einfach
    weiterschreiben – PAGER startet eine neue Agent-Sitzung im selben Ordner und schickt mit der ersten
    neuen Nachricht den bisherigen Verlauf mit (die letzten ca. 40.000 Zeichen), damit der Agent den
    Zusammenhang kennt. Anhänge liegen weiter in `anhaenge/`.
  - **Chat löschen** (oder Rechtsklick → Löschen …) entfernt Verlauf und Anhänge nach Rückfrage endgültig.
  - **✎** in der Liste bzw. **✎ Neuer Chat** beginnt einen neuen Chat.
- Ablage: `<Datenordner>/chats/<Datum_Uhrzeit>/` mit `chat.json` (Verlauf für die App), `chat.md`
  (Verlauf zum Lesen) und `anhaenge/`.
- Nach dem Speichern geänderter Einstellungen verbindet der Chat beim nächsten Senden neu.

## Verlauf (Seitenleiste → Verlauf)

- Tabelle aller Läufe: Datum, Workflow, Betreff, Status (✅ Fertig, ⛔ Fehler, ⏹ Abgebrochen,
  ⏳ Unterbrochen, 📋 Wartet auf Antwort, 💬 Agent-Fenster offen).
- Doppelklick oder **Ergebnis öffnen**; **📂 Ordner öffnen** zeigt den Arbeitsordner; **⟳ Aktualisieren**.
- Ablageort: **Einstellungen → Ablage → Verlauf** (Tooltip über der Anzahl zeigt den Pfad).

## Lessons Learned (Seitenleiste → Lessons Learned)

Kurzfassung – Details in `lessons-learned.md`: **Bibliothek** (bestätigte Lessons als Liste, Klick
klappt Details auf), **Posteingang (n)** (Entwürfe des Agenten bestätigen/verwerfen), **Archiv**
(verworfen/veraltet), **＋ Neue Lesson** öffnet den Editor.

## Einstellungen

Siehe `einstellungen.md`. Schnellwege: **Einstellungen → PAGER einrichten → Einführung starten**
(erklärt PAGER, richtet die Verbindung ein und begleitet den ersten Workflow) oder **Nur Verbindung
einrichten** (Assistent mit automatischem Verbindungstest).

## Einführung (erster Durchlauf mit Begleitung)

**Einstellungen → PAGER einrichten → Einführung starten** (danach „Einführung wiederholen“):
1. **Willkommen bei PAGER** – was PAGER kann.
2. **So läuft ein Workflow** – die vier Schritte: wählen, Fragen beantworten, prüfen & starten, Ergebnis nutzen.
3. **Verbindung zur KI** – **So lassen** (bestehende Verbindung, nur wenn schon eingerichtet),
   **KI-Agent verbinden** (öffnet mit „Einrichten …“ den Einrichtungsassistenten; wird er abgebrochen,
   bleibt die Einführung auf dieser Seite) oder **Erst mal ausprobieren** (Demo-Modus).
4. **Dein erster Workflow** – Workflow auswählen.
5. **Los geht’s** → **Workflow starten**. „Später“ schließt die Einführung jederzeit.

Danach begleitet ein blauer Hinweis („EINFÜHRUNG · SCHRITT x VON 4“) oben auf der Seite den Lauf:
Fragen beantworten → Prüfen & starten → Der Agent arbeitet (bzw. Prompt übergeben bei Copilot Chat) →
**Geschafft!** mit **Einführung abschließen**. **Beenden** im Hinweis bricht die Begleitung ab; schlägt
der Lauf fehl, erklärt ein oranger Hinweis, was zu prüfen ist. Abgeschlossen wird auch mit „Neuer
Durchlauf“ nach dem Ergebnis. PAGER merkt sich das (`intro_done`).

## Fenstergröße

Das Fenster ist frei skalierbar (mindestens 760 × 540 Pixel). Bei schmalem Fenster (unter ca. 1040 Pixel)
wird die Seitenleiste kompakt: nur Symbole, Namen als Tooltip, Verbindungsstatus als farbiger Punkt.
Formulare stellen die Beschriftung dann über das Feld, Hinweise brechen um, Knopfleisten und
Auswahlknöpfe laufen in die nächste Zeile, lange Titel werden mit „…“ gekürzt (voller Text als Tooltip).
