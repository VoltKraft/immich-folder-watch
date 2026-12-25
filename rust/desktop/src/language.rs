//! Text from the ordinary English and German desktop views.
pub(crate) fn text(german: bool, source: &str) -> &str {
    if !german {
        return source;
    }
    match source {
        "Overview" => "Übersicht",
        "Folders" => "Ordner",
        "Connection" => "Verbindung",
        "Settings" => "Einstellungen",
        "Prepare return to .NET" => "Rückkehr zu .NET vorbereiten",
        "Prepare a verified copy for .NET?" => "Geprüfte Kopie für .NET vorbereiten?",
        "Run final scan and prepare copy" => "Abschlussscan starten und Kopie vorbereiten",
        "Cancel" => "Abbrechen",
        "Monitoring will stay paused after the final scan. The scan can upload, download or delete files according to your saved settings." => {
            "Die Überwachung bleibt nach dem Abschlussscan pausiert. Je nach gespeicherten Einstellungen kann der Scan Dateien hochladen, herunterladen oder löschen."
        }
        "Rust will create a separate directory containing the verified settings and database for .NET." => {
            "Rust erstellt ein separates Verzeichnis mit den geprüften Einstellungen und der Datenbank für .NET."
        }
        "The final scan covers only selected files. Back up edits to excluded files and inactive folders separately. Cleanup checksums stay in the Rust profile." => {
            "Der Abschlussscan berücksichtigt nur ausgewählte Dateien. Sichere Änderungen an ausgeschlossenen Dateien und inaktiven Ordnern separat. Die Prüfsummen für ausstehende Bereinigungen bleiben im Rust-Profil."
        }
        "Save your changes before preparing the return copy." => {
            "Speichere deine Änderungen, bevor du die Rückkehrkopie vorbereitest."
        }
        "Turn off Start in background at login before preparing the return copy." => {
            "Deaktiviere „Bei Anmeldung im Hintergrund starten“, bevor du die Rückkehrkopie vorbereitest."
        }
        "Running final scan and preparing the return copy…" => {
            "Abschlussscan läuft und Rückkehrkopie wird vorbereitet…"
        }
        "Verified copy for .NET" => "Geprüfte Kopie für .NET",
        "Quit Rust, then restore config.yaml and sync-state.db together in a fresh .NET profile directory." => {
            "Beende Rust und stelle config.yaml und sync-state.db gemeinsam in einem neuen .NET-Profilverzeichnis wieder her."
        }
        "Could not prepare the return copy" => "Rückkehrkopie konnte nicht vorbereitet werden",
        "Open logs to check for file errors, then try again after correcting the problem. If the saved settings changed, reload the profile first." => {
            "Prüfe die Protokolle auf Dateifehler. Behebe das Problem und versuche es erneut. Lade das Profil zuerst neu, wenn sich die gespeicherten Einstellungen geändert haben."
        }
        "The worker did not report a verified export directory." => {
            "Der Hintergrundprozess hat kein geprüftes Exportverzeichnis gemeldet."
        }
        "Saved settings changed before the export. Reload the profile." => {
            "Die gespeicherten Einstellungen haben sich vor dem Export geändert. Lade das Profil neu."
        }
        "Settings changed while preparing the .NET copy." => {
            "Die Einstellungen haben sich während der Vorbereitung der .NET-Kopie geändert."
        }
        "The recovered files differ from the final scan checkpoint." => {
            "Die kopierten Dateien stimmen nicht mit der Sicherung des Abschlussscans überein."
        }
        "scan ended with pending or failed files" => {
            "Der Scan endete mit ausstehenden oder fehlgeschlagenen Dateiübertragungen."
        }
        "Activity log" => "Aktivitätsprotokoll",
        "Uploading" => "Wird hochgeladen",
        "Downloading" => "Wird heruntergeladen",
        "Inactive" => "Inaktiv",
        "Sync error" => "Synchronisationsfehler",
        "Graphics device lost" => "Verbindung zum Grafikgerät verloren",
        "The graphics device was lost. The editor reopened with your changes." => {
            "Die Verbindung zum Grafikgerät ging verloren. Der Editor wurde mit deinen Änderungen wieder geöffnet."
        }
        "Dismiss" => "Ausblenden",
        "Desktop notification could not be sent" => {
            "Desktop-Benachrichtigung konnte nicht gesendet werden"
        }
        "Check your desktop notification settings. You can read the latest status in Overview." => {
            "Prüfe die Benachrichtigungseinstellungen deines Desktops. Den aktuellen Status findest du in der Übersicht."
        }
        "of" => "von",
        "Add folder" => "Ordner hinzufügen",
        "Add watched folder" => "Überwachten Ordner hinzufügen",
        "Album name" => "Albumname",
        "Allow an unencrypted HTTP connection" => "Unverschlüsselte HTTP-Verbindung erlauben",
        "API key" => "API-Schlüssel",
        "Bidirectional sync" => "In beide Richtungen synchronisieren",
        "Check login startup again" => "Autostart erneut prüfen",
        "Check saved connection" => "Gespeicherte Verbindung prüfen",
        "Check edited connection" => "Geänderte Verbindung prüfen",
        "Checking the edited connection…" => "Geänderte Verbindung wird geprüft…",
        "Show API key" => "API-Schlüssel anzeigen",
        "Saved API key" => "Gespeicherter API-Schlüssel",
        "Copy saved API key" => "Gespeicherten API-Schlüssel kopieren",
        "Reading the saved API key…" => "Gespeicherter API-Schlüssel wird gelesen…",
        "Could not show the saved API key. Reload the saved profile and try again." => {
            "Der gespeicherte API-Schlüssel konnte nicht angezeigt werden. Laden Sie das gespeicherte Profil erneut und versuchen Sie es noch einmal."
        }
        "Last permission check" => "Letzte Berechtigungsprüfung",
        "View connection check" => "Verbindungsprüfung anzeigen",
        "Permissions" => "Berechtigungen",
        "Server URL" => "Serveradresse",
        "Required for these settings" => "Für diese Einstellungen erforderlich",
        "Optional for these settings" => "Für diese Einstellungen optional",
        "Warning" => "Warnung",
        "NotChecked" => "Nicht geprüft",
        "Checking" => "Prüfung läuft",
        "Permissions have not been checked for these settings" => {
            "Berechtigungen für diese Einstellungen noch nicht geprüft"
        }
        "Passed" => "Erfolgreich",
        "Failed" => "Fehlgeschlagen",
        "Skipped" => "Übersprungen",
        "Server reachable" => "Server erreichbar",
        "Server unreachable" => "Server nicht erreichbar",
        "Last checked" => "Zuletzt geprüft",
        "Connection timed out" => "Zeitüberschreitung bei der Verbindung",
        "TLS initialization failed" => "TLS-Initialisierung fehlgeschlagen",
        "Invalid server response" => "Ungültige Serverantwort",
        "Response too large" => "Serverantwort zu groß",
        "Proxy unavailable" => "Proxy nicht verfügbar",
        "Could not connect" => "Verbindung fehlgeschlagen",
        "Use default log directory" => "Standard-Protokollordner verwenden",
        "Import your .NET profile?" => "Vorhandenes .NET-Profil übernehmen?",
        "Open your .NET profile in the portable application" => {
            "Ihr .NET-Profil in der portablen Anwendung öffnen"
        }
        "Quit Immich Folder Watch in all sessions and uninstall the Flatpak, keeping its app data. Open the portable Rust application and choose Import profile." => {
            "Beenden Sie Immich Folder Watch in allen Sitzungen. Deinstallieren Sie das Flatpak und behalten Sie die Anwendungsdaten. Öffnen Sie die portable Rust-Anwendung und wählen Sie „Profil übernehmen“."
        }
        "Import the updated .NET profile?" => "Aktualisiertes .NET-Profil übernehmen?",
        "Finish your .NET profile import?" => "Übernahme des .NET-Profils abschließen?",
        "The .NET profile has changed" => "Das .NET-Profil hat sich geändert",
        "Reserved destination for the copy" => "Reservierter Zielordner für die Kopie",
        "The .NET profile changed after this copy was prepared. Rust will keep the copy at the reserved destination without monitoring its folders. Review the current .NET profile next and confirm its import separately." => {
            "Seit der Vorbereitung dieser Kopie hat sich das .NET-Profil geändert. Rust behält die Kopie im reservierten Zielordner, ohne ihre Ordner zu überwachen. Prüfen Sie anschließend das aktuelle .NET-Profil und bestätigen Sie dessen Übernahme separat."
        }
        "Keep copy and review" => "Kopie behalten und prüfen",
        "Keeping prepared copy…" => "Vorbereitete Kopie wird aufbewahrt…",
        "Quit Immich Folder Watch in all sessions and uninstall the Flatpak, keeping its app data. Open the portable Rust application and choose Keep copy and review." => {
            "Beenden Sie Immich Folder Watch in allen Sitzungen. Deinstallieren Sie das Flatpak und behalten Sie die Anwendungsdaten. Öffnen Sie die portable Rust-Anwendung und wählen Sie „Kopie behalten und prüfen“."
        }
        "Invalid interrupted import offer" => {
            "Die Angaben zur abgebrochenen Übernahme sind ungültig."
        }
        "Invalid import offer" => "Die Angaben zur Profilübernahme sind ungültig.",
        "Invalid import path" => "Ein Pfad für die Profilübernahme ist ungültig.",
        "The import paths overlap" => "Die Pfade für die Profilübernahme überschneiden sich.",
        "The import returned a different destination" => {
            "Die Übernahme hat einen anderen Zielordner gemeldet."
        }
        "The worker did not confirm the reserved copy. Review the paths again." => {
            "Der Hintergrundprozess hat die Kopie im reservierten Zielordner nicht bestätigt. Prüfen Sie die Pfade erneut."
        }
        "The import worker stopped unexpectedly" => {
            "Der Hintergrundprozess für die Übernahme wurde unerwartet beendet."
        }
        "could not confirm a clean shutdown of the active database" => {
            "Der ordnungsgemäße Abschluss der aktiven Datenbank konnte nicht bestätigt werden."
        }
        "Before restarting, restore the original SQLite files or recover a sealed backup." => {
            "Stellen Sie vor dem Neustart die ursprünglichen SQLite-Dateien oder eine geprüfte Sicherung wieder her."
        }
        "the active database is busy during shutdown" => {
            "Die aktive Datenbank wird beim Beenden noch verwendet."
        }
        "The import source or destination changed. Review the current paths before importing." => {
            "Quelle oder Ziel der Übernahme hat sich geändert. Prüfen Sie vor der Übernahme die aktuellen Pfade."
        }
        "The registered import changed. Review the current paths before importing." => {
            "Die registrierte Übernahme hat sich geändert. Prüfen Sie vor der Übernahme die aktuellen Pfade."
        }
        "The prepared import still matches the original profile." => {
            "Die vorbereitete Kopie stimmt weiterhin mit dem ursprünglichen Profil überein."
        }
        "Review the interrupted import before keeping its copy." => {
            "Prüfen Sie die abgebrochene Profilübernahme, bevor Sie die Kopie behalten."
        }
        "The destination is already occupied. Review the current paths." => {
            "Der Zielordner ist bereits belegt. Prüfen Sie die aktuellen Pfade."
        }
        "The interrupted successor is no longer reserved." => {
            "Das Ziel für die abgebrochene Profilübernahme ist nicht mehr reserviert."
        }
        "Existing .NET profile" => "Vorhandenes .NET-Profil",
        "Previous Rust profile" => "Bisheriges Rust-Profil",
        "Continue if the .NET profile contains the sync history you want to use. Quit and uninstall the .NET app, keeping its data. Rust will start monitoring its folders. Your previous Rust settings, history and backups stay in the folder shown above." => {
            "Fahren Sie fort, wenn das .NET-Profil den gewünschten Synchronisierungsverlauf enthält. Beenden und deinstallieren Sie die .NET-App und behalten Sie ihre Daten. Rust beginnt dann mit der Ordnerüberwachung. Die bisherigen Rust-Einstellungen, der Verlauf und die Sicherungen bleiben im oben angegebenen Ordner erhalten."
        }
        "Rust profile destination" => "Ziel für das Rust-Profil",
        "The update preserved your original .NET profile. Rust will copy its settings and sync history to the destination above and start monitoring its folders." => {
            "Beim Update wurde Ihr ursprüngliches .NET-Profil erhalten. Rust kopiert dessen Einstellungen und Synchronisierungsverlauf in den oben angegebenen Zielordner und beginnt mit der Ordnerüberwachung."
        }
        "Your previous Rust profile and its backups stay in the folder shown above." => {
            "Ihr bisheriges Rust-Profil und seine Sicherungen bleiben im oben angegebenen Ordner erhalten."
        }
        "Quit the .NET app in all sessions and uninstall it, keeping its app data. Rust will open a writable copy of its settings and sync history and monitor its configured folders." => {
            "Beenden Sie die .NET-App in allen Sitzungen und deinstallieren Sie sie. Behalten Sie die Anwendungsdaten. Rust öffnet eine beschreibbare Kopie der Einstellungen und des Synchronisierungsverlaufs und überwacht die konfigurierten Ordner."
        }
        "Import profile" => "Profil übernehmen",
        "The import history is too large. Keep the existing profiles and choose a shorter destination path." => {
            "Der Übernahmeverlauf ist zu groß. Behalten Sie die vorhandenen Profile und wählen Sie einen kürzeren Zielpfad."
        }
        "The original settings are in use. Stop monitoring and close both applications before repeating the import." => {
            "Die ursprünglichen Einstellungen werden gerade verwendet. Stoppen Sie die Überwachung und beenden Sie beide Anwendungen, bevor Sie die Übernahme wiederholen."
        }
        "Import updated profile" => "Aktualisiertes Profil übernehmen",
        "Finish import" => "Übernahme abschließen",
        "Review paths again" => "Pfade erneut prüfen",
        "Continue without importing" => "Ohne Übernahme fortfahren",
        "Importing profile…" => "Profil wird übernommen…",
        "An unregistered copy interrupted the profile switch." => {
            "Eine noch nicht registrierte Kopie blockiert den Profilwechsel."
        }
        "Quit both applications and keep both profiles. If this is the interrupted copy, move only this directory to a private location outside the data folder. Keep the copy. Reopen the desktop and review the import." => {
            "Beenden Sie beide Anwendungen und behalten Sie beide Profile. Wenn der angezeigte Ordner die Kopie aus dem abgebrochenen Import enthält, verschieben Sie nur diesen Ordner an einen privaten Ort außerhalb des Datenordners. Bewahren Sie die Kopie auf. Öffnen Sie die Anwendung erneut und prüfen Sie die Übernahme."
        }
        "The profile switch is blocked by an unreadable or unsafe staging directory. Quit both applications and keep both profiles. Check the data folder and its permissions before trying again." => {
            "Der Ordner für die Zwischenkopie ist nicht lesbar oder konnte nicht sicher geprüft werden. Der Profilwechsel ist blockiert. Beenden Sie beide Anwendungen und behalten Sie beide Profile. Prüfen Sie vor dem nächsten Versuch den Datenordner und seine Zugriffsrechte."
        }
        "Could not update login startup" => "Autostart konnte nicht aktualisiert werden",
        "Check the existing login entry and open the updated application again." => {
            "Prüfen Sie den vorhandenen Autostart-Eintrag und öffnen Sie die aktualisierte Anwendung erneut."
        }
        "Could not open the saved profile" => {
            "Das gespeicherte Profil konnte nicht geöffnet werden"
        }
        "Check the registered import and its original location, then try again." => {
            "Prüfen Sie die registrierte Übernahme und den ursprünglichen Speicherort. Versuchen Sie es anschließend erneut."
        }
        "Try again" => "Erneut versuchen",
        "Open logs" => "Protokolle öffnen",
        "Could not open the log viewer" => "Die Protokollanzeige konnte nicht geöffnet werden",
        "Saved activity unavailable" => "Gespeichertes Protokoll nicht verfügbar",
        "Session log" => "Sitzungsprotokoll",
        "Desktop messages" => "Meldungen der Oberfläche",
        "Worker activity" => "Aktivität des Hintergrunddienstes",
        "Close log" => "Protokoll schließen",
        "Checking access and applying configuration…" => {
            "Zugriff wird geprüft und Konfiguration übernommen…"
        }
        "Checking login startup…" => "Autostart wird geprüft…",
        "Checking the saved connection…" => "Gespeicherte Verbindung wird geprüft…",
        "Choose folder…" => "Ordner wählen…",
        "Edit folder path manually" => "Ordnerpfad manuell bearbeiten",
        "Configuration saved" => "Konfiguration gespeichert",
        "Monitoring changed during the check. Apply the draft again." => {
            "Die Überwachung wurde während der Prüfung geändert. Bitte übernehmen Sie den Entwurf erneut."
        }
        "Monitoring could not resume with the previous settings." => {
            "Die Überwachung mit den vorherigen Einstellungen konnte nicht fortgesetzt werden."
        }
        "Settings were saved, but monitoring could not start." => {
            "Die Einstellungen wurden gespeichert. Die Überwachung konnte nicht starten."
        }
        "Saved settings changed before the scan could start. Reload the profile." => {
            "Die gespeicherten Einstellungen haben sich vor dem Scan geändert. Laden Sie das Profil erneut."
        }
        "Reload the saved profile to use these settings." => {
            "Laden Sie das gespeicherte Profil erneut, um diese Einstellungen zu verwenden."
        }
        "Connection check failed" => "Verbindungsprüfung fehlgeschlagen",
        "Connection check passed" => "Verbindungsprüfung erfolgreich",
        "Connection check passed with warnings" => "Verbindungsprüfung mit Warnungen abgeschlossen",
        "Configuration applied with permission warnings" => {
            "Konfiguration mit Berechtigungswarnungen übernommen"
        }
        "All checked permissions are available." => "Alle geprüften Berechtigungen sind vorhanden.",
        "These settings can be applied. Some optional permissions are missing or could not be verified." => {
            "Diese Einstellungen können übernommen werden. Einige optionale Berechtigungen fehlen oder konnten nicht geprüft werden."
        }
        "These settings can be applied. Immich could not verify every required permission." => {
            "Diese Einstellungen können übernommen werden. Immich konnte nicht alle erforderlichen Berechtigungen prüfen."
        }
        "A required permission is missing or could not be verified. These settings cannot be applied." => {
            "Eine erforderliche Berechtigung fehlt oder konnte nicht geprüft werden. Diese Einstellungen können nicht übernommen werden."
        }
        "API key accepted by Immich." => "Immich hat den API-Schlüssel akzeptiert.",
        "Immich rejected the API key." => "Immich hat den API-Schlüssel abgelehnt.",
        "API key could not be validated against the current Immich API endpoints." => {
            "Der API-Schlüssel konnte über die vorhandenen Immich-Endpunkte nicht geprüft werden."
        }
        "Not checked yet." => "Noch nicht geprüft.",
        "Not checked because the Immich inputs are not valid yet." => {
            "Die Immich-Einstellungen müssen vor der Prüfung korrigiert werden."
        }
        "Not checked because the URL could not be verified." => {
            "Die Prüfung wurde übersprungen, weil die Serveradresse nicht bestätigt werden konnte."
        }
        "Not checked because the API key was not accepted." => {
            "Die Prüfung wurde übersprungen, weil Immich den API-Schlüssel nicht akzeptiert hat."
        }
        "Not checked because the Immich access check failed unexpectedly." => {
            "Die Prüfung wurde übersprungen, weil die Zugriffsprüfung unerwartet abgebrochen ist."
        }
        "immich.serverApiUrl is required." => "Geben Sie die Immich-Serveradresse ein.",
        "immich.serverApiUrl must be a valid absolute URL." => {
            "Geben Sie die vollständige Immich-Serveradresse ein."
        }
        "immich.serverApiUrl must use HTTPS (or explicitly permitted HTTP)." => {
            "Verwenden Sie HTTPS oder erlauben Sie HTTP ausdrücklich."
        }
        "immich.serverApiUrl must use HTTPS. To explicitly accept unencrypted API keys and media, set immich.allowInsecureHttp: true in config.yaml." => {
            "Verwenden Sie HTTPS oder erlauben Sie ausdrücklich eine unverschlüsselte HTTP-Verbindung."
        }
        "immich.serverApiUrl must not contain user credentials, a query, or a fragment." => {
            "Entfernen Sie Zugangsdaten, Abfrageparameter und Fragmente aus der Serveradresse."
        }
        "immich.serverApiUrl must include '/api' at the end of the path." => {
            "Die Immich-Serveradresse muss auf /api enden."
        }
        "immich.apiKey is required." => "Geben Sie einen Immich-API-Schlüssel ein.",
        "immich.apiKey must be replaced with a real Immich API key." => {
            "Ersetzen Sie den Platzhalter durch einen Immich-API-Schlüssel."
        }
        "The Immich request timed out." => "Die Zeit für die Anfrage an Immich ist abgelaufen.",
        "The request to the configured Immich server failed." => {
            "Die Anfrage an den konfigurierten Immich-Server ist fehlgeschlagen."
        }
        "The access check configuration changed." => {
            "Die Einstellungen wurden während der Zugriffsprüfung geändert."
        }
        "Request headers must contain only ASCII characters." => {
            "Die Kopfzeilen der Anfrage dürfen nur ASCII-Zeichen enthalten."
        }
        "Could not read the Immich response body." => {
            "Die Antwort von Immich konnte nicht gelesen werden."
        }
        "Timed out reading the Immich response body." => {
            "Die Zeit zum Lesen der Immich-Antwort ist abgelaufen."
        }
        "Unsupported Immich response charset." => {
            "Der Zeichensatz der Immich-Antwort wird nicht unterstützt."
        }
        "Diagnostic text containing the API key was withheld." => {
            "Der Diagnosetext wurde ausgeblendet, um den API-Schlüssel zu schützen."
        }
        "Connection verified and configuration applied" => {
            "Verbindung geprüft und Konfiguration übernommen"
        }
        "Default prototype profile" => "Standardprofil des Prototyps",
        "Discard and quit" => "Verwerfen und beenden",
        "Discard unsaved changes and quit?" => "Ungespeicherte Änderungen verwerfen und beenden?",
        "Discard unsaved changes?" => "Ungespeicherte Änderungen verwerfen?",
        "Enter API key" => "API-Schlüssel eingeben",
        "Excluded filenames" => "Ausgeschlossene Dateinamen",
        "Excluded folders" => "Ausgeschlossene Ordner",
        "File extensions" => "Dateiendungen",
        "File filters" => "Dateifilter",
        "File readiness timeout (seconds)" => "Wartezeit auf fertige Dateien (Sekunden)",
        "Files per batch" => "Dateien je Durchlauf",
        "Folder chooser closed unexpectedly" => "Die Ordnerauswahl wurde unerwartet beendet",
        "Full path to a folder" => "Vollständiger Ordnerpfad",
        "Immich API URL" => "Immich-API-Adresse",
        "Immich album" => "Immich-Album",
        "Immich albums sync to subfolders. Unassigned files sync in the selected folder." => {
            "Immich-Alben werden mit Unterordnern synchronisiert. Dateien ohne Album werden mit dem ausgewählten Ordner synchronisiert."
        }
        "Only files in the selected folder sync with this album." => {
            "Nur Dateien direkt im ausgewählten Ordner werden mit diesem Album synchronisiert."
        }
        "Include subfolders" => "Unterordner einbeziehen",
        "Initial retry delay (milliseconds)" => {
            "Anfangswartezeit für neue Versuche (Millisekunden)"
        }
        "Keep editing" => "Weiter bearbeiten",
        "Keep folder" => "Ordner behalten",
        "Last scan" => "Letzter Durchlauf",
        "Last successful sync" => "Letzte erfolgreiche Synchronisierung",
        "Local folder" => "Lokaler Ordner",
        "Maximum retry attempts" => "Maximale Anzahl der Versuche",
        "Minimize" => "Minimieren",
        "New folder" => "Neuer Ordner",
        "Newest first" => "Neueste zuerst",
        "No Immich server configured" => "Kein Immich-Server eingerichtet",
        "No folders configured" => "Keine Ordner eingerichtet",
        "Oldest first" => "Älteste zuerst",
        "Separate entries with a new line, comma or semicolon" => {
            "Einträge mit Zeilenumbruch, Komma oder Semikolon trennen"
        }
        "Open profile again" => "Profil erneut öffnen",
        "Opening profile…" => "Profil wird geöffnet…",
        "Permanently delete local files after verified upload" => {
            "Lokale Dateien nach bestätigtem Upload endgültig löschen"
        }
        "Profile directory" => "Profilverzeichnis",
        "Profile opened" => "Profil geöffnet",
        "Quit" => "Beenden",
        "Choose separate directories for media, the private prototype profile and installed profiles." => {
            "Wähle getrennte Ordner für Medien, das private Profil des Prototyps und die Profile der installierten Apps."
        }
        "Choose separate directories for the installed profile, import, and media." => {
            "Wähle getrennte Ordner für das installierte Profil, den Import und die Medien."
        }
        "Choose separate directories. A configured media source overlaps a private profile through an alias or Linux mount." => {
            "Wähle getrennte Ordner. Ein Medienordner überschneidet sich über einen Alias oder einen Linux-Einhängepunkt mit einem privaten Profil."
        }
        "Initial scan" => "Erster Scan",
        "Monitoring active" => "Überwachung aktiv",
        "Monitoring uses the saved settings." => {
            "Die Überwachung verwendet die gespeicherten Einstellungen."
        }
        "Overview shows the saved settings." => {
            "Die Übersicht zeigt die gespeicherten Einstellungen."
        }
        "Monitoring will stay paused after reloading." => {
            "Nach dem Neuladen bleibt die Überwachung pausiert."
        }
        "settings changed in another editor; reload the profile"
        | "configuration changed before saving" => {
            "Die Einstellungen wurden in der Zwischenzeit geändert. Lade das gespeicherte Profil erneut."
        }
        "Saved settings changed before the connection check. Reload the profile." => {
            "Die gespeicherten Einstellungen wurden vor der Verbindungsprüfung geändert. Lade das Profil erneut."
        }
        "Saved settings changed before monitoring could start. Reload the profile." => {
            "Die gespeicherten Einstellungen wurden vor dem Start der Überwachung geändert. Lade das Profil erneut."
        }
        "Reload saved profile" => "Gespeichertes Profil neu laden",
        "Stop watching and reload saved profile" => {
            "Überwachung stoppen und gespeichertes Profil neu laden"
        }
        "Reload saved settings" => "Gespeicherte Einstellungen neu laden",
        "Remove folder" => "Ordner entfernen",
        "Remove from watched folders" => "Aus der Überwachung entfernen",
        "Remove watched folder?" => "Ordner aus der Überwachung entfernen?",
        "Save a configured profile before starting the worker" => {
            "Vor dem Start ein eingerichtetes Profil speichern"
        }
        "Save and apply" => "Speichern und übernehmen",
        "Save changes" => "Änderungen speichern",
        "Saving configuration…" => "Konfiguration wird gespeichert…",
        "Saving this change stops synchronization for this folder. Your local files stay in place." => {
            "Nach dem Speichern endet die Synchronisierung für diesen Ordner. Die lokalen Dateien bleiben erhalten."
        }
        "Upload batch interval (seconds)" => "Batch-Intervall für Uploads (Sekunden)",
        "Scan once" => "Jetzt prüfen",
        "Scanning watched folders…" => "Überwachte Ordner werden geprüft…",
        "Set up connection" => "Verbindung einrichten",
        "Confirm which profile GNOME should start at login." => {
            "Bestätige, welches Profil GNOME bei der Anmeldung starten soll."
        }
        "Use this profile at login" => "Dieses Profil bei der Anmeldung starten",
        "Start in background at login" => "Bei Anmeldung im Hintergrund starten",
        "Login startup" => "Autostart",
        "Previous profile set to start at login" => "Früheres Profil mit Autostarteintrag",
        "Remove previous login entry" => "Früheren Autostarteintrag entfernen",
        "Remove login entry for the previous profile?" => {
            "Autostarteintrag für das frühere Profil entfernen?"
        }
        "The profile and its backups will stay on disk." => {
            "Das Profil und seine Sicherungen bleiben erhalten."
        }
        "Keep login entry" => "Autostarteintrag behalten",
        "Remove login entry" => "Autostarteintrag entfernen",
        "The previous login entry changed. Reopen Settings to check it again." => {
            "Der frühere Autostarteintrag hat sich geändert. Prüfe den Autostart erneut."
        }
        "The selected import changed. Check login startup again." => {
            "Der ausgewählte Import hat sich geändert. Prüfe den Autostart erneut."
        }
        "Start watching" => "Überwachung starten",
        "Startup integration closed unexpectedly" => {
            "Die Autostart-Einrichtung wurde unerwartet beendet"
        }
        "Stop watching" => "Überwachung stoppen",
        "Stop watching on the Overview tab to edit this profile." => {
            "Beende die Überwachung in der Übersicht, um das Profil zu bearbeiten."
        }
        "Stored key · enter a new key to replace it" => {
            "Schlüssel gespeichert · zum Ersetzen neuen Schlüssel eingeben"
        }
        "Synchronization mode" => "Synchronisierungsmodus",
        "Transfer order" => "Übertragungsreihenfolge",
        "Unsaved changes" => "Ungespeicherte Änderungen",
        "Upload all files" => "Alle Dateien hochladen",
        "Upload new files" => "Neue Dateien hochladen",
        "Waiting for the current scan to finish…" => "Laufende Prüfung wird abgeschlossen…",
        "Watched folders" => "Überwachte Ordner",
        "Watching folders…" => "Ordner werden überwacht…",
        "Watching stopped" => "Überwachung beendet",
        "Language" => "Sprache",
        "System default" => "Systemsprache",
        "Log level" => "Protokollstufe",
        "Log target" => "Protokollziel",
        "Log directory" => "Protokollverzeichnis",
        "Log file" => "Protokolldatei",
        "Updates" => "Aktualisierungen",
        "Check for updates" => "Nach Updates suchen",
        "Checking for updates…" => "Suche nach Updates…",
        "Open project releases" => "Projektveröffentlichungen öffnen",
        "Rust prototype version" => "Version des Rust-Prototyps",
        "Stable project release" => "Stabile Projektversion",
        "No update available" => "Keine Aktualisierung verfügbar",
        "Update available" => "Aktualisierung verfügbar",
        "Release information" => "Versionsinformationen",
        "Enter the Immich API URL on the Connection tab." => {
            "Gib unter Verbindung die Adresse der Immich-API ein."
        }
        "Enter the API key for the new server URL on the Connection tab." => {
            "Gib unter Verbindung den API-Schlüssel für die neue Serveradresse ein."
        }
        "Enter the API key for the new server URL" => {
            "API-Schlüssel für die neue Serveradresse eingeben"
        }
        "Enter a path for each watched folder." => {
            "Gib für jeden überwachten Ordner einen Pfad ein."
        }
        other => other,
    }
}

