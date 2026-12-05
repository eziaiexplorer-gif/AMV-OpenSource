# Draft Claude for Open Source application

**Project:** Auto Motion Video Editor 5.1

AMV brings coding-agent workflows to editable video. An agent can stage a project, edit its source and timing, seek to a problem frame, and validate the rendered result. The toolkit shares one CLI and MCP production engine, so contributors can reproduce the same operation without an agent.

We would use Claude Code to maintain the Python and JavaScript engine, expand the MCP integration and its tool-level tests, and diagnose failures across Chromium and FFmpeg. We would use it to review contributions for regression risk and asset provenance, reproduce user reports with synthetic examples, and keep the public documentation current.

The distribution is a pre-publication candidate. See the [test report](TEST_REPORT.md) for current evidence and the [release checklist](PUBLIC_RELEASE_CHECKLIST.md) for blockers. Community adoption is unverified. Before an owner submits, confirm the application program's current terms and eligibility, approve the repository and demo materials, and update the evidence after the public launch.
