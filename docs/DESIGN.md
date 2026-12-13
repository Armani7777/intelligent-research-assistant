# Design system

Direction (approved): **Minimal Academic + Modern Professional**. Dense, calm, typographic; no heavy gradients, giant cards, decorative charts or copied logos.

## Tokens (implemented as CSS variables consumed by Tailwind 4)

| Token | Light | Dark | Notes |
|---|---|---|---|
| `--canvas` | #F8F9FC | #101319 | page background |
| `--surface` | #FFFFFF | #171B23 | panels, tables |
| `--border` | #E4E7EC | #2B3240 | |
| `--primary` | #4F63D2 | #8998F5 | buttons, links, focus base |
| `--text` | #182230 | #F0F2F5 | |
| `--text-muted` | #475467 (proposed) | #A3ABB8 (proposed) | verify ≥4.5:1 on surface |
| `--error` / `--success` / `--warning` | #B42318 / #067647 / #B54708 (proposed) | #F97066 / #47CD89 / #FDB022 (proposed) | |
| `--focus-ring` | primary @ 2px + 2px offset | same | always visible on keyboard focus |

Contrast computed at Phase 0 (WCAG 2.x relative-luminance formula): text #182230 on #FFFFFF 16.0:1; primary #4F63D2 on #FFFFFF 5.19:1 and on canvas #F8F9FC 4.93:1 (AA for normal text); white on primary button 5.19:1; dark text #F0F2F5 on #171B23 15.4:1; dark primary #8998F5 on #171B23 6.47:1; proposed muted #475467 7.7:1 / #A3ABB8 7.5:1; proposed error/success/warning light 6.6 / 5.7 / 5.4:1, dark 6.2 / 8.5 / 9.4:1. All ≥4.5:1. Re-verified with axe in Phase 1.

Type: Inter (UI), Source Serif 4 (optional, editor body). Both SIL OFL — self-host, no Google Fonts runtime call. Icons: Lucide (ISC).
Spacing 4 px grid; radii 6 / 8 / 12 px; sidebar 248 px (collapsed 64 px); header 56 px; motion 120–200 ms, disabled under `prefers-reduced-motion`. Themes: light / dark / system.

## Layout

App shell = left sidebar (navigation + project context selector) · top header (global search, theme, user) · content. Three-pane layouts (Reader, Documents) use resizable panels with keyboard-resizable splitters. Breakpoints tested: 1440, 1280, 1024, 768, 390 px. Below 1024 px the sidebar becomes a drawer (hamburger) and reader side panes become tabs; dense tables scroll horizontally with a sticky first column.

## Navigation map

| Route | Phase functional | Shown in nav before then? |
|---|---|---|
| /app/overview | 2 (real counts) | prototype only in Phase 1 |
| /app/projects, /app/projects/:id | 2 | |
| /app/discover, /app/papers/:id | 3 | |
| /app/library | 4 | |
| /app/read/:assetId | 5 | |
| /app/assistant | 6 | |
| /app/documents/:id | 7 | |
| /app/notes | 4 | |
| /app/settings | 2 | |
| /app/explore, /app/reviews/:id, /app/analytics, /app/lab | V1 | **Hidden** until functional; Phase 1 mockups only, labelled "Future" |

## Component inventory (Phase 1)

Button (primary/secondary/ghost/destructive, icon), Input, Textarea, Select, Combobox, Checkbox, Radio, Switch, Tabs, Table (sortable, selectable, sticky header), Drawer (preview), Dialog (confirm archive), Toast, Tooltip, Dropdown menu, Badge (provider, OA, status), Skeleton, Empty state, Error state (with retry), Pagination, Breadcrumb, Resizable panels, Tree (collections), Tag chips, Command palette (global search), Theme switcher.

## Mandatory states per screen

Loading skeleton · empty with next action · error with retry and request id · partial results (provider) · offline. Unknown metadata renders as "Unknown", never blank or guessed. Fixture data in Phase 1 carries a visible "Prototype data" badge.
