## Neu in dieser Version

- **Ergebnis als Dateien:** Im Walkthrough-Editor lässt sich unter *Allgemein → Rückgabe* „Nur Dateien des Agenten“ wählen. Dann zeigt PAGER statt der Chat-Antwort die Dateien, die der Agent erstellt hat (z. B. PDF, Bilder, Word), zum Öffnen und Speichern. Der Agent bekommt dafür eine feste Anweisung, wo er die Dateien ablegen soll. Auch im Text-Modus werden erstellte Dateien angeboten.
- **Arbeitsschritte sichtbar:** Während eines Laufs zeigt PAGER live, woran der Agent gerade arbeitet, auch wenn noch kein Antworttext da ist.
- **Skills:** Unter *Einstellungen → Skills* einen Ordner wählen. PAGER findet darin alle Skills (Ordner mit `SKILL.md`) und stellt sie dem Agenten bei jedem Lauf zur Verfügung.
- **Editor:** Schritte und Fragen lassen sich per Drag & Drop verschieben. Die Prompt-Vorschau kann pro Walkthrough abgeschaltet werden.
- **Bedienung:** Auswahllisten verstellen sich nicht mehr versehentlich mit dem Mausrad, die Seite scrollt stattdessen.
- **Neues App-Icon und Logo.**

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
