"""Conservative explanations of update execution states."""

DIAGNOSTICS = {
    "running": {
        "title": "Installation aktiv oder unterbrochen",
        "description": ("Der Abschluss der Installation ist noch nicht bestaetigt."),
        "recommendation": ("Installerstatus und laufende Prozesse manuell pruefen."),
    },
    "verified": {
        "title": "Zielversion bestaetigt",
        "description": (
            "Die beobachtete Paketversion entspricht der freigegebenen Zielversion."
        ),
        "recommendation": "Anwendungsfunktion pruefen.",
    },
    "failed": {
        "title": "Installer meldet Fehler",
        "description": (
            "Der Installationsprozess meldete einen Exit-Code ungleich null."
        ),
        "recommendation": ("Herstellerdokumentation und Installerprotokoll pruefen."),
    },
    "unverified": {
        "title": "Installation nicht verifiziert",
        "description": (
            "Der endgueltige Installationszustand konnte "
            "nicht eindeutig bestaetigt werden."
        ),
        "recommendation": ("Installierte Version und Systemzustand manuell pruefen."),
    },
}


def diagnose_execution(execution):
    state = execution.get("status")

    diagnostic = DIAGNOSTICS.get(
        state,
        {
            "title": "Unbekannter Zustand",
            "description": "Keine eindeutige Diagnose moeglich.",
            "recommendation": "Manuelle Pruefung erforderlich.",
        },
    )

    return {
        **diagnostic,
        "status": state,
        "exit_code": execution.get("exit_code"),
        "observed_version": execution.get("observed_version"),
        "automatic_retry_allowed": False,
        "automatic_repair_allowed": False,
    }
