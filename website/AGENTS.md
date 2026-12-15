# Kenai Peninsula Decision Engine

This directory contains the planner. The Python engine in `../src/kenai_engine/` owns environmental
interpretation, scoring, rule resolution and data contracts. The website owns browser
presentation, trip inputs, navigation, local saves and rendering. Preserve the existing
Android and Pages consumers.

- Read `website/README.md` for setup and the master plan path. Start with the Phase 0 findings
  and chapters 14 and 16 before advancing a delivery package.
- Use a central destination, dates and activity selector with optional origin for
  the planner. Keep hard return and access constraints visible when relevant.
- The planner accepts synthetic examples only. The separate loopback snapshot page may
  render verified research releases in memory. Keep archives and personal data
  outside `website/`. Never present example dates or conditions as current.
- Run `node --test` and serve only `website/` for the local preview. Keep audio muted.
- No deployment, remote push, framework change or service adoption without approval.
