# NyayaBot UI

> Hackathon MVP — Offline-first AI Legal Agent interface

## Tech Stack

- **React 19** + **TypeScript**
- **Vite 6** — build tool & dev server
- **React Router 7** — routing
- **TanStack Query 5** — server state
- **TailwindCSS 3** — styling (dark mode by default)
- **Lucide Icons** — icon set
- **Vitest** + **@testing-library/react** — tests

## Quick Start

```bash
cd packages/ui
npm install
npm run dev      # starts on http://localhost:5173
```

The dev server proxies `/api/*` to `http://localhost:8000` (the NyayaBot API).

## Build

```bash
npm run build    # type-checks + production build to dist/
npm run preview  # preview the production build
```

## Tests

```bash
npm test         # run all tests once
npm run test:watch  # watch mode
```

## Screens

| Screen | Route | Description |
|--------|-------|-------------|
| Dashboard | `/` | Recent cases, research, drafts, trust reports, quick actions |
| Create Case | `/cases/new` | Form: title, description, jurisdiction |
| Case Workspace | `/cases/:id` | 3-column layout: facts/evidence/timeline \| conversation/drafts \| trust/citations/workflow |
| Research | `/cases/:id/research` | Run research, view authorities, statutes, sections, retrieved context |
| Draft | `/cases/:id/draft` | Generate legal drafts, copy/download |
| Trust Report | `/cases/:id/trust` | Run verification, view trust scores across 6 dimensions |

## API Contract

The UI communicates ONLY via HTTP. No Python backend imports.

| Method | Endpoint | Purpose |
|--------|----------|---------|
| GET | `/health` | Health check |
| GET | `/cases` | List cases |
| POST | `/cases` | Create case |
| GET | `/cases/{id}` | Get case details |
| POST | `/cases/{id}/research` | Run legal research |
| POST | `/cases/{id}/draft` | Generate draft |
| POST | `/cases/{id}/verify` | Run trust verification |
| GET | `/cases/{id}/trust-report` | Get trust report |

## Keyboard Shortcuts

| Shortcut | Action |
|----------|--------|
| `Cmd/Ctrl + K` | Go to Dashboard |
| `Cmd/Ctrl + N` | New Case |

## Architecture

```
packages/ui/
├── src/
│   ├── api/          # Typed API client (no hardcoded fetch in components)
│   ├── components/   # Reusable UI components
│   ├── hooks/        # TanStack Query hooks + keyboard shortcuts
│   ├── layouts/      # AppLayout with Sidebar
│   ├── lib/          # cn() utility, formatters
│   ├── pages/        # Screen components
│   ├── styles/       # Tailwind globals
│   ├── types/        # TypeScript types mirroring API JSON
│   ├── App.tsx       # Router + QueryClient setup
│   └── main.tsx      # React root
├── public/           # Static assets (favicon)
├── tests/            # Vitest + Testing Library
├── index.html
├── package.json
├── tailwind.config.ts
├── tsconfig.json
└── vite.config.ts
```

## Design

- **Dark theme** by default (`class="dark"` on `<html>`)
- Professional, minimal, fast
- Inspired by ChatGPT + GitHub Copilot + Cursor + Linear + Notion
- Inter font for sans, JetBrains Mono for code/numbers
- Custom color palette: `bg-primary`, `bg-secondary`, `accent`, `trust-high/medium/low`
- Skeleton loaders, loading spinners, toast notifications
- Responsive grid layouts
- Status badges (case state, risk level)
- Trust score visualization (progress bars with color-coded thresholds)
- Citation cards with verified/failed badges
- Timeline with color-coded event types
