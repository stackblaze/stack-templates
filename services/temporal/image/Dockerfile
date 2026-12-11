# Temporal for the StackBlaze catalog: one container with the Temporal server
# (all four roles), the Temporal Web UI and a Caddy front door that puts HTTP
# basic auth in front of the UI.
#
# Upstream publishes these as separate images (temporalio/server,
# temporalio/admin-tools, temporalio/ui) and stopped publishing the
# all-in-one temporalio/auto-setup image after 1.29. This image only copies
# the official binaries; nothing is rebuilt from source.
ARG TEMPORAL_VERSION=1.32.3
ARG UI_VERSION=2.60.1
ARG CADDY_VERSION=2.11.9

FROM docker.io/temporalio/server:${TEMPORAL_VERSION} AS server
FROM docker.io/temporalio/admin-tools:${TEMPORAL_VERSION} AS admin
FROM docker.io/temporalio/ui:${UI_VERSION} AS ui
FROM docker.io/library/caddy:${CADDY_VERSION}-alpine AS caddy

FROM docker.io/library/alpine:3.24

RUN apk add --no-cache ca-certificates tzdata bash && \
    apk upgrade --no-cache && \
    addgroup -g 1000 temporal && \
    adduser -u 1000 -G temporal -D temporal

# Server, schema tool + schemas, CLI (namespace bootstrap, also handy in a shell).
COPY --from=server /usr/local/bin/temporal-server /usr/local/bin/
COPY --from=admin /usr/local/bin/temporal /usr/local/bin/temporal-sql-tool /usr/local/bin/
COPY --from=admin /etc/temporal/schema /etc/temporal/schema
# Web UI server and its env-templated config.
COPY --from=ui /home/ui-server/ui-server /home/ui-server/ui-server
COPY --from=ui /home/ui-server/config/docker.yaml /home/ui-server/config/docker.yaml
# Reverse proxy with basic auth.
COPY --from=caddy /usr/bin/caddy /usr/local/bin/caddy

COPY --chmod=755 start.sh /usr/local/bin/start-temporal.sh
COPY Caddyfile /etc/caddy/Caddyfile
COPY dynamicconfig.yaml /etc/temporal/config/dynamicconfig/docker.yaml

RUN chown -R temporal:temporal /home/ui-server /etc/temporal

ENV XDG_CONFIG_HOME=/tmp/caddy XDG_DATA_HOME=/tmp/caddy

USER temporal
WORKDIR /etc/temporal
EXPOSE 8080 7233
CMD ["/usr/local/bin/start-temporal.sh"]
