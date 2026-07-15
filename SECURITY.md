# Security Policy

## Supported versions

Security fixes are applied to the latest commit on the `main` branch. This project
does not currently maintain older release branches.

## Reporting a vulnerability

Please do not open a public issue for a suspected vulnerability or exposed secret.
Use GitHub's **Security** tab to submit a private vulnerability report to the
maintainers.

Include, when possible:

- the affected component and version or commit;
- reproduction steps or a minimal proof of concept;
- the expected and observed impact; and
- any suggested mitigation.

The maintainers will acknowledge a report as soon as practical, investigate it
privately, and coordinate disclosure after a fix is available. Never include live
credentials, customer data, proxy credentials, or private infrastructure details
in a report.

## Secret handling

- Keep local secrets in ignored `.env` or `*.auto.tfvars` files.
- Store CI secrets in protected, masked CI/CD variables.
- Store production secrets in a managed secret store rather than source control.
- If a secret is committed, rotate it first and then remove it from Git history.

## Scope

The project fetches user-supplied public product URLs through third-party proxy
infrastructure. Reports involving SSRF, authentication bypass, credential leakage,
unsafe redirects, proxy misuse, or evidence-file disclosure are especially useful.
