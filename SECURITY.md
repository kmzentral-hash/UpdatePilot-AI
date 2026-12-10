# Security Policy

## Supported release

v1.0.0-rc2 is a release candidate.

## Security design

- Loopback-only application server
- Random local authentication credentials
- HttpOnly browser session cookies
- SameSite cookie restrictions
- Browser origin and request-header checks
- Explicit confirmation requirements
- Validated package identifiers
- Restricted update preparation
- No automatic software installation through the UI
- No automatic administrator elevation

## Known limitations

Local HTTP is not suitable for direct public exposure.

Local AI assessments cannot certify software security.

Third-party package sources and installer provenance
require separate validation.

Interrupted installation recovery is not fully released.

## Reporting vulnerabilities

Use GitHub private vulnerability reporting if enabled.

Otherwise contact the maintainer through an official
STUDIO M360 contact channel.

Do not publish authentication tokens, personal data,
local database contents or unredacted diagnostic logs.
