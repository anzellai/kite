# Security

## Reporting a vulnerability

Please report a vulnerability privately, through GitHub's private
vulnerability reporting: open the repository's **Security** tab and choose
**Report a vulnerability**. Do not open a public issue for it.

Say what you found, how to reproduce it, and which version (`kite --version`)
you used. You get an answer within a week.

## Supported versions

Kite is before 1.0. Only the latest release gets fixes.

## What each release carries

- `SHA256SUMS`, and `SHA256SUMS.sigstore.json` (a keyless cosign signature).
- A GitHub build-provenance attestation for each tarball and SBOM, and an
  SBOM attestation for each tarball.
- The SBOM of the Go modules linked into Kite, as CycloneDX and SPDX.

How to check a download: see "Verify a download" in the README.

Every pull request and release runs `sky audit` (govulncheck and OSV over
the generated Go), `sky audit --licences`, gitleaks and actionlint
(`scripts/ci/security.sh`).
