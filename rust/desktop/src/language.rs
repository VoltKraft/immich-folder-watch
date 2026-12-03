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
        "Activity log" => "Aktivitätsprotokoll",
        "Uploading" => "Wird hochgeladen",
        "Downloading" => "Wird heruntergeladen",
        "Inactive" => "Inaktiv",
        "Sync error" => "Synchronisationsfehler",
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
        "Permissions have not been checked for these settings" => {
            "Berechtigungen für diese Einstellungen noch nicht geprüft"
        }
        "Passed" => "Erfolgreich",
        "Failed" => "Fehlgeschlagen",
        "Skipped" => "Übersprungen",
        "Server reachable" => "Server erreichbar",
        "Server unreachable" => "Server nicht erreichbar",
        "Use default log directory" => "Standard-Protokollordner verwenden",
        "Import your .NET profile?" => "Vorhandenes .NET-Profil übernehmen?",
        "Import the updated .NET profile?" => "Aktualisiertes .NET-Profil übernehmen?",
        "Finish your .NET profile import?" => "Übernahme des .NET-Profils abschließen?",
        "Existing .NET profile" => "Vorhandenes .NET-Profil",
        "Previous Rust profile" => "Bisheriges Rust-Profil",
        "Continue if the .NET profile contains the sync history you want to use. Quit and uninstall the .NET app, keeping its data. Rust will start monitoring its folders. Your previous Rust settings, history and backups stay in the folder shown above." => {
            "Fahren Sie fort, wenn das .NET-Profil den gewünschten Synchronisierungsverlauf enthält. Beenden und deinstallieren Sie die .NET-App und behalten Sie ihre Daten. Rust beginnt dann mit der Ordnerüberwachung. Die bisherigen Rust-Einstellungen, der Verlauf und die Sicherungen bleiben im oben angegebenen Ordner erhalten."
        }
        "Rust profile destination" => "Ziel für das Rust-Profil",
        "Quit the .NET app in all sessions and uninstall it, keeping its app data. Rust will open a writable copy of its settings and sync history and monitor its configured folders." => {
            "Beenden Sie die .NET-App in allen Sitzungen und deinstallieren Sie sie. Behalten Sie die Anwendungsdaten. Rust öffnet eine beschreibbare Kopie der Einstellungen und des Synchronisierungsverlaufs und überwacht die konfigurierten Ordner."
        }
        "Import profile" => "Profil übernehmen",
        "Import updated profile" => "Aktualisiertes Profil übernehmen",
        "Finish import" => "Übernahme abschließen",
        "Review paths again" => "Pfade erneut prüfen",
        "Continue without importing" => "Ohne Übernahme fortfahren",
        "Importing profile…" => "Profil wird übernommen…",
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
        "Close log" => "Protokoll schließen",
        "Checking access and applying configuration…" => {
            "Zugriff wird geprüft und Konfiguration übernommen…"
        }
        "Checking login startup…" => "Autostart wird geprüft…",
        "Checking the saved connection…" => "Gespeicherte Verbindung wird geprüft…",
        "Choose folder…" => "Ordner wählen…",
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
        "Scan interval (seconds)" => "Prüfintervall (Sekunden)",
        "Scan once" => "Jetzt prüfen",
        "Scanning watched folders…" => "Überwachte Ordner werden geprüft…",
        "Set up connection" => "Verbindung einrichten",
        "Start in background at login" => "Bei Anmeldung im Hintergrund starten",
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
        "Enter a path for each watched folder." => {
            "Gib für jeden überwachten Ordner einen Pfad ein."
        }
        other => other,
    }
}

pub(crate) fn system_german() -> bool {
    static VALUE: std::sync::OnceLock<bool> = std::sync::OnceLock::new();
    *VALUE.get_or_init(|| {
        #[cfg(target_os = "linux")]
        {
            ["LC_ALL", "LC_MESSAGES", "LANG"]
                .iter()
                .find_map(|v| std::env::var(v).ok().filter(|s| !s.is_empty()))
                .is_some_and(|s| {
                    s.split(['_', '-', '.'])
                        .next()
                        .is_some_and(|p| p.eq_ignore_ascii_case("de"))
                })
        }
        #[cfg(windows)]
        {
            crate::platform_windows::system_german()
        }
    })
}
