# Changelog

## v1.0.0-rc2 - Windows release candidate

- The Windows starter supports help, read-only dependency checks and launching
  without opening a browser. It reserves a different local port if needed.
- Startup can reuse a compatible local Ollama model without downloading one.
  Invalid or remote-only model inventories do not indicate local readiness.
- The release quality gate validates a synthetic database, not the user's
  working database, and audits the exact pinned dependency versions.
- Real software installations through the dashboard remain disabled. This is
  a release candidate, not a production or stable release.

## v1.0.0-rc1 - Release Candidate

### Added

- Registry and WinGet inventory
- Structured update discovery
- SQLite persistence and audit history
- Local Ollama-assisted assessments
- Model-specific assessment caching
- Browser dashboard and navigation
- Server-side session management
- Persistent application settings
- Package exclusions
- Update approval and simulation integration
- Windows bootstrap and diagnostic scripts
- Automated quality gate

### Security

- Restricted frontend resources
- Absolute Windows PowerShell resolution
- Input and target-version validation
- Local model candidate filtering

### Known limitations

- Actual installation through the UI remains disabled.
- Final browser acceptance remains pending.
- Clean-machine bootstrap acceptance remains pending.
- Commercial third-party license review remains pending.