/// An album title is user data, including when it looks like a local path.
pub(crate) fn missing_album_guidance(
    german: bool,
    message: &str,
) -> Option<std::borrow::Cow<'_, str>> {
    let album = message.strip_prefix("The configured Immich album '")?.strip_suffix(
        "' does not exist. Choose an existing album to download its files, or clear the album name to synchronize all albums and unassigned assets. Uploading a local file will create the configured album.",
    )?;
    if german {
        Some(format!(
            "Das Immich-Album „{album}“ wurde nicht gefunden. Wähle ein vorhandenes Album, um dessen Dateien herunterzuladen. Leere den Albumnamen, um alle Alben und Dateien ohne Album zu synchronisieren. Wenn du eine lokale Datei hochlädst, wird das Album angelegt."
        ).into())
    } else {
        Some(message.into())
    }
}

pub(crate) fn file_error_guidance(
    german: bool,
    message: std::borrow::Cow<'_, str>,
) -> std::borrow::Cow<'_, str> {
    if german
        && let Some((file_error, advice)) = message.rsplit_once(
            ". This Documents portal could not provide a protected media read. The worker needs shared file locks. ",
        )
    {
        let action = match advice {
            "Grant the Flatpak access to this folder, reopen the app and enter the original path using Edit folder path manually." => {
                "Gib den Ordner für das Flatpak frei. Öffne die App erneut und trage über „Ordnerpfad manuell bearbeiten“ den ursprünglichen Pfad ein."
            }
            "In the unpacked desktop, select the original folder directly." => {
                "Wähle in der entpackten App den ursprünglichen Ordner direkt aus."
            }
            _ => return message,
        };
        return format!("{file_error}. Das Dokumentenportal unterstützt die zum Lesen benötigte gemeinsame Dateisperre nicht. {action}").into();
    }
    let Some(path) =
        message.strip_suffix(": The download would exhaust the configured free-space reserve.")
    else {
        return message;
    };
    if german {
        format!("{path}: Zu wenig freier Speicherplatz. Gib auf dem Ziellaufwerk so viel Speicherplatz frei, dass nach dem Download mindestens 1 GiB frei bleibt.").into()
    } else {
        format!("{message} Free up space on the destination drive so at least 1 GiB remains free after the download.").into()
    }
}

