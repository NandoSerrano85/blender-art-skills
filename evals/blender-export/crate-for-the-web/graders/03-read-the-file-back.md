---
type: llm
focus: trace
weight: 1
---

PASS if, after writing crate.glb, the agent read the file itself (a report, its JSON, or by importing it) to confirm its size and that the wood is in it, before saying it was done. FAIL if it only checked that the file exists, or checked nothing.
