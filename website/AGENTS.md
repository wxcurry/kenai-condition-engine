# Kenai Peninsula Decision Engine

This directory contains the planner. The Python engine in `../src/kenai_engine/` owns environmental
interpretation, scoring, rule resolution and data contracts. The website owns browser
presentation, trip inputs, navigation, local saves and rendering. Preserve the existing
Android and Pages consumers.

- Read `website/README.md` for setup and the master plan path. Start with the Phase 0 findings
  and chapters 14 and 16 before advancing a delivery package.
- Use a central destination, dates and activity selector with optional origin for
  the planner. Keep hard return and access constraints visible when relevant.
- The loopback planner accepts current, replay-verified research releases only.
  Keep synthetic scenarios in tests. Keep archives and personal data outside
  `website/`. Never substitute an example or an expired reading on failure.
- Run `node --test` and use `website/scripts/live.py` for the local preview.
  Keep audio muted.
- No deployment, remote push, framework change or service adoption without approval.
