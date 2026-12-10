# Software Architecture

## Design principles

Local-first operation, modular services, explicit user
approval, least privilege and conservative failure handling.

## Layers

1. Browser presentation layer
   - HTML, CSS and JavaScript
   - Dashboard and navigation
   - Session-aware API communication

2. Application API
   - FastAPI
   - Request validation
   - Session authentication
   - Browser request protection

3. Service layer
   - Software inventory
   - Update discovery
   - AI assessment
   - Settings management
   - Simulation preparation

4. Safety layer
   - Package restrictions
   - Explicit approvals
   - Live preflight validation
   - Execution state tracking

5. Infrastructure
   - Windows Registry
   - WinGet
   - Ollama
   - SQLite

## Data storage

Application state:

    %LOCALAPPDATA%/UpdatePilotAI/

SQLite stores scans, exclusions, approvals, assessments,
settings, execution history and audit events.

## Trust boundaries

AI output is untrusted advisory content.

Local HTTP does not provide transport encryption.

WinGet and external installers are separate trust
boundaries. Source authenticity and installation
compatibility require independent verification.

The application must not be exposed directly to
the internet.

## Execution

The inventory, update scan, settings, exclusions, audit history and AI
assessment are implemented integrations, not demo data. Inventory reads the
Windows uninstall registry and WinGet; update discovery uses the
Microsoft.WinGet.Client PowerShell module. Local Ollama assessments are
optional: when AI is disabled or unavailable, the application labels its
rule-based advisory fallback rather than presenting it as an AI result.

The update simulation is also not a simulated package catalog. After explicit
confirmation, it performs a live, read-only WinGet preflight against the
selected package and target version. It does not start an installer, and its
result is not evidence of installer integrity, compatibility or successful
installation. The temporary approval is revoked after the check.

Actual installation through the web application is intentionally unavailable
in this release candidate: the API has no installation endpoint, and the UI
reports installations as locked. Automatic installation is not supported.
Release of installation functionality remains blocked on the separate
acceptance and provenance requirements in the release checklist.
