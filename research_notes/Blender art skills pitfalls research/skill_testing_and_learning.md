# Testing, evaluating and continuously improving Blender art skills

Scope: how to test agent skills (SKILL.md + references + scripts) whose output is 3D art made by Python in Blender, how to check that output headless, and how a skill can learn from its failures without degrading. Research date: 2026-12-25.

How to read the citations:

- A plain link means the page was opened and read in this session.
- "(search snippet)" means the host was blocked here and only a search-engine summary was seen. Treat as UNVERIFIED until the page is opened.
- "(local file)" means a file on this machine. "(measured here)" means a measurement made in this session with `bpy` 5.3.1, Python 3.13.18, 4 CPU cores, no GPU.
- Hosts that could not be opened from this session: agentskills.io, developer.blender.org, docs.blender.org, projects.blender.org, hamel.dev, eugeneyan.com, platform.openai.com, docs.github.com, newsletter.pragmaticengineer.com, scikit-image.org. For agentskills.io the same pages were read from the site's source repository on GitHub. For Blender's test suite the source files were read from the GitHub mirror.

State of the repository when this was written (local files): seven skills under `skills/`, SKILL.md bodies of 57 to 82 lines, `tools/package.py` (checks `name` equals folder, description of at most 1024 characters, and that every `scripts/...` or `references/...` path named in SKILL.md exists), `tests/smoke_test.py` (62 calls, exit code 1 on any failure). While this research ran, another session added `tests/harness.py`, `tests/run.py` and `tests/test_modeling.py` (untracked) and edited `skills/blender-modeling/scripts/mesh_check.py`. The design at the end builds on those files and does not replace them.

## 1. What Anthropic's documentation says about authoring, testing and evaluating Agent Skills

### Takeaway
Anthropic's guidance is evaluation-first: run the agent without the skill, record the real failures, build at least three evaluations, measure the no-skill baseline, then write only enough instruction to pass, and test on every model you plan to use. As of late 2026 there are two concrete eval formats: the older `evals/evals.json` of skill-creator and the case-folder layout read by `claude plugin eval`, which runs each case with and without the plugin, three runs per arm, and can gate CI.

### Cited Findings

Authoring rules and limits

