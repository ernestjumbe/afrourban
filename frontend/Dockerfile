# syntax=docker/dockerfile:1.7
#
# AfroUrban frontend image. Build context: frontend/.
#
#   dev   - local development (Compose local override): `next dev` on a bind mount
#   prod  - production (Swarm): the Next.js standalone server, non-root
#   sourcemaps - only files, for the release workflow to upload to Sentry; never deployed
#
# docker build --target prod --build-arg RELEASE_ID=sha-<commit> -t afrourban-frontend:local frontend
# Design: docs/features/infrastructure/design.md (FR-4, FR-5).

ARG NODE_IMAGE=node:24-alpine

# ------------------------------------------------------------------ deps
FROM ${NODE_IMAGE} AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

# ------------------------------------------------------------------ dev
FROM deps AS dev
ENV NODE_ENV=development \
    NEXT_TELEMETRY_DISABLED=1
COPY . .
EXPOSE 3030
CMD ["sh", "-c", "exec npm run dev -- --hostname 0.0.0.0 --port ${FRONTEND_PORT:-3030}"]

# ------------------------------------------------------------------ build
FROM deps AS build
# Static pages are prerendered here, so RELEASE_ID must be known at build time
# for them to show the same release as the server-rendered ones. So must the public
# address: link previews need full addresses in the tags. Keep SITE_URL the same as the
# first hostname in Terraform (infra/terraform/variables.tf).
ARG RELEASE_ID=dev
ARG SITE_URL=https://afrourban.co
# AfroUrban's Google Tag Manager container; empty builds a site without it.
ARG NEXT_PUBLIC_GTM_ID=
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    RELEASE_ID=${RELEASE_ID} \
    FRONTEND_PORT=3000 \
    SITE_URL=${SITE_URL} \
    NEXT_PUBLIC_GTM_ID=${NEXT_PUBLIC_GTM_ID}
COPY . .
RUN npx next build

# ------------------------------------------------------------------ sourcemaps
# The built code with its source maps. The browser and the server have their own Sentry project.
FROM scratch AS sourcemaps
COPY --from=build /app/.next/static /browser
COPY --from=build /app/.next/server /server

# ------------------------------------------------------------------ public-files
# What browsers can download, without the source maps: they hold our source code.
FROM build AS public-files
RUN find .next/static -name '*.map' -delete

# ------------------------------------------------------------------ prod
FROM ${NODE_IMAGE} AS prod
ARG RELEASE_ID=dev
# The standalone server listens on PORT/HOSTNAME; FRONTEND_PORT is what env.ts validates.
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000 \
    HOSTNAME=0.0.0.0 \
    FRONTEND_PORT=3000 \
    RELEASE_ID=${RELEASE_ID}
WORKDIR /app
COPY --from=build --chown=node:node /app/.next/standalone ./
COPY --from=public-files --chown=node:node /app/.next/static ./.next/static
COPY --from=build --chown=node:node /app/public ./public
USER node
EXPOSE 3000
CMD ["node", "server.js"]
