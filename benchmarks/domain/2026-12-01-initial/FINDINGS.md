# Initial domain run: grading invalidated

This run preserves the original 250 Azure RAG generations, 50 tool-agent cases, ten fault cases and 310 unavailable K2 outcomes. Its judge prompt produced invalid score shapes, and the first implementation lacked a calibration stop. Do not use its zero acceptance counts as model-quality scores.

The [corrected report](../2026-12-01/FINDINGS.md) regrades every completed answer with an explicit schema and a calibration gate. It retains all candidate outcomes without regeneration. The corrected manifest pins this directory's manifest and case file by checksum; initial grading usage remains in the total accounting.
