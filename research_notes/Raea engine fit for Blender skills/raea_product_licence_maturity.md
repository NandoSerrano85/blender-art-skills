# raea ("Render Anything Engine (for Anyone)"): product, licence, releases and maturity

Research date: 28 December 2026. All facts below are about the project at github.com/shinyobjectz/raea (website raea.io), not about other things named "raea".

**Which sources could be reached from this sandbox**

- Reached: `raw.githubusercontent.com/shinyobjectz/raea/main/...` (README, LICENSE, NOTICE, Cargo.toml, docs, skills, release scripts), the public `github.com/shinyobjectz/raea` HTML pages (repository home, releases pages 1 to 5, issues list, the owner's profile), `raw.githubusercontent.com/shinyobjectz/raea-films`, the npm, crates.io and PyPI registries, and general web search.
- Not reached (blocked by the session's network settings): raea.io (so its home page, /why/, /made/, /learn/, /pricing/ and /privacy/ pages were not read), media.raea.io, fsl.software, alphasignal.ai, scriptbyai.com, revid.ai, skillsmp.com, hn.algolia.com, formulae.brew.sh. The GitHub API and `gh` were refused for this repository, and attaching the repository to the session was denied, so star counts and issue lists come from the rendered HTML pages, and the contributor graph did not load.
- GitHub release pages loaded without most release bodies ("Built by .github/workflows/release.yml; notes follow." and nothing after it), so release notes are known only for 0.1.2, 0.1.3, 0.1.4, 0.1.8 (from the releases pages) and 0.1.9, 0.1.10, 0.1.11 (from `docs/manual/whats-new/` in the repository).

## 1. Where does it live, who is behind it, and when did it first appear?

### Takeaway
raea lives at github.com/shinyobjectz/raea and raea.io. It is the work of one named copyright holder, Shane Murphy (GitHub user "shinyobjectz", company field "raea.io"), and its first numbered release, 0.1.0, is dated 9 November 2026. It is not on npm, crates.io or PyPI; it is installed by a shell script from raea.io or from GitHub release archives.

### Cited Findings
- The repository is `shinyobjectz/raea`; its README links raea.io, raea.io/made/ ("Made in raea"), raea.io/why/ ("Why raea"), raea.io/learn/ ("Docs") and the GitHub releases page — [README](https://raw.githubusercontent.com/shinyobjectz/raea/main/README.md)
- The repository's About text: "Render Anything Engine: tell your AI what to make. Videos, motion graphics, 3D and games as React and TypeScript, rendered on your own GPU. Rust + Bevy, macOS, Linux and Windows." Topics include 3d, agent-skills, ai-agents, ai-video, bevy, claude-code, game-engine, motion-graphics, react, rust, typescript, video-rendering, wgpu — [GitHub repository page](https://github.com/shinyobjectz/raea)
- The licence notice reads "Copyright 2026 Shane Murphy" — [LICENSE](https://raw.githubusercontent.com/shinyobjectz/raea/main/LICENSE); the README says "copyright Shane Murphy" — [README](https://raw.githubusercontent.com/shinyobjectz/raea/main/README.md)
- "shinyobjectz" is a personal GitHub account, not an organisation: display name "shane shinyobjectz", company "raea.io", website shinyobjectz.com, X handle @shinyobjectz_, 104 followers, 23 repositories. Pinned repositories: raea (6.9k stars), raea-skills (archived, 51 stars), montology (62 stars) — [GitHub profile](https://github.com/shinyobjectz)
- The Claude plugin marketplace file names the owner as "raea" with URL https://raea.io — [.claude-plugin/marketplace.json](https://raw.githubusercontent.com/shinyobjectz/raea/main/.claude-plugin/marketplace.json)
- The earliest items on the releases list are two pre-releases dated 7 November ("raea web modules (ad67361)" and "models-1"), then raea 0.1.0 on 9 November — [Releases, page 5](https://github.com/shinyobjectz/raea/releases?page=5). The year is 2026: the repository's own release notes date 0.1.9 as "2026-11-22" — [whats-new/0.1.9.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/manual/whats-new/0.1.9.md)
- Before 0.1.0 there were canary builds: the release recipes mention "0.1.0-canary.2 and canary.3" and say "canary.1 and canary.2 got theirs by hand on 11-06" — [tools/release/README.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/tools/release/README.md)
- Registry checks on 28 December 2026: `https://registry.npmjs.org/raea` returned 404, `https://registry.npmjs.org/@raea%2fweb` returned 404, crates.io answered "crate `raea` does not exist", and `https://pypi.org/pypi/raea/json` returned 404 — [npm](https://registry.npmjs.org/raea), [crates.io](https://crates.io/api/v1/crates/raea), [PyPI](https://pypi.org/pypi/raea/json)
- The TypeScript SDK's package.json is named `raea`, version 0.3.0, licence FSL-1.1-ALv2, and marked `"private": true` (so it is not meant to be published to npm) — [sdk/raea/package.json](https://raw.githubusercontent.com/shinyobjectz/raea/main/sdk/raea/package.json)
- A second public repository, `shinyobjectz/raea-films`, holds the source of the "Made in raea" films — [raea-films README](https://raw.githubusercontent.com/shinyobjectz/raea-films/main/README.md)
- Internal documents in the public repository refer to a second repository called "raea-platform" that holds material not in the public one (for example "docs/sdk.feature ... now live only in raea-platform") — [docs/system/broken.tsv](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/system/broken.tsv)

### Inferences
- raea looks like a single-founder product: one copyright holder, a personal GitHub account, and a company name that is the product's domain. No company registration, investor or funding source was found.
- The SDK is imported as `from "raea"` inside compositions, but that module is resolved by raea's own bundler from the installed files, not from npm. A project that wants to depend on raea cannot pin it through a package manager; it has to pin a release archive or the installer.
- There is a private side to the project (raea-platform, the desktop app, raea cloud). The public repository is the engine, the CLI, the SDK and the skills.

### Gaps
- raea.io could not be fetched, so nothing on the website (company name, legal entity, team, funding, privacy policy) was verified.
- Homebrew was not checked (formulae.brew.sh blocked). The README names no Homebrew formula.
- No funding, investor or revenue information was found in any reachable source.
- The date of the first commit and the account's join date were not shown on the pages that loaded.

## 2. What exactly does it ship, how is it installed, what does it need, and does it run headless?

### Takeaway
raea ships three things: a free engine with a `raea` command-line tool (Rust, built on Bevy 0.20, with a TypeScript/React SDK and agent skills), a free desktop app whose source is not in the public repository, and a paid cloud service ("raea cloud") with Pro, Team, Studio and Enterprise plans. The CLI renders without a window and, by the project's own release README, can run on Linux with Mesa's software Vulkan (llvmpipe) and on Windows with lavapipe, so a GPU-less server or CI machine is a stated path, though the project also says Linux and Windows are its least stable platforms.

### Cited Findings
**What it is**
- "A composition is a React component that draws a frame for a given moment"; `raea render hello.tsx -o hello.mp4` renders it; the same file can play live (`raea play`), render one frame (`-o frame.png --frame 45`) or be checked (`raea check hello.mp4`) — [README](https://raw.githubusercontent.com/shinyobjectz/raea/main/README.md)
- 3D: "Scenes in TypeScript drawn by Bevy 0.20: cameras, lights, materials, glTF models, Gaussian splats, and Bevy plugins compiled into the engine. three.js work runs as it's written: a React Three Fiber scene inside `<R3F>`, or a three.js page's script inside `<Three program>`" — [README](https://raw.githubusercontent.com/shinyobjectz/raea/main/README.md)
- Architecture: "Bevy schedules, stores and renders everything. React and TypeScript run on V8 inside a Bevy app and render as Bevy entities and systems. There is no second engine or browser beside it." HTML and CSS are laid out by Blitz (Stylo, Taffy) and painted by Vello — [docs/engine.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/engine.md)
- The desktop app: "You ask in a chat; your own AI (Claude, ChatGPT, Kimi or a local model) writes the raea code and renders it; what it makes lands in the project's feed". It is downloaded from raea.io for Mac, Windows or Linux; "on the Mac it updates itself" — [README](https://raw.githubusercontent.com/shinyobjectz/raea/main/README.md)
- The desktop app's source is not public: "This packages the public `raea` engine command and its app hosts. The desktop editor is a separate distribution whose source is absent from this checkout." — [tools/release/README.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/tools/release/README.md)
- The public engine is built without the cloud API: "The public engine is free and needs no raea account: its raea is built without raea's API (apps/cli's service feature) and with the plugin catalog (raea/plugins' 56 Bevy plugins ...)" — [tools/release.sh](https://raw.githubusercontent.com/shinyobjectz/raea/main/tools/release.sh)
- There is a cloud service: "A team's raea cloud workspace has its own MCP server" at `https://api.raea.cloud/v1/mcp` — [skills/raea/SKILL.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/skills/raea/SKILL.md); since 0.1.10 "The app is raea cloud on your own computer" — [whats-new/0.1.10.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/manual/whats-new/0.1.10.md)
- CLI verbs listed in the skill's front matter: render, play, run, check, init, cut, song, guide, skill, skills, app, workspace, project, spec, doctor, goal, make, library, setup, gen, context, brand, scene, blender — [skills/raea/SKILL.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/skills/raea/SKILL.md)

**Install**
- macOS (Apple Silicon) and Linux (x86_64): `curl -fsSL https://raea.io/install | sh`. It "puts the `raea` command under `~/.raea`, links it into `~/.local/bin`, and adds raea's agent skills to `~/.claude/skills`". Windows 10 or 11: `irm https://raea.io/install.ps1 | iex` — [README](https://raw.githubusercontent.com/shinyobjectz/raea/main/README.md)
- Alternatives to the script: "Tarballs and checksums are on the releases page", and Linux releases also attach an x86_64 AppImage with a SHA256 file — [README](https://raw.githubusercontent.com/shinyobjectz/raea/main/README.md)
- The installer changes agent configuration: `raea skills install --agent claude|codex|kimi|gemini` "also adds raea's hooks to that agent ... and the Blender MCP server; `--no-hooks` and `--no-mcp` leave them out". Setting `RAEA_NO_SKILLS=1` when installing skips the copy into `~/.claude/skills` — [skills/raea/SKILL.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/skills/raea/SKILL.md), [skills/README.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/skills/README.md)
- Build from source needs Rust (pinned to 1.99.1), bun and CMake, plus ALSA, fontconfig, udev, xkbcommon, Vulkan and NASM on Linux; `cargo build --release -p raea --no-default-features` — [README](https://raw.githubusercontent.com/shinyobjectz/raea/main/README.md), [rust-toolchain.toml](https://raw.githubusercontent.com/shinyobjectz/raea/main/rust-toolchain.toml)
- Releases are "built from a tag on GitHub's runners with attested provenance, and the binaries are attached to the GitHub release" — [docs/engine.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/engine.md)

**System requirements**
- Linux: "glibc 2.39 or newer, Vulkan: a GPU driver or Mesa's llvmpipe"; links ALSA and fontconfig (`apt install libasound2t64 libfontconfig1` on Ubuntu 24.04); a CJK font must be installed for Japanese, Chinese and Korean text — [tools/release.sh](https://raw.githubusercontent.com/shinyobjectz/raea/main/tools/release.sh)
- Linux also "needs a processor with AVX (most from 2011 on) and glibc 2.39 or newer (Ubuntu 24.04, Debian 13, Fedora 40 and later)" — [whats-new/0.1.11.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/manual/whats-new/0.1.11.md)
- Windows: "Windows 10 or 11, a DirectX 12 or Vulkan GPU driver; with no GPU, Mesa's lavapipe and WGPU_BACKEND=vulkan". The archive's `bin\` carries the Visual C++ runtime, ONNX Runtime, DXC, FFmpeg (LGPL) and uv — [tools/release.sh](https://raw.githubusercontent.com/shinyobjectz/raea/main/tools/release.sh)
- macOS: Apple Silicon only (archive name `raea-VERSION-macos-arm64.tar.gz`); no Intel Mac build is named — [tools/release.sh](https://raw.githubusercontent.com/shinyobjectz/raea/main/tools/release.sh)
- Windows on ARM got a native build in 0.1.11, "checked in CI without drawing: GitHub's ARM64 runner has no GPU raea can draw on" — [whats-new/0.1.11.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/manual/whats-new/0.1.11.md)
- `WGPU_BACKEND` chooses the graphics API (`dx12`, `vulkan`, `gl`); on Windows raea picks DirectX 12 when the PC has an Intel or AMD GPU because "their OpenGL and Vulkan drivers crashed raea there" — [docs/settings.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/settings.md)
- Optional local audio models are large: TokenSynth about 6 GB, Stable Audio Open Small about 2 GB — [docs/settings.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/settings.md)
- The "Made in raea" films are mostly ray traced, "so they render on a GPU raea can ray trace on; they were made on Apple silicon Macs" — [raea-films README](https://raw.githubusercontent.com/shinyobjectz/raea-films/main/README.md)

**Headless, server and CI use**
- The skill marks each step by where it runs: "HEADLESS: the `raea` CLI alone, in any shell. HOST: needs the raea app running on this machine ... PAGE: needs the person's feed open in the app. PERSON: only the person can do it. Every PAGE step says what a headless agent does instead." Install, reading, making an item and delivering are all marked HEADLESS — [skills/raea/SKILL.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/skills/raea/SKILL.md)
- A display is needed only for raea's own window: "A window of raea's own (raea play) needs a display (X11 or Wayland; Xvfb on a server)" — [tools/release.sh](https://raw.githubusercontent.com/shinyobjectz/raea/main/tools/release.sh)
- The AppImage requirements repeat it: "a Vulkan loader and GPU driver (or Mesa's software Vulkan), and a display for windowed apps"; the release checks themselves run under Xvfb — [tools/release/README.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/tools/release/README.md)
- `RAEA_OFFLINE=1` makes raea refuse every network request while "What's on disk keeps working" — [docs/settings.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/settings.md)
- In chat-only settings the skill cannot render: "Rendering needs raea on a computer, so in chat the skill can explain and write compositions but can't render them." — [skills/README.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/skills/README.md)

**Relation to Blender (relevant to a Blender skills team)**
- raea's plugin and installer ship a third-party Blender skill pack beside its own skill: "blender (`blender/`): EL4CTEO's Blender Agent Skills, MIT. 28 skills for Blender 5.2 and later, from modeling, rigging and look-dev to baking and game export, with Python scripts that run inside Blender." It is pinned at commit 1a1cc6c (21 November 2026, release 1.3.3) — [skills/README.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/skills/README.md), [skills/blender/UPSTREAM.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/skills/blender/UPSTREAM.md)
- raea's own guide treats Blender as an asset workshop, not the renderer: "Blender is the workshop one asset passes through on its way into `media/`: a saved script reads a source file and writes one `.glb`, and a scene loads that with `<Model>`", run as `raea blender run blender/X.py IN OUT ARGS`. It adds: "Never use Blender yourself for layout, cameras, lights, final materials or animation timing: those are TSX" — [skills/raea/3d/blender.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/skills/raea/3d/blender.md)
- Formats raea cannot load directly: "FBX, OBJ, .blend, STL, PLY"; they go through a Blender `convert.py` step to `.glb` — [skills/raea/3d/blender.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/skills/raea/3d/blender.md)

### Inferences
- The interchange point between Blender work and raea is a `.glb` file. raea does not read `.blend` files and does not use Blender's render engines (Cycles, Eevee); it draws with Bevy.
- Headless rendering on a GPU-less Linux machine is a documented configuration (llvmpipe), but nothing found measures its speed or says which features (ray tracing with Solari, hardware encoding) work there. The films' README implies the ray-traced look needs a ray-tracing-capable GPU, and those films were made on Apple Silicon.
- Installing raea with the default script writes into `~/.claude/skills` and, through `raea skills install`, can add hooks and a Blender MCP server to an agent's settings. A team that maintains its own Blender skills should expect a name or routing overlap with the bundled "blender" skill pack unless `RAEA_NO_SKILLS=1`, `--no-hooks` and `--no-mcp` are used.

### Gaps
- No test of raea in a sandbox was made here; whether it renders correctly under llvmpipe in a container was not verified.
- Minimum macOS version, minimum GPU memory, and supported GPU models are not stated in the files read.
- raea.io/learn/ (the docs site) could not be reached, so any requirements page there was not read.
- Whether the desktop app requires sign-in is not settled: the 0.1.10 notes say "the welcome and sign-in come first" the first time it opens, but do not say whether sign-in can be skipped — [whats-new/0.1.10.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/manual/whats-new/0.1.10.md)

## 3. Release history and cadence, breaking changes and road map

### Takeaway
The current latest release is raea 0.2.0, dated 13 December 2026; both numbers in the screenshot (0.1.6 and v0.1.8) are stale. Nineteen numbered releases shipped in the 34 days from 0.1.0 (9 November) to 0.2.0 (13 December), often daily, and the project calls itself a "canary" that "changes a lot from day to day".

### Cited Findings
**Which version is current**
- The releases page marks "raea 0.2.0" as "Latest", dated 13 December, commit 8d7e8a2, with 10 assets; a 0.2.0-rc1 pre-release is on the same commit — [Releases, page 1](https://github.com/shinyobjectz/raea/releases)
- The workspace version on `main` is `version = "0.2.0"` — [Cargo.toml](https://raw.githubusercontent.com/shinyobjectz/raea/main/Cargo.toml)
- The v0.2.0 release page says "363 commits to main since this release" (read on 28 December 2026); the v0.1.17 page says 612 commits since that release — [v0.2.0](https://github.com/shinyobjectz/raea/releases/tag/v0.2.0), [v0.1.17](https://github.com/shinyobjectz/raea/releases/tag/v0.1.17)
- The README on `main` no longer carries the "0.1.6 ... is the latest release" sentence from the screenshot. It now says: "raea releases experimentally and often, so the newest release is always on Releases. The app is unstable for now, especially on Linux and Windows: expect rough edges". The release badge is a live shields.io badge that shows whatever the latest GitHub release is — [README](https://raw.githubusercontent.com/shinyobjectz/raea/main/README.md)

**All releases found (dates as GitHub shows them; year 2026)**

| Version | Date | Notes found |
|---|---|---|
| web modules (ad67361), models-1 | 7 Nov | pre-releases holding browser builds and model files, not raea releases |
| 0.1.0 | 9 Nov | no notes on the page |
| 0.1.1 | 12 Nov | no notes on the page |
| 0.1.2 | 13 Nov | Chrome-matching layout measurement, canvas, requestAnimationFrame and Image support, alpha-channel video, emailed review links |
| 0.1.3 | 14 Nov | 3D scenes in the app's feed; Mac app update fixes; known: Windows app unsigned |
| 0.1.4 | 15 Nov | "the speed release"; CapCut-style timeline editor; plans (`plan.org`); storage settings |
| 0.1.5 | 16 Nov | chat-first app, `/goal`, Index (per README) |
| 0.1.6 | 17 Nov | Review tab, lighter app (per README) |
| 0.1.7 | 17 Nov | no notes on the page |
| 0.1.8 | 20 Nov | Windows brought level with the Mac; bundled Git, FFmpeg, uv; `raea export layers` and `export xml`; `WGPU_BACKEND` |
| 0.1.9 | 22 Nov | `raea render` checks its own 3D; 3D parts follow the frame; `raea ask` |
| 0.1.10 | 26 Nov | app becomes "raea cloud on your own computer" in the system webview; publishing; Solari improvements |
| 0.1.11 | 27 Nov (notes say 26 Nov) | goals as make jobs; Windows on ARM build; plan-gated voice |
| 0.1.12 | 28 Nov | no notes on the page |
| 0.1.13 | 30 Nov | no notes on the page |
| 0.1.14 | 30 Nov | no notes on the page |
| 0.1.15 | 1 Dec | no notes on the page |
| 0.1.16 | 2 Dec | no notes on the page (8 release candidates in two days) |
| 0.1.17 | 6 Dec | no notes on the page (5 release candidates) |
| 0.2.0 | 13 Dec | no notes on the page |

Sources for the table: [Releases page 1](https://github.com/shinyobjectz/raea/releases), [page 2](https://github.com/shinyobjectz/raea/releases?page=2), [page 3](https://github.com/shinyobjectz/raea/releases?page=3), [page 4](https://github.com/shinyobjectz/raea/releases?page=4), [page 5](https://github.com/shinyobjectz/raea/releases?page=5), [README](https://raw.githubusercontent.com/shinyobjectz/raea/main/README.md), [whats-new/0.1.9.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/manual/whats-new/0.1.9.md), [whats-new/0.1.10.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/manual/whats-new/0.1.10.md), [whats-new/0.1.11.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/manual/whats-new/0.1.11.md)

- The screenshot's date for 0.1.6, 17 November 2026, matches the releases page (0.1.6 and 0.1.7 are both dated 17 November) — [Releases, page 4](https://github.com/shinyobjectz/raea/releases?page=4)
- 0.1.8 was a real release (20 November), which explains the screenshot's badge; it was the latest release for two days — [Releases, page 4](https://github.com/shinyobjectz/raea/releases?page=4)

**Changes in behaviour that would break a dependent workflow**
- 0.1.9: page words over a 3D part became an error unless marked `data-allow-overlap`; camera moves that go in and back out, parts that snap, and empty frames became errors; "`raea show` won't post a render with an error" unless `--despite CHECK "why"` is given — [whats-new/0.1.9.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/manual/whats-new/0.1.9.md)
- 0.1.10: the app was rebuilt around the system webview and the cloud dashboard layout; "The separate Publishing page is gone"; earlier projects "move in" on first start — [whats-new/0.1.10.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/manual/whats-new/0.1.10.md)
- The skills folder says to read `raea skill` when the installed version differs from the skill file's `raea-tested-against:` value, because the skill is regenerated with each release — [skills/raea/SKILL.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/skills/raea/SKILL.md)

**Road map (as stated)**
- "raea plans its engine work in feature files kept outside this repository." Stated directions: full Bevy coverage from TypeScript (custom shaders, instancing), HTML/CSS/React "at browser parity" ("a long-term goal, not a promise of the canary releases"), Bevy's Solari path tracer with MetalFX denoising and upscaling on the Mac, an optional MLX-DLSS integration, a character SDK on one skeleton (NVlabs SOMA-X), and a web target — [docs/engine.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/engine.md)
- "Characters (the Character SDK) come in a later release." — [whats-new/0.1.11.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/manual/whats-new/0.1.11.md)

### Inferences
- The cadence is roughly one release every two days, with bursts of several release candidates per day. An integration written against one version should expect CLI flags, checks and SDK imports to move within weeks.
- No release followed 0.2.0 in the 15 days up to 28 December even though 363 commits landed on `main`; that is the longest gap in the project's history so far. Whether it is a holiday pause or a change of cadence cannot be told from the sources.
- Version numbers are not kept in one place for outsiders: the engine is 0.2.0, the SDK's private package.json says 0.3.0, and the skill's front matter on `main` says `raea-tested-against: 0.1.0-rc1`. The repository's own defect list also records that its "what's new" pages stop at 0.1.11 while releases through 0.1.17 are tagged (row B022) — [docs/system/broken.tsv](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/system/broken.tsv)
- No semantic-versioning or deprecation promise was found. The jump from 0.1.17 to 0.2.0 has no notes that could be read, so what it broke is unknown.

### Gaps
- Release notes for 0.1.0, 0.1.1, 0.1.5 to 0.1.7 and 0.1.12 to 0.2.0 did not load. What 0.2.0 changed is not known.
- There is no CHANGELOG file at the repository root (404).
- The planning feature files are, by the project's own statement, outside the public repository, so there is no dated road map.

## 4. Licence, outputs, pricing, telemetry, accounts and cloud dependency

### Takeaway
The engine is under FSL-1.1-ALv2: anyone may use, copy, modify and redistribute it for any purpose except offering it to others in a commercial product or service that substitutes for raea or offers substantially similar functionality, and each version becomes Apache-2.0 two years after its release. The licence text says nothing about outputs, so rendered pictures and videos are not restricted by it; the skills folder and the example films' code are Apache-2.0. The engine needs no account and states it sends no telemetry; paid plans (Pro, Team, Studio, Enterprise) cover cloud features only, and prices could not be read.

This section reports what the licence text says. It is not legal advice.

### Cited Findings
**The licence text (as in the repository)**
- Grant: "we hereby grant you the right to use, copy, modify, create derivative works, publicly perform, publicly display and redistribute the Software for any Permitted Purpose" — [LICENSE](https://raw.githubusercontent.com/shinyobjectz/raea/main/LICENSE)
- Restriction: "A Permitted Purpose is any purpose other than a Competing Use. A Competing Use means making the Software available to others in a commercial product or service that: 1. substitutes for the Software; 2. substitutes for any other product or service we offer using the Software that exists as of the date we make the Software available; or 3. offers the same or substantially similar functionality as the Software." — [LICENSE](https://raw.githubusercontent.com/shinyobjectz/raea/main/LICENSE)
- Explicitly permitted: "for your internal use and access", "non-commercial education", "non-commercial research", and "in connection with professional services that you provide to a licensee using the Software in accordance with these Terms and Conditions" — [LICENSE](https://raw.githubusercontent.com/shinyobjectz/raea/main/LICENSE)
- Redistribution condition: "you must include a copy of or a link to these Terms and Conditions and not remove any copyright notices"; the terms "apply to all copies, modifications and derivatives of the Software" — [LICENSE](https://raw.githubusercontent.com/shinyobjectz/raea/main/LICENSE)
- Patents: a patent licence for permitted purposes that "ends immediately" if you bring a patent claim over the Software — [LICENSE](https://raw.githubusercontent.com/shinyobjectz/raea/main/LICENSE)
- Trademarks: "you have no right under these Terms and Conditions to use our trademarks, trade names, service marks or product names", except to show the licence details and name the origin — [LICENSE](https://raw.githubusercontent.com/shinyobjectz/raea/main/LICENSE)
- Future licence: "We hereby irrevocably grant you an additional license to use the Software under the Apache License, Version 2.0 that is effective on the second anniversary of the date we make the Software available." — [LICENSE](https://raw.githubusercontent.com/shinyobjectz/raea/main/LICENSE)
- "The Software" is "each version of the software that we make available", so the two-year clock runs per version — [LICENSE](https://raw.githubusercontent.com/shinyobjectz/raea/main/LICENSE)
- The project's own plain summary: "Use it, change it, build on it and pass it on for anything except a product that competes with raea. Each version becomes Apache-2.0 two years after its release. Third-party parts keep their own licences; see NOTICE." — [README](https://raw.githubusercontent.com/shinyobjectz/raea/main/README.md)
- The licence text has no clause about works made with the Software (searched the whole file: the only subjects are the Software, its copies, modifications and derivatives, patents and trademarks) — [LICENSE](https://raw.githubusercontent.com/shinyobjectz/raea/main/LICENSE)

**Parts under other licences**
- The skills folder is Apache-2.0: "Apache-2.0; the copied guides keep their notices"; the bundled video-decompiler, bevy and blender skill packs are MIT and the threejs skills Apache-2.0 — [skills/README.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/skills/README.md)
- The example films: "each project's code under Apache-2.0, to read, render and take apart, and its models, textures and sound for anyone with a free raea account" — [README](https://raw.githubusercontent.com/shinyobjectz/raea/main/README.md)
- The NOTICE file lists derived and bundled work: HeyGen's HyperFrames (Apache-2.0, ported composition format), muxide, unity-rs, Bevy (MIT OR Apache-2.0), mediabunny (MPL-2.0), and on Windows Microsoft's Visual C++ runtime and ONNX Runtime — [NOTICE](https://raw.githubusercontent.com/shinyobjectz/raea/main/NOTICE)
- The Windows build ships a static FFmpeg 9.0.2 under LGPL 2.1 or later, with sources attached as a separate release — [Releases, page 4](https://github.com/shinyobjectz/raea/releases?page=4)

**Paid tier, account, telemetry, cloud**
- "The app and the engine are free. Pro adds cloud storage, search across your computers and publishing; Team puts up to five people on one plan (pricing: raea.io/pricing/)" — [README](https://raw.githubusercontent.com/shinyobjectz/raea/main/README.md)
- Further plan names appear in release notes: "Talking with Ideate comes with Studio (300 minutes a month) and Enterprise (no limit). Free and Pro type." — [whats-new/0.1.11.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/manual/whats-new/0.1.11.md)
- Some CLI features are paid from a plan: "`raea ask` puts questions about a piece's picture and sound to a model, paid from your raea plan" — [whats-new/0.1.9.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/manual/whats-new/0.1.9.md); the swipe-graph skill needs "a raea Pro or Studio sign-in" — [skills/README.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/skills/README.md)
- "The engine is free and needs no account." — [README](https://raw.githubusercontent.com/shinyobjectz/raea/main/README.md)
- "raea sends nothing on its own: no telemetry, crash reports or update checks. What reaches the network is what you ask for (a remote URL in a composition, a model downloaded on first use, a `raea gen` step on a provider you hold a key for), and `RAEA_OFFLINE=1` refuses all of it." — [README](https://raw.githubusercontent.com/shinyobjectz/raea/main/README.md)
- `raea bug TITLE --text TEXT` "sends it to raea's server with raea's version and the OS, no account needed. It sends words only: paths, emails and keys are taken out before it goes, and `--dry-run` prints what would go." — [README](https://raw.githubusercontent.com/shinyobjectz/raea/main/README.md)
- `raea gen` calls third-party generation providers with the user's own keys "and spends your money there"; a review link made in the app "uploads the cut you choose to share"; a privacy policy is at raea.io/privacy/ — [skills/README.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/skills/README.md)
- The desktop app "tells you when a new version is out; on the Mac it updates itself" (so the app, unlike the engine, does check for updates) — [README](https://raw.githubusercontent.com/shinyobjectz/raea/main/README.md)
- The film projects' heavy media (models, textures, sound) need "a raea account, which is free" — [raea-films README](https://raw.githubusercontent.com/shinyobjectz/raea-films/main/README.md)

### Inferences
What the text means for the three cases asked about (reading of the licence text above, not legal advice):
- (a) Someone who uses raea to make pictures and videos. This is use for a permitted purpose. Commercial use of the tool is allowed; only "making the Software available to others in a commercial product or service" that substitutes for raea is excluded. The licence places no condition on rendered output, so stills and videos made with raea carry no raea licence terms. Third-party assets or generated media used in a render keep their own terms.
- (b) An open-source project that documents or scripts raea but does not bundle it. Such a project does not copy or redistribute the Software, so the FSL's conditions are not triggered by the project's own files; those files can be under any licence the project chooses. Two cautions: copying text from raea's `skills/` folder is governed by Apache-2.0 (and MIT for the bundled packs), not FSL, and requires keeping notices; and the name "raea" is a product name the licence gives no trademark rights in beyond naming the origin.
- (c) Bundling raea. Redistribution of raea's binaries or source is allowed for a permitted purpose if a copy of or link to the FSL terms is included and copyright notices are kept. The bundle as a whole would then not be open source in the OSI sense, because the raea part carries the competing-use restriction until that version turns two years old. If the bundle were a commercial product or service offering "the same or substantially similar functionality" as raea (for example a paid rendering service or a paid agent-driven video or 3D maker built on it), that would be a Competing Use. The Windows archive also contains Microsoft runtime files and an LGPL FFmpeg with their own redistribution terms.
- The first version, 0.1.0 (9 November 2026), becomes Apache-2.0 on 9 November 2028; 0.2.0 (13 December 2026) on 13 December 2028. Nothing before late 2028 is available under an open-source licence.
- The phrase "substantially similar functionality" is broad, and raea's functionality is itself broad (video, motion graphics, 3D, games, agent skills, and since 0.1.10 a cloud dashboard). A free, non-commercial skills project is outside the definition because a Competing Use requires "a commercial product or service"; a paid offering in the same space would need a closer look.
- The licence can change for future versions at the copyright holder's choice (one holder, and outside contributions are "taken case by case"); versions already released keep their FSL grant and their irrevocable Apache-2.0 conversion.
- Background not verified in this session because fsl.software was blocked: the Functional Source License was published by Sentry in 2023, is described by its authors as "Fair Source", and is not approved by the Open Source Initiative. Check [fsl.software](https://fsl.software/) before relying on this.

### Gaps
- raea.io/pricing/ could not be read, so plan prices and exact plan limits are unknown.
- raea.io/privacy/ could not be read.
- The desktop app's licence is unknown: its source is not in the public repository, and no end-user licence for it was found.
- fsl.software's FAQ (the licence authors' own examples of what is and is not a competing use) could not be read.
- Whether contributors sign a contributor licence agreement was not found; CONTRIBUTING.md says only that "A contribution that lands keeps you as the author of your commits".

## 5. Maturity and reception

### Takeaway
The repository shows strong early attention for a seven-week-old project (about 6.9k stars and 546 forks on 28 December 2026) and an active single-maintainer pace (2,328 commits on main), but it is self-described as unstable, especially on Linux and Windows, and its own defect register lists 146 open rows. No independent review, Hacker News thread or Reddit discussion was found; the third-party pages that surfaced are directory listings that repeat the README.

### Cited Findings
**Repository numbers (read from the HTML page on 28 December 2026)**
- 6.9k stars, 546 forks, 18 watchers, 2,328 commits on main, 6 open issues, 3 open pull requests — [GitHub repository page](https://github.com/shinyobjectz/raea)
- The issue filter `is:issue` reports 146 issues in total, and issue and pull request numbers reach #942 — [Issues list](https://github.com/shinyobjectz/raea/issues?q=is%3Aissue)
- Open issues on that list include: #279 "Windows: renders always encode in software (openh264); the ffmpeg backend asks for libx264, which raea's Windows ffmpeg doesn't have" (30 November), #733 "Gemini sign-in dead-ends" (14 December), #489 "Proposal: machine-readable drift findings from raea doctor" (9 December), and two that read as outreach from other vendors (#534 from a Meshy account, #762 about a Chinese name for the MCP server) — [Issues list](https://github.com/shinyobjectz/raea/issues?q=is%3Aissue)
- Of the 25 most recent issues listed, 20 are closed; a run of 14 CSS and SVG rendering bugs filed by one outside user on 26 to 29 November (for example "display: table elements are not drawn (no warning)", "font-variant: small-caps is ignored", "drawImage of a loaded Image onto a 2D canvas draws nothing") are all closed — [Issues list](https://github.com/shinyobjectz/raea/issues?q=is%3Aissue)
- Release notes credit outside contributors by handle (0.1.4: @Ragulsundaram; 0.1.8: @wackyza) — [Releases, page 4](https://github.com/shinyobjectz/raea/releases?page=4)

**The project's own statements about stability**
- "The app is unstable for now, especially on Linux and Windows: expect rough edges" — [README](https://raw.githubusercontent.com/shinyobjectz/raea/main/README.md)
- "raea is a canary release, and it changes a lot from day to day. The best way to help right now is to file an issue ... a good bug report usually gets fixed sooner than a pull request can be reviewed against code that has moved on." Pull requests "are taken case by case" — [.github/CONTRIBUTING.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/.github/CONTRIBUTING.md)
- The repository keeps a public register of known defects with 146 rows marked open, including "Four of raea-sys-page's unit tests fail on Linux" (B063), a level-of-detail test that "fails on Linux x86 ... CI skips it by name" (B153), and "`raea make bake light --compare` asks the Blender library for look.py and lightbake.py, and the library has neither" (B062) — [docs/system/broken.tsv](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/system/broken.tsv)
- Known limits listed in release notes up to 0.1.11: "A long 4K `raea render` can still hang before its first frame (#158)"; a CSS transition's still frame does not match the video; "postprocessing's Outline, TextureEffect, DepthEffect and LUT1D, and TSL's OutlineNode, are skipped"; Solari's light "can still crawl in a few patches"; "The Windows app is unsigned"; a PAC proxy file is not read; "Characters (the Character SDK) come in a later release" — [whats-new/0.1.9.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/manual/whats-new/0.1.9.md), [whats-new/0.1.10.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/manual/whats-new/0.1.10.md), [whats-new/0.1.11.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/manual/whats-new/0.1.11.md)
- 0.1.8 fixed launch crashes on Windows with Intel and AMD graphics (#155), a Linux render start failure "Failed to build event loop" (#182) and stack-overflow crashes (#112, #124) — [Releases, page 4](https://github.com/shinyobjectz/raea/releases?page=4)

**Security**
- The whole security policy is two sentences: "Report security problems privately through this repository's Security tab ("Report a vulnerability"), not in public issues. Fixes go into the latest release and main." — [.github/SECURITY.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/.github/SECURITY.md)
- Releases are built on GitHub's runners "with attested provenance"; archives have SHA256 files; the repository has a `.gitleaks.toml`; the release check verifies an archive "holds nothing key-shaped" — [docs/engine.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/engine.md), [tools/release.sh](https://raw.githubusercontent.com/shinyobjectz/raea/main/tools/release.sh), [GitHub repository page](https://github.com/shinyobjectz/raea)
- The default install is a pipe-to-shell script from raea.io that writes to `~/.raea`, `~/.local/bin` and `~/.claude/skills` — [README](https://raw.githubusercontent.com/shinyobjectz/raea/main/README.md)
- The Claude plugin directory "carries an edition of this plugin without the hooks, since it takes none from an organization Anthropic hasn't verified" — [skills/README.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/skills/README.md)

**Independent reception**
- Two web searches for Hacker News, Reddit and review coverage returned no discussion threads and no independent review; the results were the project's README and third-party listings (AlphaSignal "raea gives coding agents a gpu native renderer without chromium", ScriptByAI "Raea: Free AI Video, Motion Graphics, and Game Creation Studio", revid.ai "Code to video, compared" raea versus Remotion, Toolify, SkillsMP, SkillsLLM, MCP Market). None of those pages could be opened from this sandbox, so only their titles and search snippets were seen — [AlphaSignal](https://alphasignal.ai/repo/raea-gives-coding-agents-a-gpu-native-renderer-without-chromium), [ScriptByAI](https://www.scriptbyai.com/raea-ai-creation-studio/), [revid.ai](https://www.revid.ai/raea-vs-remotion), [MCP Market](https://mcpmarket.com/tools/skills/raea-3d-motion-engine)
- A search snippet attributed to those listings said render speed, cross-platform visual consistency and hardware-encoding availability "still need testing", and advised to "expect very new software and the FSL license" (snippet only; page not read) — [ScriptByAI](https://www.scriptbyai.com/raea-ai-creation-studio/)

### Inferences
- The star count is high for the project's age, and the fork-to-star ratio (about 8%) suggests real interest, but stars are not usage. The measurable community signals are small: 18 watchers, 6 open issues, 3 open pull requests, a handful of named outside contributors.
- Bus factor is one: a single copyright holder and account, pull requests accepted case by case, and planning kept outside the public repository.
- Issue turnaround looks fast (most recent outside bug reports are closed within days), which fits the "file an issue, it gets fixed" stance in CONTRIBUTING.md.
- The Windows hardware-encoding issue (#279) and the Linux-only test failures support the README's warning that Linux and Windows are behind the Mac. A team whose tests run on Linux should weigh that.
- The defect register is unusually candid. It also shows the size of the surface: many rows concern the cloud, the app and internal documents, not the renderer.

### Gaps
- Hacker News (hn.algolia.com), Reddit and X could not be searched directly; web search found nothing there. Absence in search results is not proof that no discussion exists.
- No Discord server, forum or community size was found in the README or other files read.
- The contributor graph did not load, so the number of contributors and the share of commits by the main author are unknown.
- No security advisories were visible (the Security tab was not fetched), and no third-party security review was found.
- No independent benchmark of the README's speed claim ("On an Apple Silicon Mac those 90 frames render in about a second") was found.

## 6. Documentation quality

### Takeaway
The repository carries a large, generated, agent-oriented skill (a 34 KB `SKILL.md` plus reference files for every CLI verb and SDK import, generated from the code), a settings page, design pages and a public example-films repository. A human-oriented docs site exists at raea.io/learn/ but could not be read here, and the project's own defect list says its "what's new" manual is six releases behind.

### Cited Findings
- The agent skill has reference files "Generated from the code by `tools/skills.sh gen`, so they're current": `reference/cli.md` (every verb and flag), `reference/sdk.md` (what each import gives a composition), `reference/files.md`, `reference/feed.md`, `reference/app.md`, `reference/platforms.md`, plus guides by task (3d.md, games.md, graphics.md, footage.md, sound.md, components.md, delivery.md and a `craft/` folder) — [skills/raea/SKILL.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/skills/raea/SKILL.md)
- A release is refused if the skill is stale: "the skills gate: the committed tree at REF against this release's raea, so a stale reference, a flag no verb takes or a dead link refuses the release" — [tools/release.sh](https://raw.githubusercontent.com/shinyobjectz/raea/main/tools/release.sh)
- The CLI documents itself: `raea --help` "lists every verb", `raea guide` prints the craft guides, `raea skill` prints the skill as the installed version ships it, and `raea fix "what you see"` looks up an error — [README](https://raw.githubusercontent.com/shinyobjectz/raea/main/README.md), [skills/raea/SKILL.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/skills/raea/SKILL.md)
- The documentation policy states a standard: "raea's documents follow ISO 24495-1:2023, plain language", each page in one Diátaxis mode, checked by a `docs` gate. Pages listed: settings.md, engine.md, components.md, story.md, web-export.md, and generated `bevy-parity.md` and `sdk-coverage.md` ("what of Bevy raea reaches and matches") — [docs/README.md](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/README.md)
- Gallery: "Films, music videos, a tutorial and a game made with raea are on media.raea.io." The raea-films repository lists seven pieces (for example "Berlin, Winter 1917", documentary, 9:32; "FLOOR3", a horror game; "Stay", a ray-traced music video) with full project source; "one frame of each was rendered that way, the first six on raea 0.1.6 and Berlin, Winter 1917 on 0.1.8" — [README](https://raw.githubusercontent.com/shinyobjectz/raea/main/README.md), [raea-films README](https://raw.githubusercontent.com/shinyobjectz/raea-films/main/README.md)
- A 5 minute 50 second app tutorial video ("Goose Learns raea") is linked from the README — [README](https://raw.githubusercontent.com/shinyobjectz/raea/main/README.md)
- Known documentation defects, from the project's own register: "docs/manual/whats-new stops at 0.1.11 while releases through 0.1.17 are tagged" (B022); "sdk/raea/docs holds the docs of packages that moved out of sdk/raea" (B026); comments that "cite docs that are not in raea" because they live only in raea-platform — [docs/system/broken.tsv](https://raw.githubusercontent.com/shinyobjectz/raea/main/docs/system/broken.tsv)
- GitHub release bodies say only "Built by .github/workflows/release.yml; notes follow." for most releases as fetched — [Releases, page 2](https://github.com/shinyobjectz/raea/releases?page=2)

### Inferences
- The documentation is written first for coding agents, not for people: the richest material is the skill and its generated references. For a team that writes agent skills this is directly comparable prior art, and it is Apache-2.0.
- The API reference exists as generated Markdown inside the skill (`reference/sdk.md`, `reference/cli.md`) and through the CLI, not as a browsable, versioned web API reference that could be confirmed here.
- The example films were last confirmed to render on 0.1.6 and 0.1.8; whether they still render on 0.2.0 is not stated, which matters given the pace of change.

### Gaps
- raea.io/learn/, raea.io/why/ and raea.io/made/ could not be read, so the public docs site's depth, search and versioning are unknown.
- The generated reference files (`reference/sdk.md`, `reference/cli.md`) and the 3D guide (`3d.md`) were not read in full for this note; their existence is taken from the skill's own index.
- media.raea.io could not be opened, so the quality of the gallery pieces was not seen.
