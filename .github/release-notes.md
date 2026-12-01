## Neu in 0.5.0

- **Chat:** Neuer Eintrag in der Seitenleiste (über den Einstellungen) – frei mit dem KI-Agenten schreiben, im Stil der Claude-Desktop-App. Mit Anhängen (**+** oder Drag & Drop), Rückfragen und Freigaben direkt über dem Eingabefeld, Stopp-Knopf und „Kopieren“ unter jeder Antwort. Voraussetzung: „KI-Agent über ACP“ oder Demo-Modus.
- **PAGER-Hilfe:** Der Agent kennt PAGER jetzt vollständig. Ein mitgelieferter Skill beschreibt Bedienung und Technik – frag im Chat einfach „Wie lege ich einen Workflow an?“ oder „Was bewirkt diese Einstellung?“.
- **Lessons Learned:** Neue Bibliothek in der Seitenleiste. Korrigierst du den Agenten im Chat oder Agent-Fenster, legt er einen Entwurf an (rote Zahl am Symbol). Nach dem Bestätigen ruft er die Lesson bei passenden Aufgaben selbst ab. Mit Posteingang, Archiv, Editor samt Live-Vorschau und Abruftest. Alles wird automatisch eingebunden – nichts einzurichten (abschaltbar unter *Einstellungen → Lessons Learned*).
- **Aufgeräumter:** Graue Erklärtexte sind kurz; ausführliche Erklärungen stehen hinter einem kleinen **?**. Die Hervorhebung in der Seitenleiste blendet jetzt zügig über.

## Neu in 0.4.1

- **Seitenleiste:** unter dem ATLAS-AI-Schriftzug steht jetzt „PAGER“; Start, Verlauf und Einstellungen haben Symbole im Apple-Stil statt Emojis.
- **Animation zurück:** Beim Verlassen eines Workflows (Zurück-Pfeil, „Start“ in der Seitenleiste, „Neuer Durchlauf“) schrumpft die Seite wieder in ihre Kachel auf der Startseite.
- **„Start“:** Der Knopf zum Absenden heißt jetzt einfach „▶ Start“.

## Neu in 0.4.0

- **Workflows statt Walkthroughs:** Überall in PAGER heißen die geführten Abläufe jetzt *Workflows*.
- **Einrichtungsassistent:** Unter *Einstellungen → PAGER einrichten* führt ein Assistent durch die Verbindung zum KI-Agenten: GHE-Adresse eingeben, PAGER testet die Verbindung automatisch.
- **Entwicklermodus:** Ein Schalter in den Einstellungen blendet bei jedem Vorgang ein Protokoll ein, außerdem die Prompt-Vorschau, die ACP-Rohdaten im Agent-Fenster und die Auswahl der Freigaben. Ohne Entwicklermodus bleibt die Oberfläche aufgeräumt.
- **Freigaben:** Standard ist jetzt „Alles erlauben“ – der Agent arbeitet ohne Rückfragen.
- **ID folgt dem Namen:** Wird ein Workflow umbenannt, ändern sich ID und Dateiname mit (sofern die ID nicht von Hand vergeben wurde).
- **Neue Optik:** ruhigeres, helleres Design mit dem ATLAS-AI-Schriftzug in der leicht bläulichen Seitenleiste, Einstellungen unten über dem Verbindungsstatus und dezenten Animationen – ein Workflow öffnet sich, indem seine Kachel auf die volle Größe wächst.
- **Windows:** Das App-Icon erscheint jetzt auch im Explorer, in der Taskleiste und in der Titelleiste.

## Download

| System | Datei | Hinweis |
|---|---|---|
| Windows 10/11 | `PAGER-…-windows.zip` | **Empfohlen.** Entpacken und `PAGER\PAGER.exe` starten. |
| Windows 10/11 | `PAGER-…-windows.exe` | Einzelne Datei, startet etwas langsamer (entpackt sich bei jedem Start). |
| macOS 12+ (Apple Silicon) | `PAGER-…-macos.zip` | Entpacken und `PAGER.app` in *Programme* ziehen. |

Eine Installation oder Administratorrechte sind nicht nötig.

### Beim ersten Start

Die Programme sind nicht von einem Hersteller signiert. Deshalb warnt das Betriebssystem beim ersten Start:

- **Windows (SmartScreen):** *Weitere Informationen → Trotzdem ausführen*.
- **macOS:** Beim ersten Öffnen meldet macOS, dass PAGER nicht geöffnet werden kann. Wähle dann *Systemeinstellungen → Datenschutz & Sicherheit → Dennoch öffnen*. Alternativ im Terminal: `xattr -dr com.apple.quarantine /Applications/PAGER.app`

### Für den KI-Agenten

PAGER bringt den Agenten nicht mit. Für Claude Code brauchst du die [Claude Code CLI](https://docs.anthropic.com/en/docs/claude-code/setup) und [Node.js](https://nodejs.org/) (für den ACP-Adapter). Die Einrichtungsprüfung in den Einstellungen zeigt, was fehlt.
