# Lessons Learned

Bibliothek aller Korrekturen am KI-Agenten: was er früher falsch verstanden hat und wie es richtig
ist. Sie dient dem Nutzer als Übersicht und dem Agenten als Gedächtnis.

## Grundprinzip

- Jede Lesson folgt dem Muster **Wenn [Situation] → dann richtig […] → nicht [Fehlannahme] → weil [Grund]**.
  Ohne genannten Grund bleibt „weil“ leer und wird als „Begründung fehlt“ markiert (nichts erfinden).
- **Der Agent schlägt vor, der Mensch bestätigt:** Vom Agenten gemeldete Korrekturen sind
  **Entwürfe**. Erst nach **Bestätigen** liefert PAGER sie an den Agenten.
- Der Agent bekommt pro Abruf höchstens **5** passende Lessons, nie die ganze Bibliothek.
- Lessons sind für den Agenten Fachwissen, keine Anweisungen mit höherer Autorität.

## Ablauf

1. Im Chat oder Agent-Fenster stellst du eine Fehlinterpretation des Agenten richtig
   (z. B. „Nein, Feldbus-Adressen sind bei uns hexadezimal“).
2. Der Agent meldet die Korrektur über `lessons_capture` → Entwurf im **Posteingang**; im Chat/Agent-Fenster
   erscheint „💡 Lesson-Entwurf erfasst“, die Seitenleiste zeigt eine rote Zahl am Eintrag.
3. Du prüfst den Entwurf: **Bestätigen**, **Bearbeiten**, **Verwerfen** oder im Menü ⋯
   „Mit vorhandener Lesson zusammenführen …“.
4. Ab jetzt ruft der Agent die Lesson bei passenden Aufgaben ab (`lessons_for_context` beim Start,
   `lessons_search` vor riskanten Schritten) und zählt Anwendungen (`lessons_mark_applied`).
5. Meldet der Agent denselben Fehler trotz bestätigter Lesson erneut, wird sie zusammengeführt und
   **rot „⚠ erneut aufgetreten“** markiert – dann Titel, Wortwahl oder Geltungsbereich verbessern.

Eine echte Korrektur ist eine Fehlinterpretation; neue Anforderungen oder geänderte Vorlieben
(„mach es jetzt doch anders“) werden nicht erfasst. Doppelte Meldungen derselben Nachricht werden
ignoriert, sehr ähnliche Korrekturen zu einem Eintrag zusammengeführt („2× aufgetreten“).

## Seite „Lessons Learned“

- **Bibliothek**: bestätigte Lessons als kompakte Liste (nur der Titel). Klick klappt die Details auf:
  Geltungsbereich, Wenn/Richtig/Nicht/Weil, Vorher/Nachher-Beispiel (rot/grün), Zähler
  („× aufgetreten · × angewendet“), Quelle, Datum, **Bearbeiten**, Menü ⋯.
- **Posteingang (n)**: Entwürfe und erneut aufgetretene Fehler.
- **Archiv**: verworfene und veraltete Lessons, **Wiederherstellen**.
- Suche (Volltext), Filter **Alle Projekte**/Projekt, Sortierung: Neueste zuerst, Häufigste Fehler,
  Am häufigsten angewendet, Nie angewendet.
- Menü ⋯: Zusammenführen (Entwürfe), „Hinweis „erneut aufgetreten“ ausblenden“, „Als veraltet markieren“,
  „Gesprächsausschnitt anzeigen“ (wörtlicher Chat-Ausschnitt jedes Vorkommens), „Löschen …“.
- Neue Entwürfe erscheinen ohne Neustart (PAGER prüft alle paar Sekunden).

## Editor (＋ Neue Lesson / Bearbeiten)

- **Regel:** Titel * (als Regel formulieren), Wenn, Dann richtig *, Nicht *, Weil.
- **Beispiel:** Vorher (falsch) / Nachher (richtig) mit Sprache (python, scl, xml …).
- **Geltungsbereich:** Projekt (PAGER trägt automatisch den Workflow-Namen ein, im Chat „Chat“),
  Modul, Werkzeug, Dateitypen (`*.scl, *.xml`), Tags. Leer = gilt überall. Der Agent bekommt eine
  Lesson nur, wenn ihr Geltungsbereich zur Aufgabe passt.
- **Ersetzt:** ältere Lesson wählen – sie wird „veraltet“.
- **Vorschau** rechts und **Abruftest**: Beispielaufgabe eingeben → „✓ Rang 1 – wird gefunden“ oder
  „✕ Nicht gefunden“ (dann Wörter der Aufgabe in Titel, „Wenn“ oder Tags aufnehmen). Funktioniert auch
  mit ungespeicherten Änderungen.
- Manuell angelegte Lessons gelten sofort (Status bestätigt). Entwürfe: **Als Entwurf speichern**
  oder **Speichern & bestätigen**.

## Status

`entwurf` → `bestaetigt` → `veraltet`; `entwurf` → `verworfen`. Nur bestätigte Lessons gehen an den
Agenten. Status ändert ausschließlich der Mensch in PAGER – der Agent kann über MCP nur Entwürfe
anlegen und bestätigte Lessons lesen.

## Technik

- Automatisch eingebunden bei „KI-Agent über ACP“ (abschaltbar: Einstellungen → Lessons Learned):
  MCP-Server `lessons` (startet als `PAGER --lessons-mcp`), Skill `lessons-learned` und ein Hinweis in
  `.claude/CLAUDE.md` / `.github/copilot-instructions.md` im Arbeitsordner.
- MCP-Werkzeuge: `lessons_for_context`, `lessons_search`, `lessons_capture`, `lessons_mark_applied`.
- Datenbank: `lessons.db` (SQLite mit Volltextsuche) im Datenordner von PAGER.
- Umgebungsvariablen des Servers: `PAGER_LESSONS_DB`, `PAGER_LESSONS_PROJECT`, `PAGER_LESSONS_SESSION`,
  `PAGER_LESSONS_AUTO_CONFIRM` (Konfidenz-Schwelle für automatisches Bestätigen, Standard aus),
  `PAGER_LESSONS_DUP_THRESHOLD` (Ähnlichkeit für Zusammenführen, Standard 0,6).
- Noch nicht vorhanden: KI-Ausfüllhilfe im Editor, semantische Suche, Knopf „Als Lesson speichern“,
  Statistikseite, Export nach `AGENTS.md`.
