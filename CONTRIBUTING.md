# Contributing

Contributions should preserve the local-first architecture,
explicit approval requirements and security boundaries.

Before submitting changes:

1. Add meaningful regression tests.
2. Run the existing test suite.
3. Run Ruff and Mypy.
4. Review security findings.
5. Update documentation.
6. Review new dependency licenses.

Never commit credentials, user databases, local logs,
virtual environments or private backup files.

Do not add silent installation, unrestricted shell
execution or automatic privilege elevation.
