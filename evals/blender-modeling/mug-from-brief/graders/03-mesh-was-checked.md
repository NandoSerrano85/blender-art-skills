---
type: llm
focus: trace
weight: 1
---

PASS if, before finishing, the agent ran a check on the mesh itself (for example open edges, flipped faces, unapplied scale, size) and either reported it clean or fixed what it found. FAIL if it saved the file without checking the mesh, or only looked at a render.