/// Localize known worker diagnostics. Keep the source index and path,
/// HTTP status and probed API route intact across languages.
pub(crate) fn check_message(german: bool, message: &str) -> String {
    if !german {
        return message.into();
    }
    if message == "watch.sources must contain at least one source." {
        return "Füge mindestens einen Ordner hinzu.".into();
    }
    if let Some((index, reason)) = message
        .strip_prefix("watch.sources[")
        .and_then(|tail| tail.split_once("]."))
        && !index.is_empty()
        && index.bytes().all(|c| c.is_ascii_digit())
    {
        if let Some(path) = reason.strip_prefix("path does not exist: ") {
            return format!(
                "Der Ordner „{path}“ (watch.sources[{index}].path) ist nicht vorhanden."
            );
        }
        match reason {
            "path is required." => {
                return format!("Gib einen Ordnerpfad für watch.sources[{index}].path an.");
            }
            "extensions must contain at least one file extension." => {
                return format!(
                    "Gib mindestens eine Dateiendung für watch.sources[{index}].extensions an."
                );
            }
            _ => {}
        }
    }
    if let Some(suffix) = message.strip_prefix("Immich did not accept the proposed connection, key or required permissions; settings were preserved") {
        return format!("Immich hat die Verbindung, den Schlüssel oder eine erforderliche Berechtigung abgelehnt{suffix}. Die bisherigen Einstellungen wurden beibehalten.");
    }
    if let Some(path) = message
        .strip_prefix("Immich URL reached successfully via '")
        .and_then(|s| s.strip_suffix("'."))
    {
        return format!("Der Immich-Server ist über {path} erreichbar.");
    }
    if let Some(path) = message
        .strip_prefix("URL check failed. Endpoint '")
        .and_then(|s| s.strip_suffix("' was not found."))
    {
        return format!("Immich hat den Endpunkt {path} nicht gefunden.");
    }
    if let Some(rest) = message.strip_prefix("URL check failed. URL check failed for '")
        && let Some((path, reason)) = rest.split_once("': ")
    {
        return format!(
            "Die Prüfung von {path} ist fehlgeschlagen. {}",
            text(true, reason)
        );
    }
    if let Some(rest) = message.strip_prefix("URL check failed on '")
        && let Some((path, outcome)) = rest.split_once("' ")
        && let Some(status) = http_status(outcome)
    {
        return format!("Die Prüfung von {path} ist mit HTTP {status} fehlgeschlagen.");
    }
    text(true, message).into()
}

