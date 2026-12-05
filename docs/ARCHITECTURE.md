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

The web application supports preparation and simulation.
Actual installation remains disabled for this candidate.
