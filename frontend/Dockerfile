FROM node:26-slim AS build
RUN npm install -g pnpm@12
WORKDIR /app
COPY package.json pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY . .
RUN pnpm build

FROM caddy:2.11
COPY --from=build /app/dist /srv
