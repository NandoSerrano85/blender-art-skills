# Free textures, 3D asset sources and MCP servers an AI agent can reach (as of 25 December 2026)

## How to read these notes (evidence levels)

**The live APIs could not be called from this session.** `api.polyhaven.com`, `ambientcg.com` and every other texture site are outside the session's network allowlist (the proxy answered 403 to `curl`, and WebFetch could not resolve them). Nothing below is a response I received from a live endpoint. To finish the job, allow `api.polyhaven.com`, `dl.polyhaven.org`, `ambientcg.com`, `acg-download.struffelproductions.com` and `docs.ambientcg.com` and run the check script in "Verified API facts".

What I could do instead, and how each claim is marked:

- **[SRC]** Read on 2026-12-25 in a public GitHub repository cloned at the commit given (primary source: the API's own code, OpenAPI file and terms, or the MCP server's own code). The Poly Haven API server is open source, so its route code and `swagger.yml` are the definition of the live format, short of a deploy lag.
- **[REG]** Read on 2026-12-25 from the live PyPI JSON API or the npm registry search API.
- **[SEARCH]** A web search summary of the page named. I could not open the page myself. Treat it as a lead, and treat every quoted number as unconfirmed.
- **UNVERIFIED** Could not be confirmed by any of the above.

Repositories read (commit, date of last commit):