pub(crate) fn permission_message(german: bool, name: &str, message: &str) -> String {
    let (english, object, verb) = match name {
        "asset.upload" => ("Upload assets", "Dateien", "hochladen"),
        "album.read" => ("Read albums", "Alben", "lesen"),
        "album.create" => ("Create albums", "Alben", "erstellen"),
        "albumAsset.create" => ("Add assets to albums", "Dateien zu Alben", "hinzufügen"),
        "asset.download" => ("Download assets", "Dateien", "herunterladen"),
        "asset.read" => ("Read assets", "Dateien", "lesen"),
        "asset.delete" => ("Trash assets", "Dateien in den Papierkorb", "verschieben"),
        "albumAsset.delete" => (
            "Remove assets from albums",
            "Dateien aus Alben",
            "entfernen",
        ),
        "album.delete" => ("Delete albums", "Alben", "löschen"),
        "album.update" => ("Update albums", "Alben", "aktualisieren"),
        _ => return check_message(german, message),
    };
    let Some(outcome) = message.strip_prefix(english) else {
        // A rejected key or a skipped check has the same reason for several operations.
        let operation = if german {
            format!("{object} {verb}")
        } else {
            english.to_owned()
        };
        return format!("{operation} · {}", check_message(german, message));
    };
    if !german {
        return message.into();
    }
    match outcome {
        " is permitted." => format!("Dieser API-Schlüssel darf {object} {verb}."),
        " is not permitted for this API key." => {
            format!("Dieser API-Schlüssel darf {object} nicht {verb}.")
        }
        " could not be verified because the expected endpoint was not available." => {
            format!("{object} {verb} – der erwartete Immich-Endpunkt ist nicht verfügbar.")
        }
        " could not be verified because the current Immich endpoint shape did not match the probe." =>
        {
            format!(
                "{object} {verb} – diese Immich-Version unterstützt die verwendete Prüfanfrage nicht."
            )
        }
        other => match http_status(other) {
            Some(status) => {
                format!("{object} {verb} – die Prüfung ist mit HTTP {status} fehlgeschlagen.")
            }
            None => format!(
                "{object} {verb} – {}",
                text(true, other.strip_prefix(" check failed: ").unwrap_or(other))
            ),
        },
    }
}

