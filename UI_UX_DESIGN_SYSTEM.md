# NexusAI — Enterprise Design System Specification

## 1. Visual Direction
NexusAI targets corporate treasury, CFO, and procurement risk teams. Surfaces prioritize legibility, crisp `1px` structural borders, restrained electric blue action accents, semantic severity signals, and high data density without decorative clutter.

---

## 2. Semantic Color Tokens (Light Default + Dark Theme)

Implemented via CSS custom properties in `frontend/src/index.css` mapped into Tailwind (`tailwind.config.js`):

| Semantic Token | Light Theme (`default`) | Dark Theme (`[data-theme="dark"]`) | Usage |
|---|---|---|---|
| `--bg-canvas` | `#F4F6F9` | `#0B1220` | Application viewport backdrop |
| `--bg-surface` | `#FFFFFF` | `#111827` | Cards, panels, tables, navigation rails |
| `--bg-elevated` | `#F8FAFC` | `#1F2937` | Inset panels, input wells, hover rows |
| `--text-primary` | `#17243A` | `#F8FAFC` | Headings, primary financial figures |
| `--text-secondary` | `#64748B` | `#94A3B8` | Subtitles, metadata, axis labels |
| `--border-subtle` | `#E2E8F0` | `#334155` | Card borders, table dividers, sidebar edge |
| `--accent-primary` | `#2563EB` | `#3B82F6` | Primary CTAs, active nav accent, links |
| `--status-positive` | `#0D9488` | `#14B8A6` | Healthy ratios, verified citations, completed state |
| `--status-warning` | `#D97706` | `#F59E0B` | Moderate risk, grey zone, missing data warning |
| `--status-critical` | `#DC5252` | `#F87171` | Critical bottlenecks, high risk, errors |

---

## 3. Typography & Numeric Discipline
- **Font Family:** `Inter`, system sans fallback; `JetBrains Mono` for entity IDs (`SUP-001`), formulas, and metrics codes.
- **Scale:** Page Title (`18px–20px` semibold), Section Heading (`15px` semibold), Card Title (`14px` semibold), Body (`13px–14px`), Table/Controls (`12px–13px`), Micro Labels (`11px` uppercase tracked).
- **Tabular Numerals:** `.tabular-nums` (`font-variant-numeric: tabular-nums`) enforced on all financial ratios, currency figures, percentages, and table numeric columns so rows align vertically.

---

## 4. Standardized Component Primitives (`frontend/src/components/common/UI.tsx`)
- `Card`, `StatCard` (clean header/value/badge stacking preventing badge collision)
- `Button` (`primary`, `secondary`, `ghost`, `danger`, `sm`/`md`)
- `Input`, `Select`, `Tabs`
- `StatusBadge` & `ProvenanceBadge` (paired with leading icons/patterns so severity is never conveyed by color alone)
- `ResponsiveTable` (`role="region"`, `tabIndex={0}`, sticky table header, horizontal scroll safety + mobile readability)
- `SkeletonLoader` (`OverviewSkeleton`, `PageSkeleton`), `EmptyState`, `ErrorBanner`, `AlertBanner`
- `ConfirmDialog` (native `<dialog>`), `ToastProvider` + `useToast`

---

## 5. Theme Persistence & Accessibility
- Theme state defaults to **Light** (`localStorage` key `nexusai_theme`: `'light' | 'dark'`).
- Synchronized `<meta name="color-scheme">` prevents white/dark flashes across native inputs and scrollbars.
- Respects `@media (prefers-reduced-motion: reduce)` by disabling pulse/slide transitions.
