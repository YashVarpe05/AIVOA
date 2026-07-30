# AIVOA Complaints Design System

## Intent

A QA associate works under bright office lighting during a time-sensitive deviation triage, scanning dense batch details while preserving an audit trail. The interface therefore uses a light, restrained product palette, compact information density, and a clear visual split between source conversation and controlled record.

## Color

All implementation colors use OKLCH tokens.

- Background: pure white for the controlled record surface.
- Secondary surface: a very light mineral-teal neutral for the copilot workspace and supporting controls.
- Ink: near-black teal-tinted neutral with at least 7:1 contrast on the page background.
- Primary: AIVOA blue-violet around hue 265, reserved for primary actions, focus, active workspace tabs, and AI-authored field indicators.
- Brand mark: the current cyan angular rising-arrow mark from AIVOA's public QMS product.
- Accent: dark coral-red around hue 25, reserved for critical risk and destructive/error states.
- Semantic colors: explicit success, warning, error, and information roles. Color is always paired with a label or icon.

## Typography

Google Inter is the only family, matching the assignment and the conventions of a data-dense product interface. The fixed type scale is 12, 13, 14, 16, 18, 22, and 28 px. Labels use 12-13 px medium weight; body and controls use 14 px; the page title uses 22-28 px depending on viewport. Tabular numbers use Inter's tabular numeral feature.

## Layout

- Desktop: a roughly 60/40 split between the scrollable complaint record and fixed-height copilot panel, matching the reference workflow.
- Tablet: record and copilot remain beside one another where space permits, then become explicit workspace tabs.
- Mobile: record and copilot become tabs so neither panel is squeezed into an unusable column.
- Spacing uses a 4 px base scale: 4, 8, 12, 16, 24, 32, and 48 px.
- Form sections use dividers and whitespace rather than nested cards.

## Components

- Read-only AI-managed fields with visible source state and a brief update highlight.
- Risk classification uses labelled badges plus plain-language rationale.
- Chat composer supports prompt submission and document upload from one control group.
- Activity trace exposes LangGraph stages without overwhelming the primary workflow.
- Buttons use one 8 px radius vocabulary; panels and dialogs use 12-16 px maximum.

## Interaction and Motion

State transitions run for 150-220 ms with an ease-out curve. Newly changed fields receive a short background wash and "Updated by copilot" announcement. Document processing uses specific progress copy. Reduced-motion users receive instant state changes with no translation effects.

## Content

Copy is concise, specific, and appropriate for regulated work. Risk output is labelled as an AI recommendation for QA review. Errors explain what happened and the next recovery action. No placeholder or novelty copy appears in the submission build.
