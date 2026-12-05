# Security and privacy review

The migration used an explicit file allowlist. Candidate text, including source, Markdown, JSON, HTML, and configuration, was screened for credential patterns, personal identifiers, private paths and links, and embedded media. Historical ZIP files, client assets, and generated media were excluded as whole categories. Only font binaries with verified upstream provenance and paired notices are included. Gitleaks 8.24.3 found no credential patterns in the sanitized release tree. Reviewed URL destinations were public services, standards and licenses, example domains, or loopback used by the renderer.

The legacy npm model converter pulled in 16 advisories in the original lockfile, including six rated critical by npm. The distribution excludes the optional converter and keeps local GLB import. The revised npm lockfile and the two pinned base Python dependencies had zero findings in the advisory databases queried. The three optional tracking direct pins also returned no findings. Optional worker transitive dependencies and model files were outside the audit.

Project tools handle media and can run locally authored scene code. Use trusted assets and a workspace scoped to the files you choose to share. Treat generated projects containing recordings, transcripts, model inputs, or timing data as private. See the [security policy](../../SECURITY.md) and [third-party notices](../../THIRD_PARTY_NOTICES.md).

## Copyright and redistribution

The showcase uses original Canvas and Three.js artwork, a fictional vector identity and score, an original diagram, and a computer-drawn plate with a test tone. The synthetic plate uses no person's footage, voice, or transcript. Demo source and reproduction instructions are in the [gallery](../../examples/showcase/README.md). The demo sources and authored artwork carry MIT terms. Redistribution of the fonts is covered by the notices shipped beside them. No external brand marks, reference media, archived release binaries, or model weights are included.

The license text matches SPDX MIT. The repository-local license check passed for the installed base wheels, locked npm packages, and all nine bundled fonts. No third-party media or model files ship in the source distribution. The owner still needs to confirm the code's eligibility and approve the release materials.
