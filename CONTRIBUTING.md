# Contributing to ProxyMaze

Thank you for helping improve ProxyMaze. Contributions should be focused,
reviewable, and safe to run in local and CI environments.

## Before you start

1. Search existing issues and pull requests for related work.
2. Open an issue before a large architectural or behavior-changing change.
3. Never include credentials, private product data, or internal infrastructure
   identifiers in code, fixtures, screenshots, logs, or documentation.

Security vulnerabilities should be reported privately as described in
[SECURITY.md](SECURITY.md).

## Development setup

Follow the local setup instructions in [README.md](README.md#development). Copy
example environment files and keep populated versions untracked.

## Quality checks

Run the relevant checks before opening a pull request:

```bash
python -m pytest tests/unit
cd dashboard
npm ci
npm run build
```

Integration tests require PostgreSQL and Redis:

```bash
python -m pytest tests/integration
```

Tests must not contact live retailer, proxy, cloud, or LLM services. Mock external
boundaries and use synthetic fixtures.

## Pull requests

- Explain the problem and the chosen solution.
- Link the relevant issue when one exists.
- Add or update tests for behavior changes.
- Update documentation and `.env.example` for configuration changes.
- Keep unrelated formatting or generated artifacts out of the change.
- Confirm that no secrets or private identifiers are present in the diff.

By contributing, you agree that your contribution may be distributed under the
project's [MIT License](LICENSE).
