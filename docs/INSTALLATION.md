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

    .\scripts\bootstrap.ps1 -CheckOnly

    .\scripts\healthcheck.ps1

## Automated tests

    .\.venv\Scripts\python.exe -m unittest discover -s tests -v

## Data location

    %LOCALAPPDATA%/UpdatePilotAI/

Back up this directory before removing or migrating
the application.

## Troubleshooting

If port 8765 is occupied, identify and close the
existing application manually.

If Ollama is unavailable, rule-based assessment
remains available where supported.

If PowerShell script execution is restricted, follow
the administrator-approved policy for your computer.

Do not disable operating-system security protections.
