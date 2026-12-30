# Dokus design system

Read this before creating or changing any screen. The token values live in
[`frontend/app/assets/css/tokens.css`](frontend/app/assets/css/tokens.css), which is what the app
runs; if this file and that one ever disagree, `tokens.css` wins and this file gets fixed.
The original clickable prototype is in [`docs/design/prototype.html`](docs/design/prototype.html)
(open it in a browser).

## 1. Idea: a document analysis desk

Cool neutral paper, ink, ruler, annotation margin, rubber stamp. The app is an instrument for
checking documents, so it reads like one.

- The page is the **desk** (`--c-desk`); content sits on **sheets** (`.sheet`).
- Depth comes from paper on the desk. No floating shadows: sheets get a 1px outline. Only dialogs
  and toasts lift.
- **One action colour** (ink blue). Every other colour means status.
- Human edits look like a pencil annotation (dashed, violet, ✎), so they are never confused with
  what the AI extracted.
- Final states are stamps: concluído, rejeitado, falhou.

## 2. Colour

Name colours by role. Never write a hex value in a component.

| Token | Light | Dark | Role |
|---|---|---|---|
| `--c-desk` | `#eef0f1` | `#0f1114` | Page background |
| `--c-sheet` | `#ffffff` | `#181b1f` | Reading surfaces |
| `--c-sheet-sunk` | `#f5f6f7` | `#1e2227` | Headers, footers, recessed areas |
| `--c-sheet-hover` | `#f0f2f4` | `#23282d` | Hover |
| `--c-ink` | `#15181c` | `#eceef0` | Main text |
| `--c-ink-2` | `#434a52` | `#b9bfc6` | Secondary text |
| `--c-ink-3` | `#5f6770` | `#8f97a0` | Metadata, labels |
| `--c-rule` | `#d6dadd` | `#2e3339` | Lines and outlines |
| `--c-rule-strong` | `#aab1b8` | `#4a5159` | Control borders |
| `--c-tick` | `#c3c9ce` | `#3a4047` | Ruler ticks |
| `--c-action` | `#2140a6` | `#8ea6ff` | Primary button, links, focus |
| `--c-action-hover` | `#19318a` | `#aabcff` | |
| `--c-action-active` | `#132669` | `#c3d0ff` | |
| `--c-action-on` | `#ffffff` | `#0b1433` | Text on the action colour |
| `--c-action-soft` | `#e7ebf7` | `#1c2442` | Drag-over background |
| `--c-highlight` | `#fff2b8` | `#4a3f12` | Marker on the original text |
| `--c-scrim` | 48% ink | 62% black | Dialog backdrop |

Each status has three tokens: text (`--c-x`), background (`--c-x-bg`) and border (`--c-x-line`).

| Status | Light text / bg / line | Dark text / bg / line | Used for |
|---|---|---|---|
| `success` | `#1b6a38` / `#e4f1e8` / `#8cc4a0` | `#74d095` / `#14281b` / `#2f6b44` | `completed`, rule passed |
| `warning` | `#845000` / `#fbefd9` / `#dcb36a` | `#e9b862` / `#2c2313` / `#75592a` | `awaiting_review` |
| `danger` | `#b0231a` / `#fbe5e3` / `#e39a94` | `#ff8f86` / `#331a19` / `#7d3a35` | `failed`, invalid field, reject |
| `progress` | `#0b5b69` / `#dff0f2` / `#86c3cc` | `#68c8d6` / `#112a2e` / `#2c6670` | `running` |
| `neutral` | `#4f5760` / `#eceef0` / `#c3c9ce` | `#aab1b8` / `#23272c` / `#454c54` | `pending`, `rejected` |
| `annot` | `#3c3f8f` / `#eeeef8` / `#9a9dd0` | `#b3b6ff` / `#1f2140` / `#4f5394` | Human correction (authorship, not status) |

The theme is `data-theme="light|dark"` on `<html>`. It follows the OS on the first visit and is
then stored in `localStorage` under `dokus-theme`. The dark palette is chosen on its own, not
derived from the light one.

## 3. Typography

| Token | Family | Used for |
|---|---|---|
| `--font-display` | IBM Plex Serif | Screen and section titles, document text |
| `--font-ui` | IBM Plex Sans | Interface |
| `--font-mono` | IBM Plex Mono | Extracted values, ids, times, small caps labels |

Sizes (≈1.25 scale): `--t-12` 12 · `--t-14` 14 · `--t-16` 16 · `--t-18` 18 · `--t-20` 20 ·
`--t-24` 24 · `--t-32` 32 · `--t-40` 40 (px).
Line heights: `--lh-tight` 1.2 · `--lh-snug` 1.35 · `--lh-body` 1.55.
Weights: `--w-regular` 400 · `--w-medium` 500 · `--w-semi` 600. Numbers are tabular everywhere.

Classes: `.t-display`, `.t-title`, `.t-section` (serif, regular) · `.t-sub` (sans, semibold) ·
`.t-body-lg`, `.t-caption` · `.t-label` (mono, uppercase, spaced: the eyebrow above a title) ·
`.mono`, `.serif`, `.muted`, `.ink-2`.

## 4. Space, shape, motion, layout

