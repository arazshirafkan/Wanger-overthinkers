# ADR 0006: React and Vite for the web client

- Status: Proposed (implemented in M1; awaiting owner review)
- Date: 2026-12-25

## Context
The client is a private, signed-in chat and dashboard. Clients stay thin (ADR 0001). Persian and English, including right-to-left layout, matter from the start.

## Options
1. **React + Vite (static files):** no second server that handles private content; cheap hosting.
2. **Next.js:** server rendering and public-page SEO, at the cost of a second runtime inside the trust boundary.
3. **Nuxt/Vue:** comparable to option 2.

## Decision
TypeScript, React, and Vite, built to static files. The browser calls the API on the same origin, so no CORS and first-party cookies only. UI text lives in typed dictionaries: a missing translation fails the build. CSS uses logical properties so both directions share one stylesheet.

## Consequences
No server rendering; a public marketing site, if needed, is separate. Production needs a proxy that serves the files and forwards API paths on one origin.

## Revisit when
Public, indexable content becomes part of the product, or a third language makes inline dictionaries unwieldy.
