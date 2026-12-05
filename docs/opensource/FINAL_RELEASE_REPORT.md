# AMV 5.1 final release gate

**Public release decision: NO-GO.** The local candidate is ready for owner review. The destination remains public and empty. The first push requires the owner's explicit approval after reviewing this report.

## Candidate and audit

The distribution contains the production source, editable demo inputs, documentation, and tests on an independent Git history. Private Git history, production footage and transcripts, client assets, internal archives, the separate TTS project, and credentials are outside the allowlist. The demo assets use original artwork, an original fictional identity and score, or synthetic media. Original AMV code uses the standard MIT text. Bundled fonts have their own redistributable notices. The owner still needs to confirm the release rights and materials.

- [Release file allowlist](migration-allowlist.json)
- [Security, privacy, copyright, and dependency audit](SECURITY_AUDIT.md)
- [Third-party notices](../../THIRD_PARTY_NOTICES.md)

## Verification

The six original demo studies passed full decode and sampled frame review. The final motion graphics and brand builds enlarged their secondary type. Brand layout QA now reports zero design warnings. The talking-head demo passes export QA and retains a caption-size advisory. The [gallery](../../examples/showcase/README.md) includes editable inputs and reproduction commands. The [test report](TEST_REPORT.md) records outputs, checksums, and the completed checks.

Claude Code discovered the AMV skill and connected to the project MCP server. Direct stdio testing exercised tool discovery, reference lookup, and project creation. The [setup guide](../MCP.md) covers Claude Code, Codex, and OpenCode.

## Outstanding checks

- Owner review of copyright, publication, and demo playback and audio.
- GitHub-hosted Actions run after the first authorized push. Local workflow lint and local test execution are recorded.
- Windows installation and a signed-in Claude Code production turn. This Linux environment has no authenticated Claude Code session.

The [Anthropic application](ANTHROPIC_APPLICATION.md) is an unsubmitted draft. Its adoption and eligibility sections remain subject to evidence and the program's current terms.
