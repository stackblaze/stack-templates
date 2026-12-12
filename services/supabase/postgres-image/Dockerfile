# CloudNativePG's PostgreSQL 16 image plus the extensions Supabase needs that
# the stock image doesn't ship:
# - wal2json: Realtime's Postgres Changes decode the WAL with it (PGDG package).
# - pg_graphql: the GraphQL API (/graphql/v1), Supabase's own release .deb,
#   pinned by version and sha256. It needs glibc 2.34+, hence bookworm
#   (bullseye has 2.31 and is end of life; PGDG moved it to its archive).
# Built by .github/workflows/build-supabase-postgres.yaml as
# ghcr.io/stackblaze/stack-templates/supabase-postgres.
# The digest is ghcr.io/cloudnative-pg/postgresql:16.16-202612070809-system-bookworm
# (the "system" flavour: the same contents as the legacy postgresql:16 image,
# Barman Cloud included) on 2026-12-12.
FROM ghcr.io/cloudnative-pg/postgresql:16.16-202612070809-system-bookworm@sha256:d9cedc8be0f89c347b0a5d37c10b42de750e0bb91b57b5264651bf75f65af487
ARG PG_GRAPHQL_VERSION=1.6.3
ARG PG_GRAPHQL_SHA256=162fd0960f45e568ca673e8bce8426daf983e4a5e53d2d68b14064fa96c3b96e
USER root
RUN set -eux \
 && apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl postgresql-16-wal2json \
 && curl -fsSL -o /tmp/pg_graphql.deb \
      "https://github.com/supabase/pg_graphql/releases/download/v${PG_GRAPHQL_VERSION}/pg_graphql-v${PG_GRAPHQL_VERSION}-pg16-amd64-linux-gnu.deb" \
 && echo "${PG_GRAPHQL_SHA256}  /tmp/pg_graphql.deb" | sha256sum -c - \
 && dpkg -i /tmp/pg_graphql.deb \
 && rm -f /tmp/pg_graphql.deb \
 && apt-get purge -y --auto-remove curl \
 && rm -rf /var/lib/apt/lists/* \
 && test -f /usr/lib/postgresql/16/lib/wal2json.so \
 && test -e /usr/lib/postgresql/16/lib/pg_graphql.so \
 && test -e /usr/share/postgresql/16/extension/pg_graphql.control \
 && ldd /usr/lib/postgresql/16/lib/pg_graphql.so | (! grep -q 'not found')
USER 26
