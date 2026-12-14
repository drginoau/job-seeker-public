# CV templates (code-generated, layout-identical to the current PDFs)

```
CV Template/
  CV.yaml               content of the industry CV
  CV Research.yaml      content of the academic CV
  Render.py             generator (reportlab) -> PDF
  out/                  rendered PDFs
```

## Render

```
cd /workspace/CV Template
python3 Render.py CV.yaml out/CV.pdf
python3 Render.py CV Research.yaml "out/CV Research.pdf"
```
It prints the page count. For a job, copy the yaml
(e.g. `cp CV.yaml "jobs/123 Acme/cv.yaml"`), edit the copy, render to
`.../CV - Acme.pdf`. Never edit CV.yaml / CV Research.yaml for a single job.

PDFs use the built-in Helvetica, Helvetica-Bold, and Helvetica-Oblique fonts, and a plain bullet.
To use your own Arial files instead, set `JOB_SEEKER_FONT_DIR` to a folder that contains
`Arial.ttf`, `Arial Bold.ttf`, and `Arial Italic.ttf`, or set `cv_font_dir` in `Config/Config.yaml`
to that folder. If the folder or any of those files is missing, rendering stays on Helvetica.
Do not commit the font files; `CV Template/Fonts/` is gitignored.

## The only three things a writer changes

1. **Summary** - replace the text under `summary: >-` (one paragraph; line breaks in the
   yaml do not matter, the renderer wraps and justifies it). Keep the source brackets,
   e.g. `(Point 1 in Northwind)`. Do not use `*` in plain text (it is markup, see below).
2. **Skills order** - in `skills.lines`, reorder the entries inside each `items: [...]`.
   Do not add or delete items. The line is printed as `Label: a, b, c.`
   (comma-joined, full stop added). Line order (Software / Programming / Others) can
   also be swapped by moving the whole `- label:` block.
3. **Bullet order** - inside one entry's `bullets:`, move whole `- ...` items up/down.
   Do not edit bullet text; do not move bullets between entries; do not reorder entries
   or sections. A bullet that is a mapping (`- text: ...` with `metrics:`/`subs:`, e.g.
   the publications bullet in CV Research.yaml) moves as one block.

**Skills under Summary** (pending global change, default OFF = current layout):
set `skills_under_summary: true` in the yaml, or pass `--skills-under-summary`
(`--skills-bottom` forces the current layout). The `- skills` line inside `sections:`
marks where Skill sits when the flag is off. Page breaks are recomputed: an entry is never
split, and a heading always stays with its first entry (with the flag on, the Research CV
pushes "Industrial Experience" to page 2).

**Highlight changes** (`--highlight`, default OFF): paints yellow behind yaml-marked text so a
reviewer sees what changed. Marks: `summary_highlight: true` (top level), `highlight: true` on a
`skills.lines` entry, or a bullet written as `- text: "..."` + `highlight: true`. Without the flag
the marks are ignored and the output is pixel-identical to before, so render the same yaml twice
for a marked and a clean copy.

## Markup / fields
- `**bold**`, `*italic*` inside text (used in the publication lines). Helvetica-Oblique
  draws italics. If you point at your own Arial files, italics come from `Arial Italic.ttf`.
- `metrics: word` (on an entry or a bullet) = text Word originally set: 10pt advance widths
  under 10.08pt glyphs, and justified lines may squeeze spaces to 75%. Pair kerning
  is applied only when your Arial files include a kern table.
  Default (`full`) = text re-set later by the PDF editor. Keep the flags as they are; new
  text (e.g. a new Summary) uses `full`.
- `quirks:` measured oddities of the originals, kept for a one-to-one match:
  `contact_x`/`name_x` (line not exactly centred), `summary_right` (CV summary justified
  to 506.39 instead of 505.04), `nudge` (per-block vertical offsets in pt, keyed by section
  title, `<role>/role`, `<role>/bullets`). All are optional; deleting them gives the clean
  default layout (differences < 1.4pt). When the Summary is rewritten, `summary_right` may
  stay (edge lines up with the heading rule) or be deleted (edge lines up with bullets).

## Text vs the Word originals

The renderer uses plain semicolons, hyphens, and normal spaces. Layout quirks in the yaml
are optional; delete them to use the clean default. The sample CV is fictional.
