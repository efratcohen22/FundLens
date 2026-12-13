---
name: ui-ux-design
description: FundLens web interface conventions. Use when changing pages, components, charts, wording or colors in frontend/src, or the look of the Power BI report.
---

# Interface design in FundLens

## Guidelines
- The idea behind the design is the audited figure: every metric carries an evidence mark. Full circle is supported, half circle is a proxy, dashed circle is not in the data.
- Never show a zero, a dash or a blank for an unsupported metric. Write "Not in the data" and link to the reason.
- Fade bars for incomplete months and for groups under 30 campaigns, and explain it in the legend.
- Filters live in the URL, so a view can be shared and the back button works.
- Every chart has a table view and a text summary for screen readers.
- One color per meaning: teal for individuals, blue for matching, ochre for attention.

## Validation rules
- `npm run lint`, `npm test` and `npm run build` pass.
- `pytest tests/e2e` passes with `FUNDLENS_E2E=1`: no axe violations, no console errors, no sideways scroll at 390 px.
- Look at a screenshot of each changed page at desktop and phone width.

## Conventions
- Schibsted Grotesk for headings and figures, Public Sans for text. Color tokens are in the Tailwind theme.
- US English, sentence case, en-US dates. Formatting goes through `src/lib/format.ts`.
- Loading, empty and error states come from `src/components/states.tsx`.
