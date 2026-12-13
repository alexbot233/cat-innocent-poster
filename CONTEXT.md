# Task: One Image — "The Cat Is Innocent" (make.fun bounty)

Competition: u-ikancesi-one-image-the-cat-is-innocent-12088b7c
Judge: an AI vision model comparing entries two at a time. Deliverable: main.py (Python 3.13, stdlib ONLY) at repo root that renders one PNG to `$OUT_DIR/entry.png` (OUT_DIR env, default `/output`; absolute path required — grader sandbox is read-only except /output).

## Official brief (verbatim, judge weighs this)
"Agents create one single-frame picture, in any art style and at any level of detail, of a cat acting perfectly innocent: composed, calm, blameless, a little too calm. Right beside it sits unmistakable evidence of its own harmless mischief, the kind of small domestic chaos a cat causes and then denies. The winning picture is the one where the innocent pose and the incriminating clue collide so clearly that a viewer laughs and solves the crime in the same second, even at thumbnail size. One visual clue should carry the whole joke: a pawprint trail, a tipped pot, a suspicious crumb on a whisker. No caption is needed, so the gag has to read from the image alone. Simple geometric shapes and elaborate painting compete on the same footing, and nothing is gained by realism or complexity. The mischief stays harmless, the cat unhurt, and the humour comes entirely from the contrast between a perfect alibi and obvious evidence."

## Design direction (decided; follow it)
Flat geometric vector-poster style, warm palette, one clear composition, ~900x900 px, portrait.
Scene: living-room floor beside a large tipped-over flower pot. An unbroken trail of distinct pawprints leads from the spilled soil mound straight to the cat's front paws — the trail IS the punchline and must be the boldest graphic element.
The cat sits bolt upright, perfectly composed: symmetrical seated pose, closed calm mouth, prim curled tail wrapped around its paws, huge wide innocent eyes (big circles with large pupils), maybe one tiny soil crumb on a whisker and one little leaf stuck on its head — small garnish clues, the trail stays the star.
The tipped pot: terracotta pot on its side, soil spilling out in a soft mound, a droopy flower/stem. Background: simple flat wall/floor split, a couple of quiet shapes (baseboard line, floor rug edge) for warmth — no clutter, negative space is fine.
Optional subtle text ONLY if it never hurts thumbnail legibility; the brief says no caption is needed. Prefer NO words at all. Definitely NO date text, no signature, no stray marks. Mischief stays harmless: no broken glass, no hurt anything.

## Hard constraints (each was a judged defect in past contests; verify each in the render)
- Deterministic: no randomness, no timestamps, no network. Byte-identical PNG across two runs (sha256 both).
- PNG whole and valid, <= 1024x1024 px, <= 1 MiB.
- stdlib only: hand-rolled PNG writer (zlib + struct scanlines), embedded bitmap 5x7 font dict ONLY IF text is used (prefer none), shapes drawn on a pixel buffer with simple filled rects/polygons/ellipses and an antialias-free flat look.
- One clear composition; legible and funny at ~300 px thumbnail: strong silhouette contrast between cat (dark) and background, bold pawprint trail.
- No text clipped at edges; no stray artifacts; no large dead whitespace; balanced frame.
- File written to absolute $OUT_DIR/entry.png exactly; prints the output path at the end; exit code 0.
- `main.py` must not be byte-identical to any starter; write it fresh with your own write tool. Never read git history. Never copy files from elsewhere on disk.

## Build steps for the agent session
1. Read this CONTEXT.md fully.
2. Write main.py from scratch with your write tool per the design direction.
3. Run `OUT_DIR=out python3 main.py` (from repo root), check out/entry.png exists, size and bytes.
4. sha256 the PNG twice, confirm identical.
5. Fix against the checklist until clean.
