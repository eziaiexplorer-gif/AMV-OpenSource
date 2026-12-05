# Technical overview

AMV uses Python for production planning, media analysis, captions, and asset staging. Its browser runtime supports Canvas and native Three.js, and FFmpeg handles encoding and stream checks. Agents use an MCP stdio adapter over the same Python entry points that drive CLI workflows.

Follow the [architecture notes](../../ARCHITECTURE.md), [MCP integration](../MCP.md), and [demo gallery](../../examples/showcase/README.md) to verify this flow. Core build and render paths have local test coverage. Optional model workers and live Claude Code integration have separate validation requirements.