- Frontmatter: `name` at most 64 characters, lowercase letters, digits and hyphens only, no XML tags, no reserved words `anthropic` or `claude`. `description` non-empty, at most 1,024 characters, no XML tags, "should describe what the Skill does and when to use it". — [Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)
- The open specification adds: `name` must match the parent directory name, cannot start or end with a hyphen or contain `--`. Optional fields: `license`, `compatibility` (1 to 500 characters, only for real environment requirements), `metadata` (string to string map), `allowed-tools` (space-separated, experimental). Optional directories `scripts/`, `references/`, `assets/`. Validation command: `skills-ref validate ./my-skill`. — [Agent Skills specification, source of agentskills.io/specification](https://raw.githubusercontent.com/agentskills/agentskills/main/docs/specification.mdx)
- Progressive disclosure budget in the specification: metadata about 100 tokens loaded at startup for all skills, SKILL.md body "under 5,000 tokens recommended", resources loaded only when required, main SKILL.md under 500 lines. — [Agent Skills specification](https://raw.githubusercontent.com/agentskills/agentskills/main/docs/specification.mdx)
- "Keep the `SKILL.md` body under 500 lines for optimal performance." "Keep references one level deep from `SKILL.md`", because Claude may preview a nested file with `head -100` and miss the rest. "For reference files longer than 100 lines, include a table of contents at the top." — [Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)
- Conciseness: "The context window is a public good." "Default assumption: Claude is already very smart. Only add context Claude doesn't already have." Their example shows the same instruction at about 50 tokens (good) and about 150 tokens (bad). — [Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)
- Descriptions: write in third person, include what the skill does and when to use it, be specific and include key terms. Claude picks from "potentially 100+ available Skills" using the description alone. — [Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)
- In Claude Code the skill listing has its own limits: each entry's combined `description` and `when_to_use` text is capped at 1,536 characters, the whole listing budget "scales at 1% of the model's context window", and when it overflows Claude Code "drops descriptions starting with the skills you invoke least". After compaction only the first 5,000 tokens of each invoked skill are kept, within a 25,000-token combined budget, "so put the most important instructions near the top of `SKILL.md`". — [Claude Code skills docs](https://code.claude.com/docs/en/skills.md)
- Scripts: "Solve, don't defer" (handle errors in the script), no "voodoo constants" (every value justified), "Prefer scripts for deterministic operations", make clear whether a script is to be run or read, "Make validation scripts verbose with specific error messages". Feedback loop pattern: "Run validator → fix errors → repeat. This pattern greatly improves output quality." — [Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)
- "Use visual analysis: when inputs can be rendered as images, have Claude analyze them." — [Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)
- Avoid time-sensitive information. Keep deprecated methods in an "Old patterns" section. Use one term for one thing. Do not offer many options: give a default and an escape hatch. — [Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)

Evaluation-driven development

- "Create evaluations BEFORE writing extensive documentation." The five steps: identify gaps by running Claude without a skill, create three scenarios that test the gaps, measure the baseline without the skill, write minimal instructions, iterate against the baseline. — [Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)
- The documented evaluation record has four fields: `skills` (list), `query`, `files` (list), `expected_behavior` (list of strings). The page states "There is not currently a built-in way to run these evaluations." — [Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)
- Checklist items under Testing: "At least three evaluations created", "Tested with Haiku, Sonnet, and Opus", "Tested with real usage scenarios". Per-model questions: Haiku "Does the Skill provide enough guidance?", Sonnet "Is the Skill clear and efficient?", Opus "Does the Skill avoid over-explaining?" — [Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)
- Claude A / Claude B method: one instance helps write the skill, a fresh instance with the skill loaded does real tasks, and observations go back to the first. Watch for unexpected exploration paths, missed references, over-reliance on one section, and bundled files that are never read. — [Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)
- "Start with evaluation: identify specific gaps in your agents' capabilities by running them on representative tasks." "Iterate with Claude: ask Claude to capture its successful approaches and common mistakes into reusable context and code within a skill." If it goes off track, ask it to "self-reflect on what went wrong". Stated future aim: "enable agents to create, edit, and evaluate Skills on their own". — [Equipping agents for the real world with Agent Skills](https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills)
- Two kinds of skill: capability uplift (the base model cannot do it reliably) and encoded preference (the model can, the skill fixes the order and style). "Capability uplift skills may become less necessary as models improve. Evals tell you when that's happened." If the base model passes the evals without the skill, "the skill isn't broken; it's just no longer necessary." Published 2026-03-03. — [Improving skill-creator: test, measure, and refine Agent Skills](https://claude.com/blog/improving-skill-creator-test-measure-and-refine-agent-skills)

skill-creator: the older `evals/evals.json` format

- `evals/evals.json` has `skill_name` and an `evals` array. Each entry has `id`, `prompt`, `expected_output`, `files` (paths relative to the skill root, usually under `evals/files/`) and a list of verifiable statements. The public repository's schema calls that list `expectations`. — [anthropics/skills skill-creator schemas.md](https://raw.githubusercontent.com/anthropics/skills/main/skills/skill-creator/references/schemas.md)
- The agentskills.io page calls the same list `assertions` and says to add it only after the first round of outputs. Start with 2 to 3 test cases, vary phrasing, include at least one edge case. — [Evaluating skill output quality, source of agentskills.io](https://raw.githubusercontent.com/agentskills/agentskills/main/docs/skill-creation/evaluating-skills.mdx)
- Workspace layout: `<skill>-workspace/iteration-N/<case>/{with_skill,without_skill|old_skill}/{outputs/,grading.json,timing.json}`, plus `benchmark.json` and `feedback.json` per iteration. To compare against the previous version, snapshot first with `cp -r <skill-path> <workspace>/skill-snapshot/` and save to `old_skill/`. — [Evaluating skill output quality](https://raw.githubusercontent.com/agentskills/agentskills/main/docs/skill-creation/evaluating-skills.mdx)
- `grading.json`: an array of `{text, passed, evidence}` plus `summary {passed, failed, total, pass_rate}`. The array is named `expectations` in skill-creator ("the viewer depends on these exact field names") and `assertion_results` on agentskills.io. — [skill-creator SKILL.md](https://raw.githubusercontent.com/anthropics/skills/main/skills/skill-creator/SKILL.md); [Evaluating skill output quality](https://raw.githubusercontent.com/agentskills/agentskills/main/docs/skill-creation/evaluating-skills.mdx)
- `timing.json`: `total_tokens`, `duration_ms`, `total_duration_seconds`. `benchmark.json`: `metadata` (`skill_name`, `executor_model`, `evals_run`, `runs_per_configuration`), `runs[]` (`eval_id`, `eval_name`, `configuration`, `run_number`, `result {pass_rate, passed, failed, total, time_seconds, tokens, tool_calls, errors}`), `run_summary` per configuration with `mean`, `stddev`, `min`, `max` for `pass_rate`, `time_seconds`, `tokens`, a `delta`, and free-text `notes`. Aggregation command: `python -m scripts.aggregate_benchmark <workspace>/iteration-N --skill-name <name>`. — [anthropics/skills skill-creator schemas.md](https://raw.githubusercontent.com/anthropics/skills/main/skills/skill-creator/references/schemas.md); [skill-creator SKILL.md](https://raw.githubusercontent.com/anthropics/skills/main/skills/skill-creator/SKILL.md)
- Grader agent: grade each expectation with cited evidence, and also critique the evals. "A passing grade on a weak assertion is worse than useless — it creates false confidence." It must inspect output files, "don't rely solely on what the transcript says the executor produced". A PASS needs "genuine task completion, not just surface-level compliance". — skill-creator `agents/grader.md` (local file: `/root/.claude/skills/synced/a0ecdc3e-4ab3-4b59-aece-c96f098136fe_99e93aed-dd38-448a-a86a-9237ec9e5d4b/skill-creator/agents/grader.md`); public copy in [anthropics/skills](https://github.com/anthropics/skills)
- Comparator agent: blind A/B. It receives two outputs labelled A and B, builds a content rubric and a structure rubric scored 1 to 5, and returns `comparison.json` with `winner` ("A", "B" or "TIE"), `reasoning`, `rubric`, `output_quality`, `expectation_results`. — skill-creator `agents/comparator.md` (local file, same folder); [anthropics/skills skill-creator schemas.md](https://raw.githubusercontent.com/anthropics/skills/main/skills/skill-creator/references/schemas.md)
- Analyzer pass: look for "assertions that always pass regardless of skill (non-discriminating), high-variance evals (possibly flaky), and time/token tradeoffs". — [skill-creator SKILL.md](https://raw.githubusercontent.com/anthropics/skills/main/skills/skill-creator/SKILL.md)
- Reading the benchmark: an assertion that passes in both configurations should be removed or replaced, one that fails in both is broken or too hard, one that passes only with the skill is where the skill adds value, and high standard deviation means a flaky eval or ambiguous instructions. — [Evaluating skill output quality](https://raw.githubusercontent.com/agentskills/agentskills/main/docs/skill-creation/evaluating-skills.mdx)
- Improving from results: generalise from feedback instead of "fiddly overfitty changes, or oppressively constrictive MUSTs", keep the skill lean ("If pass rates plateau, try removing rules"), explain why instead of ALWAYS/NEVER, and if every run wrote the same helper script, move it into `scripts/`. — [skill-creator SKILL.md](https://raw.githubusercontent.com/anthropics/skills/main/skills/skill-creator/SKILL.md); [Evaluating skill output quality](https://raw.githubusercontent.com/agentskills/agentskills/main/docs/skill-creation/evaluating-skills.mdx)

Trigger (description) testing

- Format: a JSON array of `{"query": "...", "should_trigger": true|false}`. About 20 queries, 8 to 10 that should trigger and 8 to 10 near-misses that share keywords but need something else. Run each query 3 times, `trigger_rate = triggers / runs`, pass threshold 0.5. Split 60% train and 40% validation, fix failures using the train set only, pick the iteration with the best validation score, about 5 iterations, then test with 5 to 10 fresh queries. "Don't add keywords from specific failed queries." — [Optimizing skill descriptions, source of agentskills.io](https://raw.githubusercontent.com/agentskills/agentskills/main/docs/skill-creation/optimizing-descriptions.mdx)
- Detection in Claude Code: run `claude -p "$query" --output-format json` and look for a `tool_use` block with `.name == "Skill"` and `.input.skill` equal to the skill name. — [Optimizing skill descriptions](https://raw.githubusercontent.com/agentskills/agentskills/main/docs/skill-creation/optimizing-descriptions.mdx)
- skill-creator automates this: `python -m scripts.run_loop --eval-set <json> --skill-path <skill> --model <id> --max-iterations 5 --verbose`, returning `best_description` "selected by test score rather than train score to avoid overfitting". Anthropic reports "improved triggering on 5 out of 6 public skills". — [skill-creator SKILL.md](https://raw.githubusercontent.com/anthropics/skills/main/skills/skill-creator/SKILL.md); [Improving skill-creator](https://claude.com/blog/improving-skill-creator-test-measure-and-refine-agent-skills)
- "Simple one-step requests rarely trigger skills", so trigger queries must be realistic and detailed. — [skill-creator SKILL.md](https://raw.githubusercontent.com/anthropics/skills/main/skills/skill-creator/SKILL.md)

`claude plugin eval` (Claude Code v2.1.269 or later)

- "The `claude plugin eval` shell command runs your plugin against a suite of test cases and scores the results. Each case is a realistic prompt plus one or more graders." `claude plugin eval init` writes a suite interactively. `claude plugin eval init --bare <name>` writes a blank case. `claude plugin eval .` runs everything under `evals/`. — [Test plugins with evals](https://code.claude.com/docs/en/plugin-evals.md)
- Requirements: a plugin directory with `plugin.json` or `.claude-plugin/plugin.json`, or a skills-directory plugin. Git 2.31 or later if git is installed. Every run and every judge call is a real billed model call. — [Test plugins with evals](https://code.claude.com/docs/en/plugin-evals.md)
- Layout: `evals/<case>/prompt.md` (frontmatter plus the prompt), `evals/<case>/graders/<name>.md` (one grader per file), optional `evals/<case>/case.yaml`, optional `evals/mocks/`, and `evals/results/<timestamp>/{aggregate-result.json,report.html}`. "A case without at least one grader fails to load." Cases can be grouped by nesting them under a directory that is not itself a case. — [Test plugins with evals](https://code.claude.com/docs/en/plugin-evals.md)
- `prompt.md` frontmatter fields (an unknown key is an error): `schema_version` ("1.1"), `name`, `description`, `tags`, `plugins`, `runs` (default 3, 1 to 50), `expected_outcome`, `model`, `max_turns` (default 10, up to 200), `timeout_seconds` (default 300, up to 3600), `allowed_tools`, `disallowed_tools`, `append_system_prompt`, `env` (keys must match `EVAL_[A-Z0-9_]*`). — [Test plugins with evals](https://code.claude.com/docs/en/plugin-evals.md)
- `case.yaml` requires `schema_version: "1.1"` and `name`. Fields only it has: `context.scaffold_script` (runs only with `--scaffold`, 120-second limit), `context.history_file`, `context.add_dirs`, `execution.prompt`, `graders`. — [Test plugins with evals](https://code.claude.com/docs/en/plugin-evals.md)
- Six grader types: `regex` (`pattern`, `flags`, `match`, `target`), `tool_used` (`tool`, `input_match`, `min`, `max`), `tool_order` (`before`, `after`), `file_exists` (`path`, `exists`), `llm` (`criteria`, `focus`; passes when a judge "votes PASS on the rubric in at least two of three votes"), `baseline` (`baseline_file`, `criteria`). Common keys: `type`, `weight` (default 1), `arm` (`with-only` or `both`). "There are no custom-code graders." — [Test plugins with evals](https://code.claude.com/docs/en/plugin-evals.md)
- What a grader can see (`target` or `focus`): `last_message` (default), `trace`, `files` (paths created, not contents), `{ source: file, path: <path> }` (file contents), `mock_calls`. "A PNG, JPEG, GIF, or WebP file is shown to an `llm` judge as an image." Other binaries are refused. — [Test plugins with evals](https://code.claude.com/docs/en/plugin-evals.md)
- Scoring: "each case runs three times by default. A run's score is the fraction of its graders that passed, weighted if you set weights, and the case's score is the mean across its runs. A case passes when its score meets the `--threshold`, `1.0` by default." — [Test plugins with evals](https://code.claude.com/docs/en/plugin-evals.md)
- Baseline: each case is repeated without the plugin, giving `WITH`, `W/OUT` and `Δ`. "If a case scores 1.0 both with and without the plugin, the plugin isn't what made it pass." `tool_used: Skill` graders are reported but not scored in a two-arm run. The delta never changes the exit code. — [Test plugins with evals](https://code.claude.com/docs/en/plugin-evals.md)
- Stable-signal advice: grade long output with `regex` over the file, keep `llm` graders for short outputs with "concrete PASS and FAIL conditions", give each case one grader on the result and one on the steps, and to check a build or test "have the prompt ask Claude to run it and write the outcome to a file, grade that file, and assert the command ran with a `tool_used` grader". — [Test plugins with evals](https://code.claude.com/docs/en/plugin-evals.md)
- CI command given in the docs: `claude plugin eval . --trust-plugin --json results.json --threshold 0.8 --model claude-sonnet-5 --judge-model claude-haiku-4-5 --no-publish --max-cost-usd 20`. "Pin it in CI so a model rollout isn't mistaken for a plugin regression." Exit codes: 0 pass, 1 fail, 2 partial (cost ceiling or credentials), 130 interrupted, 143 terminated. — [Test plugins with evals](https://code.claude.com/docs/en/plugin-evals.md)
- JSON result fields for gating: `aggregates.overallScore`, `aggregates.casesPassed`, `aggregates.casesTotal`, `aggregates.meanDelta`, `cases[].aggregates.score`, `cases[].aggregates.delta`, `partial`, `costUsd`, `durationSeconds`, `claudeVersion`. — [Test plugins with evals](https://code.claude.com/docs/en/plugin-evals.md)
- Isolation: each run gets a temporary home, an empty working directory and its own configuration. Personal and project CLAUDE.md, skills and MCP servers do not load. The agent cannot read the eval directory. Granting `Bash` requires the OS sandbox (on Linux install `bubblewrap` and `socat`), writes are confined to the workspace, the home directory is unreadable, and network is limited to granted domains. — [Test plugins with evals](https://code.claude.com/docs/en/plugin-evals.md)
- Cost control: "give quick every-change suites only graders that don't call a judge, use `--ablation none` where you don't need `Δ`". — [Test plugins with evals](https://code.claude.com/docs/en/plugin-evals.md)
- Local check: this machine has Claude Code 2.1.358, and `claude plugin eval --help` lists the same options and says `--judge-model` defaults to haiku. `bwrap` and `socat` are not installed here, so a Bash-granting eval run would be refused on this machine. — (measured here: `claude --version`, `claude plugin eval --help`, `which bwrap socat`)

Conflict between sources about formats

- The Claude Code docs say skill-creator uses "its own `evals/evals.json` format" and "The two formats aren't interchangeable." — [Claude Code skills docs](https://code.claude.com/docs/en/skills.md)
- The skill-creator copy synced to this machine is newer than the public repository. It writes each test as a case folder (`evals/<case-name>/prompt.md`, `case.yaml`, `graders/NN-few-words.md`, `files/`) "in the layout `claude plugin eval` reads", and labels evals.json "older format: read it, don't write it". Its grader template is `type: llm`, `focus: trace`, `weight: 1`, with the assertion as the body. — skill-creator `references/schemas.md` (local file: `/root/.claude/skills/synced/a0ecdc3e-4ab3-4b59-aece-c96f098136fe_99e93aed-dd38-448a-a86a-9237ec9e5d4b/skill-creator/references/schemas.md`); contradicted by [anthropics/skills skill-creator schemas.md](https://raw.githubusercontent.com/anthropics/skills/main/skills/skill-creator/references/schemas.md), which still defines only evals.json

### Inferences
- The case-folder layout is the safer choice for new eval cases in this repository. It is the only one of the two formats with a CLI runner and CI exit codes, and the newest skill-creator already writes it.
- `claude plugin eval` cannot run Python graders, so mesh, UV, rig and image metrics must reach the grader as a file. Two ways: the prompt asks the agent to run the skill's own checker and save its report, graded by `regex`, or a separate script inspects the saved `.blend` after the run (kept with `--keep-temp`). The second is more trustworthy because it does not rely on the agent's own report.
- This repository has no plugin manifest. `skills/` at the repository root is already the standard plugin layout, so adding `.claude-plugin/plugin.json` at the root should make `claude plugin eval .` work with one `evals/` folder for all seven skills. This was not tried.
- Blender tasks will not fit the defaults of 10 turns and 300 seconds. Expect to set `max_turns` to about 40 and `timeout_seconds` to 1200 or more per case.
- With the Bash sandbox the home directory is unreadable, so `bpy` installed with `pip install --user` would be invisible inside a run. Install it system-wide or in a virtual environment outside the home directory. This was not tried.

### Gaps
- agentskills.io itself could not be opened. Its pages were read from the GitHub source, which may differ slightly from the published site.
- Whether a bare skill folder (no manifest) is accepted as a `claude plugin eval` target is unclear. The synced skill-creator says to run it "from the skill directory", while the docs require a plugin manifest or a skills-directory plugin.
- No Anthropic page gives a recommended number of eval cases per skill beyond "at least three" and skill-creator's "2-3 realistic test prompts".

## 2. Recommended eval designs for agent skills

### Takeaway
Use deterministic code graders wherever a number or file can decide, model graders only for what needs judgment (binary, one dimension each, calibrated against a human), and human review for taste. Run several trials, keep a regression suite that should pass nearly always separate from a capability suite that starts low, build both from real failures, and hold out part of the cases so the skill is not fitted to its own tests.

### Cited Findings
- Definitions: a task is "a single test with defined inputs and success criteria", a trial is one attempt, a grader scores one aspect, the transcript is the full record, and the outcome is the final state of the environment, not what the agent says. — [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- Three grader types. Code-based: string match, binary tests (fail-to-pass, pass-to-pass), static analysis, outcome verification, tool-call checks. Fast, cheap, reproducible, but brittle to valid variation. Model-based: rubric scoring, natural-language assertions, pairwise comparison, multi-judge consensus. Flexible, but non-deterministic and "needs human calibration". Human: gold standard, slow and costly. — [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- Capability evals "should start at a low pass rate", giving "a hill to climb". Regression evals should have "a nearly 100% pass rate". Capability evals with high pass rates "graduate" into the regression suite. — [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- Variance: pass@k is the chance of at least one success in k trials, pass^k the chance all k succeed. A 75% per-trial rate over 3 trials gives about 42% pass^3. — [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- Start small: "Twenty to fifty simple tasks drawn from real failures is a good start." Convert manual pre-release checks and user-reported failures into cases. — [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- "A good task is one where two domain experts would independently reach the same pass/fail verdict." Write a reference solution to prove the task is solvable. With frontier models a 0% pass rate over many trials more often means a broken task than an incapable agent. — [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- Balanced sets: test where a behaviour should happen and where it should not. — [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- Isolation: each trial from a clean environment. One internal eval was inflated because the agent could see git history from earlier trials. — [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- Grader design: prefer deterministic graders, grade what was produced and not the path (step-sequence checks are "overly brittle"), give partial credit on multi-part tasks, calibrate model judges with experts, let the judge answer "Unknown", and use an isolated judge per rubric dimension. — [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- "You won't know if your graders are working well unless you read the transcripts and grades." "An eval at 100% tracks regressions but provides no signal for improvement." — [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- Swiss cheese model: "no single evaluation layer catches every issue". Combine automated evals, monitoring, user feedback, transcript review and human studies. — [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- The article's example task YAML uses `task.id`, `task.desc`, `graders[].type` in {`deterministic_tests`, `llm_rubric`, `static_analysis`, `state_check`, `tool_calls`} and `tracked_metrics` (`n_turns`, `n_toolcalls`, `n_total_tokens`, latency). — [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- For tools (the same holds for skill scripts): base eval prompts on real use, avoid "overly simplistic or superficial 'sandbox' environments", pair each prompt with "a verifiable response or outcome", avoid "overly strict verifiers that reject correct responses", and avoid "overspecifying or overfitting to strategies". Track runtime, number of tool calls, tokens and tool errors as well as accuracy. — [Writing effective tools for agents](https://www.anthropic.com/engineering/writing-tools-for-agents)
- "We relied on held-out test sets to ensure we did not overfit to our 'training' evaluations." "What agents omit in their feedback and responses can often be more important than what they include." Tool errors should be "specific and actionable". — [Writing effective tools for agents](https://www.anthropic.com/engineering/writing-tools-for-agents)
- Evidence on what makes skills help. SkillsBench (87 tasks, 8 domains, 18 model and harness configurations, deterministic pytest verifiers, 3 trials per cell): curated skills raise the average pass rate from 33.9% to 50.5% (+16.6 points). 13 of 87 tasks got worse with skills. One skill gave +18.0 points, 2 to 3 skills +19.0, four or more only +10.1. Compact (+19.0) and standard-length (+21.5) skills beat detailed (+14.5) and comprehensive (+0.7) ones: "focused procedural guidance beats exhaustive prose". Skills written by the model itself scored below the no-skill baseline in all three configurations tested (−8.1, −11.3, −11.5 points). — [SkillsBench abstract](https://arxiv.org/abs/2602.12670); [SkillsBench full text](https://arxiv.org/html/2602.12670)
- SkillsBench reasons for negative deltas: the skill prescribed a heavier pipeline than the task needed, displaced a stronger default strategy, or pointed to a tool the agent could not debug. Advice: "optimize for verifier-facing detail an agent cannot infer", state when a pipeline applies, and include a lightweight fallback. — [SkillsBench full text](https://arxiv.org/html/2602.12670)
- Repository context files (AGENTS.md, CLAUDE.md) "do not generally improve task success rates" for coding agents, for both model-written and developer-written files, and raise inference cost "by over 20% on average". The authors conclude "any attempts to improve performance should be rigorously evaluated before deployment". — [Evaluating AGENTS.md](https://arxiv.org/abs/2602.11988)
- Hamel Husain and Shreya Shankar's evals FAQ advises starting with error analysis, not infrastructure: review 20 to 50 outputs by hand after any significant change, and use one domain expert as the quality decision-maker. It recommends binary pass/fail over 1 to 5 ratings. — [AI Evals FAQ](https://hamel.dev/blog/posts/evals-faq/) (search snippet)
- Husain on judge validation: "If an error occurs in 5% of examples, a judge that always predicts Pass still has 95% agreement while detecting none of the errors", so measure whether the judge catches the failures (true positive and true negative rates), not raw agreement. — [Pragmatic Engineer guest article on evals](https://newsletter.pragmaticengineer.com/p/evals) (search snippet)
- Eugene Yan's survey: studies show pairwise comparisons "lead to more stable results and smaller differences between LLM judgments and human annotations relative to direct scoring", and "where possible, I have my evaluators return binary outputs". — [Evaluating the Effectiveness of LLM-Evaluators](https://eugeneyan.com/writing/llm-evaluators/) (search snippet)
- Position bias in LLM judges "is not due to random chance", varies by judge and task, and is strongly affected by the quality gap between the two answers (15 judges, 22 tasks, over 150,000 instances). — [Judging the Judges](https://arxiv.org/abs/2406.07791)

### Inferences
- For this repository the three grader types map cleanly. Code: mesh, UV, weight, loop and image-statistic checks (most already exist in the skills' scripts). Model: "does the render match the brief" and "which of two renders is better". Human: a contact sheet uploaded from CI.
- Because the model-written-skill result in SkillsBench is negative, a skill must never accept a lesson written by an agent on the agent's word alone. A lesson needs outside evidence: a failing test or an eval delta.
- The with-skill versus without-skill delta, not the with-skill pass rate, is the number that says whether a skill or a new lesson earns its tokens.
- A fixed 60/40 split of eval cases (as used for description tuning) can be reused for behaviour evals: change the skill using only the "train" cases and report the "held-out" cases.

### Gaps
- OpenAI's evaluation guidance could not be opened (platform.openai.com is blocked here). From memory, UNVERIFIED: it recommends eval-driven development, task-specific evals, logging everything, calibrating automated scoring against human judgment, and preferring pairwise comparison, classification or scoring against criteria over open-ended judging.
- Hamel Husain's and Eugene Yan's pages were seen only as search snippets. Exact numbers such as target judge agreement rates are UNVERIFIED.
- No published study was found that measures how many eval cases a single skill needs for a stable delta.

## 3. Agents that improve through text instead of weights, and rules for a lessons file

### Takeaway
The research line from Reflexion to ACE shows that stored text lessons can raise success, but only when a reliable outside signal says which lessons are true, and only when memory is updated in small itemised steps. Whole-file rewrites lose detail (context collapse), repeated summarising produces generic advice (brevity bias), and long or self-written context can make agents worse. A lessons file should be itemised, evidence-gated, counted, capped, and drained into tests and scripts.

### Cited Findings
- Reflexion: agents "reinforce language agents not by updating weights, but instead through linguistic feedback", keeping reflective text in an episodic memory buffer. Feedback can be scalar or free-form, external or self-simulated. 91% pass@1 on HumanEval against 80% for GPT-4 at the time. — [Reflexion](https://arxiv.org/abs/2303.11366)
- Voyager: an "ever-growing skill library of executable code for storing and retrieving complex behaviors" plus an iterative prompting loop using "environment feedback, execution errors, and self-verification". Skills are "temporally extended, interpretable, and compositional", which "alleviates catastrophic forgetting". 3.3 times more unique items and tech-tree milestones up to 15.3 times faster than earlier methods. — [Voyager](https://arxiv.org/abs/2305.16291)
- ExpeL: insights are extracted by comparing a failed and a successful trajectory for the same task, and by finding patterns across successes. The list is edited with four operations: ADD, EDIT, UPVOTE, DOWNVOTE. "A newly added insight will have an initial importance count of two", the count rises on UPVOTE or EDIT and falls on DOWNVOTE, and "if an insight's importance count reaches zero, it will be removed". Results: HotpotQA 39% against 28% for ReAct, ALFWorld 59% against 40%. The authors note that insights may eventually need retrieval to fit the context window. — [ExpeL](https://arxiv.org/html/2308.10144)
- Agent Workflow Memory: induces reusable routines ("workflows") from past tasks, offline or online, and supplies them selectively. Relative success gains of 24.6% on Mind2Web and 51.1% on WebArena, with fewer steps. — [Agent Workflow Memory](https://arxiv.org/abs/2409.07429)
- Dynamic Cheatsheet: "a lightweight framework that endows a black-box LM with a persistent, evolving memory", "self-curated, focusing on concise, transferable snippets rather than entire transcript", without ground-truth labels. GPT-4o on Game of 24 rose from 10% to 99% after it found and reused a Python solution. — [Dynamic Cheatsheet](https://arxiv.org/abs/2504.07952)
- ACE names two failure modes of earlier methods: "brevity bias, which drops domain insights for concise summaries" (defined in the paper as "the tendency of optimization to collapse toward short, generic prompts") and "context collapse, where iterative rewriting erodes details over time". — [ACE abstract](https://arxiv.org/abs/2510.04618); [ACE full text](https://arxiv.org/html/2510.04618)
- ACE's measured collapse: with Dynamic Cheatsheet on AppWorld, a context of 18,282 tokens at 66.7 accuracy was rewritten at the next step to 122 tokens, and accuracy fell to 57.1, below the 63.7 no-adaptation baseline. — [ACE full text](https://arxiv.org/html/2510.04618)
- ACE's design: the context is a list of itemised bullets, each with an identifier and counters for how often it was marked helpful or harmful. A Generator does the task and flags which bullets helped or misled, a Reflector distils lessons from successes and errors, and a Curator turns them into small "delta" entries that are merged "deterministically into the existing context by lightweight, non-LLM logic". Grow-and-refine: new bullets are appended, existing ones updated in place, duplicates removed by embedding similarity, either after each delta or only when the context limit is exceeded. — [ACE full text](https://arxiv.org/html/2510.04618)
- ACE results: +10.6% on agent tasks and +8.6% on finance tasks, AppWorld average 59.4 against 42.4 for the base agent, and an average 86.9% lower adaptation latency. — [ACE abstract](https://arxiv.org/abs/2510.04618); [ACE full text](https://arxiv.org/html/2510.04618)
- ACE's stated limits: it "relies on a reasonably strong Reflector", without which the context "may become noisy or even harmful". Without reliable feedback signals both ACE and Dynamic Cheatsheet "may degrade". Some tasks "often benefit more from concise, high-level instructions". — [ACE full text](https://arxiv.org/html/2510.04618)
- SceneCraft, a Blender agent, improves itself by "library learning": it "compiles common script functions into a reusable library" and so improves "without expensive LLM parameter tuning". — [SceneCraft](https://arxiv.org/abs/2403.01248)
- BlenderLLM's self-improvement loop peaked and then fell: iteration 3 scored 0.748 on CADBench-Sim and 0.664 on CADBench-Wild, iteration 4 scored 0.747 and 0.608. — [BlenderLLM and CADBench](https://arxiv.org/html/2412.14203)
- Memory files in Claude Code: "target under 200 lines per CLAUDE.md file. Longer files consume more context and reduce adherence." "If two instructions contradict each other, Claude may pick one arbitrarily." Review "periodically to remove outdated or conflicting instructions". `/doctor prompt-audit` reports outdated or contradictory instructions. "The more specific and concise your instructions, the more consistently Claude follows them." — [How Claude remembers your project](https://code.claude.com/docs/en/memory.md)
- Auto memory: `MEMORY.md` is an index with one line per memory. Only "the first 200 lines or 25KB of `MEMORY.md`, whichever comes first" load at session start. Detail goes into topic files read on demand. Near the limit Claude Code tells Claude to "keep one line per entry, move detail into topic files, and merge or drop stale entries". — [How Claude remembers your project](https://code.claude.com/docs/en/memory.md)
- Memory files are context, not enforcement: "there's no guarantee of strict compliance". For something that must happen every time, use a hook. — [How Claude remembers your project](https://code.claude.com/docs/en/memory.md)
- Context is finite: as the window grows "the model's ability to accurately recall information from that context decreases" (context rot). Aim for the "smallest possible set of high-signal tokens". Prefer "diverse, canonical examples" to a list of every edge case. Agents can keep notes outside the context (for example a NOTES.md file) and read them back. — [Effective context engineering for AI agents](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)
- Negative evidence on accumulated context: comprehensive skills gave +0.7 points against +19.0 to +21.5 for compact and standard ones, self-generated skills were below baseline, and repository context files added over 20% cost without a general gain. — [SkillsBench full text](https://arxiv.org/html/2602.12670); [Evaluating AGENTS.md](https://arxiv.org/abs/2602.11988)

### Inferences
Concrete rules for a per-skill lessons file, each following from the findings above:

- Itemised entries with a stable identifier and counters, never free prose. (ACE bullets, ExpeL importance counts.)
- Append or edit one entry at a time. Never ask a model to rewrite or "tidy" the whole file. (ACE context collapse: 18,282 tokens to 122.)
- Keep the specific detail: the exact property, value, Blender version and symptom. Do not let entries be summarised into general advice. (Brevity bias.)
- No entry without outside evidence: a failing test that reproduces it, or an eval case whose result it changes. An agent's own reflection is only a candidate. (ACE needs reliable feedback. Self-generated skills scored below baseline.)
- Count use. A new entry starts at a small positive count, goes up when a run shows it helped, down when it misled, and is removed at zero. (ExpeL starts at 2 and removes at 0.)
- Prefer code to text. When a lesson can become a default in a script or a check in a checker, move it there and delete the text. (Voyager and SceneCraft store executable skills. Anthropic: "Prefer scripts for deterministic operations".)
- Cap the file and load it on demand. Anchors: 200 lines for CLAUDE.md and MEMORY.md, 500 lines and about 5,000 tokens for a SKILL.md body, table of contents above 100 lines.
- Detect contradictions mechanically, because a model facing two conflicting rules "may pick one arbitrarily".
- Re-measure the skill with and without the lessons at each release, because more text can lower scores. Stop adding when the held-out score stops rising. (BlenderLLM iteration 4. SkillsBench comprehensive skills.)

### Gaps
- No paper was found that tests a lessons file inside the Agent Skills format specifically. The rules above are transferred from memory research on other agent set-ups.
- "Unverifiable lessons" and "conflicting lessons" are discussed in ACE and the Claude Code docs only in general terms. No study was found that counts how often self-written lessons are wrong.
- The Voyager detail that a skill enters the library only after self-verification succeeds is from memory of the paper body and was not re-read here (UNVERIFIED). The abstract confirms self-verification is part of the loop.
- Whether ACE-style counters help at the small scale of one skill (tens of entries, a few runs a week) is untested.

## 4. How Blender and 3D output is tested automatically

### Takeaway
Blender's own suite renders test scenes with `--background --factory-startup` and compares against stored reference images with a per-pixel tolerance and an allowed share of failing pixels, with looser limits and block lists per GPU vendor because results differ between platforms. For a skills repository, property checks (mesh, UV, weights, curves, image statistics) are steadier and more useful than golden images, Cycles on CPU is the engine that runs everywhere, and Eevee needs a graphics context and aborts the whole process without one.

### Cited Findings

Blender's own render tests

- Comparison defaults in `render_report.py`: `self.fail_threshold = 0.016` and `self.fail_percent = 1`. The command is `oiiotool ref_img tmp_out_img --fail <threshold> --failpercent <percent> --diff`. A non-zero return code fails the test. — [blender/tests/python/modules/render_report.py](https://raw.githubusercontent.com/blender/blender/main/tests/python/modules/render_report.py)
- Reference images sit beside the test file in `reference_renders/<testname>.png` by default (Cycles uses `cycles_renders`, Eevee `eevee_renders`). — [render_report.py](https://raw.githubusercontent.com/blender/blender/main/tests/python/modules/render_report.py); [cycles_render_tests.py](https://raw.githubusercontent.com/blender/blender/main/tests/python/cycles_render_tests.py); [eevee_render_tests.py](https://raw.githubusercontent.com/blender/blender/main/tests/python/eevee_render_tests.py)
- Updating references: `self.update = os.getenv('BLENDER_TEST_UPDATE') is not None`. With it set, a failing or missing reference is overwritten by the new render and the test counts as passed. Without it, a missing reference gives the error "VERIFY". — [render_report.py](https://raw.githubusercontent.com/blender/blender/main/tests/python/modules/render_report.py)
- Other variables: `BLENDER_TEST_IGNORE_BLOCKLIST`, `BLENDER_VERBOSE`, `BLENDER_TEST_COLOR`, `BLENDER_TEST_FILTER` (fnmatch patterns separated by `:`). — [render_report.py](https://raw.githubusercontent.com/blender/blender/main/tests/python/modules/render_report.py)
- Report: `report.html` with columns Name, New, Reference, Diff Color, Diff Alpha. Diff images are made with `--sub --abs --mulc 16`. Crashed tests are marked "CRASH" and the remaining files re-run in a new process. There is no retry for a failed comparison. — [render_report.py](https://raw.githubusercontent.com/blender/blender/main/tests/python/modules/render_report.py)
- Cycles test command line: `--background --factory-startup --enable-autoexec --debug-memory --debug-exit-on-error --console-crash-handler <file.blend> -E CYCLES -o <output> -F PNG -f 1`, with the device after `--` as `--cycles-device <device>`. Sample count is scaled with `CYCLESTEST_SPP_MULTIPLIER`. No seeds are set in the test script. — [cycles_render_tests.py](https://raw.githubusercontent.com/blender/blender/main/tests/python/cycles_render_tests.py)
- Cycles thresholds are loosened by directory: 0.032 for `motion_blur`, `integrator`, `displacement`; 0.02 with 4% of pixels for `light` and `camera`; 0.048 with 3% for `volume` and `openvdb`; 0.05 for `colorspace`. Comments: "Increase threshold for motion blur, see #78777", "Volume scattering probability guiding renders differently on different platforms". — [cycles_render_tests.py](https://raw.githubusercontent.com/blender/blender/main/tests/python/cycles_render_tests.py)
- Cycles block lists exist for all platforms and per device. Examples: `many_lights.blend` under "High noise variance between platforms", GPU entries under "Uninvestigated differences with GPU", OptiX entries under "Ray intersection precision issues". GPU renders are compared against CPU renders. — [cycles_render_tests.py](https://raw.githubusercontent.com/blender/blender/main/tests/python/cycles_render_tests.py)
- Eevee defaults: `set_fail_percent(0.08)` and `set_fail_threshold(4.0 / 255.0)`, with more than 20 per-directory and per-vendor overrides, for example `texture*` 0.46% at 6/255, `render_layer*` 0.5% at 8/255, `raycast*` on AMD 0.42% at 12/255. One comment: "References are supposed to be generated on OpenGL Nvidia." — [eevee_render_tests.py](https://raw.githubusercontent.com/blender/blender/main/tests/python/eevee_render_tests.py)
- Eevee block lists per backend and vendor (Metal, Vulkan, AMD, Intel, NVIDIA), with reasons such as mipmap filtering differences, line rasterisation differences and one test flagged as non-deterministic with unknown cause. The command adds `--gpu-backend <backend> --debug-gpu-backend-no-fallback`. — [eevee_render_tests.py](https://raw.githubusercontent.com/blender/blender/main/tests/python/eevee_render_tests.py)
- Blender's tracker records that Cycles "does not generate the exact same images when a scene is rendered twice" on an NVIDIA GPU, that CPU and GPU give different results, and that reference images were at first only valid for CPU. — [issue 101726](https://projects.blender.org/blender/blender/issues/101726), [issue 78432](https://projects.blender.org/blender/blender/issues/78432), [issue 82193](https://projects.blender.org/blender/blender/issues/82193) (search snippets)

Determinism measured in this session (Cycles, CPU, bpy 5.3.1, 160 by 120 pixels, 16 samples, sphere on a plane with one area light, adaptive sampling off)

- Same seed, rendered twice in fresh factory scenes: every pixel identical (maximum difference 0/255). — (measured here)
- Same seed, 1 thread against automatic thread count: every pixel identical. — (measured here)
- Seed 0 against seed 1, no denoising: mean difference 2.62/255, maximum 145/255, 33.9% of pixels differ by more than 1/255. — (measured here)
- With denoising on: two runs at the same seed identical. Seed 0 against seed 1: mean 0.49/255, maximum 40/255, 13.1% of pixels differ by more than 1/255. — (measured here)

Running Blender headless

- Blender's manual documents `-b` / `--background` (run without a UI), `--factory-startup` (skip the user's startup file) and `--python-exit-code` ("Set the exit-code in [0..255] to exit if a Python exception is raised (only for scripts executed from the command line), zero disables"). — [Blender manual, command line arguments](https://docs.blender.org/manual/en/4.3/advanced/command_line/arguments.html) (search snippet)
- `bpy` on PyPI is Blender as a Python module, published by the Blender Foundation. "Each Blender release supports one Python version." Wheels for Linux x86-64 (glibc 2.28 or later), Windows x86-64 and ARM64, macOS ARM64. System requirements are "the same as Blender's". Versions outside the LTS window are removed from PyPI but stay at download.blender.org/pypi/bpy/ for use with `--extra-index-url`. — [bpy on PyPI](https://pypi.org/project/bpy/)
- On this machine `import bpy` and Cycles CPU rendering work with no display and no `libEGL`. The existing `tests/smoke_test.py` ran 62 calls with 0 failures in 29 seconds, including two Cycles draft renders and two texture bakes. — (measured here)
- On this machine an Eevee render attempt printed "Unable to initialize a Vulkan 1.1 instance" and "Couldn't open libEGL.so.1", then the Python process was killed with exit status 134 (abort). No Python exception was raised, so `try/except` cannot catch it. — (measured here)
- In bpy 5.3.1 the Eevee engine identifier is `BLENDER_EEVEE`. The skills' own code selects `BLENDER_EEVEE_NEXT` when that name exists (Blender 4.2 to 4.5). — (measured here; local file `skills/blender-lighting-render/scripts/studio.py`, function `eevee()`)
- Blender added headless OpenGL rendering on Linux in 2022 through a surfaceless EGL fallback that needs the `EGL_MESA_platform_surfaceless` extension. It is Linux only. — [bf-blender-cvs commit 3195a381200, August 2022](https://lists.blender.org/pipermail/bf-blender-cvs/2022-August/176810.html) (search snippet)

pytest with Blender

- pytest-blender "executes your pytest testsuite with Blender in headless mode" using Blender's bundled Python. Options: `--blender-executable`, `--blender-template`, `--blender-addons-dirs`, `--blender-addons-cleaning`. Arguments after `--` go to Blender. Fixtures include `blender_executable`, `blender_version`, `blender_python_executable`. Its CI example downloads Blender with `blender-downloader` and caches it with `actions/cache`, but its matrix lists Blender 2.83, 2.93 and 3.1 with Python 3.9. — [pytest-blender README](https://raw.githubusercontent.com/mondeja/pytest-blender/master/README.md)
- blender-addon-tester runs pytest inside downloaded Blender versions: `BAT.test_blender_addon(addon_path=addon, blender_revision=blender_rev)`, with coverage. Its newest listed release (v0.10) adds Blender 3.4 and 3.5. — [blender-addon-tester README](https://raw.githubusercontent.com/nangtani/blender-addon-tester/master/README.md)

Image comparison methods

- Pixel difference with tolerance: Blender's own method, described above, needs both a per-pixel threshold and an allowed share of failing pixels, and still needs per-platform exceptions. — [eevee_render_tests.py](https://raw.githubusercontent.com/blender/blender/main/tests/python/eevee_render_tests.py)
- pytest-mpl (Matplotlib's image tests) subtracts the generated image from the baseline and fails if the RMS of the residual is "larger than a user-specified tolerance". It also has a hash mode and an HTML summary (`--mpl-generate-summary=html`). — [pytest-mpl README](https://raw.githubusercontent.com/matplotlib/pytest-mpl/main/README.rst)
- FLIP (NVIDIA) is a perceptual difference metric for rendered images with LDR and HDR versions: `pip install flip-evaluator`, `flip -r reference.png -t test.png`, Python 3.10 or newer, BSD 3-Clause. — [NVlabs/flip README](https://raw.githubusercontent.com/NVlabs/flip/main/README.md)
- Perceptual hashes (ImageHash: average, pHash, dHash, wavelet, colour, crop-resistant) are compared by Hamming distance. They survive rescaling and moderate JPEG compression, but "mirroring, rotating and cropping do change the hash", and "a transparent pixel contributes whatever colour is stored underneath it", which matters for renders on transparent backgrounds. — [ImageHash README](https://raw.githubusercontent.com/JohannesBuchner/imagehash/master/README.rst)
- BlenderGym scores edits with photometric loss and 1 minus CLIP similarity over at least three fixed camera views, and Chamfer distance for geometry, and notes these "can miss physical plausibility" and vary in scale between task types. — [BlenderGym full text](https://arxiv.org/html/2504.01786)

Property checks that already exist in this repository (local files)

- `mesh_check.check()` reports non-manifold edges, open edges, zero-area faces, inconsistent normals (`not e.is_contiguous`), doubles within `size * 1e-5`, non-uniform scale above 1% under a bevel, solidify or subdivision, negative scale, edges sharper than 60 degrees with no bevel, flat shading above 60 faces, missing materials, and triangle count against a budget. — (local file `skills/blender-modeling/scripts/mesh_check.py`)
- `uv_bake.stretch()` returns the ratio of the 98th or 2nd percentile texture density to the median, area-weighted, and flags values of 2 or more. — (local file `skills/blender-textures/scripts/uv_bake.py`)
- `motion.check_loop()` checks that each animation curve has the same value and speed at the loop join, with a tolerance of 2% of the curve's range. — (local file `skills/blender-character-animation/scripts/motion.py`)
- `review.measure()` computes share of pixels burnt out (limit 2%), share pure black (limit 5%), tonal range between the 2nd and 98th luminance percentiles (minimum 0.45), share very saturated (limit 25%), distance of the subject from the frame edge (minimum 2%), subject coverage (12% to 80%) and subject-to-background contrast (minimum 0.10). — (local file `skills/blender-art-director/scripts/review.py`)
- The new `tests/test_modeling.py` uses fault injection: each case builds one deliberately broken mesh and fails unless `mesh_check` names the fault. The new `tests/run.py` runs each test file in its own process, probes Eevee first, and keeps measured numbers against `tests/baseline.json` with a 10% drift flag and an `--accept` option. — (local files, untracked)

### Inferences
- Exact golden-image comparison is safe only for Cycles on CPU with a fixed seed, the same Blender version and the same machine type. Across Blender versions, CPU against GPU, or with Eevee, even Blender's own team needs tolerances and exception lists. Store references per Blender major version if at all, and treat a difference as "look at this", not as failure.
- Because seed changes alone move a third of pixels at low sample counts, every render used in a test must set `scene.cycles.seed` explicitly and must not use animated seed.
- Image statistics (percentiles, coverage, clipping) average over many pixels, so they are far less sensitive to noise than pixel comparison. They are the right default assertion for lighting and render tests. The same is true of silhouette masks from a flat emission override.
- Metric checks worth adding because no script covers them yet: skin weights sum to 1 per vertex and no vertex is unweighted; at most 4 influences per vertex for game export; mesh volume change at an extreme pose as a collapse detector; bone roll consistency; material node trees with no unconnected or missing image nodes; non-colour maps (normal, roughness) set to Non-Color; baked normal map mean near (0.5, 0.5, 1.0) (the smoke test already prints this); world-space dimensions in a plausible metre range; no object far from the origin; camera inside clip range of the subject. These are proposals, not sourced findings.
- Every Eevee test must run in a child process, because a missing graphics context kills the interpreter. `tests/run.py` already does this.
- pytest-blender and blender-addon-tester solve add-on installation into a downloaded Blender. This repository's scripts are plain modules that also run under `pip install bpy`, so neither tool is needed. Plain Python with one process per file is enough.

### Gaps
- Blender's developer handbook page on testing (developer.blender.org/docs/handbook/testing) could not be opened. The `make test` and `ctest` workflow and the test-data repository layout are therefore not cited here.
- Whether Eevee renders correctly under Mesa software drivers (llvmpipe for OpenGL, lavapipe for Vulkan) on Blender 4.2 to 5.3 was not verified. `tests/run.py` suggests pointing `VK_ICD_FILENAMES` at lavapipe, which is untested here because the machine lacks `libEGL`.
- No source was found on whether Open Image Denoise gives identical output on different CPU models. Same-machine output was identical here.
- SSIM could not be sourced (scikit-image.org blocked). From memory, UNVERIFIED: `skimage.metrics.structural_similarity` needs an explicit `data_range` for float images and uses a 7-pixel window by default.
- No measured data exists yet on how much the metric values in this repository move between Blender 4.2, 4.5 and 5.x. The baseline file will show it once CI runs the matrix.

## 5. Vision-language models as judges of renders

### Takeaway
A VLM is a useful but weak judge of 3D work: it agrees with people more often than chance and beats CLIP-style scores, mostly when asked to choose between two candidates, and it fails on counting, overlap, exact colour, subtle differences and anything that depends on position in the prompt. Use it only for what numbers cannot measure, in pairwise or binary form, with several views, both orders and repeated votes, and check it against a person.

### Cited Findings
- GPTEval3D compares two text-to-3D results with GPT-4V on five criteria: text-asset alignment, 3D plausibility, texture details, geometry details, texture-geometry coherency. Each asset is shown from 1, 4 or 9 viewpoints in a grid, with surface-normal renders in the same layout beside the colour renders. The prompt asks for a short explanation before the choice. Answers are ensembled over 4 to 5 perturbations (seed, layout, number of views, criteria grouping) because "a single response from GPT-4V might not capture its true prior knowledge". Results become Elo ratings. — [GPTEval3D full text](https://arxiv.org/html/2401.04092)
- Agreement with human experts (Kendall's tau, average over criteria): GPTEval3D 0.710, aesthetic score 0.671, CLIP score 0.568. Plausibility is the weakest for all (0.641, 0.410, 0.282). — [GPTEval3D full text](https://arxiv.org/html/2401.04092)
- GPTEval3D's stated limits and failure cases: hallucination, "bias toward certain image positions", possible adversarial patterns, quadratic cost of pairwise comparison. It "fails to detect the mismatch in the number of balloons", and attention to low-level noise made it overlook a major plausibility fault (multiple faces and an extra leg). — [GPTEval3D full text](https://arxiv.org/html/2401.04092)
- BlenderGym's verifier picks the better of two candidate renders against a goal. Over 7,950 human pairwise judgments, chance is 0.5, the best VLM verifier (Claude 3.5 Sonnet) reached 0.66 agreement and people agreed with each other at 0.79. Some models "consistently favor the second edit candidate". — [BlenderGym full text](https://arxiv.org/html/2504.01786)
- BlenderGym on scaling verification: repeating verification with reshuffled candidates improves selection, to the point that a small open model with scaled verification beat unscaled GPT-4o and Claude 3.5 Sonnet on blend-shape tasks. With little compute spend it on generation, with more spend a larger share on verification. — [BlenderGym full text](https://arxiv.org/html/2504.01786)
- BlenderGym generator failures: "The VLM sometimes struggles to detect visual differences between start and goal scenes", it often hallucinates differences, and "Even powerful closed-source VLMs fail to generate lighting settings with accurate colors." Human Blender users with an 8-minute limit were far better (blend-shape photometric loss 0.934e-3 against 9.140e-3 for the best VLM system). — [BlenderGym full text](https://arxiv.org/html/2504.01786)
- BlenderAlchemy pairs a vision-based edit generator with a "state evaluator" that chooses among candidates, and adds reference images made by an image generator. BlenderGym runs this design with depth 3 and breadth 4. — [BlenderAlchemy](https://arxiv.org/abs/2404.17672); [BlenderGym full text](https://arxiv.org/html/2504.01786)
- SceneCraft uses a vision-language model to "analyze rendered images and iteratively refine the scene". LL3M agents "automatically self-critique using code and visuals". — [SceneCraft](https://arxiv.org/abs/2403.01248); [LL3M](https://arxiv.org/abs/2508.08228)
- CADBench grades with GPT-4o on binary criteria (each 0 or 1), from four rendered views for visual criteria and from the script for script criteria. Agreement with people: Cohen's kappa 0.791, against 0.883 between two human raters. — [BlenderLLM and CADBench](https://arxiv.org/html/2412.14203)
- MLLM-as-a-Judge (ICML 2024): multimodal judges show "remarkable human-like discernment in Pair Comparison" but "significant divergence from human preferences in Scoring Evaluation and Batch Ranking", with "diverse biases, hallucinatory responses, and inconsistencies in judgment", even for GPT-4V. — [MLLM-as-a-Judge](https://arxiv.org/abs/2402.04788)
- "Vision language models are blind": on simple tasks such as whether two circles overlap or how many times lines cross, four leading VLMs averaged 58.07% (best 77.84%). They "consistently struggle with those tasks that require precise spatial information when geometric primitives overlap or are close". — [Vision language models are blind](https://arxiv.org/abs/2407.06581)
- Anthropic's general advice for model judges applies: one isolated judge per dimension, concrete rubric, an "Unknown" option, and calibration against human experts. `claude plugin eval` implements part of this: rubrics as "concrete PASS and FAIL conditions" and a 2-of-3 vote. — [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents); [Test plugins with evals](https://code.claude.com/docs/en/plugin-evals.md)
- Judge model strength matters: "A small judge model can mark a correct answer wrong because it's formatted differently from what the rubric describes." — [Test plugins with evals](https://code.claude.com/docs/en/plugin-evals.md)

### Inferences
How to structure render judging so that it is as reliable as these results allow:

- Ask for a choice between two images (new against previous accepted, or with-skill against without-skill), not a score out of ten. Run each pair in both orders and count it only if both orders agree. Otherwise record a tie.
- Where a single image must be judged, use binary criteria, one per call, phrased as visible facts: "the mug has a handle on one side", "the shadow falls to the right of the object", "there is a visible gap between lid and body".
- Show several views plus a clay or normal render. The repository's `review.sheet()` already produces picture, greyscale, silhouette, clay, thumbnail and three turns in one image, which matches GPTEval3D's multi-view plus normal-map input.
- Vote at least three times and treat disagreement as "needs a person".
- Never ask the VLM what a script can measure: counts of objects, intersections and overlaps, proportions, clipping, exact colours, loop closure. These are the areas where the cited studies show it failing.
- Keep a small human-labelled set (30 to 50 judgments) and track how often the judge agrees with it on the failing examples specifically, since BlenderGym found 0.66 against a human ceiling of 0.79.
- The judge should not see the agent's description of its own work, only the images and the brief.

### Gaps
- No study was found that measures VLM judges giving unearned praise to renders ("hallucinated praise") as a separate effect. The nearest evidence is hallucinated differences (BlenderGym), overlooked major faults (GPTEval3D) and skill-creator's warning not to trust what the transcript says was produced.
- "VLMs as verifiers" was not found as a distinct paper title. The verifier findings here are from BlenderGym and BlenderAlchemy.
- All cited agreement figures are for 2023 to 2025 models (GPT-4V, GPT-4o, Claude 3.5 Sonnet). No published figures were found for the models current in December 2026.
- No published rubric was found for judging rigs or animation with a VLM (for example from contact sheets). That would have to be validated locally.

## 6. Benchmarks for LLMs doing Blender and 3D tasks, and what to borrow

### Takeaway
The benchmarks agree on a few transferable ideas: define each task by a start scene and a goal produced by scripts, render fixed cameras, count "the script ran and produced an image" as the first metric, score binary criteria per dimension, and include prompts taken from real users alongside synthetic ones.

### Cited Findings
- BlenderGym (CVPR 2025): 245 hand-made start-goal scene pairs in five categories: procedural geometry 50, lighting adjustment 40, procedural material 40, blend shape 75, object placement 40. Each instance has a base Blender file, a pair of Python scripts that generate start and goal, rendered images of both and "a language description of the differences between the two scenes". At least three fixed cameras, two given to the model, all used for scoring. Metrics: photometric loss, 1 minus CLIP score, Chamfer distance (geometry, placement and blend shape only). — [BlenderGym abstract](https://arxiv.org/abs/2504.01786); [BlenderGym full text](https://arxiv.org/html/2504.01786)
- BlenderGym human baseline: ten ordinary Blender users, about 20% of instances, 8 minutes each. Conclusion: "graphics editing remains an unsolved challenge for VLMs". Open models other than one failed to produce runnable scripts for more than 75% of geometry instances. — [BlenderGym full text](https://arxiv.org/html/2504.01786)
- CADBench (with BlenderLLM): 700 instructions, 500 synthetic (CADBench-Sim) and 200 real forum questions (CADBench-Wild). Dimensions: object attributes (shape, colour, size, proportion, texture), spatial understanding and structure (space, contact), instruction understanding and execution, and syntax error rate, defined as the share of scripts that fail to produce an image. Scores: BlenderLLM 0.748 on Sim with 3.4% syntax errors, GPT-4o 0.565 with 21.4%, Claude 3.5 Sonnet 0.593 with 15.6%. Every model scored lower on Wild than Sim. — [BlenderLLM and CADBench](https://arxiv.org/html/2412.14203)
- GPTEval3D: pairwise comparisons on five criteria turned into Elo ratings. — [GPTEval3D full text](https://arxiv.org/html/2401.04092)
- SceneCraft: text to Blender scripts through a scene graph and numeric layout constraints, refined from renders, evaluated on "adherence to constraints" and human assessment. — [SceneCraft](https://arxiv.org/abs/2403.01248)
- 3D-GPT: three agents (task dispatch, conceptualization, modeling) that turn text into parameters for procedural generation in Blender. — [3D-GPT](https://arxiv.org/abs/2310.12945)
- LL3M: a multi-agent system that writes Blender Python, uses a retrieval base built from the Blender API documentation (BlenderRAG), and self-critiques "using code and visuals". — [LL3M](https://arxiv.org/abs/2508.08228)
- Text2CAD (NeurIPS 2024): about 170K models and 660K text prompts at beginner to expert levels, evaluated on visual quality, parametric precision and geometric accuracy. — [Text2CAD](https://arxiv.org/abs/2409.17106)
- SkillsBench, the only benchmark found that tests skills as such, grades with deterministic pytest verifiers, not model judges, over three trials per cell. — [SkillsBench full text](https://arxiv.org/html/2602.12670)

### Inferences
Designs to borrow for a small in-repo suite:

- First grader for every agent case: the script ran, and a render file exists and is not blank (CADBench's syntax error rate). Report it separately from quality.
- BlenderGym's five categories map onto five of the seven skills: procedural geometry to blender-modeling, procedural material to blender-textures, lighting adjustment to blender-lighting-render, blend shape to blender-character-modeling, object placement to blender-art-director (camera and composition). An "edit this start scene to match this description" case per skill gives a measurable target, because the goal scene exists.
- Where a goal scene exists, score with geometry and image-statistic distances on fixed cameras. Where the task is open ("make a mug"), score with binary criteria per dimension as CADBench does: attributes, spatial relations, instruction followed.
- Write half of the prompts the way real users ask (short, vague, with complaints such as "it looks plastic"), since every model scored lower on real forum prompts than synthetic ones.
- Record a human time limit and result for a few cases, as BlenderGym did, so scores have a reference point.
- Keep the suite small: 3 to 5 cases per skill. BlenderGym's 245 tasks are for comparing models. A skill needs only enough cases to show a with-skill against without-skill difference.

### Gaps
- No benchmark named "3D-Bench" for LLM-driven Blender work could be identified. It may refer to a different title.
- No benchmark was found that covers rigging, skin weights or character animation by LLM-written Blender code. Cases for blender-character-animation must be designed from scratch.
- No benchmark was found for cel shading or non-photorealistic output.
- BlenderGym's and CADBench's licences and whether their task files can be reused directly were not checked.

## 7. Continuous integration on GitHub Actions

### Takeaway
A CPU-only matrix over `bpy` wheels is practical: Blender 4.2 to 5.0 wheels need Python 3.11 and 5.1 to 5.3 need Python 3.13, the wheels are 350 to 430 MB, and the current smoke test takes about half a minute on four cores. Run deterministic layers on every push, upload renders and scorecards as artefacts for a person to look at, and run billed agent evals on a schedule with pinned models and a cost ceiling.

### Cited Findings
- Python version required by each `bpy` release on PyPI (from the package index metadata, read 2026-12-25):

  | bpy release | Latest patch on PyPI (upload date) | Requires Python | Wheel tag | Largest wheel |
  |---|---|---|---|---|
  | 4.2 LTS | 4.2.23 (2026-07-21) | ==3.11.* | cp311 | 350 MB |
  | 4.3 | 4.3.0 (2024-11-21) | ==3.11.* | cp311 | 377 MB |
  | 4.4 | 4.4.0 (2025-03-18) | ==3.11.* | cp311 | 368 MB |
  | 4.5 LTS | 4.5.18 (2026-12-15) | ==3.11.* | cp311 | 372 MB |
  | 5.0 | 5.0.1 (2025-12-16) | ==3.11.* | cp311 | 374 MB |
  | 5.1 | 5.1.2 (2026-05-19) | ==3.13.* | cp313 | 390 MB |
  | 5.2 | 5.2.6 (2026-12-15) | ==3.13.* | cp313 | 402 MB |
  | 5.3 | 5.3.1 (2026-12-08) | ==3.13.* | cp313 | 427 MB |

  — [PyPI JSON metadata for bpy](https://pypi.org/pypi/bpy/json)
- Platforms: Linux wheels are `manylinux_2_28_x86_64` only (no Linux ARM wheel). Windows has amd64 and, from 4.4, arm64. macOS x86-64 wheels stop after 4.5; 5.x is macOS ARM64 only, and 5.3 needs macOS 13. — [PyPI JSON metadata for bpy](https://pypi.org/pypi/bpy/json)
- "Each Blender release supports one Python version." Versions outside the LTS window are removed from PyPI and remain at download.blender.org/pypi/bpy/. — [bpy on PyPI](https://pypi.org/project/bpy/)
- Installed size of bpy 5.3.1 on this machine: 919 MB. — (measured here)
- Runtime: `python tests/smoke_test.py` took 29 seconds on 4 cores with no GPU (62 calls, 2 Cycles draft renders, 2 bakes). A 160 by 120 Cycles render at 16 samples took about 0.3 seconds. — (measured here)
- GitHub-hosted `ubuntu-latest` runners for public repositories have 4 vCPU, 16 GB RAM and 14 GB SSD and are free. Private repositories get 2 vCPU and 8 GB. Standard runners have no GPU. The `ubuntu-latest` label was scheduled to move to Ubuntu 26.04 in October to November 2026. — [GitHub-hosted runners reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners) (search snippet); [GitHub changelog 2026-09-17](https://github.blog/changelog/2026-09-17-ubuntu-26-generally-available-and-latest-migration) (search snippet)
- `--python-exit-code` makes Blender return a non-zero exit status when a script raises, which is what lets CI fail when running through the Blender program instead of the module. — [Blender manual, command line arguments](https://docs.blender.org/manual/en/4.3/advanced/command_line/arguments.html) (search snippet)
- For agent evals in CI the runner needs Claude Code, credentials such as `ANTHROPIC_API_KEY`, `--trust-plugin`, pinned `--model` and `--judge-model`, `--no-publish`, a `--max-cost-usd` ceiling, and on Linux `bubblewrap` and `socat` if Bash is granted. `report.html` is "a single self-contained file that makes no external requests, so you can attach it to a CI job". — [Test plugins with evals](https://code.claude.com/docs/en/plugin-evals.md)
- Call volume: "roughly cases × runs agent runs with the plugin and the same number again for the no-plugin baseline, plus three short judge calls per `llm` or `baseline` grader per run". The docs' own example shows one case, six runs, 74 seconds, $0.41. — [Test plugins with evals](https://code.claude.com/docs/en/plugin-evals.md)
- The README of this repository claims the smoke test "passes on Blender 4.5 LTS and 5.3; 4.2 and later should work". — (local file `README.md`)

### Inferences
- Minimal matrix that checks the README's claim: bpy 4.2.23 and 4.5.18 on Python 3.11, bpy 5.2.6 and 5.3.1 on Python 3.13, all on `ubuntu-latest`. Pin exact versions and bump them by pull request so a new Blender patch release cannot break CI unseen. Adding 5.0.1 (Python 3.11) covers the first release after the slotted-actions change that the animation skill hides, if a fifth job is acceptable.
- Cache pip downloads with `actions/setup-python`'s `cache: pip`, keyed on a requirements file per matrix entry. Four wheels of about 400 MB each are well inside the usual cache allowance, but this was not measured.
- Expected time per job: under 2 minutes for install with a warm cache plus under 2 minutes for tests at today's size. A 10-minute job timeout is generous.
- Renders in tests should stay at or below about 256 pixels and 16 to 32 samples, so that the whole deterministic suite stays under about 5 minutes on 4 cores.
- Eevee should be a separate job marked allowed-to-fail until software rendering is proven. System packages are needed for a graphics context (this machine lacked `libEGL.so.1`).
- Upload `tests/out/` (scorecard, review sheets, renders, baked maps) with `if: always()` so that pictures can be inspected when a test fails, and also when it passes.
- Agent evals: run weekly and on demand, not on every push. With 21 cases, 3 runs and 2 arms that is 126 agent runs plus judge calls. Scaling the docs' example ($0.41 for 6 short runs) gives a floor of roughly $9, and Blender cases are much longer, so set `--max-cost-usd` and start with `--runs 1 --ablation none` while writing graders.
- A sketch of the deterministic workflow, not run:

  ```yaml
  name: tests
  on: [push, pull_request]
  jobs:
    blender:
      runs-on: ubuntu-latest
      timeout-minutes: 15
      strategy:
        fail-fast: false
        matrix:
          include:
            - {bpy: "4.2.23", python: "3.11"}
            - {bpy: "4.5.18", python: "3.11"}
            - {bpy: "5.2.6",  python: "3.13"}
            - {bpy: "5.3.1",  python: "3.13"}
      steps:
        - uses: actions/checkout@v4
        - uses: actions/setup-python@v5
          with: {python-version: "${{ matrix.python }}", cache: pip}
        - run: pip install "bpy==${{ matrix.bpy }}" pillow numpy
        - run: python tests/run.py
          env: {SKILLS_TEST_EEVEE: "0"}
        - uses: actions/upload-artifact@v4
          if: always()
          with: {name: "out-bpy-${{ matrix.bpy }}", path: tests/out/}
  ```

### Gaps
- docs.github.com could not be opened. Runner sizes are from a search summary, and action version numbers (`checkout@v4`, `setup-python@v5`, `upload-artifact@v4`) and artefact retention periods are from memory (UNVERIFIED).
- The list of system libraries that `import bpy` needs on a clean Ubuntu runner was not verified. From experience, UNVERIFIED: `libxi6`, `libxxf86vm1`, `libxfixes3`, `libxrender1`, `libxkbcommon0`, `libsm6`, `libgl1`, and `libegl1` for Eevee. The first CI run will show what is missing.
- Whether Blender 5.2 is the current LTS was not confirmed. Its monthly patch releases through December 2026 suggest it.
- Whether the skills' scripts pass on 4.2 is unknown until the matrix runs. Only 5.3.1 was run here.
- No real cost figure exists for a Blender agent eval case. It needs one trial run.

## Recommended design

A specific, minimal proposal for `/home/user/blender-art-skills/`. It keeps what exists (`tools/package.py`, `tests/smoke_test.py`, and the new `tests/harness.py`, `tests/run.py`, `tests/test_modeling.py`) and adds only files. Each element names the source it rests on.

### A. Test layers

| Layer | What it checks | Where | Runs | Needs | Source |
|---|---|---|---|---|---|
| 0. Static lint | Frontmatter: `name` equals folder, at most 64 characters, lowercase and hyphens; description at most 1,024 characters and states what and when. SKILL.md body under 500 lines. Every referenced file exists and is one level deep. Reference files over 100 lines start with a contents list. Copies of shared scripts are byte-identical. Lessons file obeys its caps and every lesson names a test that exists. | `tests/test_static.py` (extends the checks in `tools/package.py`) | every push, seconds | Python only | [Best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices); [specification](https://raw.githubusercontent.com/agentskills/agentskills/main/docs/specification.mdx) |
| 1. Unit and metric tests | Each builder and tool does what its docstring says, asserted on properties (counts, manifoldness, stretch ratio, weight sums, curve values, image percentiles), never on exact pixels. Each checker catches each fault it claims to catch (fault injection). | `tests/test_<skill>.py`, one file per skill, using `@case`, `expect`, `near`, `between`, `metric` | every push, Blender matrix | bpy, CPU | "Prefer deterministic graders", grade outcomes ([Anthropic evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)); Blender needs per-platform pixel tolerances ([eevee_render_tests.py](https://raw.githubusercontent.com/blender/blender/main/tests/python/eevee_render_tests.py)) |
| 2. Pitfall regression cases | One case per accepted lesson. The case reproduces the mistake and asserts that the skill's script prevents it or its checker reports it. Expected pass rate: 100%. | same files, case name starts with the lesson id, for example `@case('MOD-007 bevel after boolean keeps the cut soft')` | every push | bpy, CPU | Regression evals "nearly 100% pass rate", fail-to-pass tests, tasks "drawn from real failures" ([Anthropic evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)) |
| 3. Render scorecard | A few canonical renders per skill, fixed seed, at most 256 pixels and 32 samples. Records `review.measure()` numbers with `metric()`. `tests/run.py` compares to `tests/baseline.json` and flags drift over 10%. Pictures are uploaded for a person. No pixel-exact comparison. | `tests/test_<skill>.py` cases marked `slow=True` | every push (Cycles), optional job (Eevee) | bpy; Eevee needs a graphics context | Fixed seed gives identical pixels, a different seed moves 34% of pixels (measured here); `BLENDER_TEST_UPDATE` pattern for accepting new references ([render_report.py](https://raw.githubusercontent.com/blender/blender/main/tests/python/modules/render_report.py)); human review layer ([Anthropic evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)) |
| 4. Trigger evals | 20 queries per skill, about half near-misses that belong to a sibling skill (for example a character request sent to blender-modeling). 3 runs each, pass at trigger rate above or below 0.5, 60/40 split. | `evals/triggers/<skill>.json` | before a release and after any description change | Claude Code, billed | [Optimizing descriptions](https://raw.githubusercontent.com/agentskills/agentskills/main/docs/skill-creation/optimizing-descriptions.mdx) |
| 5. Agent evals, with and without the skill | 3 cases per skill to start (two typical, one edge), 3 runs per arm. Graded by file checks, checker output and a small number of image judgments. The number that matters is the delta. | `evals/<skill>/<case>/` | weekly, on demand, and before a release | Claude Code, billed, pinned models | Baseline comparison ([best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)); [plugin evals](https://code.claude.com/docs/en/plugin-evals.md); 3 trials ([SkillsBench](https://arxiv.org/html/2602.12670)) |

Notes on the layers:

- Layers 0 to 3 are free and deterministic and gate every change. Layers 4 and 5 cost model calls and report a trend. Keep them out of the push path, as the plugin-eval docs advise for judge-graded suites.
- Keep `tests/smoke_test.py` as it is. It is the fast "nothing is broken" check and already runs in 29 seconds.
- Run layers 1 to 3 on the matrix in section 7 so that a lesson can record which Blender versions it applies to.
- Test with at least a small and a large model in layer 5 before a release, since Anthropic's checklist asks for Haiku, Sonnet and Opus and a skill can help one and over-explain to another.

### B. Format of a per-skill agent eval case

Use the layout `claude plugin eval` reads. It is plain files, the newest skill-creator writes the same layout, and it works without the CLI because any agent can read it. To use the CLI, add `.claude-plugin/plugin.json` at the repository root (inference from the docs, untried) and add `evals/results/` to `.gitignore`.

```text
evals/
├── blender-modeling/                 # a grouping folder, not a case
│   ├── mug-from-brief/               # case name: lowercase, hyphens, says what is tested
│   │   ├── prompt.md
│   │   ├── case.yaml
│   │   └── graders/
│   │       ├── 01-render-exists.md
│   │       ├── 02-mesh-report-clean.md
│   │       ├── 03-ran-mesh-check.md
│   │       ├── 04-skill-fired.md
│   │       └── 05-looks-like-brief.md
│   └── fix-faceted-vase/ ...
├── blender-textures/ ...
└── triggers/blender-modeling.json    # [{"query": "...", "should_trigger": true}, ...]
```

`prompt.md` (phrased as a user would, never naming the skill; limits raised because Blender work is slow):

```markdown
---
tags: [blender-modeling, train]
max_turns: 40
timeout_seconds: 1500
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Model a ceramic coffee mug with a handle in Blender, about 9 cm tall. Save the scene as mug.blend,
render it to render.png at 800 by 600, and save the printed output of your mesh check to mesh_report.txt.
```

`case.yaml`:

```yaml
schema_version: "1.1"
name: mug-from-brief
expected_outcome: |
  mug.blend holds a closed, bevelled mug with wall thickness and a separate handle, in metres.
  render.png shows the whole mug. mesh_report.txt reports no open or non-manifold edges on the body.
```

Graders, one fact per file:

```markdown
---
type: file_exists
path: render.png
---
```

```markdown
---
type: regex
target: { source: file, path: mesh_report.txt }
pattern: '\b(\d+) of \1 meshes are clean'
---
```

The pattern passes only when every mesh is clean ("6 of 6"), not on "0 of 6". It depends on the line `mesh_check.check()` prints today, so the layer 0 lint should fail if that wording changes.

Run command, since Write, Edit and Bash need an operator grant: `claude plugin eval . --allow-tools Write Edit Bash --threshold 0.8 --model <pinned> --judge-model <pinned> --no-publish --max-cost-usd <ceiling>`.

```markdown
---
type: tool_used
tool: Bash
input_match: 'mesh_check'
---
```

```markdown
---
type: tool_used
tool: Skill
input_match: '"skill"\s*:\s*"(?:[\w-]+:)?blender-modeling"'
---
```

```markdown
---
type: llm
focus: { source: file, path: render.png }
---

PASS if the picture shows one mug with one handle, fully inside the frame, with a visible rim thickness.
FAIL if there is no handle, more than one mug, the mug is cut off by the frame, or the picture is blank or a single flat colour.
```

Rules for cases, with sources:

- At most one or two `llm` graders per case, each a single visible fact with PASS and FAIL conditions. Everything countable goes through a file and a `regex` grader, because there are no custom-code graders and judges vary more on long input. — [plugin evals](https://code.claude.com/docs/en/plugin-evals.md)
- Do not ask the judge about counts beyond one or two, overlaps, exact colour or proportion. — [GPTEval3D](https://arxiv.org/html/2401.04092); [Vision language models are blind](https://arxiv.org/abs/2407.06581)
- Add a verifier outside the run: `tests/verify_eval.py <workspace>` opens the saved `.blend` headless and runs the repository's own `mesh_check`, `uv_bake.stretch`, `motion.check_loop` and `review.measure` on it, so the result does not depend on what the agent wrote in its report. Run it on directories kept with `--keep-temp`. — the outcome is the environment's final state, not the agent's claim ([Anthropic evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)); "don't rely solely on what the transcript says" (skill-creator grader, local file)
- Tag each case `train` or `heldout` (about 60/40) and never change. Edit skills using only `train` failures. Report `heldout` separately. — [Writing tools for agents](https://www.anthropic.com/engineering/writing-tools-for-agents); [Optimizing descriptions](https://raw.githubusercontent.com/agentskills/agentskills/main/docs/skill-creation/optimizing-descriptions.mdx)
- Write half the prompts in real-user style, including complaints ("my render looks plastic, fix it" with a start scene supplied through `context.scaffold_script`). — [CADBench](https://arxiv.org/html/2412.14203); [BlenderGym](https://arxiv.org/html/2504.01786)
- For comparing two versions of a skill, add a blind pairwise step on the review sheets, in both orders, three votes. — [MLLM-as-a-Judge](https://arxiv.org/abs/2402.04788); [BlenderGym](https://arxiv.org/html/2504.01786); skill-creator comparator (local file)
- Read the transcripts of failures and of a sample of passes before trusting a score. Delete or replace a grader that passes in both arms. — [Anthropic evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents); [Evaluating skill output quality](https://raw.githubusercontent.com/agentskills/agentskills/main/docs/skill-creation/evaluating-skills.mdx)

### C. Format of a per-skill lessons file

Location: `skills/<skill>/references/lessons.md`, one level below SKILL.md and read on demand. SKILL.md gets one line under its "Check" heading: "If a check fails or the render looks wrong in a way this page does not explain, read `references/lessons.md`." Candidates that are not yet proven live outside the skills, in `lessons/inbox/<skill>.md`, so they are never packaged or loaded.

```markdown
# Lessons: blender-modeling

Faults seen in real runs that the scripts do not yet prevent. Find your symptom, apply the fix.
Entries are added one at a time and removed when a script or checker makes them unnecessary.

## MOD-007 Boolean cut has a razor edge
- Symptom: the cut edge renders as a hard black line; mesh_check says "razor-sharp edges and no bevel".
- Cause: the bevel modifier sits above the boolean, so it never sees the new edges.
- Fix: order the stack mirror, solidify, boolean, bevel, subdivision. Call `b.cut(a, cutter)` before `b.bevel(a)`.
- Test: tests/test_modeling.py :: MOD-007
- Evidence: 2026-12-20, eval blender-modeling/crate-with-slot, 2 of 3 runs, Blender 5.3.1
- Applies to: Blender 4.2 and later
- Count: 3 (helped 2, misled 0)
```

Field rules:

| Field | Rule | Source |
|---|---|---|
| Identifier | Skill prefix and number, never reused. The matching test case name starts with it. | ACE bullet identifiers ([ACE](https://arxiv.org/html/2510.04618)) |
| Symptom | What is seen in the render or printed by a checker, in the checker's own words, so it can be found by search. | "Make validation scripts verbose with specific error messages" ([best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)) |
| Cause and Fix | One line each, naming the exact function, property or value. Explain why, no ALWAYS or NEVER. | Brevity bias ([ACE](https://arxiv.org/html/2510.04618)); "explain the why" ([skill-creator](https://raw.githubusercontent.com/anthropics/skills/main/skills/skill-creator/SKILL.md)) |
| Test | Required. Must name an existing case that failed before the fix. The lint rejects an entry without one. | Fail-to-pass tests ([Anthropic evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)); self-written context scored below baseline ([SkillsBench](https://arxiv.org/html/2602.12670)) |
| Evidence | Required. Date, where it was seen (eval case and run, or a user report), how often, Blender version. | ACE degrades without reliable feedback ([ACE](https://arxiv.org/html/2510.04618)) |
| Applies to | Blender version range. Removed when the range falls out of the test matrix. | "Avoid time-sensitive information" ([best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)) |
| Count | Starts at 2. Plus 1 when a run cites the lesson and passes, minus 1 when a run that followed it fails for that reason. Removed at 0. | ExpeL importance count ([ExpeL](https://arxiv.org/html/2308.10144)); ACE helpful and harmful counters |

### D. The loop: failure to lesson to test

1. Observe. A failure appears in one of four places: a layer 1 to 3 test, an agent eval run, a person reviewing uploaded pictures, or an agent using the skill that finds a fault the checks did not explain. Source: error analysis on real outputs first ([AI Evals FAQ](https://hamel.dev/blog/posts/evals-faq/), search snippet); read transcripts ([Anthropic evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)).
2. Record a candidate. Append one entry to `lessons/inbox/<skill>.md` with symptom, suspected cause and evidence. Nothing in the skill changes yet. Source: Reflexion-style reflection is kept, but as a candidate only ([Reflexion](https://arxiv.org/abs/2303.11366); [ACE](https://arxiv.org/html/2510.04618) on Reflector quality).
3. Reproduce. Write a case in `tests/test_<skill>.py` that builds the faulty situation and fails. If it cannot be reproduced, the candidate stays in the inbox and is deleted after 60 days. Source: "0% pass" usually means a broken task, so prove the task ([Anthropic evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)).
4. Fix at the strongest level that works, in this order:
   1. Change a script so the mistake cannot be made (a safer default, an automatic step).
   2. Change a checker so the mistake is reported with the fix in the message.
   3. Add or sharpen one line in SKILL.md, if the fault is one of judgment that applies to most uses.
   4. Add a lessons entry, if it is real but rare.
   Source: "Prefer scripts for deterministic operations", "Solve, don't defer" ([best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)); executable skill libraries ([Voyager](https://arxiv.org/abs/2305.16291); [SceneCraft](https://arxiv.org/abs/2403.01248)); bundle repeated work into `scripts/` ([skill-creator](https://raw.githubusercontent.com/anthropics/skills/main/skills/skill-creator/SKILL.md)).
5. Verify. The new case passes, every older case still passes, and the scorecard shows no metric worse than baseline. For fixes at levels 3 and 4, run the affected agent eval cases with the old skill snapshot against the new one and keep the change only if the held-out delta is not negative. Source: `old_skill` snapshot comparison ([Evaluating skill output quality](https://raw.githubusercontent.com/agentskills/agentskills/main/docs/skill-creation/evaluating-skills.mdx)); held-out sets ([Writing tools for agents](https://www.anthropic.com/engineering/writing-tools-for-agents)).
6. Promote and drain. If the fix landed in a script or checker (levels 1 and 2), there is no lessons entry at all: the regression case is the memory. If a lessons entry exists and a later change makes it automatic, delete the entry and keep the test. Add one line to `CHANGELOG.md` with the identifier. Source: capability evals graduate to regression suites ([Anthropic evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)).
7. Update counts. After each agent eval run, raise or lower `Count` for lessons the transcript shows were read. This is the only edit made to existing entries besides deletion. Source: ACE counters updated in place, merged by deterministic logic ([ACE](https://arxiv.org/html/2510.04618)).

### E. Guard rails against bloat and decay

| Guard rail | Limit or rule | Enforced by | Source |
|---|---|---|---|
| Size of `lessons.md` | At most 25 entries and 150 lines per skill. To add one at the cap, promote or delete one first. | `tests/test_static.py` | 200-line targets for CLAUDE.md and MEMORY.md ([memory docs](https://code.claude.com/docs/en/memory.md)); compact skills beat comprehensive ones ([SkillsBench](https://arxiv.org/html/2602.12670)) |
| Size of SKILL.md | Body at most 150 lines for these skills (they are 57 to 82 today), hard limit 500. Most important rules first. | lint | 500-line rule ([best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)); first 5,000 tokens kept after compaction ([skills docs](https://code.claude.com/docs/en/skills.md)) |
| No whole-file rewrites | Lessons change by adding, editing or deleting single entries. A diff that touches more than 3 entries fails review. | review rule, optional lint on the diff | Context collapse ([ACE](https://arxiv.org/html/2510.04618)) |
| Evidence gate | No entry without a named, existing test and an evidence line. | lint | [ACE](https://arxiv.org/html/2510.04618); [SkillsBench](https://arxiv.org/html/2602.12670) |
| Contradictions | Two entries must not share a symptom line, and a fix must not name a function that no longer exists in `scripts/`. | lint | "Claude may pick one arbitrarily" ([memory docs](https://code.claude.com/docs/en/memory.md)) |
| Decay | Delete at count 0. Delete when "Applies to" leaves the matrix. Review any entry not cited in the last 20 eval runs. | counts, lint on version range | [ExpeL](https://arxiv.org/html/2308.10144); periodic review ([memory docs](https://code.claude.com/docs/en/memory.md)) |
| The skill must still earn its place | At each release run layer 5 with and without each skill. Investigate any skill whose held-out delta is zero or negative, and try removing text before adding more. | release checklist | "the skill isn't broken; it's just no longer necessary" ([skill-creator announcement](https://claude.com/blog/improving-skill-creator-test-measure-and-refine-agent-skills)); 13 of 87 tasks worse with skills ([SkillsBench](https://arxiv.org/html/2602.12670)); "If pass rates plateau, try removing rules" ([Evaluating skill output quality](https://raw.githubusercontent.com/agentskills/agentskills/main/docs/skill-creation/evaluating-skills.mdx)) |
| No fitting to the evals | Held-out cases are never used to choose edits. Add two new held-out cases per skill each quarter and move saturated ones to the regression suite. | case tags, release checklist | [Writing tools for agents](https://www.anthropic.com/engineering/writing-tools-for-agents); eval saturation ([Anthropic evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)) |
| Stop when it stops helping | If two rounds of lessons in a row do not raise the held-out score, stop adding text to that skill and look at scripts or cases instead. | release checklist | BlenderLLM iteration 4 fell below iteration 3 ([CADBench](https://arxiv.org/html/2412.14203)) |
| Cost of always-on text | Lessons stay in `references/`, never in SKILL.md or a project memory file. | layout | Context files add over 20% cost without a general gain ([Evaluating AGENTS.md](https://arxiv.org/abs/2602.11988)) |

### F. Order of work

1. Layer 0 lint and the CI matrix for the existing smoke test. Cheapest, and it tests the README's "4.2 and later should work" claim.
2. Layer 1 and 2 files for each skill, starting with fault-injection cases for the four checkers that already exist (`mesh_check`, `uv_bake.stretch`, `motion.check_loop`, `review.measure`).
3. Empty `references/lessons.md` and `lessons/inbox/` per skill with the lint, so the loop exists before the first lesson.
4. Three agent eval cases for one skill (blender-modeling is the simplest to grade), run once without the skill first to find real gaps, as Anthropic's evaluation-first order requires.
5. Trigger evals for all seven skills together, since the skills' descriptions overlap by design (modeling against character modeling, lighting against cel shading).

### G. Open points to settle by trying

- Whether `claude plugin eval .` accepts this repository once a root manifest is added, and whether `bpy` is importable inside its Bash sandbox.
- Real cost and duration of one Blender agent eval case.
- Whether Eevee can run on a hosted runner with software drivers. Until then, Eevee paths are tested only on machines with a graphics context.
- How far the scorecard numbers move between Blender 4.2, 4.5, 5.2 and 5.3. That decides whether `tests/baseline.json` needs one baseline per version.
