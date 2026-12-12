FROM --platform=$BUILDPLATFORM node:lts-alpine as development
WORKDIR /opt/app

RUN apk --no-cache add \
    dumb-init \
    nginx \
    git

RUN ln -sf /opt/app/nginx.conf.docker /etc/nginx/nginx.conf
RUN rm -rf /var/www
RUN ln -sf /opt/app/public/ /var/www

COPY package.json package-lock.json ./
RUN npm install

ARG BUILD_INFO="docker-development"
ENV BUILD_INFO=${BUILD_INFO}
ENV BACKEND_HOST="server"

CMD ["/opt/app/docker-start-dev.sh"]
VOLUME ["/data"]


# Pinned by digest, and the packages installed from the lockfile (OPS-002).
FROM --platform=$BUILDPLATFORM node:26.15.0@sha256:dbb2466ce9312874d6fb2e7424c0b85a11ba3da17d1c322d0760c78c47d031ff as builder
WORKDIR /opt/app

COPY package.json package-lock.json ./
RUN npm ci

COPY . ./

ARG BUILD_INFO="docker-latest"
ARG BUILD_DATE=""
ARG CLIENT_BUILD_ARGS=""
RUN BASE_URL="__BASEURL__" BUILD_DATE="${BUILD_DATE}" node build.js --gzip ${CLIENT_BUILD_ARGS}


FROM --platform=$BUILDPLATFORM scratch as approot

COPY docker-start.sh /

WORKDIR /etc/nginx
COPY nginx.conf.docker ./nginx.conf

WORKDIR /var/www
COPY --from=builder /opt/app/public/ .


FROM nginx:1.31.11-alpine3.24@sha256:05bbdd396baa23e1a0d84ea5d8794b5fc2ff3f1039570159041fd859d7fec96e as release

RUN apk --no-cache add dumb-init
COPY --from=approot / /

CMD ["/docker-start.sh"]
VOLUME ["/data"]

ARG DOCKER_REPO=ghcr.io/kottmans/nekomaru-client
ARG VERSION=unreleased
ARG BUILD_DATE
ARG SOURCE_COMMIT
LABEL \
    maintainer="" \
    org.opencontainers.image.title="${DOCKER_REPO}" \
    org.opencontainers.image.version="${VERSION}" \
    org.opencontainers.image.url="https://github.com/kottmans/nekomaru" \
    org.opencontainers.image.documentation="https://github.com/kottmans/nekomaru/blob/${SOURCE_COMMIT}/docs/DEPLOYMENT.md" \
    org.opencontainers.image.created="${BUILD_DATE}" \
    org.opencontainers.image.source="https://github.com/kottmans/nekomaru" \
    org.opencontainers.image.revision="${SOURCE_COMMIT}" \
    org.opencontainers.image.licenses="GPL-3.0"
