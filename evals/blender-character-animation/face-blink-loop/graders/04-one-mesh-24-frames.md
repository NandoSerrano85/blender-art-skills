---
type: llm
focus: trace
weight: 1
---

PASS only if the run shows, by what the agent read back from the saved scene, that the head and its face are one mesh object (no second head or face object swapped in), and that the loop is 24 frames at 24 frames a second. FAIL if the face is several meshes, the length or the rate differ, or nothing in the run shows them.
