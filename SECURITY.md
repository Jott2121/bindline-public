# Security policy

## Scope

This public repository is an export of a private build repository (`PROVENANCE.md`). It holds
public or synthetic data only.

## Reporting

Report a vulnerability privately, through GitHub's private vulnerability reporting on this
repository (the Security tab, "Report a vulnerability"), not in a public issue or pull request.
The repository owner reads every report.

## Secrets

This repository holds no secrets. Never commit credentials, keys or tokens. CI runs gitleaks on
every pull request.

## Runbooks

- **Secret leak:** revoke the secret, rotate it, run gitleaks over the full history, and say what
  happened in a commit message.
- **Licence issue:** remove the data concerned and record the removal in a commit message.

No employer data, systems or names, ever.
