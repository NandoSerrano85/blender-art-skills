# Free textures: what you may do with them

Checked at the sites in December 2026. Terms change, so open the page again before a commercial release. "Bundle" means giving out the texture files themselves, for example inside a template, an asset pack, a skill or a public repository. A picture, a video or a finished game made with them is not bundling, except where noted.

| Site | Terms | Script it? | Bundle the files? |
|---|---|---|---|
| [Poly Haven](https://polyhaven.com) | CC0. Photographed textures, HDRIs, models | Yes, [open API](https://polyhaven.com/our-api): name your app in the User-Agent. An app that shows its live content must say it is from Poly Haven | Yes |
| [ambientCG](https://ambientcg.com) | CC0. More than 2,000 materials, decals, HDRIs | Yes, API v3 | Yes |
| [TextureCan](https://www.texturecan.com) | CC0. Up to 4K. A few contain brand marks: avoid those | By hand | Yes |
| [3DTextures.me](https://3dtextures.me) | CC0. Good for stylised and sci-fi. 4K and source files are for supporters | By hand | Yes |
| [3D Valley](https://3dvalley.com/textures) | Each file is CC0 (it collects Poly Haven, ambientCG, cgbookcase, TextureCan). The collection, its previews and descriptions are not | Yes, with a free account key or its MCP server; not in bulk. An app that shows its results must credit it with a link | The single files, yes. Not a copy of the library |
| [ShareTextures](https://www.sharetextures.com/p/license) | **Not plain CC0**, although it is often listed so: "custom CC0" with limits. Commercial use is fine, no credit needed | **No** automated downloads or hotlinks | **No**, unless they agree in writing |
| [Texturelabs](https://texturelabs.org/terms/) | Own terms. Commercial use is fine, printed clothing included when the texture is part of a design. Grunge, paper, scratches: overlays, not PBR sets | By hand | **No.** Not in templates, materials, packs or in 3D models from which it can be taken out. Not for training or assisting AI image generators |
| [Fab, with Quixel Megascans](https://www.fab.com) | Fab Standard License, needs an Epic account. Commercial use in any engine | By hand or their plugin | **No** |

How to choose: take Poly Haven or ambientCG unless they lack what you need. They cover most real surfaces, and nothing can go wrong later. For anything that will be sold as an asset, or put in a public repository, use only CC0 files.

An AI agent should not click through a site that forbids automated downloads. Give the person the page and the name of the texture, and ask for the zip.

`fetch_textures.py` writes `SOURCES.json` beside the files: where each came from, its licence and the date. Do the same by hand for the rest. It takes a minute now and an afternoon later.

If the downloads are refused with a network error, the computer or the assistant's workspace blocks these addresses: `api.polyhaven.com`, `dl.polyhaven.org`, `ambientcg.com`. Ask the person to allow them or to download the zip; do not look for a mirror.
