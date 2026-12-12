# Pinned by digest (OPS-002): a rebuild of the same commit starts from the same base.
ARG ALPINE_VERSION=3.22.8@sha256:49340b346798875b5592e5d420241f2f9cfba5f47e62ebb1446a1b34734e898f


FROM alpine:$ALPINE_VERSION AS prereqs
WORKDIR /opt/app

RUN apk --no-cache add \
        python3 \
        python3-dev \
        py3-pip \
        build-base \
        libheif \
        libheif-dev \
        libavif \
        libavif-dev \
        ffmpeg \
        # sandbox for yt-dlp (SEC-001); without it yt-dlp is disabled: \
        bubblewrap \
        # from requirements.txt: \
        py3-yaml \
        py3-psycopg2 \
        py3-sqlalchemy \
        py3-certifi \
        py3-numpy \
        py3-pillow \
        py3-pynacl \
        py3-tz \
        py3-pyrfc3339
# Exact versions, with the dependencies Alpine does not provide (OPS-002); yt-dlp is
# updated deliberately, with a release.
RUN pip3 install --no-cache-dir --disable-pip-version-check --break-system-packages \
        "alembic==1.20.1" \
        "Mako==1.4.3" \
        "MarkupSafe==3.0.4" \
        "typing_extensions==4.16.0" \
        "coloredlogs==5.0" \
        "humanfriendly==10.1" \
        "yt-dlp==2026.12.6" \
        # pillow-heif v1.5.0 breaks linux/arm/v7 support
        "pillow-heif==1.4.0" \
        "pillow-avif-plugin==1.6.0"
RUN apk --no-cache del py3-pip

COPY ./ /opt/app/
RUN rm -rf /opt/app/szurubooru/tests


FROM --platform=$BUILDPLATFORM prereqs AS testing
WORKDIR /opt/app

RUN apk --no-cache add \
        py3-pip \
        py3-pytest \
        py3-pytest-cov \
        # the release's WSGI server, for the route decoding tests: \
        py3-waitress \
        postgresql \
 && pip3 install --no-cache-dir --disable-pip-version-check --break-system-packages \
        "pytest-pgsql==1.1.2" \
        "testing.postgresql==1.3.0" \
        "testing.common.database==2.0.3" \
        "pg8000==1.31.8" \
        "scramp==1.5.0" \
        "asn1crypto==1.5.1" \
        "python-dateutil==4.0.0" \
        "tzdata==2026.6" \
        "pytest-xdist==3.9.0" \
        "execnet==2.1.2" \
        "freezegun==1.5.5" \
 && apk --no-cache del py3-pip \
 && addgroup app \
 && adduser -SDH -h /opt/app -g '' -G app app \
 && chown app:app /opt/app

COPY --chown=app:app ./szurubooru/tests /opt/app/szurubooru/tests/

ENV TEST_ENVIRONMENT="true"
USER app
ENTRYPOINT ["pytest", "--tb=short"]
CMD ["szurubooru/"]


FROM prereqs AS development
WORKDIR /opt/app

ARG PUID=1000
ARG PGID=1000

RUN apk --no-cache add \
    dumb-init \
    py3-pip \
    py3-setuptools \
    py3-waitress \
    && pip3 install --no-cache-dir --disable-pip-version-check --break-system-packages \
    hupper \
    && mkdir -p /opt/app /data \
    && addgroup -g ${PGID} app \
    && adduser -SDH -h /opt/app -g '' -G app -u ${PUID} app \
    && chown -R app:app /opt/app /data

USER app
CMD ["/opt/app/docker-start-dev.sh"]

ARG PORT=6666
ENV PORT=${PORT}
EXPOSE ${PORT}

ARG THREADS=4
ENV THREADS=${THREADS}

VOLUME ["/data/"]


FROM prereqs AS release

COPY ./ /opt/app/
RUN rm -rf /opt/app/szurubooru/tests

WORKDIR /opt/app

ARG PUID=1000
ARG PGID=1000

RUN apk --no-cache add \
        dumb-init \
        py3-setuptools \
        py3-waitress \
 && mkdir -p /opt/app /data \
 && addgroup -g ${PGID} app \
 && adduser -SDH -h /opt/app -g '' -G app -u ${PUID} app \
 && chown -R app:app /opt/app /data

USER app
CMD ["/opt/app/docker-start.sh"]

ARG PORT=6666
ENV PORT=${PORT}
EXPOSE ${PORT}

ARG THREADS=4
ENV THREADS=${THREADS}

VOLUME ["/data/"]

ARG DOCKER_REPO=ghcr.io/kottmans/nekomaru-server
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