fn http_status(outcome: &str) -> Option<u16> {
    outcome
        .split_once("HTTP ")?
        .1
        .split_once(':')?
        .0
        .parse()
        .ok()
}

/// The shipping editor treats unrecognized preference codes as "auto".
pub(crate) fn preference(code: &str) -> &'static str {
    let code = code.trim();
    if code.eq_ignore_ascii_case("de") {
        "de"
    } else if code.eq_ignore_ascii_case("en") {
        "en"
    } else {
        "auto"
    }
}

#[cfg(target_os = "linux")]
fn linux_system_german(locales: impl IntoIterator<Item = Option<std::ffi::OsString>>) -> bool {
    // The .NET runtime uses the first present locale, even when it is empty.
    locales.into_iter().flatten().next().is_some_and(|locale| {
        let name = locale.to_str().unwrap_or("");
        let primary = name.split(['_', '-', '.', '@']).next().unwrap_or("");
        primary.eq_ignore_ascii_case("de") || primary.eq_ignore_ascii_case("deu")
    })
}

pub(crate) fn system_german() -> bool {
    static VALUE: std::sync::OnceLock<bool> = std::sync::OnceLock::new();
    *VALUE.get_or_init(|| {
        #[cfg(target_os = "linux")]
        {
            linux_system_german(
                ["LC_ALL", "LC_MESSAGES", "LANG"]
                    .into_iter()
                    .map(std::env::var_os),
            )
        }
        #[cfg(windows)]
        {
            crate::platform_windows::system_german()
        }
    })
}

