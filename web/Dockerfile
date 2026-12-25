# Built from the folder above, because the pages about the API are made from its contract:
#   docker build -f web/Dockerfile .
FROM node:24-alpine AS build
WORKDIR /app/web
ENV NEXT_TELEMETRY_DISABLED=1
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY api ../api
COPY web .
# Of a server of your own with the background of the map. It ends up in the pages.
ARG NEXT_PUBLIC_MAP_URL=
# The address of the website isn't known yet: start.mjs puts it in.
RUN NEXT_OUTPUT=standalone WEB_URL=https://address.invalid npm run build

FROM node:24-alpine
WORKDIR /app/web
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT=3000
COPY --from=build --chown=node /app/web/.next/standalone ./
COPY --from=build --chown=node /app/web/.next/static ./.next/static
COPY api ../api
COPY web/scripts/start.mjs ./
USER node
EXPOSE 3000
CMD ["node", "start.mjs"]
