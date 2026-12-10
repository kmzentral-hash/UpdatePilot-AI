# Installation and Usage

## Prerequisites

Install Python 3.13 and Windows Package Manager
using their official distribution channels.

Optional: install Ollama and a supported local chat model.

For structured WinGet discovery, install the official
Microsoft.WinGet.Client PowerShell module if missing.

Review all third-party installation prompts.

## Start

Double-click start.bat.

The bootstrap creates a virtual environment when needed,
installs pinned dependencies and checks local services.

No automatic administrator elevation is performed.

## Diagnostics

Run in PowerShell:

    .\start.bat --check-only

This only verifies the existing local runtime. It does not prepare a missing
environment, install dependencies, write application data or start the server.
A missing or stale environment returns exit code 1. Start normally to prepare it.
The previous `start.bat -CheckOnly` and direct `scripts\bootstrap.ps1 -CheckOnly`
forms remain supported.

To check a running server independently:

    .\scripts\healthcheck.ps1

If the console shows a different port, pass that number to the healthcheck:

    .\scripts\healthcheck.ps1 -Port 49152

Replace `49152` with the actual port. To start without opening a browser:

    .\start.bat --no-browser

The previous `-NoBrowser` spelling still works. Run `start.bat --help` for
usage. Unknown or additional flags return exit code 2; no option waits for
a key press on failure.

## Automated tests

    .\.venv\Scripts\python.exe -m unittest discover -s tests -v

## Data location

    %LOCALAPPDATA%/UpdatePilotAI/

Back up this directory before removing or migrating
the application.

## Troubleshooting

UpdatePilot AI prefers `http://127.0.0.1:8765`. If that port is
occupied, it leaves the other process untouched and opens a new
free loopback port. Use the actual address printed by the server.

If Ollama is unavailable, rule-based assessment
remains available where supported.

If PowerShell script execution is restricted, follow
the administrator-approved policy for your computer.

Do not disable operating-system security protections.

### Hardwareabhängige lokale KI

`start.bat` kann ein bereits vorhandenes, zum verfügbaren RAM bzw. NVIDIA-VRAM
passendes Modell aus dem lokalen Ollama-Inventar als Standard wählen. Eine
manuell gespeicherte Auswahl oder deaktivierte KI wird nicht überschrieben.
Ohne passendes Modell oder bei nicht erreichbarem Ollama startet die App
weiterhin. Automatische Downloads sind noch nicht aktiv. Technische
Referenz: [Ollama-Modellinventar](https://docs.ollama.com/api/tags).