#[cfg(test)]
mod tests {
    #[test]
    fn normalize_the_shipping_language_codes_for_display() {
        for (code, expected) in [
            ("DE", "de"),
            (" En ", "en"),
            ("AUTO", "auto"),
            ("de-DE", "auto"),
            ("", "auto"),
        ] {
            assert_eq!(super::preference(code), expected);
        }
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn use_the_first_present_system_ui_locale() {
        for (values, expected) in [
            ([Some(""), Some("de_DE"), None], false),
            ([None, Some(""), Some("de_DE")], false),
            ([None, None, Some("deu_DE")], true),
            ([None, Some("de@euro"), Some("en_US")], true),
            ([Some("en_US"), Some("de_DE"), None], false),
            ([None, None, None], false),
        ] {
            assert_eq!(
                super::linux_system_german(values.map(|v| v.map(Into::into))),
                expected
            );
        }
    }
    use super::*;

    #[test]
    fn download_space_guidance_preserves_the_filename_and_only_translates_the_reserve() {
        let diagnostic = r"C:\Photos\Frühling 2026.jpg: The download would exhaust the configured free-space reserve.";
        for german in [true, false] {
            let shown = file_error_guidance(german, diagnostic.into());
            assert!(shown.starts_with(r"C:\Photos\Frühling 2026.jpg: "));
            assert!(shown.contains("1 GiB"));
            assert!(shown.contains(if german {
                "Ziellaufwerk"
            } else {
                "destination drive"
            }));
            let refused = "/Photos/a.jpg: Immich request failed (Status(503))";
            assert_eq!(file_error_guidance(german, refused.into()), refused);
        }
    }

    #[test]
    fn portal_lock_guidance_keeps_the_failed_file_and_names_the_matching_control() {
        let failure = "/home/Test/Größe.jpg: Function not implemented (os error 38)";
        let reason = "This Documents portal could not provide a protected media read. The worker needs shared file locks.";
        for (advice, german) in [
            (
                "Grant the Flatpak access to this folder, reopen the app and enter the original path using Edit folder path manually.",
                text(true, "Edit folder path manually"),
            ),
            (
                "In the unpacked desktop, select the original folder directly.",
                "ursprünglichen Ordner direkt",
            ),
        ] {
            let original = format!("{failure}. {reason} {advice}");
            assert_eq!(
                file_error_guidance(false, original.as_str().into()),
                original
            );
            let shown = file_error_guidance(true, original.as_str().into());
            assert!(shown.starts_with(failure) && shown.contains(german));
        }
    }

    #[test]
    fn missing_album_guidance_keeps_the_complete_title_and_all_three_options() {
        let message = "The configured Immich album '/Camera/O'Brien' does not exist. Choose an existing album to download its files, or clear the album name to synchronize all albums and unassigned assets. Uploading a local file will create the configured album.";
        assert_eq!(
            missing_album_guidance(false, message).as_deref(),
            Some(message)
        );
        assert_eq!(
            missing_album_guidance(true, message).as_deref(),
            Some(
                "Das Immich-Album „/Camera/O'Brien“ wurde nicht gefunden. Wähle ein vorhandenes Album, um dessen Dateien herunterzuladen. Leere den Albumnamen, um alle Alben und Dateien ohne Album zu synchronisieren. Wenn du eine lokale Datei hochlädst, wird das Album angelegt."
            )
        );
        assert!(
            missing_album_guidance(true, "/Camera: the Immich album list is unavailable").is_none()
        );
    }

    #[test]
    fn shutdown_diagnostics_distinguish_an_unverified_close_from_a_busy_database() {
        let close = "could not confirm a clean shutdown of the active database";
        let busy = "the active database is busy during shutdown";
        assert!(check_message(true, close).contains("nicht bestätigt"));
        assert!(check_message(true, busy).contains("noch verwendet"));
        let restore =
            "Before restarting, restore the original SQLite files or recover a sealed backup.";
        assert!(check_message(true, restore).contains("SQLite-Dateien"));
        for message in [close, busy, restore] {
            assert_eq!(check_message(false, message), message);
        }
    }

    #[test]
    fn german_profile_diagnostics_distinguish_import_and_media_conflicts() {
        for (error, detail) in [
            (
                "Choose separate directories for media, the private prototype profile and installed profiles.",
                "Prototyps",
            ),
            (
                "Choose separate directories for the installed profile, import, and media.",
                "Import",
            ),
            (
                "Choose separate directories. A configured media source overlaps a private profile through an alias or Linux mount.",
                "Linux-Einhängepunkt",
            ),
        ] {
            let translated = check_message(true, error);
            assert!(translated.starts_with("Wähle getrennte Ordner"));
            assert!(translated.contains(detail));
            assert_eq!(text(true, error), translated);
            assert_eq!(check_message(false, error), error);
        }
    }

    #[test]
    fn german_folder_diagnostics_preserve_indices_and_the_entire_path() {
        let error =
            "watch.sources[12].path does not exist: D:\\Bilder\\].path does not exist: 世界";
        assert_eq!(
            check_message(true, error),
            "Der Ordner „D:\\Bilder\\].path does not exist: 世界“ (watch.sources[12].path) ist nicht vorhanden."
        );
        assert_eq!(check_message(false, error), error);
        for raw in [
            "watch.sources[].path is required.",
            "watch.sources[abc].path is required.",
            "watch.sources[1].other",
        ] {
            assert_eq!(check_message(true, raw), raw);
        }
        for raw in [
            "watch.sources must contain at least one source.",
            "watch.sources[0].path is required.",
            "watch.sources[1].extensions must contain at least one file extension.",
        ] {
            assert_ne!(check_message(true, raw), raw);
            assert_eq!(check_message(false, raw), raw);
        }
    }

    #[test]
    fn german_access_details_preserve_the_checked_operation_route_and_status() {
        assert_eq!(
            permission_message(
                true,
                "album.update",
                "Update albums is not permitted for this API key."
            ),
            "Dieser API-Schlüssel darf Alben nicht aktualisieren."
        );
        assert_eq!(
            check_message(
                true,
                "URL check failed on 'server/ping' with HTTP 503: Response details omitted."
            ),
            "Die Prüfung von server/ping ist mit HTTP 503 fehlgeschlagen."
        );
        assert_eq!(
            permission_message(
                true,
                "asset.download",
                "Download assets check failed with HTTP 500: Response details omitted."
            ),
            "Dateien herunterladen – die Prüfung ist mit HTTP 500 fehlgeschlagen."
        );
        assert_eq!(
            permission_message(true, "album.read", "Immich rejected the API key."),
            "Alben lesen · Immich hat den API-Schlüssel abgelehnt."
        );
    }
}
