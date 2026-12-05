# UpdatePilot AI

### Local-first software update assistant for Windows

**A STUDIO M360 project**

UpdatePilot AI combines Windows software inventory,
update discovery, local AI-assisted review and
controlled update preparation in one browser dashboard.

## Features

- Windows Registry and WinGet inventory
- Structured update discovery
- Local Ollama-assisted assessments
- Configurable AI model selection
- Persistent SQLite application settings
- Package exclusions and audit history
- Explicit user approval
- Live target-version validation
- Non-installing update simulation
- Server-side browser sessions
- Windows bootstrap and health checks
- Responsive browser interface

## Quick start

Requirements:

- Windows 11
- Python 3.13
- Windows Package Manager
- Microsoft.WinGet.Client PowerShell module
- Ollama for optional AI assessments

Run:

    start.bat

Open:

    http://127.0.0.1:8765

Use the login token displayed in the local server console.
Do not share this token.

## Technology

Python, FastAPI, Uvicorn, SQLite, HTML, CSS,
JavaScript, PowerShell and optional Ollama.

No Docker or paid AI API is required.

## Privacy and networking

The application server binds to the local loopback
interface. Application data is stored locally.

Internet access may be required for dependency
installation, WinGet discovery and external updates.

Ollama itself must be configured for local inference.
Model name filtering alone does not guarantee that
a model or provider never uses external services.

## Safety

AI assessments are advisory and do not authorize
software installations.

Actual installation through the web interface is
disabled in this release candidate.

Simulation results do not prove installer integrity,
software compatibility or successful installation.

## Project status

Release candidate: v1.0.0-rc1

Production approval is pending final release checks.

## Documentation

- [Installation](docs/INSTALLATION.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Roadmap](docs/ROADMAP.md)
- [Release checklist](docs/RELEASE_CHECKLIST.md)
- [Security](SECURITY.md)
- [Support](SUPPORT.md)
- [FAQ](FAQ.md)
- [Third-party notices](THIRD_PARTY_NOTICES.md)

## License

The project's original source code is licensed
under the MIT License, subject to the existing
LICENSE file.

Third-party software and AI models retain their
respective licenses.

## Developer

STUDIO M360

https://studio-m360.de
