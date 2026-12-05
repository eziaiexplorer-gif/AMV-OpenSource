# Migration report

The upstream main tree contained 2,212 tracked files. The independent distribution stages the production engine, Agent Skills, MCP contracts, local render runtimes, Windows and Linux setup, tests, configuration templates, and public documentation. See the [explicit destination file allowlist](migration-allowlist.json) for the final set.

Private audit data, client files, footage, voices, transcripts, the historical gallery, and the 233-video archive were held outside the distribution. Historical release packages, generated renders, legacy gallery tools, and material with uncertain redistribution rights were withheld. The separate TTS project was excluded. Recorded microphone audio, local narration import, and the base audio tools remain available. The legacy online model fetcher and converter were withheld. The local GLB import path remains available and tested.

The private migration inventory classifies upstream entries as PUBLIC, PRIVATE, REQUIRES_REVIEW, or EXCLUDED and is maintained outside the distribution because filenames can disclose private projects. Where upstream tests depended on private inputs, synthetic fixtures now exercise the retained production behavior. One legacy test now checks output collision handling through the shared scene renderer.