- **Spacing** (8px base, 4px as a half step): `--s-half` 4, `--s-1` 8, `--s-2` 16, `--s-3` 24,
  `--s-4` 32, `--s-5` 40, `--s-6` 48, `--s-8` 64, `--s-10` 80.
- **Radius**: `--r-1` 2px (sheets, tables), `--r-2` 4px (fields, buttons), `--r-3` 8px (dropzone,
  dialogs), `--r-pill`. **Lines**: `--line` 1px, `--line-2` 2px.
- **Elevation**: `--elev-sheet` (1px outline), `--elev-lift` (dialogs).
- **Motion**: `--m-fast` 150ms, `--m-base` 220ms, `--m-slow` 320ms, `--m-exit` 140ms;
  `--ease-out`, `--ease-in`. Motion explains a change of state and stops under
  `prefers-reduced-motion`.
- **Layout**: `--sidebar-w` 248px, `--content-max` 1120px, `--tap` 44px (minimum touch target).

Breakpoints:

| Width | What changes |
|---|---|
| ≤ 1100px | Two-column grids (upload, run, result) become one |
| ≤ 960px | Review split becomes "Original / Campos" tabs |
| ≤ 860px | Sidebar becomes top bar + bottom navigation; tables become stacked rows |

## 5. Frame and screens

Every screen uses the default layout: sidebar (brand, three destinations, theme button) and a
centred `.page`. A screen starts with `.page-head`: eyebrow (`.t-label`), then the title.

| Route | Screen | Dominant structure |
|---|---|---|
| `/` | Upload | A sheet you drop the document on, with a requirements card beside it |
| `/documents` | List and review queue | Filter chips over a table |
| `/executions/[id]` | Run | Vertical stepper, the pipeline as a ruler |
| `/executions/[id]/result` | Result | Field ficha with annotation margin, stamp |
| `/executions/[id]/review` | Human review | Original text beside the form |
| `/executions/[id]/record` | Rejected or failed | A final record with a stamp |

## 6. Components

| Component | Class | Notes |
|---|---|---|
| Buttons | `.btn` + `-primary`, `-secondary`, `-danger`, `-ghost`, `-block`, `-icon` | One primary per view. `.is-loading` shows the spinner |
| `TypeBadge` | `.badge-type` | Always neutral: code + name. Dashed when unknown |
| `StatusBadge` | `.badge-status[data-tone]` | Colour **and** icon **and** text, never colour alone |
| Sheet | `.sheet`, `.sheet-head`, `.sheet-body`, `.ruler` | |
| `AppBanner` | `.banner[data-tone]` | Explains what happened and what to do |
| `BudgetNotice` | `.banner[data-tone="warning"]` | Shown beside upload and reprocess actions while the Usage budget is exhausted. Renders nothing otherwise |
| `ToastRegion` | `.toast` | Max 3; 4.5s, or 7s with an action |
| `PipelineStepper` | `.stepper`, `.step[data-state]` | Steps come from the Execution status alone: no times, notes or retry step |
| `ExtractedField` | `.xf`, `.xf--error`, `.xf--corrected` | A correction shows who, when and the old value |
| `ReviewField` | `.f-row`, `.f-input` | Help line shows the extracted value, format and source line |
| `ExecutionStamp` | `.stamp--done`, `--reject`, `--fail` | Each has its own border shape |
| `RejectDialog` | `dialog.dlg` | A reason is mandatory |
| `AppIcon` | `.od-icon` | The only icon set (`app/utils/icons.ts`): 24×24, 1.75 stroke. Size with `--od-icon-size` |

### Base components

Build screens from these. Do not copy their markup into a page.

| Component | Use it for |
|---|---|
| `BaseButton` | Every `.btn`, including links that look like buttons (`to`). `loading` adds the spinner |
| `BaseSheet` | Every sheet: optional ruler, `title` and an `aside` slot in the header |
| `PageHeader` | The top of a screen: eyebrow, title, `badges` and `actions` slots |
| `EmptyState` | Nothing to show: icon, title, explanation, `actions` slot |
| `AppBanner`, `AppIcon`, `TypeBadge`, `StatusBadge` | Messages, icons and badges |

Pages fetch data and assemble components. Logic with state goes in plain TypeScript in
`app/logic/` (no Nuxt imports, tested with Vitest), with a composable as its thin adapter
(`useUpload`, `useExecution`); a block with its own markup goes in `components/<subject>/`.

## 7. How to write styles here

- `tokens.css`: tokens only. `components.css`: component classes. `layout.css`: app frame, screen
  grids and breakpoints. All imported by `main.css`.
- Reuse a class before writing a new one. Tailwind utilities are fine for small one-off spacing;
  the tokens are exposed to them (`bg-sheet`, `text-ink-2`, `border-rule`, `rounded-field`).
- Do not use Tailwind's default palette (`bg-gray-100`, `text-blue-600`).
- Do not name a class after a Tailwind utility (the table is `.data-table` for that reason).

## 8. Voice and accessibility

- Interface text is Brazilian Portuguese; code and documentation are English.
- Errors say what failed and how to fix it.
- Keep the skip link, visible focus, labelled controls, `sr-only` state text and the live region.
- Body text meets WCAG AA in both themes.