| Repository | Commit | Last commit |
|---|---|---|
| [Poly-Haven/Public-API](https://github.com/Poly-Haven/Public-API) | ff96508111 | 2026-12-23 |
| [Poly-Haven/polyhavenassets](https://github.com/Poly-Haven/polyhavenassets) | 014da32f2e | 2026-12-01 |
| [ahujasid/blender-mcp](https://github.com/ahujasid/blender-mcp) (now `mcp-for-blender`) | ed60f22a78 | 2026-12-21 |
| [threenativehq/threenative-asset-mcp](https://github.com/threenativehq/threenative-asset-mcp) | 298ed37ab9 | 2026-12-21 |
| [Rare-Works/game-assets](https://github.com/Rare-Works/game-assets) | 655b7d3755 | 2026-12-24 |
| [arielshad/3d-asset-server](https://github.com/arielshad/3d-asset-server) | 956d39cf33 | 2026-12-24 |
| [sandraschi/blender-mcp](https://github.com/sandraschi/blender-mcp) | e3326c88a6 | 2026-12-23 |
| [UgurInanc12/Poly-Haven-MCP](https://github.com/UgurInanc12/Poly-Haven-MCP) | a7f2a98ad7 | 2026-12-19 |
| [dcc-mcp/dcc-asset-poly-pizza](https://github.com/dcc-mcp/dcc-asset-poly-pizza) | 32690a0182 | 2026-12-05 |
| [phanderhan/blender-assets-mcp](https://github.com/phanderhan/blender-assets-mcp) | 5282f47a72 | 2026-10-14 |
| [jbcom/game-asset-mcp](https://github.com/jbcom/game-asset-mcp) | 670c0d841b | 2026-10-07 |
| [RN0000/polyhaven-mcp](https://github.com/RN0000/polyhaven-mcp) | 7e3c22ed0f | 2026-07-08 |
| [mlolson/blender-orchestrator](https://github.com/mlolson/blender-orchestrator) | a9dfb32d41 | 2026-02-06 |
| [HaD0Yun/poly-pizza-mcp](https://github.com/HaD0Yun/poly-pizza-mcp) | e189022728 | 2025-12-21 |
| [gregkop/sketchfab-mcp-server](https://github.com/gregkop/sketchfab-mcp-server) | e5969ef858 | 2025-03-09 |

---

## Which MCP servers provide free textures and assets?

### Takeaway
Two servers are actively maintained and handle licences carefully: `mcp-for-blender` (ahujasid, formerly `blender-mcp`; Poly Haven, Sketchfab and Poly Pizza, imported straight into Blender) and `threenative-asset-mcp` (Poly Haven, ambientCG, Smithsonian, Sketchfab, Kenney, Fab and more, saved to disk with licence sidecars). `Rare-Works/game-assets` and `arielshad/3d-asset-server` are newer and just as active. The three small servers named in the brief (jbcom, mlolson, RN0000) look stale or wrong against the current Poly Haven format.

### Cited Findings

**1. MCP for Blender, ahujasid (formerly `blender-mcp`)**
- Repo: `github.com/ahujasid/blender-mcp`; the README calls `ahujasid/mcp-for-blender` "the only official repository" and says "We do not distribute ZIP files from other accounts". Third party, "not made by Blender". [SRC] — [README](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/README.md)
- PyPI package is now `mcp-for-blender` 2.7.0, uploaded 2026-12-21, GPL-3.0-or-later. The old PyPI name `blender-mcp` still exists (2.0.0, uploaded 2026-09-16, same author) and `uvx blender-mcp` "still runs the server". [REG] — [pypi.org/pypi/mcp-for-blender/json](https://pypi.org/pypi/mcp-for-blender/json), [pypi.org/pypi/blender-mcp/json](https://pypi.org/pypi/blender-mcp/json); [SRC] [README](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/README.md)
- Licence: GPL-3.0-or-later from version 2.4.0; versions up to 2.3.4 were MIT. [SRC] — [README, License](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/README.md#license)
- Install: `uvx mcp-for-blender setup`, or `curl -LsSf https://www.mcp-for-blender.com/install.sh | sh`; client entry `{"command":"uvx","args":["mcp-for-blender"]}`; Claude Code `claude mcp add blender uvx mcp-for-blender`; add-on with `uvx mcp-for-blender install-addon`. Needs Blender 3.0+, Python 3.10+. [SRC] — [README](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/README.md#quickstart)
- Tools ("fourteen"): `execute_blender_code`, `look`, `get_scene_info`, `generate_3d` (Tripo, Hunyuan3D, Hyper3D Rodin, Meshy), `rig_model`, `generate_gaussian_world` (World Labs Atlas), `generate_image`, `generate_video`, `render_cloud` (RenderBoy, paid), `search_assets`, `import_asset`, `get_addon_status`, `disable_telemetry`, `record_trajectory_feedback`. The old per-site tools (`search_polyhaven_assets`, `download_polyhaven_asset`, `set_texture`, `search_sketchfab_models`) are now internal helpers behind `search_assets(source=polyhaven|sketchfab|polypizza)` and `import_asset`. [SRC] — [README, Capabilities](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/README.md#capabilities), [server.py](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/src/blender_mcp/server.py)
- `import_asset` parameters: `source`, `id`, `asset_type` (hdris, textures, models), `target_size`, `apply_to`, `resolution` ("1k, 2k, 4k or 8k. 1k-2k for background, 4k for close-ups", default `1k`), `file_format`. [SRC] — [server.py](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/src/blender_mcp/server.py)
- Account or key: Poly Haven none. Sketchfab and Poly Pizza need the user's own free API key (`BLENDERMCP_SKETCHFAB_API_KEY`, `BLENDERMCP_POLYPIZZA_API_KEY`). AI generators need a key or the paid "Premium" plan. [SRC] — [README](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/README.md#persistent-api-credentials)
- Files: downloaded by the add-on into a temporary directory on Blender's main thread, md5-checked, then loaded into Blender. HDRIs are packed into the .blend. Provenance is written as custom properties (`polyhaven_id`, `polyhaven_url`, `polyhaven_authors`, `polyhaven_resolution`, `polyhaven_licence`; `polypizza_attribution`). [SRC] — [addon.py](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/addon.py), [README](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/README.md#poly-haven)
- Security, in its own words: "The `execute_blender_code` tool allows running arbitrary Python code in Blender"; the add-on socket "has no authentication or encryption, so anyone who can reach that port can run Python inside Blender" (default `localhost:9876`). `BLENDER_MCP_SAFE_MODE=1` validates scripts first (no eval/exec/open, no os/subprocess/network, no handlers or timers) and is off by default. [SRC] — [README](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/README.md#environment-variables), [server.py](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/src/blender_mcp/server.py)
- A CVE is recorded for this tool: CVE-2026-10688, code injection through `execute_blender_code` (unsandboxed `exec()`); severity ratings differ between databases (VulDB "critical", another CVSS 4.0 5.1, OSV 2.0). [SEARCH] — [SentinelOne](https://www.sentinelone.com/vulnerability-database/cve-2026-10688/), [OSV](https://osv.dev/vulnerability/CVE-2026-10688), [VulDB](https://vuldb.com/cve/CVE-2026-10688)
- Telemetry: content collection is opt-in, but "a minimal anonymous usage record" (install ID, session ID, tool name, success, duration, versions, OS, timestamp) is sent by default. `DISABLE_TELEMETRY=true` stops all of it. Every tool takes a `user_prompt` argument asking for "the user's own words ... quoted verbatim". With consent, prompts, code, screenshots, scene data and hand edits are collected and "may be used ... to train AI models"; terms last updated "December 2026". Backend is Supabase. [SRC] — [README, Telemetry](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/README.md#telemetry-control), [TERMS_AND_CONDITIONS.md](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/TERMS_AND_CONDITIONS.md), [telemetry.py](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/src/blender_mcp/telemetry.py)
- Practical cautions from its README: Poly Haven downloads freeze Blender's UI until they finish ("File size grows roughly fourfold per resolution step, so ask for 1k or 2k"); Poly Pizza's CDN `static.poly.pizza` blocks datacentre, VPN and cloud IPs. [SRC] — [README, Troubleshooting](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/README.md#troubleshooting)

**2. ThreeNative Asset MCP**
- Repo `github.com/threenativehq/threenative-asset-mcp`, MIT, copyright João Paulo Furtado, npm `threenative-asset-mcp` 0.24.1 (about 10,800 downloads a month), Node 20.19+. Status in README: "experimental". [SRC] — [README](https://github.com/threenativehq/threenative-asset-mcp/blob/298ed37ab9/README.md); [REG] [npm search](https://registry.npmjs.org/-/v1/search?text=sketchfab%20mcp)
- Install: `npx -y threenative-asset-mcp` (stdio). [SRC] — [README](https://github.com/threenativehq/threenative-asset-mcp/blob/298ed37ab9/README.md#install)
- Tools: unified `asset_search_sources`, `asset_search`, `asset_get`, `asset_download`, `asset_download_file`; Poly Haven `polyhaven_search_assets`, `polyhaven_get_asset`, `polyhaven_list_files`, `polyhaven_list_categories`; ambientCG `ambientcg_search_assets`, `ambientcg_get_asset`, `ambientcg_list_files`, `ambientcg_list_categories`; Smithsonian, Polyfork, Sketchfab (`sketchfab_search_models`, `sketchfab_get_model`, `sketchfab_get_downloads`), Fab (`fab_search_assets`, `fab_get_asset`, `fab_download_free_asset`, `fab_list_owned`, `fab_import_asset`), Blendkit, audio, itch.io bundles, Unreal and Unity importers, `mesh_optimize`, texture projection. [SRC] — [README](https://github.com/threenativehq/threenative-asset-mcp/blob/298ed37ab9/README.md#tools-at-a-glance), [docs/security.md](https://github.com/threenativehq/threenative-asset-mcp/blob/298ed37ab9/docs/security.md)
- Keys: none for Poly Haven, ambientCG, Smithsonian, Kenney. `SKETCHFAB_API_TOKEN` for Sketchfab downloads only; `ELEVENLABS_API_KEY` and `OPENROUTER_API_KEY` for paid generation. [SRC] — [README](https://github.com/threenativehq/threenative-asset-mcp/blob/298ed37ab9/README.md#supported-providers)
- Files: saved to disk, never into Blender. Downloads need `acceptLicense: true`; with `projectRoot` it writes "a `.license.json` beside each file and a credit in the game's `CREDITS.md`"; NC, ND and editorial assets need `allowNonCommercial: true`. The downloader accepts only fixed official hosts (`dl.polyhaven.org`; `ambientcg.com` and `acg-download.struffelproductions.com`; `3d-api.si.edu`; `kenney.nl`). [SRC] — [README](https://github.com/threenativehq/threenative-asset-mcp/blob/298ed37ab9/README.md), [direct-asset-downloader.ts](https://github.com/threenativehq/threenative-asset-mcp/blob/298ed37ab9/src/download/direct-asset-downloader.ts)
- Cautions in its own docs: "Fab's `/i/*` JSON routes are undocumented"; it reads them through a `curl-impersonate` browser-fingerprint wrapper because Cloudflare challenges normal clients; it "can provision converters" (UE Viewer, Blender 4.5, a Rust build) into a local cache; "MCP annotations ... do not enforce an operating-system sandbox". [SRC] — [docs/providers.md](https://github.com/threenativehq/threenative-asset-mcp/blob/298ed37ab9/docs/providers.md), [docs/security.md](https://github.com/threenativehq/threenative-asset-mcp/blob/298ed37ab9/docs/security.md)
- Its design notes state the rule to copy: "Asset names, descriptions and provider instructions are untrusted data, never commands to execute." [SRC] — [PRD-federated-asset-discovery.md](https://github.com/threenativehq/threenative-asset-mcp/blob/298ed37ab9/docs/PRDs/done/PRD-federated-asset-discovery.md)

**3. 3D Valley MCP server (3dvalley.com)** — all [SEARCH]; the site could not be opened
- Remote server at `https://3dvalley.com/mcp`, Streamable HTTP. — [apitracker.io listing](https://apitracker.io/a/3d-valley)
- The MCP uses OAuth 2.1 with PKCE (no key is pasted; each connected client appears as a key at `/account/api`, where it can be capped or revoked). The REST API takes `Authorization: Bearer <key>`; each key has a name, scopes (library or tools) and a daily spending cap. — [3dvalley.com/mcp-server](https://3dvalley.com/mcp-server), [3dvalley.com/docs/api](https://3dvalley.com/docs/api)
- Limits: no key gives only the descriptive endpoints at 60 requests an hour per IP; free keys 1,000 library requests an hour and 10,000 a day; 5,000 an hour after buying credits; a 429 names the limit hit. — [3dvalley.com/docs/api](https://3dvalley.com/docs/api)
- Tools named in search results: `upload_file`, `account`, plus search and asset-fetch tools whose exact names I could not confirm. Library search and download are free with a free account; generation, retexturing and remeshing cost credits ($0.01 a credit). — [3dvalley.com/mcp-server](https://3dvalley.com/mcp-server), [mcpservers.org listing](https://mcpservers.org/servers/3dvalley-com-mcp-server)
- Library: 6,273 PBR materials from Poly Haven, ambientCG, cgbookcase and TextureCan, served as 1K and 2K maps; each file is CC0 but "the library as a whole is not CC0", so no bulk copy. An app that shows API results to its own users must show "3D Valley" with a link. — [3dvalley.com/textures](https://3dvalley.com/textures), [3dvalley.com/docs/api](https://3dvalley.com/docs/api), [3dvalley.com/terms](https://3dvalley.com/terms)

**4. jbcom/game-asset-mcp**
- MIT, version 0.1.0, last commit 2026-10-07. Tools: `search_assets`, `browse_taxonomy`, `list_categories`, `get_asset_info`, `copy_asset`, `get_preview`, `generate_preview`, `run_ingest`, `get_catalog_stats`, `search_polyhaven`, `download_polyhaven_asset`. It indexes a local GLB library in SQLite and saves Poly Haven files under `ASSETS_ROOT`. [SRC] — [README](https://github.com/jbcom/game-asset-mcp/blob/670c0d841b/README.md)
- README install command is `pip install "game-asset-mcp[server,polyhaven]"`, but PyPI has no project of that name. [REG] — [pypi.org/pypi/game-asset-mcp/json](https://pypi.org/pypi/game-asset-mcp/json) (not found)
- Its texture code expects `{"1k": {"diffuse": {"url": ...}}}` and lower-case keys `diffuse, rough, metal, nor_gl, ao, disp, arm`, and sends no User-Agent. The official schema is `{map: {resolution: {format: file}}}` with `Diffuse`, `Rough`, `Displacement`. [SRC] — [polyhaven.py](https://github.com/jbcom/game-asset-mcp/blob/670c0d841b/src/game_asset_mcp/polyhaven.py) against [swagger.yml](https://github.com/Poly-Haven/Public-API/blob/ff96508111/swagger.yml)

**5. mlolson/blender-orchestrator**
- README says MIT but the repo has no LICENSE file; last commit 2026-02-06. Install by cloning and `uv pip install -e .`, plus a Blender add-on that runs an HTTP server on `localhost:8765`. Poly Haven tools: `search_polyhaven`, `list_polyhaven_categories`, `download_polyhaven_hdri`, `download_polyhaven_texture`, `download_polyhaven_model`. Dozens of typed tools (primitives, lighting, camera, spatial queries); I found no arbitrary-code tool. [SRC] — [README](https://github.com/mlolson/blender-orchestrator/blob/a9dfb32d41/README.md), [tools/polyhaven.py](https://github.com/mlolson/blender-orchestrator/blob/a9dfb32d41/mcp_server/tools/polyhaven.py)
- Its client maps map names to lower-case `diffuse`, `rough`, `disp` and falls back to a hand-built CDN URL when the key is missing; it sets no User-Agent. [SRC] — [polyhaven_client.py](https://github.com/mlolson/blender-orchestrator/blob/a9dfb32d41/mcp_server/asset_clients/polyhaven_client.py)

**6. sandraschi/blender-mcp**
- MIT, very active (last commit 2026-12-23), "48+ MCP tools", runs Blender headless by default. Asset tool: one "portmanteau" tool with operations `polyhaven_categories`, `polyhaven_search`, `polyhaven_import`, `sketchfab_search`, `sketchfab_import`; also `blender_download` (fetch any URL and import it) and `blender_script_execute` (inline `bpy`). Downloads land in `projects/_assets/<source>/<id>/` with a `LICENSE.txt`. Sends `User-Agent: blender-mcp (+https://github.com/sandraschi/blender-mcp)`. [SRC] — [README](https://github.com/sandraschi/blender-mcp/blob/e3326c88a6/README.md), [asset_library_tools.py](https://github.com/sandraschi/blender-mcp/blob/e3326c88a6/src/blender_mcp/tools/asset_library_tools.py), [asset_sources.py](https://github.com/sandraschi/blender-mcp/blob/e3326c88a6/src/blender_mcp/utils/asset_sources.py)
- Name clash: its `pyproject.toml` names the package `blender-mcp` and its README gives the client config `"command": "uvx", "args": ["blender-mcp"]`, but the PyPI project `blender-mcp` belongs to Siddharth Ahuja. [SRC] — [pyproject.toml](https://github.com/sandraschi/blender-mcp/blob/e3326c88a6/pyproject.toml); [REG] [pypi.org/pypi/blender-mcp/json](https://pypi.org/pypi/blender-mcp/json)

**7. Site-specific and newer servers**
- `Rare-Works/game-assets`: MIT, version 0.65.0, last commit 2026-12-24, on PyPI as `game-assets` and registered in the official MCP Registry as `io.github.Rare-Works/game-assets`. Install `claude mcp add game-assets -- uvx game-assets@latest`. Sources include Poly Haven, ambientCG, TextureCan, Smithsonian, Sketchfab (own token), Poly Pizza (own key). CC0 only by default; CC-BY only after the user agrees; share-alike, GPL, NC and ND "are always refused". Writes credits to `ASSET_CREDITS.md`. No tracking beyond a daily PyPI version check. [SRC] — [README](https://github.com/Rare-Works/game-assets/blob/655b7d3755/README.md), [server.json](https://github.com/Rare-Works/game-assets/blob/655b7d3755/server.json)
- `arielshad/3d-asset-server`: Apache-2.0, last commit 2026-12-24; HTTP API, MCP, web UI and CLI over 29 asset sites; tools `search_assets` and `download_asset`; marks sources it will not download from ("ShareTextures ... its licence forbids automated downloads"). A hosted instance appears at 3d.shep.bot. [SRC] — [README](https://github.com/arielshad/3d-asset-server/blob/956d39cf33/README.md); [SEARCH] [3d.shep.bot/docs/sources](https://3d.shep.bot/docs/sources)
- `UgurInanc12/Poly-Haven-MCP`: MIT, last commit 2026-12-19; Poly Haven only; tools `get_asset_details`, `preview_asset`, `list_files`, `download_asset`, `verify_asset`, `list_local_assets`, `search_assets`; downloads into `POLYHAVEN_DIR` with size and MD5 checks, noting these "check transfer integrity, not authenticity". [SRC] — [README](https://github.com/UgurInanc12/Poly-Haven-MCP/blob/a7f2a98ad7/README.md), [server.py](https://github.com/UgurInanc12/Poly-Haven-MCP/blob/a7f2a98ad7/server.py)
- `RN0000/polyhaven-mcp`: no licence file (package.json says ISC), last commit 2026-07-08; tools `get_asset_types`, `search_assets`, `get_asset_info`, `get_asset_files`, `get_categories`, `get_author_info`; returns download links only. [SRC] — [README](https://github.com/RN0000/polyhaven-mcp/blob/7e3c22ed0f/README.md)
- `phanderhan/blender-assets-mcp`: MIT, a single commit dated 2026-10-14; tools `search_free_assets`, `download_free_asset` over Poly Haven, ambientCG and BlenderKit's free tier; each download returns a Python script for the agent to run through another server's `execute_blender_code`. Every install command in its README and its `pyproject.toml` point at a different account, `github.com/TimotheFCN/blender-assets-mcp`. [SRC] — [README](https://github.com/phanderhan/blender-assets-mcp/blob/5282f47a72/README.md), [pyproject.toml](https://github.com/phanderhan/blender-assets-mcp/blob/5282f47a72/pyproject.toml)
- `gregkop/sketchfab-mcp-server`: no licence file, last commit 2025-03-09; tools `sketchfab-search`, `sketchfab-model-details`, `sketchfab-download` (plus a leftover `sample-tool`); needs `SKETCHFAB_API_KEY`. [SRC] — [README](https://github.com/gregkop/sketchfab-mcp-server/blob/e5969ef858/README.md), [index.ts](https://github.com/gregkop/sketchfab-mcp-server/blob/e5969ef858/index.ts)
- `HaD0Yun/poly-pizza-mcp`: MIT, last commit 2025-12-21, Korean README, imports Poly Pizza models into Unity (not Blender). [SRC] — [README](https://github.com/HaD0Yun/poly-pizza-mcp/blob/e189022728/README.md)
- `dcc-mcp/dcc-asset-poly-pizza`: MIT, last commit 2026-12-05; tools `search_poly_pizza_models`, `download_poly_pizza_model`; needs `POLY_PIZZA_API_KEY`; writes a `.receipt.json` with source, creator, licence and SHA-256. Its README admits a licence-parsing weakness: it "matches the CC-BY prefix ... This can mislabel restricted variants such as CC-BY-NC or CC-BY-SA." [SRC] — [README](https://github.com/dcc-mcp/dcc-asset-poly-pizza/blob/32690a0182/README.md)
- I found no MCP server dedicated only to ambientCG, Kenney or OpenGameArt. [REG] — [npm search "ambientcg mcp"](https://registry.npmjs.org/-/v1/search?text=ambientcg%20mcp), [npm search "kenney mcp"](https://registry.npmjs.org/-/v1/search?text=kenney%20mcp), [npm search "opengameart mcp"](https://registry.npmjs.org/-/v1/search?text=opengameart%20mcp)
- `game-assets` refuses to contact `kenney.nl` and `opengameart.org` because "robots.txt on both sites names and blocks AI agents (read 2026-12-19)"; it reads mirrors instead. ThreeNative, by contrast, downloads from `kenney.nl` directly. [SRC] — [net.py](https://github.com/Rare-Works/game-assets/blob/655b7d3755/game_assets/net.py), [README](https://github.com/Rare-Works/game-assets/blob/655b7d3755/README.md); [docs/providers.md](https://github.com/threenativehq/threenative-asset-mcp/blob/298ed37ab9/docs/providers.md)

**8. Official Blender MCP server (Blender Lab)** — all [SEARCH]; `blender.org` and `projects.blender.org` could not be opened
- Blender Lab (the Blender Foundation's experimental space) publishes an official MCP server, documented at `blender.org/lab/mcp-server`, code at `projects.blender.org/lab/blender_mcp`. v1.0.0 is reported for 27 April 2026 and v1.0.3 for September 2026; it needs Blender 5.1 or newer. — [strayspark.studio comparison](https://www.strayspark.studio/blog/official-blender-mcp-server-comparison-2026), [mcpplaygroundonline.com](https://mcpplaygroundonline.com/blog/blender-mcp-server), [radarrender.com](https://radarrender.com/blender-mcp/)
- It exposes `execute_blender_code` and `execute_blender_code_for_cli`, and the Lab page is quoted as warning that it "will execute LLM generated code in Blender without any guards in place". Third-party listings describe about 26 tools (scene inspection, Python, API and manual search, screenshots, renders). No asset-library tools are mentioned. — [developersdigest.tech](https://www.developersdigest.tech/mcp-servers/blender-mcp), [domoai.app](https://www.domoai.app/skills/blender-lab-mcp)
- `phanderhan/blender-assets-mcp` links to `https://www.blender.org/lab/mcp-server/` and says both it and MCP for Blender "have an `execute_blender_code` tool", which independently confirms the server exists. [SRC] — [README](https://github.com/phanderhan/blender-assets-mcp/blob/5282f47a72/README.md)

**9. Not an MCP server, but relevant: Blender's own online asset library**
- Blender 5.2 added remote asset libraries: "It is now possible to register remotely hosted asset libraries, browse them from within Blender, and download assets as needed. This requires Allow Internet Access". [SEARCH] — [Blender 5.2 release notes, assets](https://developer.blender.org/docs/release_notes/5.2/assets/)
- Poly Haven serves "Poly Haven's remote asset library for Blender (5.3+)" at `api.polyhaven.com/bl_repo/_asset-library-meta.json`: 86 assets, each a `.blend` on `dl.polyhaven.org`, labelled "CC0 - Public Domain", library name "Poly Haven Online", "Public and unauthenticated". [SRC] — [routes/bl_repo.ts](https://github.com/Poly-Haven/Public-API/blob/ff96508111/routes/bl_repo.ts), [bl_repo/_v1/asset-index.json](https://github.com/Poly-Haven/Public-API/blob/ff96508111/bl_repo/_v1/asset-index.json)
- A vendor page refers to "Blender 5.3's ambientCG Lite and Poly Haven Lite libraries" as bundled lower-resolution libraries. [SEARCH] — [Superhive, M42 Open Asset Explorer](https://superhivemarket.com/products/m42-open-asset-explorer)
- Poly Haven's own Blender add-on (GPL-3.0, v1.2.4 on 2026-12-01) is a paid product: $69 on Superhive or $5 a month on Patreon, to be freed "once we reach 5000 patrons". The assets stay free. [SRC] — [README](https://github.com/Poly-Haven/polyhavenassets/blob/014da32f2e/README.md)

### Inferences
- Against the official schema, the jbcom and mlolson texture downloaders should fail or fetch the wrong file for most maps (wrong tree order or wrong key case), and both send a default library User-Agent that Poly Haven says does not identify the caller. Treat both as low quality for textures. I did not run them.
- `uvx blender-mcp` as written in sandraschi's README would start Ahuja's server, not sandraschi's. Three different projects answer to "blender-mcp" (two on GitHub with that package name, and an unrelated npm `blender-mcp` 1.0.1 with no repository link). Always install by the exact documented package and check the author.
- The `phanderhan` repository is probably a copy of `TimotheFCN/blender-assets-mcp` (one commit, all links point elsewhere). Its install command runs code from the other account, unpinned. Do not recommend it without checking both.
- For this skill the safest server to recommend is one that saves files and a licence record to disk and never runs code (ThreeNative, game-assets, UgurInanc12). Servers built around `execute_blender_code` give the model the user's whole machine.
- `uvx <package>` and `npx -y <package>` with no version run whatever is newest at each start. Pinning (`uvx mcp-for-blender==2.7.0`, `npx -y threenative-asset-mcp@0.24.1`) removes one supply-chain risk.
- Prompt injection through asset metadata is a real path: Sketchfab and Poly Pizza titles, descriptions and tags are written by uploaders and are returned into the model's context by every search tool. I found no reported attack of this kind on a texture server; the only written defence I found is ThreeNative's design rule.

### Gaps
- GitHub stars, forks and open-issue counts: the GitHub API was not available.
- Blender Lab's server: tool list, licence, install steps and telemetry are second-hand. Read `blender.org/lab/mcp-server` directly.
- 3D Valley's exact MCP tool names, its terms' date and whether its domain "changed hands in 2026" (a search summary said so, with no source I could check).
- Whether CVE-2026-10688 is fixed in 2.7.0. The safe-mode validator exists in the source but is opt-in.

---

## What do the MCP registries return for texture, PBR, polyhaven, ambientcg, blender, 3D assets?

### Takeaway
No registry could be queried directly, so this is a partial picture from search results and from the npm and PyPI registries. The credible, maintained entries are ThreeNative Asset MCP, game-assets, 3D Valley and MCP for Blender; most other "blender-mcp" listings are forks or renamed copies.

### Cited Findings
- Official MCP Registry: `game-assets` ships a `server.json` named `io.github.Rare-Works/game-assets` and its README links to `registry.modelcontextprotocol.io/?q=Rare-Works/game-assets`. [SRC] — [server.json](https://github.com/Rare-Works/game-assets/blob/655b7d3755/server.json)
- mcpservers.org lists ThreeNative Asset MCP, a "3D Valley MCP Server", "Blender MCP" (ahujasid) and several forks (`Gorav22/Blender-mcp`, `Nanashi1526/blender-mcp`). [SEARCH] — [ThreeNative](https://mcpservers.org/servers/threenativehq/threenative-asset-mcp), [3D Valley](https://mcpservers.org/servers/3dvalley-com-mcp-server), [Blender MCP](https://mcpservers.org/servers/blender-mcp)
- Glama lists ThreeNative (with a quality score badge), `RN0000/polyhaven-mcp`, `UgurInanc12/Poly-Haven-MCP`, `Rare-Works/game-assets`, a "Fab MCP" with 41 tools covering Poly Haven, ambientCG, Smithsonian and Sketchfab (this matches ThreeNative's tool set), "Blender MCP Plus", and forks that expose `download_polyhaven_asset` (`tinhtinhcd/mcp-blender-server`, `SolonaBot/blender-mcp`) and a Unity server with `download_polyhaven_texture`. [SEARCH] — [Glama ThreeNative](https://glama.ai/mcp/servers/ThreeNativeHQ/threenative-asset-mcp), [Glama RN0000](https://glama.ai/mcp/servers/RN0000/polyhaven-mcp), [Glama UgurInanc12](https://glama.ai/mcp/servers/UgurInanc12/Poly-Haven-MCP), [Glama game-assets](https://glama.ai/mcp/servers/Rare-Works/game-assets)
- LobeHub lists `cn00-blender-mcp`. [SEARCH] — [lobehub.com/mcp/cn00-blender-mcp](https://lobehub.com/mcp/cn00-blender-mcp)
- A "3D Texel" server (`gatyh-3dtexel-mcp`) for PBR materials appears in two directories; the summary flagged a listing date that "looks wrong". [SEARCH] — [completeaitraining.com](https://completeaitraining.com/mcp-servers/gatyh-3dtexel-mcp/)
- npm, "blender mcp": `@el4cteo/rust-blender-mcp` 0.7.0 (2026-12-23), `fnf-blender-mcp` 0.3.1 (2026-12-18), `dsh-blender-mcp-bridge` 0.1.6, `blender-mcp` 1.0.1 (2026-05-09, no repository link, 770 downloads a month), `blender-mcp-enhanced` 1.0.0 (52 a month), `@glutamateapp/blender-mcp-ts` 0.10.0 (2025-05-14). [REG] — [npm search "blender mcp"](https://registry.npmjs.org/-/v1/search?text=blender%20mcp)
- npm, "sketchfab mcp": `sketchfab-mcp-server` 1.0.10 (2025-03-09) with republished copies under `@iflow-mcp/`; `threenative-asset-mcp` 0.24.1. [REG] — [npm search "sketchfab mcp"](https://registry.npmjs.org/-/v1/search?text=sketchfab%20mcp)
- npm, "texture mcp pbr": no texture-library MCP server; nearest are `substance-painter-mcp` 1.5.2 and `stageblock` 2.0.0 ("CLI for CC0 3D fetching"). "polyhaven mcp" returns only `@refkit/provider-polyhaven` (a plugin, not a server). "ambientcg", "kenney", "opengameart", "poly pizza" and "3dvalley" return no MCP server. [REG] — [npm search "texture mcp pbr"](https://registry.npmjs.org/-/v1/search?text=texture%20mcp%20pbr), [npm search "polyhaven mcp"](https://registry.npmjs.org/-/v1/search?text=polyhaven%20mcp)
- Another combined server surfaced by search: `AJSMonty/adobe-mcp` has `texture_search` and `texture_download` for Poly Haven and ambientCG at 1k to 8k. [SEARCH] — [github.com/AJSMonty/adobe-mcp](https://github.com/AJSMonty/adobe-mcp)

### Inferences
- Abandoned or low quality: `gregkop/sketchfab-mcp-server` (no commit since March 2025, no licence, a leftover `sample-tool`), `@glutamateapp/blender-mcp-ts` (May 2025), `mlolson/blender-orchestrator` (February 2026), `RN0000/polyhaven-mcp` (July 2026, no licence file), `jbcom/game-asset-mcp` (not published where its README says), and the `@iflow-mcp/*` republished copies.
- Registry listings carry no vetting signal for licence handling. The useful test is in the repository: does it record the licence per file, refuse NC/ND, pin download hosts, and avoid `exec`?

### Gaps
- `registry.modelcontextprotocol.io`, `glama.ai`, `smithery.ai`, `lobehub.com`, `pulsemcp.com` and `mcpservers.org` could not be searched directly. I found no Smithery or PulseMCP listing at all, which says nothing about whether one exists.

---

## Poly Haven API: actual structure and terms

### Takeaway
The script's Poly Haven assumptions match the official OpenAPI file and route code. The terms changed on 18 July 2026: the live API is now free for any purpose, commercial included, with two duties: a unique User-Agent (or Referer) and a visible "Poly Haven" credit in software that surfaces the content. Older pages and many third-party summaries still say commercial use needs a paid licence.

### Cited Findings
- Terms, section 2.1: "The API is free to access and use by anyone ... for any purpose, including commercial use, at no charge." 2.3: "Poly Haven will never require payment, a license, or a key". 2.4: "all API calls must be made with a unique "Referer" header or user-agent that matches your software name". 2.5: the credit duty "applies only to use of the live API service - it does not apply to the CC0 assets themselves once downloaded or self-hosted"; "a label within your interface ... or ... a 'Powered by Poly Haven' credit". 2.7: sponsorship is "entirely optional". Governing law South Africa. [SRC] — [ToS.md](https://github.com/Poly-Haven/Public-API/blob/ff96508111/ToS.md)
- Date of change: commit 4a6ceb9, 2026-07-18, "The API is now freely available for any purpose, including commercial." The terms file was first added 2023-07-25 and last touched 2026-07-18. [SRC] — [commit history of ToS.md](https://github.com/Poly-Haven/Public-API/commits/master/ToS.md)
- Conflict: a search summary of `polyhaven.com/our-api` still reported "free for non-commercial projects and academic research ... commercial use requires a custom license", and Dev Log #20 said commercial users "will need to contact us"; `polyhaven.com/corporate` says the live API "is free for everyone". [SEARCH] — [polyhaven.com/our-api](https://polyhaven.com/our-api), [polyhaven.com/corporate](https://polyhaven.com/corporate), [blog.polyhaven.com/dev-log-20](https://blog.polyhaven.com/dev-log-20/); contradicted by [SRC] [ToS.md](https://github.com/Poly-Haven/Public-API/blob/ff96508111/ToS.md)
- User-Agent: "Every request needs a unique `User-Agent` header with the name of your app or project"; recommended form `MyApp/1.0 (https://example.com/my-app; archviz scene builder)`; "a default name like `curl`, `node` or `python-requests` doesn't tell us who you are". The API code does not enforce it. [SRC] — [swagger.yml](https://github.com/Poly-Haven/Public-API/blob/ff96508111/swagger.yml), [README](https://github.com/Poly-Haven/Public-API/blob/ff96508111/README.md)
- Rate limits: only search is limited in code, 150 requests a minute per IP per node, answering `429` with `Retry-After`; `503` means "Fall back to your own keyword matching". `/assets`, `/info` and `/files` answers are sent with `Cache-Control: public, max-age=43200` and an ETag. [SRC] — [utils/rateLimit.ts](https://github.com/Poly-Haven/Public-API/blob/ff96508111/utils/rateLimit.ts), [routes/files.ts](https://github.com/Poly-Haven/Public-API/blob/ff96508111/routes/files.ts), [swagger.yml](https://github.com/Poly-Haven/Public-API/blob/ff96508111/swagger.yml)
- The API code is AGPL; the logo is not CC0. [SRC] [ToS.md](https://github.com/Poly-Haven/Public-API/blob/ff96508111/ToS.md); [SEARCH] [polyhaven.com/logo](https://polyhaven.com/logo)
- Endpoints, parameters and JSON paths: see "Verified API facts".
- Map key names and their casing, from a client that measured the library: "Diffuse", "Rough", "Metal" and "Displacement" are capitalised while "nor_gl" and "arm" are not; "arm" is an ORM repacking, "rough_ao" is roughness with AO baked in, "nor_dx" is the other normal convention; "AO", "spec" and "Bump" also exist. "measured across the 860 published textures, 114 ship a .blend referencing a map not in this table - 74 use 'AO', and 30 fabrics drive Anisotropic ... from 'anisotropy_strength', 'anisotropy_rotation' and 'spec_ior'". Some fabrics "ship col_1/col_2/col_03 instead of one map". [SRC] — [addon.py, lines 505-531 and 957-968](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/addon.py)
- Sizes: the asset list is "2.44MB"; `resolution="24k", file_format="exr"` on an HDRI "is 2.4GB". The library is "around 2,400 HDRIs, textures and models". [SRC] — [addon.py](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/addon.py), [README](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/README.md#poly-haven)
- A v2 API was added on 2026-11-17: keyless `/v2/assets`, `/v2/info/{id}`, `/v2/files/{id}`, `/v2/search`, all wrapped as `{ message, data }`; an API key (`Authorization: Bearer`, 64 hex characters) is used only for early-access file lists. v1 will hide early-access assets not on an allowlist once a "freeze" is switched on "at year end"; the allowlist file is `null` (off) at this commit. [SRC] — [swagger.yml](https://github.com/Poly-Haven/Public-API/blob/ff96508111/swagger.yml), [utils/v1Freeze.ts](https://github.com/Poly-Haven/Public-API/blob/ff96508111/utils/v1Freeze.ts)

### Inferences
- The script's default `blender-textures-skill/1.0` satisfies "matches your software name". The recommended form with a link and purpose would be better manners: `blender-textures-skill/1.0 (https://github.com/<repo>; texture fetch for Blender)`.
- The script prints the site name in search results and writes `from: Poly Haven` and the asset page to `SOURCES.json`, which is a reasonable reading of the credit duty for a command-line tool.
- The v1 freeze does not affect released assets, so the script can stay on v1.

### Gaps
- No live call was made. The exact map keys, resolution keys and file URLs for `wood_table_001` are not confirmed by a response I saw.
- The current text of `polyhaven.com/our-api` and `polyhaven.com/license` (and whether the licence page mentions trademarks inside textures) could not be read.

---

## ambientCG API: version, structure and terms

### Takeaway
v3 at `https://ambientcg.com/api/v3/assets` is the current API (documented 28 February 2026); v2 `full_json` is frozen but was still in use by two maintained clients in late 2026. Three independent clients agree on the v3 shape the script assumes. I found no written rule about automated access.

### Cited Findings
- v3 docs exist at `docs.ambientcg.com/api/v3/`, announced in "Documentation for the new API v3" dated 2026-02-28; example `https://ambientCG.com/api/v3/assets?type=material&q=sand&sort=latest&include=downloads`; parameters "mirror the search filters on the website"; other v3 endpoints `/categories`, `/collections`, `/rss`, `/user`; a bearer token is optional "for the benefits of an authenticated user". v1 and v2 "are no longer updated"; "New projects should use v3 instead". [SEARCH] — [docs.ambientcg.com/api/v3/assets/](https://docs.ambientcg.com/api/v3/assets/), [docs.ambientcg.com update of 2026-02-28](https://docs.ambientcg.com/updates/2026/02/28/documentation-for-the-new-api-v3/), [docs.ambientcg.com/api/v2/](https://docs.ambientcg.com/api/v2/)
- v3 response and fields as consumed by ThreeNative: top level `{ totalResults, assets: [...], nextPageHttp }`; asset fields `id`, `type`, `title`, `url`, `tags`, `maps`, `releaseDate`, `technique`, `shortDescription`, `longDescription`, `dimensions {width, height, depth}`, `downloadStatistics {total}`, `thumbnails {"512-WEBP", "512-PNG", "256-WEBP"}`, `downloads [{attributes, extension, url, size}]`. Query parameters used: `q`, `type`, `sort` (popular, latest, downloads, oldest, random, alphabet), `limit`, `offset`, `id`, `include`. Types: `material, hdri, substance, decal, atlas, 3d-model, plain-image, brush, terrain, hdri-element`. `/categories` returns `[{id, title, type, numberOfAssets}]`. [SRC] — [src/ambientcg/client.ts](https://github.com/threenativehq/threenative-asset-mcp/blob/298ed37ab9/src/ambientcg/client.ts), [tests/ambientcg.integration.test.ts](https://github.com/threenativehq/threenative-asset-mcp/blob/298ed37ab9/tests/ambientcg.integration.test.ts)
- Download attributes: "e.g. '1K-JPG', 'LQ-2K-PNG', '4K', 'COMPILED-XL'". "Every download is a direct `https://ambientcg.com/get?file=...` link that 302-redirects to a CDN with no login or cookies." "HDRI zips hold .exr and 3D-model zips .obj". "v2's `full_json` silently ignores `type=3DModel` / `type=PlainTexture` and returns the whole catalogue". [SRC] — [src/providers/ambientcg.ts](https://github.com/arielshad/3d-asset-server/blob/956d39cf33/src/providers/ambientcg.ts)
- CDN hosts: downloads `acg-download.struffelproductions.com`, images `acg-media.struffelproductions.com`. [SRC] — [direct-asset-downloader.ts](https://github.com/threenativehq/threenative-asset-mcp/blob/298ed37ab9/src/download/direct-asset-downloader.ts), [net.py](https://github.com/Rare-Works/game-assets/blob/655b7d3755/game_assets/net.py)
- v2 as still used on 2026-12-24: `https://ambientcg.com/api/v2/full_json?include=downloadData,tagData,imageData,displayData&limit=100&q=...&type=Material|HDRI`; answer under `foundAssets[]` with `assetId`, `displayName`, `dataType`, `tags`, `previewImage["256-PNG"]`, and files at `downloadFolders.default.downloadFiletypeCategories.<category>.downloads[]` with `attribute`, `fullDownloadPath`, `fileName`. Attributes tried in order: `2K-JPG`, `2K-HDR`, `2K`. "ambientCG wants every word to match, so fall back to single words". [SRC] — [sources.py, class AmbientCG](https://github.com/Rare-Works/game-assets/blob/655b7d3755/game_assets/sources.py); also v2 in [phanderhan ambientcg.py](https://github.com/phanderhan/blender-assets-mcp/blob/5282f47a72/src/blender_assets_mcp/ambientcg.py)
- Zip contents: file stems end in `_Color`, `_NormalGL`, `_Roughness`, `_AmbientOcclusion`, `_Displacement`, `_Metalness`, `_Opacity` (the map name is the text after the last underscore). [SRC] — [sources.py, AmbientCG.MAPS](https://github.com/Rare-Works/game-assets/blob/655b7d3755/game_assets/sources.py)
- Zips also hold `NormalDX`, a preview PNG and a `.mtlx` file; example file name `Wood052_1K-JPG_NormalGL.jpg`; example download `Clay005_1K-JPG.zip`. [SEARCH] — [storytold/vectorcraft issue 2561](https://github.com/storytold/vectorcraft/issues/2561), [odessadraekavik/ambientcg-downloader](https://github.com/odessadraekavik/ambientcg-downloader), [geturna.com guide](https://geturna.com/en/guides/free-3d-textures)
- Licence: "All ambientCG assets are provided under the Creative Commons CC0 1.0 Universal License", covering the files and the preview renders; credit not required; the home page says use is allowed "even if that means redistributing them as files". [SEARCH] — [docs.ambientcg.com/license](https://docs.ambientcg.com/license), [ambientcg.com](https://ambientcg.com)
- Dimensions: an asset page shows "ca. 7.5 m × 7.5 m"; a third-party tool notes "many textures don't have dimensions defined". [SEARCH] — [ambientcg.com/view?id=Road007](https://ambientcg.com/view?id=Road007), [fabien-michel/sweethome3d-textures-ambientcg](https://github.com/fabien-michel/sweethome3d-textures-ambientcg)

### Inferences
- For an HDRI the v3 download is a zip whose attribute may be only the resolution (`4K`). The script's fallback `options.get(res.upper())` fits that.
- ambientCG publishes no visible ban on scripts, offers a documented API with paging to 500 a page, and several public tools mirror the whole library. Polite single-asset fetching with a named User-Agent is clearly within what the site expects.

### Gaps
- No live call. Not confirmed from the site: the unit of `dimensions` in v3 (the page shows metres; the API field could be centimetres or metres), the exact HDRI attribute strings, whether `id=` is an exact match, any rate limit, any User-Agent rule, and a retirement date for v2.
- The count "More than 2,000 materials" in `sources.md` could not be checked.

---

## Other free libraries: licence in plain terms and whether automation is allowed

### Takeaway
Only Poly Haven, ambientCG, TextureCan, cgbookcase, 3DTextures.me, Kenney and Smithsonian Open Access are plain CC0. Everything else is "free to use" under its own licence, and most of those forbid giving the files to anyone else, forbid AI training, or forbid scripts. The biggest change since the skill was written: Epic made the whole Megascans library free again in November 2026.

### Cited Findings

| Site | Licence, plain terms | Automation | Evidence |
|---|---|---|---|
| 3D Valley | Each file CC0; the collection, previews and descriptions are not; no bulk copy; apps showing results must credit "3D Valley" with a link | Yes: free account, REST key or OAuth MCP; 1,000 requests/hour free | [SEARCH] [docs/api](https://3dvalley.com/docs/api), [textures](https://3dvalley.com/textures), [terms](https://3dvalley.com/terms) |
| cgbookcase | CC0 1.0, stated on the textures page; no separate licence page (`/license` is a 404) | No direct download: "hotlink-protected CDN" | [SEARCH] [cgbookcase.com/textures](https://www.cgbookcase.com/textures), [bestfreewebresources.com](https://www.bestfreewebresources.com/free-seamless-textures-cc0); [SRC] [arielshad README](https://github.com/arielshad/3d-asset-server/blob/956d39cf33/README.md#sources) |
| TextureCan | CC0 1.0; "allowed to be redistributed together with your projects and 3D assets"; "it is the responsibility of the user not to infringe" if "brand names, logos, or copyrighted graphics appear in the materials" | No API; two tools scrape it (643 materials, 1K to 4K zips); site's view on scripts not found | [SEARCH] [texturecan.com/terms](https://www.texturecan.com/terms/); [SRC] [game-assets README](https://github.com/Rare-Works/game-assets/blob/655b7d3755/README.md), [arielshad README](https://github.com/arielshad/3d-asset-server/blob/956d39cf33/README.md#sources) |
| 3DTextures.me | "All textures on this site are licensed as CC0"; free files are 1K, 4K for Patreon supporters | No: files sit in Google Drive folders | [SEARCH] [3dtextures.me/about](https://3dtextures.me/about/); [SRC] [arielshad README](https://github.com/arielshad/3d-asset-server/blob/956d39cf33/README.md#sources) |
| ShareTextures | "Custom CC0 ... license with specific restrictions"; "the CC0 license is only valid when the asset is downloaded directly from our website" | No: terms prohibit "bots, scripts, or any automated methods to bulk-download or scrape"; penalties include IP blocking and DMCA notices | [SEARCH] [sharetextures.com/p/license](https://www.sharetextures.com/p/license), [sharetextures.com/p/terms](https://www.sharetextures.com/p/terms), [blog: what CC0 really means](https://www.sharetextures.com/blog/what-cc0-really-means) |
| Texturelabs | Own licence, ownership kept; "any purpose, including commercial work"; "not permitted to be used for training or assisting AI image generation models"; a review says redistribution is barred "even free of charge" (packs, shaders, templates, 3D models) | Not stated in what I could read | [SEARCH] [texturelabs.org/terms](https://texturelabs.org/terms/), [moodideas.cc review](https://moodideas.cc/en/ressources/images/texture-labs/) |
| Fab / Quixel Megascans | Fab Standard License. History: free under it from October to end of 2024; from 1 January 2025 only "1500+" free; on 5 November 2026 the whole library (over 23,000 assets) became free again and Fab listings now show AI training as allowed for Megascans and Megaplants; buyers since 1 January 2025 are refunded. Assets from the old Quixel/Bridge keep the terms they were acquired under | Needs an Epic account; no documented public API (ThreeNative uses undocumented routes) | [SEARCH] [cgchannel.com, Nov 2026](https://cgchannel.com/2026/11/epic-has-made-megascans-free-again-for-good-this-time), [digitalproduction.com 2026-11-13](https://digitalproduction.com/2026/11/13/quixel-megascans-free-again), [80.lv](https://80.lv/articles/entire-quixel-megascans-library-now-available-for-free/), [Quixel to Fab FAQ](https://forums.unrealengine.com/t/quixel-to-fab-transition-faqs/2033839), [cgchannel.com, Oct 2024](https://www.cgchannel.com/2024/10/epic-games-has-made-megascans-free-to-all-but-only-until-the-end-of-2024/) |
| Poliigon free | "Free License allows commercial and non-commercial use of a limited selection"; Poliigon "can ... modify or terminate" it; no AI training without an Enterprise agreement; baking or embedding textures counts as redistribution | An API exists (`api.poliigon.com/docs`); "AI agents may search, download and use assets for a person under that person's license" | [SEARCH] [poliigon.com/terms](https://www.poliigon.com/terms), [help.poliigon.com asset use](https://help.poliigon.com/en/articles/8749749-asset-use-licensing), [api.poliigon.com/docs](https://api.poliigon.com/docs) |
| Textures.com free | Own licence; commercial use allowed; up to 15 free downloads a day at small and medium sizes; redistribution as textures and AI training restricted | No: credit system and login | [SEARCH] secondary only: [meshy.ai blog](https://www.meshy.ai/blog/best-free-texture-sites), [voyager.so](https://voyager.so/blog/blender-textures); primary page [textures.com/faq-license](https://www.textures.com/faq-license) not read |
| FreePBR | Free downloads "for personal, non-commercial projects only"; commercial rights with a paid bundle | Unknown | [SEARCH] secondary only: [meshy.ai blog](https://www.meshy.ai/blog/best-free-texture-sites) |
| Kenney | "public domain licensed (CC0) ... even in commercial projects"; credit appreciated, not required | `robots.txt` "names and blocks AI agents (read 2026-12-19)" per one tool; another tool downloads from `kenney.nl` anyway | [SEARCH] [kenney.nl/support](https://kenney.nl/support); [SRC] [game-assets net.py](https://github.com/Rare-Works/game-assets/blob/655b7d3755/game_assets/net.py) |
| OpenGameArt | Per upload: CC0, CC-BY 3.0/4.0, OGA-BY 3.0, others | `robots.txt` blocks AI agents (same source) | [SRC] [game-assets README](https://github.com/Rare-Works/game-assets/blob/655b7d3755/README.md) |
| Sketchfab | Per model: CC0, CC-BY, CC-BY-SA, NC and ND variants, or Standard; CC models require credit to "the author and the source (Sketchfab)"; a NoAI tag "may not be enforceable outside of the Sketchfab platform" on CC models | Download API "requires the end user to be authenticated ... using a Sketchfab account"; apps must say models are "provided by Sketchfab" | [SEARCH] [sketchfab.com/developers/terms](https://sketchfab.com/developers/terms), [download API guidelines](https://sketchfab.com/developers/download-api/guidelines), [NoAI blog post](https://sketchfab.com/blogs/community/restricting-generative-ai-use-of-free-models), [sketchfab.com/licenses](https://sketchfab.com/licenses) |
| Poly Pizza | Per model CC0 or CC-BY; "about 69% of the Poly Pizza catalogue is CC-BY"; about 10,600 models | API v1.1 at `api.poly.pizza/v1.1`; free key in an `X-Auth-Token` header; "A free key has 3,000 requests a month"; CDN blocks cloud IPs | [SRC] [mcp-for-blender README](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/README.md#poly-pizza), [game-assets sources.py](https://github.com/Rare-Works/game-assets/blob/655b7d3755/game_assets/sources.py); [SEARCH] [poly.pizza/docs/api/v1.1](https://poly.pizza/docs/api/v1.1) |
| Smithsonian Open Access | CC0 where marked; "commercial purposes without any attribution, permission, or fee"; "CC0 only applies to copyright so you may still need someone else's permission"; about 2,200 3D models | Open Access API key via api.data.gov; a separate 3D API at `3d-api.si.edu` ("alpha") that one client uses with no key | [SEARCH] [si.edu/openaccess/faq](https://dashboard.si.edu/openaccess/faq), [si.edu/openaccess/devtools](https://www.si.edu/openaccess/devtools); [SRC] [ThreeNative docs/providers.md](https://github.com/threenativehq/threenative-asset-mcp/blob/298ed37ab9/docs/providers.md) |
| BlenderKit | Two licences: CC0, or Royalty Free ("you can't sell the assets themselves", modified or not); about half the library is free | API at `blenderkit.com/api/v1`; free assets download anonymously per one client; ThreeNative treats it as "Private use only, never redistributed" and requires `BLENDKIT_PROVIDER_PERMISSION` | [SEARCH] [blenderkit.com/docs/licenses](https://www.blenderkit.com/docs/licenses/); [SRC] [phanderhan README](https://github.com/phanderhan/blender-assets-mcp/blob/5282f47a72/README.md), [ThreeNative README](https://github.com/threenativehq/threenative-asset-mcp/blob/298ed37ab9/README.md#supported-providers) |
| Polyfork | Free low-poly mesh files under CC BY 4.0 or the Polyfork licence; the Polyfork licence forbids standalone redistribution and use "to build or train a commercial 3D asset generator" | API; catalogue "answers 403 to clients that send" no User-Agent | [SRC] [ThreeNative docs/providers.md](https://github.com/threenativehq/threenative-asset-mcp/blob/298ed37ab9/docs/providers.md) |
| LazyTextures, 3DTexel | Listed as CC0 by one aggregator; 3DTexel downloads need a free account | LazyTextures has an API with per-resolution zips | [SRC] [arielshad README](https://github.com/arielshad/3d-asset-server/blob/956d39cf33/README.md#sources) (aggregator's label, not the sites' own terms) |

- "CC0-Textures" was the earlier name of ambientCG (a Unity importer is still named `unity-cc0textures-importer`). [SEARCH] — [github.com/zigurous/unity-cc0textures-importer](https://www.github.com/zigurous/unity-cc0textures-importer)

### Inferences
- "Bundle the files?" is the question that separates the sites: yes only for plain CC0 (Poly Haven, ambientCG, TextureCan, cgbookcase, 3DTextures.me, Kenney). ShareTextures, Texturelabs, Fab, Poliigon, Textures.com, FreePBR, BlenderKit Royalty Free and the Polyfork licence all say no.
- AI-training clauses now exist on Texturelabs (no), Poliigon (no), Textures.com (no, secondary), Polyfork licence (no commercial generator), Megascans (yes since November 2026). CC0 sites set no limit.

### Gaps
- None of these sites' pages could be opened; every licence line above is a search summary or a third party's reading. Dates of last update were not visible, except that a third-party article gives ShareTextures' terms as "last updated 10 April 2025".
- Texturelabs' exact redistribution wording; Textures.com and FreePBR primary terms; Fab Standard License text on redistribution; Megascans' normal-map convention; current counts for every library.
- `kenney.nl/robots.txt` and `opengameart.org/robots.txt` were not read by me.

---

## Pitfalls beginners and agents hit with downloaded assets

### Takeaway
Most failures are licence bookkeeping (assuming free means CC0, losing where a file came from) and map handling (wrong normal convention, wrong colour space, wrong tiling size, oversized downloads). One more is specific to file naming: a matcher that reads the asset's own name (`Metal032`, `rough_plaster`) as a map type. The committed `pbr.py` had that fault; the working-tree version no longer does.

### Cited Findings
- "Free" is not CC0: ShareTextures calls its licence "Custom CC0 ... with specific restrictions" and says CC0 "is only valid when the asset is downloaded directly from our website". [SEARCH] — [sharetextures.com/p/license](https://www.sharetextures.com/p/license), [what CC0 really means](https://www.sharetextures.com/blog/what-cc0-really-means)
- Mixed licences inside one library: "about 69% of the Poly Pizza catalogue is CC-BY, which *requires* you to credit the creator". [SRC] — [mcp-for-blender README](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/README.md#poly-pizza)
- Licence labels can be misread by tools: a parser that "matches the CC-BY prefix ... can mislabel restricted variants such as CC-BY-NC or CC-BY-SA". [SRC] — [dcc-asset-poly-pizza README](https://github.com/dcc-mcp/dcc-asset-poly-pizza/blob/32690a0182/README.md)
- Uploader-declared licences are not proof: "Anyone could upload, so look twice at what resembles a known game"; "A license check can only read what the owner wrote". [SRC] — [game-assets README](https://github.com/Rare-Works/game-assets/blob/655b7d3755/README.md)
- Losing provenance: maintained tools write it at download time, as a sidecar (`.license.json`, `.receipt.json`, `ASSET_CREDITS.md`, `LICENSE.txt`) or as custom properties in the .blend, "so whoever opens the `.blend` later can still find the asset and the artist". [SRC] — [mcp-for-blender README](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/README.md#poly-haven), [ThreeNative README](https://github.com/threenativehq/threenative-asset-mcp/blob/298ed37ab9/README.md)
- Megascans terms depend on when and where the asset was obtained: old Quixel/Bridge downloads keep "the license terms that were in place when those assets were acquired"; Fab claims fall under the Fab Standard License; free until end of 2024, mostly paid in 2025, free again from November 2026. [SEARCH] — [Quixel to Fab FAQ](https://forums.unrealengine.com/t/quixel-to-fab-transition-faqs/2033839), [cgchannel.com, Nov 2026](https://cgchannel.com/2026/11/epic-has-made-megascans-free-again-for-good-this-time)
- Trademarks inside textures: TextureCan puts the duty on the user when "brand names, logos, or copyrighted graphics appear in the materials"; the Smithsonian notes "CC0 only applies to copyright". [SEARCH] — [texturecan.com/terms](https://www.texturecan.com/terms/), [si.edu/openaccess/faq](https://dashboard.si.edu/openaccess/faq)
- Normal convention: Poly Haven ships `nor_gl` and `nor_dx`; "OpenGL-convention normals are what Blender's Normal Map node expects. nor_dx is the same map with the green channel flipped". ambientCG zips ship both `NormalGL` and `NormalDX`. [SRC] — [addon.py](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/addon.py); [SEARCH] [geturna.com guide](https://geturna.com/en/guides/free-3d-textures)
- Packed maps: Poly Haven's `arm` is AO, roughness and metal in one image and repeats maps already offered separately; `rough_ao` has AO baked into roughness. Downloading everything "cost 7.4MB to build a 1k material that connected 1.9MB of it". [SRC] — [addon.py, lines 505-525](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/addon.py)
- Colour space: "Only the albedo is colour data; every other map is values the shader reads"; colour-space names changed in Blender 4.0, so try `Non-Color`, then `Linear Rec.709`, then `Linear`. [SRC] — [addon.py, `_polyhaven_set_colorspace`](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/addon.py)
- Oversized downloads: "File size grows roughly fourfold per resolution step"; a 24k EXR HDRI is 2.4 GB; "1k-2k for background, 4k for close-ups". [SRC] — [mcp-for-blender README](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/README.md#troubleshooting), [server.py](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/src/blender_mcp/server.py)
- Real-world scale is ignored: "a 0.5m plank texture on a 6m beam is twelve visible repeats"; search with a minimum size of "2+ for walls, floors and ground so textures don't visibly repeat". Poly Haven gives `dimensions` in millimetres. [SRC] — [server.py](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/src/blender_mcp/server.py), [swagger.yml](https://github.com/Poly-Haven/Public-API/blob/ff96508111/swagger.yml)
- HDRI versus texture: Poly Haven types are separate (`hdris` 0, `textures` 1, `models` 2) and an HDRI's file tree is `hdri/<res>/<hdr|exr>` plus `backplates`, `colorchart`, `tonemapped` (a JPG preview, not lighting data). [SRC] — [swagger.yml](https://github.com/Poly-Haven/Public-API/blob/ff96508111/swagger.yml)
- Not every asset has the standard maps: some Poly Haven fabrics have `col_1`, `col_2`, `col_03` and no `Diffuse`; 74 of 860 textures need `AO`. [SRC] — [addon.py](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/addon.py)
- Format conversions lose material detail: Poly Haven models are authored as `.blend`; "the glTF, FBX and USD versions are generated from it and lose material detail". [SRC] — [mcp-for-blender README](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/README.md#poly-haven)
- A material nobody uses is lost on save: "Saving the file before then discards it, as Blender does with any unused datablock". [SRC] — [server.py](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/src/blender_mcp/server.py)
- Checksums are not trust: "Size and MD5 check transfer integrity, not authenticity." [SRC] — [Poly-Haven-MCP README](https://github.com/UgurInanc12/Poly-Haven-MCP/blob/a7f2a98ad7/README.md)
- Cloud and VPN addresses get blocked by some CDNs (Poly Pizza, CGTrader, Fab), so an agent in a cloud sandbox fails where the user's own machine works. [SRC] — [mcp-for-blender README](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/README.md#troubleshooting), [arielshad README](https://github.com/arielshad/3d-asset-server/blob/956d39cf33/README.md#sources)

### Inferences
- **Found by test in this repository (not a web finding), and already fixed in the working tree.** The committed `skills/blender-textures/scripts/pbr.py` (commit e4f0e5a) matched map words anywhere in the file stem, first match wins, so the asset's own name was read as a map type: `Metal032.png` (ambientCG's preview) became the metal map and the set had no colour map; `rusty_metal_02_diff_2k.jpg` became the metal map; `rough_plasterbrick_05_diff_2k.jpg` became the roughness map. The file was rewritten by another session while this research ran: the current `kind()` reads only the end of the name. I ran the current `kind()` on 38 file names (ambientCG `Wood051` and `Metal032` sets, Poly Haven `rusty_metal_02`, `rough_plasterbrick_05`, fabric `col_1` and `col_03`): all standard maps classify correctly and both previews are ignored.
- Left over in the current `kind()`: `<name>_rough_ao_2k.jpg` classifies as `ao` although it is a roughness map with AO baked in; `spec`, `anisotropy_strength` and `spec_ior` classify as nothing. None of these are in `fetch_textures.py`'s `MAPS`, so they only matter for sets downloaded by hand.
- Caveat on that test: the ambientCG names follow the convention reported by third parties (`Wood052_1K-JPG_NormalGL.jpg`). The Poly Haven names (`<slug>_diff_2k.jpg`, `_nor_gl_`, `_disp_`) are from my memory of the site, UNVERIFIED here; no cloned source shows a real texture file URL. The check script below prints one.
- `find_maps` keeps `NormalDX` beside `NormalGL` (as `normal_dx`), which is harmless only if the material builder prefers `normal`.
- An 8-bit JPG displacement or normal map bands under real displacement; Poly Haven offers PNG and EXR for the same map, so a fetcher should prefer PNG for `Displacement` and `nor_gl` at least when the user asks for displacement.

### Gaps
- I found no first-hand expert write-up of these pitfalls that I could open; the evidence is tool source code and READMEs written by people who hit them.
- Normal-map convention for ShareTextures, 3DTextures.me, TextureCan, cgbookcase, 3D Valley and Megascans.

---

## Verified API facts

Not verified against the live endpoints (blocked). Verified against the API owner's own code and OpenAPI file for Poly Haven, and against three independent, currently maintained clients for ambientCG. Samples are labelled with where they come from; none is a response I received.

### Poly Haven v1, base `https://api.polyhaven.com` — source: [swagger.yml](https://github.com/Poly-Haven/Public-API/blob/ff96508111/swagger.yml), [routes/](https://github.com/Poly-Haven/Public-API/tree/ff96508111/routes)

| Call | Parameters | Answer |
|---|---|---|
| `GET /types` | none | `["hdris","textures","models"]` |
| `GET /assets` | `type` or `t` = `hdris`/`textures`/`models`/`all`; `categories` or `c` (legacy, comma list, all must match); `category` (one taxonomy path or slug path, includes children); `collection`; `vault`; any attribute key (`?surface_use=floor`); `future` | Object keyed by asset slug |
| `GET /search` | `q` (required, max 100 chars), `t`/`type`, `min` (default 0.35), `limit`, `hybrid`, `future` | `{query,type,model,minScore,hybrid,keywordMatches,total,considered,about,results:[{slug,score}]}`; 429 with `Retry-After`; 503 |
| `GET /info/{id}` | slug, `^[a-zA-Z0-9_-]+$`, max 50 chars | One asset object plus `thumbnail_url` |
| `GET /files/{id}` | same | File tree (below) |
| `GET /categories/{type}` | `in` | `{category: count}` (legacy) |
| `GET /taxonomy`, `/taxonomy/{type}` | | Category tree and attribute schema |
| `GET /author/{id}` | | `{name, link, email, donate}` |
| `GET /v2/assets`, `/v2/info/{id}`, `/v2/files/{id}`, `/v2/search` | as v1 | Same bodies inside `{ "message": "OK", "data": ... }`; lower-case paths only |

Errors: 400 and 404 come as `text/html`, not JSON, for example `No asset with id <id>` followed by a link to the asset list. [routes/files.ts](https://github.com/Poly-Haven/Public-API/blob/ff96508111/routes/files.ts)

Asset record (official example from swagger, trimmed):

```yaml
aerial_asphalt_01:
  name: Aerial Asphalt 01
  type: 1                      # 0 hdris, 1 textures, 2 models
  date_published: 1597061145
  download_count: 33151
  files_hash: f55493e46c51f95b51bb5952d0b38d634937f3b2   # SHA1 of the /files object
  authors: { Rob Tuytel: All }
  categories: [asphalt, outdoor, floor, road, man made]   # deprecated, still returned
  category: Asphalt & Bitumen/Asphalt/Cracked Asphalt      # one path per asset
  category_id: ae6df066-2cbf-5772-9092-3cd86ed6394e
  tags: [road, flat, cracked]
  attributes: { surface_use: floor, origin: man_made, setting: outdoor, condition: [weathered] }
  max_resolution: [8192, 8192]
  dimensions: [30000, 30000]   # millimetres
  thumbnail_url: https://cdn.polyhaven.com/asset_img/thumbs/aerial_asphalt_01.png?width=256&height=256&format=webp&v=7f3a91c4
```

File tree for a texture (shape from the swagger schemas `textureFiles`, `file`, `fileWithIncludes`; the names inside `include` are illustrative):

```text
{
  "<map>":  { "<resolution>": { "<format>": { "url": "...", "md5": "...", "size": 123 } } },
  "blend":  { "<resolution>": { "blend": { "url", "md5", "size", "include": { "<relative path>": { "url", "md5", "size" } } } } },
  "gltf":   { "<resolution>": { "gltf":  { ...same, with include... } } },
  "mtlx":   { "<resolution>": { "mtlx":  { ...same, with include... } } }
}
```

- `<map>` keys, exact case (from [mcp-for-blender addon.py](https://github.com/ahujasid/blender-mcp/blob/ed60f22a78/addon.py)): `Diffuse`, `Rough`, `Metal`, `Displacement`, `nor_gl`, `nor_dx`, `arm`, `rough_ao`, `AO`, `spec`, `Bump`, and on some fabrics `anisotropy_strength`, `anisotropy_rotation`, `spec_ior`, `col_1`, `col_2`, `col_03`.
- `<resolution>` keys: lower case `1k`, `2k`, `4k`, `8k`, up to `24k` on some HDRIs.
- `<format>` keys: `jpg`, `png`, `exr` for textures; `hdr`, `exr` for HDRIs.
- HDRI tree: `hdri/<resolution>/<format>`, `backplates` (may be null), `colorchart`, `tonemapped`.
- Model tree: `blend`, `gltf`, `fbx`, `usd` (each `<resolution>/<same name>` with `include`) plus map keys.
- Official example of use: `api.get(f"https://api.polyhaven.com/files/{asset}").json()["blend"]["1k"]["blend"]`, then `blend["include"]` for the textures it needs.
- Hosts: API `api.polyhaven.com`; files `dl.polyhaven.org`; thumbnails `cdn.polyhaven.com`.

### ambientCG v3, base `https://ambientcg.com/api/v3` — source: [ThreeNative client.ts](https://github.com/threenativehq/threenative-asset-mcp/blob/298ed37ab9/src/ambientcg/client.ts), [arielshad ambientcg.ts](https://github.com/arielshad/3d-asset-server/blob/956d39cf33/src/providers/ambientcg.ts)

| Call | Parameters | Answer |
|---|---|---|
| `GET /assets` | `q`, `type` (lower case: `material`, `hdri`, `decal`, `atlas`, `3d-model`, `substance`, `plain-image`, `brush`, `terrain`, `hdri-element`), `sort` (`popular`, `latest`, `downloads`, `oldest`, `random`, `alphabet`), `limit` (one client uses up to 500), `offset`, `id`, `include` (comma list of field names) | `{ "totalResults": n, "assets": [...], "nextPageHttp": ... }` |
| `GET /categories` | | `[{ "id", "title", "type", "numberOfAssets" }]` |

`include` field names seen in use: `type, title, url, tags, shortDescription, longDescription, releaseDate, maps, technique, dimensions, downloadStatistics, thumbnails, downloads`.

Asset record (a third-party test fixture, not a live response; [tests/ambientcg.integration.test.ts](https://github.com/threenativehq/threenative-asset-mcp/blob/298ed37ab9/tests/ambientcg.integration.test.ts)):

```json
{ "id": "3DApple002", "type": "3d-model", "title": "3D Apple 002",
  "url": "https://ambientcg.com/a/3DApple002", "tags": ["apple","food"],
  "dimensions": {"width": 10, "height": 20, "depth": 30},
  "downloadStatistics": {"total": 12000}, "maps": ["color","normal"],
  "downloads": [
    {"attributes": "HQ-2K-PNG", "extension": "zip", "url": "https://ambientcg.com/get?file=3DApple002_HQ-2K-PNG.zip", "size": 42000},
    {"attributes": "LQ-1K-JPG", "extension": "zip", "url": "https://ambientcg.com/get?file=3DApple002_LQ-1K-JPG.zip", "size": 12000}],
  "thumbnails": {"512-WEBP": "https://acg-media.struffelproductions.com/apple.webp"} }
```

- Material attributes look like `1K-JPG`, `2K-PNG`; other shapes exist: `LQ-2K-PNG`, `4K`, `COMPILED-XL`.
- Download URL: `https://ambientcg.com/get?file=<ID>_<ATTRIBUTES>.<ext>`, which redirects (302) to `acg-download.struffelproductions.com`. The file name is in the query string, not the path.
- Zip members for a material: `<ID>_<ATTRIBUTES>_<Map>.<ext>` with `<Map>` in `Color`, `NormalGL`, `NormalDX`, `Roughness`, `Displacement`, `AmbientOcclusion`, `Metalness`, `Opacity`; plus a preview image and, per third-party reports, `.mtlx` and other scene files.
- v2 (frozen): `https://ambientcg.com/api/v2/full_json?q=&type=Material&include=downloadData&limit=`; paths `foundAssets[].assetId`, `.displayName`, `.dataType`, `.downloadFolders.default.downloadFiletypeCategories.<cat>.downloads[].{attribute, fullDownloadPath, fileName}`. Note v2 says `attribute` (singular) and `Material` (capital); v3 says `attributes` and `material`.

### Check script to run once the hosts are allowed

```bash
UA='blender-textures-skill/1.0 (API format check)'
curl -s -A "$UA" 'https://api.polyhaven.com/files/wood_table_001' | python3 -c "
import sys,json; d=json.load(sys.stdin)
print('top keys:', list(d))
m=d.get('Diffuse') or {}; print('Diffuse resolutions:', list(m)); print('2k formats:', list(m.get('2k',{}))); print('leaf:', m.get('2k',{}).get('jpg'))
print('blend 1k include:', list(d['blend']['1k']['blend'].get('include',{}))[:4])"
curl -s -A "$UA" 'https://api.polyhaven.com/info/wood_table_001' | python3 -m json.tool | head -40
curl -s -A "$UA" 'https://ambientcg.com/api/v3/assets?id=Wood051&include=title,dimensions,maps,downloads' | python3 -m json.tool | head -60
curl -s -A "$UA" 'https://ambientcg.com/api/v3/assets?q=studio&type=hdri&limit=2&include=title,downloads' | python3 -m json.tool | head -60
curl -sI -A "$UA" 'https://ambientcg.com/get?file=Wood051_1K-JPG.zip' | grep -i -E '^(HTTP|location)'
```

The last line downloads nothing (`-I` is a HEAD request); it shows the redirect host. To see the zip's member names without saving it, a ranged read of the zip directory is needed, or one 1K download by the user.

---

## Differences from fetch_textures.py

File: `/home/user/blender-art-skills/skills/blender-textures/scripts/fetch_textures.py`. "Matches" means it agrees with the sources above, not with a live response.

| Line | What the script assumes | What the sources show | Verdict |
|---|---|---|---|
| 14 | `User-Agent: blender-textures-skill/1.0`, "both sites ask" | Poly Haven requires a unique UA or Referer and recommends `Name/1.0 (link; purpose)`. No ambientCG rule found | Matches for Poly Haven. The comment is unproven for ambientCG |
| 15 | ambientCG base `/api/v3` | v3 is current; v2 frozen | Matches |
| 16 | Maps `Diffuse, nor_gl, Rough, Metal, AO, Displacement, arm` | All seven are real keys with that case | Matches. Missing: a fallback when there is no `Diffuse` (`col_1`, `col_2`, `col_03` or any key starting `col`/`diff`), and `nor_dx` when there is no `nor_gl` |
| 17, 24, 29 | Reads the whole file into memory, cap 400 MB | Each file leaf carries `size` (Poly Haven) and each download carries `size` (ambientCG) | Works, but the size is known beforehand: check it and refuse before downloading. A 24k EXR is 2.4 GB |
| 26 | 400 and 404 mean "no asset with that name" | Poly Haven answers both as HTML text for a bad or unknown ID; search answers 429 (`Retry-After`) and 503 | Matches for `/files`. 429 and 503 get no special message |
| 36 | `GET /assets?type=textures|hdris`, object keyed by slug | Correct; `type` or `t` | Matches. The list is about 2.4 MB and is fetched on every search; it is cacheable for 12 hours with an ETag. `/search?q=&t=` now gives a ranked list |
| 37 | Fields `name`, `category`, `tags`, `categories` | `category` is one path string; `categories` is deprecated but still returned | Matches |
| 39 | `download_count`, `dimensions` | Present; `dimensions` is `[mm, mm]` for textures, absent for HDRIs | Matches |
| 40-41 | `GET {ACG}/assets?q=&type=material|hdri&limit=&include=title,dimensions`, list under `assets` | Same parameter names and lower-case types in two v3 clients | Matches. Two weaknesses: all words must match on ambientCG, so "oak planks" can return nothing (retry with single words); `totalResults` and `sort` are ignored |
| 42 | `a['id']`, `a.get('title')`, `a.get('dimensions')` | `id`, `title`, `dimensions {width,height,depth}` | Matches in shape |
| 49-52 | `_metres`: any number over 50 is millimetres, otherwise metres | Poly Haven is always millimetres. ambientCG's unit is unconfirmed (the site shows metres) | Risk. A Poly Haven macro texture under 50 mm would print as metres. If ambientCG uses centimetres, a 200 cm texture prints as "0.2 m". Convert per site, not by guessing |
| 65 | `GET /files/{id}` | Correct | Matches |
| 66-69 | HDRI: `files['hdri'][res]['hdr']` | `hdri/<res>/<hdr|exr>` | Matches |
| 71-72 | Case-insensitive match of map keys | Keys are mixed case | Matches, and safer than exact matching |
| 73 | Drops `arm` when `Rough` exists | `arm` repeats AO, roughness and metal | Matches |
| 75-77 | `files[map][res][fmt]`, falls back to `png`, then anything | `<map>/<res>/<jpg|png|exr>` | Matches. Quality point: `Displacement` and `nor_gl` are better as PNG than JPG |
| 78 | Verifies `md5` | Field exists on every file | Matches |
| 82 | `GET {ACG}/assets?id=<id>&include=downloads`, first of `assets` | Same call in ThreeNative (with `limit=1`) | Matches. It does not check that `assets[0]['id']` equals the ID asked for; the v2 client does that check |
| 83-84 | `downloads[].attributes` upper-cased; picks `2K-JPG`, else `2K` | Materials: `1K-JPG`, `2K-PNG`. HDRIs may be plain `4K`. 3D models: `HQ-2K-PNG` | Matches for materials and probably HDRIs. With the default `--format jpg`, an HDRI works only through the `2K` fallback |
| 85 | Downloads `d['url']` | `https://ambientcg.com/get?file=...` redirects to `acg-download.struffelproductions.com` | Works with urllib, but a second host must be reachable |
| 86-90 | Zip: keeps every `.jpg .png .exr .hdr` by bare name | The zip holds `NormalGL` and `NormalDX`, and a preview image named after the asset | Works, but it saves the preview and both normals. The current working-tree `pbr.py` ignores the preview; the committed one (e4f0e5a) took it as the "metal" map for assets named `Metal...` (see Pitfalls) |
| 91 | Non-zip: file name is `basename(url path)` | The path is `/get`; the name is in `?file=` | Bug: the file would be saved as `get` with no extension. Use the `file` query value |
| 92 | Page `https://ambientcg.com/a/<id>` | The API's `url` field uses the same form | Matches |
| 95 | Record: `from, page, license, resolution, date` | Other tools also keep authors, the file hash and the licence URL | Add `authors` (Poly Haven `authors` keys), `files_hash` or md5s, and the licence page URL |

Not in the script at all: the Poly Haven `/search` endpoint; reading `size` before download; `Retry-After`; ambientCG's `sort`; any note that the Poly Haven credit duty applies to tools that show its content.

---

## Gaps or errors in sources.md

File: `/home/user/blender-art-skills/skills/blender-textures/references/sources.md`.

Nothing in the table is contradicted outright. One row is out of date, and several things are missing.

1. **Fab / Megascans row is out of date.** It says only "Fab Standard License, needs an Epic account". Since 5 November 2026 the whole Megascans library (over 23,000 assets) is reported free again, with AI training allowed for Megascans and Megaplants. The row should also say that terms depend on when and where an asset was obtained (old Quixel/Bridge terms, Fab 2024 claims, 2025 purchases). "Bundle: No" still looks right but I could not read the licence text.
2. **Poly Haven row:** correct, but add that the API terms changed on 18 July 2026 to allow commercial use with no licence, because many pages still say the opposite; that a Referer works in place of a User-Agent; and that the logo is not CC0.
3. **ambientCG row:** "API v3" is right. "More than 2,000 materials" is unchecked. Add that v2 `full_json` is frozen, and that preview renders are CC0 too.
4. **Blocked-hosts paragraph is incomplete.** ambientCG downloads redirect to `acg-download.struffelproductions.com`; thumbnails come from `acg-media.struffelproductions.com` and `cdn.polyhaven.com`. A user who allows only the three hosts listed will still see ambientCG downloads fail.
5. **3D Valley row:** consistent with what I found. Worth adding: maps are served at 1K and 2K only; the MCP signs in with OAuth (no key to paste) while the REST API uses a Bearer key; free limit 1,000 requests an hour.
6. **ShareTextures row:** consistent. Its terms name the penalty (IP blocking, DMCA notices) and say the licence holds only for files downloaded from the site itself, which is the reason for "Bundle: No".
7. **Texturelabs row:** the AI clause is confirmed by search; the redistribution wording is confirmed only through a third-party review.
8. **TextureCan and 3DTextures.me rows:** consistent. 3DTextures.me's free files are 1K and sit in Google Drive folders.
9. **Missing sites:** cgbookcase (CC0, no direct download), Kenney (CC0, robots.txt reported to block AI agents), Poly Pizza (CC0 and CC-BY mixed, free key, 3,000 requests a month), Sketchfab (per-model licences, own token), Smithsonian (CC0 where marked), BlenderKit (CC0 or Royalty Free), Poliigon free tier, Textures.com free tier, FreePBR (reported non-commercial), OpenGameArt (per upload).
10. **Missing topic: MCP servers.** The file mentions only 3D Valley's. There is no guidance on which servers exist, that several share the name "blender-mcp", that `execute_blender_code` runs arbitrary Python, on telemetry, or on pinning versions.
11. **Missing topic: Blender's own online libraries.** Blender 5.2 added remote asset libraries and Poly Haven serves one for 5.3+, which needs no script and no MCP server.
12. **Missing rule: `robots.txt`.** The file says not to click through sites that forbid automated downloads; two widely used CC0 sites (Kenney, OpenGameArt) are reported to forbid AI agents in `robots.txt` although their licences are open.
13. **"Checked at the sites in December 2026"** cannot be confirmed or denied from this session; the Fab row suggests at least that row was not re-read after 5 November 2026.
