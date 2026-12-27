# Code signing policy

Kenamic 1.4.1 ships as a ZIP with a signed update manifest. The optional Windows installer and its launcher use a self-signed certificate (`CN=Kenamic`). Smart App Control may block them. SignPath Foundation has not signed these files. The project has integrated a signing workflow and requires SignPath Foundation approval before using its certificate.

## Responsibilities

- Author, committer and reviewer for external contributions — [heiung](https://github.com/heiung)
- Release approver — [heiung](https://github.com/heiung)

Repository and signing team members must use multi-factor authentication. External contributions require review. Before approving each signing request, the maintainer reviews the source commit, workflow, version, dependencies and files to be signed. Only builds from this repository on GitHub-hosted Windows runners are eligible for SignPath signing.

## Windows releases

For releases explicitly identified as SignPath-signed, the following credit applies.

Free code signing provided by [SignPath.io](https://signpath.io/), certificate by [SignPath Foundation](https://signpath.org/).

The [workflow](https://github.com/heiung/dynamic-island/actions/workflows/windows.yml) submits only the Kenamic launcher and installer for Authenticode signing. The launcher is verified before packaging. Third-party binaries retain their original signatures. Without approval, the workflow publishes only the ZIP in its release artifact. The separately packaged 1.4.1 installer has its own SHA-256 digest in the release notes and is excluded from automatic updates.

Kenamic verifies the ECDSA signature of `update.json` and checks the size and SHA-256 digest of the ZIP before installing updates. The maintainer keeps this separate key off GitHub. See [privacy policy](https://github.com/heiung/dynamic-island/blob/main/PRIVACY.md) and [release procedure](https://github.com/heiung/dynamic-island/blob/main/distribution/RELEASE.md).
