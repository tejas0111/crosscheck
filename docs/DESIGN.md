# Design direction - "The Docket"

Crosscheck is a courtroom for numbers, so the interface borrows from the one visual
language people already associate with evidence and verdicts: **the legal docket and the
paper receipt**, not the usual dark-mode AI dashboard.

## Principles

1. **Evidence over decoration.** Every number on screen is attached to the method that
   produced it. If a number has no artifact, it does not render.
2. **One verdict at a time.** The screen has a single emotional focus: the current claim and
   whether it survived. Everything else is supporting material.
3. **Paper, not glass.** Warm paper and ink, ruled lines, stamps. The contrast with every
   other submission (dark gradients, neon) is itself memorable.
4. **Motion means meaning.** Things move only when a verdict changes. No ambient animation.

## Palette

| Token | Hex | Use |
| --- | --- | --- |
| `--paper` | `#F7F3EC` | page background |
| `--paper-2` | `#EFE9DE` | cards, receipt body |
| `--ink` | `#16130F` | primary text |
| `--ink-2` | `#6B6157` | secondary text |
| `--rule` | `#D8CEBD` | hairlines, rules |
| `--dispute` | `#B23A22` | disputed verdict, the wrong number |
| `--verdict` | `#1E5B45` | accepted verdict, verified number |
| `--stamp` | `#A67C2E` | rubber stamp, receipt seal |
| `--wash` | `#E9E0CC` | highlight for the adjudicator's ruling |

Contrast: ink on paper is 15.8:1; `--verdict` on paper is 7.4:1; `--dispute` on paper is 5.1:1;
all pass WCAG AA for normal text.

## Type

| Role | Family | Notes |
| --- | --- | --- |
| Display / verdicts | **Fraunces** (variable serif) | loaded locally, `font-display: swap` |
| Evidence, SQL, numbers | **IBM Plex Mono** | tabular numbers, always monospace so digits align |
| UI, body | **Inter** | fallback to system sans |

Numbers are set in mono and `font-variant-numeric: tabular-nums` so a changing value does not
shift the layout. Verdict words are display serif, all-caps, tracked +0.08em.

## Spacing and layout

Scale: 4, 8, 12, 16, 24, 32, 48, 64, 96 px.

Desktop (>= 1080px): three columns - **Docket rail** (280px, run metadata and actors),
**Transcript** (fluid, the event cards), **Receipt** (360px, the answer and seal).
Tablet: two columns, receipt moves under the transcript. Mobile 375px: one column, the
receipt becomes a sticky bottom sheet that expands.

## Signature element

**The Stamp.** A rotated rubber stamp (VERIFIED / DISPUTED / ESCALATED) with a slightly
irregular edge, a short hash under it, and a 320ms "thump" animation
(`scale 1.25 -> 1`, `rotate -8deg`, cubic-bezier(.2,.9,.25,1.2)). It is the only large motion
in the product, and it appears exactly when the verdict changes. The receipt ends in a
perforated tear edge with the seal.

## Motion

- Durations: 160ms (micro), 240ms (cards), 320ms (stamp).
- Easing: `cubic-bezier(.22,.61,.36,1)` for entries; a slight overshoot only for the stamp.
- Event cards enter with 8px rise + fade, staggered 40ms, capped at 6 cards.
- The number only appears after the verdict; it counts up in 400ms in mono.
- `prefers-reduced-motion`: all transforms removed, opacity transitions kept at 0ms.

## Accessibility

Semantic landmarks, one `h1`, `aria-live="polite"` on the verdict region, focus-visible rings
in `--stamp`, full keyboard operation (arrow keys move the docket, Enter opens a card),
never colour alone (verdicts carry words + icons + stamps), and a contrast-checked palette.

## Anti-patterns avoided

Default violet gradients, three-card feature heroes, stock icon sets, glassmorphism,
fake terminal windows, filler copy like "revolutionize" - and any chart the data does not
actually support.
