# Agent and MCP setup

Run [installation](INSTALLATION.md) and activate the project's Python environment from the repository root. Start your agent from that shell. The server communicates over stdio. Run it with your developer account and give it only files you intend it to read or modify.

## Claude Code

Start `claude` from the checkout. Review and approve the project server in `.mcp.json` if prompted. Use `/mcp` to check its status. Run `/auto-motion-video-editor` and ask it to call `step0_interactive_wizard_or_direct_route` with no arguments. Then ask it to build a two-second offline D5 project in a fresh `work/claude-demo` directory and inspect the staged timeline.

Claude Code 2.1.337 discovered the slash command and connected to the project MCP server after test approval. The direct protocol smoke test checks tool calls. A signed-in model turn is pending.

## Codex and OpenCode

Codex discovers the project skill under `.agents/skills/`. To register the server, use `codex mcp add amv -- python /absolute/path/to/AMV-OpenSource/scripts/mcp_server.py` from the activated environment, or use the virtual environment's absolute Python path in the registration. OpenCode 1.19.6 discovered the shared project skill and connected to the server defined by `opencode.json`.

## Protocol smoke test

Run `python tests/mcp_smoke.py`. It initializes the live stdio server, sends the initialized notification, discovers the tools, invokes a reference lookup and builds an editable offline project with a tool call.
