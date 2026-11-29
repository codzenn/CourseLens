# CourseLens frontend

The frontend is a Next.js App Router application that consumes the FastAPI
contract under `/api/v1`. It provides a course library, course/section
organization, SRT/VTT upload with ingestion progress and retries, and a
course-scoped assistant with verified lesson citations.

## Local development

1. Run the backend and apply its migrations as described in the repository
   [backend API guide](../docs/backend-api.md).
2. Create the frontend's private environment file:

   ```bash
   cp .env.local.example .env.local
   ```

3. Copy the `API_BEARER_TOKEN` value from the repository-root `.env` into
   `frontend/.env.local`. Set `COURSELENS_API_URL` if the backend is not
   available at `http://127.0.0.1:8000`.
4. Install dependencies and run the app:

   ```bash
   npm ci
   npm run dev
   ```

The frontend proxies API requests through a Next.js Route Handler. The bearer
token is read only by the server and is never prefixed with `NEXT_PUBLIC_` or
sent to browser JavaScript. Keep `.env.local` private.

This is a private, single-owner frontend. The server-side proxy uses that
owner's API credential, so anyone who can reach the app can act as that owner.
Do not expose it publicly without adding real user authentication and
per-owner authorization, or placing it behind a trusted access gateway.
State-changing proxy requests also require a same-origin browser request to
reduce cross-site request forgery risk.

## Validation

Run from `frontend/`:

```bash
npm run typecheck
npm run lint
npm test
npx playwright install chromium
npm run test:e2e
npm run build
```

Component tests cover timestamp/upload validation and citation interactions.
Playwright tests mock the API contract to exercise course creation, subtitle
upload status, and grounded chat rendering without requiring provider
credentials. They do not replace backend/PostgreSQL integration tests.

The chat stream displays the backend's complete answer only after the
citation-validated SSE response completes; it does not simulate token streaming.
The API currently has no lesson video URL, so citation timestamp controls copy
the exact start time rather than linking to an invented video.
