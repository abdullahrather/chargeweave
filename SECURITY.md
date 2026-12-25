# Security policy

## Supported versions

Security fixes go into `main` and the next release. Only the latest release is supported.

## Reporting a vulnerability

Please don't report security problems in public issues, pull requests or discussions.

Report them privately through GitHub: open the repository's **Security** tab and choose **Report a vulnerability**. Only the maintainer can see the report.

Include what you can of:

- what the problem is and what someone could do with it
- the steps to reproduce it, or a proof of concept
- the commit, and the platform, you tested
- any idea for a fix

## What happens next

The report is confirmed, then investigated. If it's a real problem, a fix is prepared in a private advisory and released, and the advisory is published with credit to you, unless you'd rather stay anonymous.

## Scope

[How it is protected](docs/security.md) says what Chargeweave is meant to withstand, and what isn't protected.

In scope: the API server, the gateway for charging stations, the website, the two apps, the SDK, the API contract, and the set-ups for Docker and Kubernetes in this repository.

Out of scope: problems in third-party services or dependencies (report those upstream), and set-ups changed from the documented one.
