# TrackTurn design tokens (v1)

Working brand name: **TrackTurn**  
Product: always-on-top FL Studio sidecar — drop a loop → key/scale → chords → MIDI.

## Color palette (from user swatch)

Sampled from the provided cream–orange strip:

| Token | Hex | Role |
|-------|-----|------|
| `--tt-orange-deep` | `#CC5500` | Primary text accents, strong CTAs, focus rings |
| `--tt-orange` | `#FF7C1F` | Primary buttons, active chord highlight |
| `--tt-orange-soft` | `#FFAC71` | Secondary chips, progress / confidence fills |
| `--tt-cream-peach` | `#FFDCC3` | Panels, chord strip background, soft dividers |
| `--tt-cream` | `#FFF4EC` | App chrome / window background |

Supporting neutrals (for contrast on cream):

| Token | Hex | Role |
|-------|-----|------|
| `--tt-ink` | `#2A1A0F` | Primary body / brand text |
| `--tt-ink-muted` | `#6B4E3D` | Labels, meta, confidence scores |
| `--tt-border` | `#E8C4A8` | Hairlines, drop-zone outline |

## Typography

Avoid generic Inter/Roboto and the “cream + terracotta serif” cliché.

| Role | Family | Notes |
|------|--------|-------|
| Brand / display | **Syne** | “TrackTurn” wordmark — geometric, modern |
| UI body | **DM Sans** | Compact labels, chord names, buttons |
| Mono / MIDI | **IBM Plex Mono** | MIDI numbers, file paths, BPM |

## Sidecar layout (target)

Fixed-size always-on-top window (460×700) so switching states never changes its height.
Below the header, two views share one stage and cross-fade:

1. **Header** — TrackTurn wordmark, pin (keep on top) and close buttons
2. **Drop view** (idle / processing) — instrumental `.wav` / `.mp3`; while analyzing, a ring orbits the icon and a progress line steps through pitch → key/scale → chords
3. **Results view** (ready)
   - File bar — file name + Replace
   - Key + scale — best match, confidence bar, close alternatives as chips
   - Chord strip — four chord cards with time ranges
   - Controls — BPM stepper, ½ bar / 1 bar grid toggle
   - Export MIDI — pinned to the bottom

Mockup: `ui/trackturn-sidecar-mockup.html` (serve with `python -m http.server 8765 --directory ui`).

## Motion

- Animate only `opacity` and `transform` (no width, height, or blur on large areas).
- One easing curve `cubic-bezier(0.22, 1, 0.36, 1)`; speeds 160 ms (hover/press), 300 ms (fades), 560 ms (movement).
- Use CSS transitions driven by `data-state` so animations stay interruptible (Replace mid-reveal reverses cleanly).
- Results stagger in ~70 ms apart; chord cards ~60 ms apart; confidence bar fills via `scaleX`.
- Buttons press to `scale(0.96)`; changing labels fade out, swap, and fade back in.
- Respect `prefers-reduced-motion`.

## Design skills used

Installed locally for the agent under `.agents/skills/` (not committed; sources pinned in `skills-lock.json`):

| Skill | Source | Used for |
|-------|--------|----------|
| make-interfaces-feel-better | jakubkrehel/make-interfaces-feel-better | Motion timing, press feedback, tabular numbers, concentric radii |
| impeccable | pbakaus/impeccable | Overall visual polish and typography choices |
| ui-ux-pro-max (+ design, design-system, ui-styling, brand, banner-design, slides) | nextlevelbuilder/ui-ux-pro-max-skill | Palette / layout guidance, accessibility checks |
| antislop (+ ui, code, copywriting, human, layoutmobile, pixel) | miqdadbadjuber/anti-slop | Avoiding generic "AI-looking" UI, copy, and comments |
| stageshow | benjitaylor/skills | Faux product UI for demos |

Some of these were flagged Medium/Critical by the installer's security scan, which is another reason they stay out of the repo.
