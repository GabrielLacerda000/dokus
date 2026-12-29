# Dokus front end

Nuxt 4 + TypeScript single-page app (`ssr: false`). It gets all its data from the REST API, so the backend has to be running: see [Installation](../README.md#installation) for the database, the API key and both processes.

```bash
pnpm install
pnpm dev        # http://localhost:3000, proxies /api to http://localhost:8000
pnpm test
pnpm typecheck
pnpm build
```

Read [DESIGN.md](../DESIGN.md) before creating or changing a screen.
