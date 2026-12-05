# Release Checklist

## Required before release candidate publication

- [ ] Complete automated release quality gate
- [ ] Verify all JavaScript resources
- [ ] Test login and page reload in browser
- [ ] Test all navigation views
- [ ] Test real inventory and discovery
- [ ] Test live AI assessment
- [ ] Test update simulation
- [ ] Test exclusions and settings
- [ ] Test bootstrap on a clean environment
- [ ] Review dependency license terms
- [ ] Review remaining security findings
- [ ] Confirm no credentials or private data in Git
- [ ] Generate source archive and SHA-256 checksum
- [ ] Obtain explicit publication approval

## Additional requirements for installation release

- [ ] Verify trusted WinGet sources
- [ ] Verify interrupted installation recovery
- [ ] Test actual installation in isolated environment
- [ ] Review installer provenance
- [ ] Verify post-installation state

Production installation is not approved.
