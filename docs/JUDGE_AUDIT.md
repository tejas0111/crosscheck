# Crosscheck Hackathon Audit Report
Generated: 2026-12-31T16:xx:xx

## INSTABOX LINKS (14 found across all live pages)

All 14 instabox links point to the same external service:
`https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech`

**Landing page (/):**
- See the March dispute → `.../api/runs/run_9be9faf8b3f3-p2/report`
- Replay both attempts → `.../verify?run=run_9be9faf8b3f3-p2`
- Compare SQL in the log → `.../api/runs/run_9be9faf8b3f3-p2/events.json`
- Inspect the revenue run → `.../console?run=run_31960e12fefa&still=1`
- Read the AOV report → `.../api/runs/run_f937de1c17e2/report`

**Console (/console.html):**
- recorded online dispute → `.../api/runs/run_9be9faf8b3f3-p2/report`
- first-pass revenue bundle → `.../api/runs/run_31960e12fefa/bundle`
- the tamper lab for that run → `.../verify?run=run_9be9faf8b3f3-p2`
- the runs page → `.../runs`

**Demo (/demo/):**
- Read the ruling → `.../api/runs/run_9be9faf8b3f3-p2/report`
- Compare SQL → `.../api/runs/run_9be9faf8b3f3-p2/events.json`
- Replay both attempts → `.../verify?run=run_9be9faf8b3f3-p2`
- Download both attempts → `.../api/runs/run_9be9faf8b3f3-p2/bundle`
- Extraction error → `.../api/runs/run_f937de1c17e2/report`

**Guide getting-started (/guide/getting-started/):**
- recorded online dispute → `.../api/runs/run_9be9faf8b3f3-p2/report`
- first-pass revenue bundle → `.../api/runs/run_31960e12fefa/bundle`
- the tamper lab for that run → `.../verify?run=run_9be9faf8b3f3-p2`
- the runs page → `.../runs`

## BROKEN / CONCERNING FINDINGS (5)

### P0: Judge cannot test / dead link prominent / visible instabox
1. **console.html shows "Nothing on the docket yet"** - the happy path cannot be tested. The docket is idle, no run is loaded, and the "awaiting a verified claim" message is the only content. A judge starting from the console cannot run a protocol.
2. **Console input not interactable** - the question input textarea exists at y=749 (below visible viewport on many screens) and cannot be focused or filled by Playwright. Multiple retry attempts all failed with "element is not visible".
3. **verify.html has no receipt loaded by default** - the page shows "Loading a real receipt..." with no way to load one without clicking "Load latest verified run", which then doesn't appear to populate any visible receipt content.

### P1: Broken workflow or confusing state
4. **demo/ page shows 0 run items** - the runs history table has 0 rows. Historical run IDs (`run_9be9faf8b3f3-p2`, `run_f937de1c17e2`, `run_31960e12fefa`) referenced throughout the site are not findable on this page. The runs are loaded dynamically, and the static page provides no fallback.
5. **Railway backend vs instabox service mismatch** - The GitHub Pages site references historical runs and instabox URLs on `8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech`, while the Railway backend (`crosscheck-production-0a59deea.up.railway.app`) only contains 1 run (`run_bcd4d058b61b`). The site's reference runs exist on a different service, creating uncertainty about data consistency.

### P2: Polish
6. **Mobile/desktop visual inconsistencies** - several pages have overlapping/clipped content where instabox links appear inline with body text, and the "See the March dispute" link text with a ↗ arrow suggests it's treated as an external link but sits within body copy.

## VERIFIED WORKING
- GitHub Pages site loads and renders correctly at `https://tejas0111.github.io/crosscheck/`
- Railway backend API returns run data at `https://crosscheck-production-0a59deea.up.railway.app/api/runs`
- The site architecture (protocol, roles, receipt system) is coherently designed
- All CSS/HTML structures are well-formed (no parse errors)
- The film asset (`assets/launch-v2.mp4`) is linked and accessible
- The launch film and walkthrough videos are present

## ARTIFACTS
- Detailed audit logs and screenshots: `/data/tmp/audit-results/` and `/data/tmp/audit-results3/`
- JUDGE_AUDIT.md: `/data/workspace/zyrelyx-hackathon/docs/JUDGE_AUDIT.md`
- Console screenshots: desktop and mobile (in audit artifact dirs)
- Key URLs referenced:
  - Landing: https://tejas0111.github.io/crosscheck/
  - Console: https://tejas0111.github.io/crosscheck/console.html
  - Verify: https://tejas0111.github.io/crosscheck/verify.html
  - Demo: https://tejas0111.github.io/crosscheck/demo/
  - Instabox service: https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech
  - Railway backend: https://crosscheck-production-0a59deea.up.railway.app

## GAPS - Unexplored / Cheapest Next Test
- **Test instabox service health**: `curl -fsS https://8000-agq3geder2ss5x7dtbcrws2h7y.instabox.tech/api/runs/run_9be9faf8b3f3-p2/report` - is the service up?
- **Test Railway run API**: Already confirmed 1 run exists (`run_bcd4d058b61b`). Can we list all runs?
- **Test console with actual run**: Open the console with a `?run=` query parameter, e.g., `console.html?run=run_31960e12fefa`
- **Test verify.html with a known receipt**: Try loading the sample receipt JSON from `/assets/sample-receipt.json`
- **Mobile viewport check**: Use `curl` + `scripts` to render phone viewport and check for clipping of instabox links
