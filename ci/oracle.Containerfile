FROM docker.io/library/ubuntu:24.04@sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b
# Adapted from hoard ci/oracle.Containerfile at 043449f2 (itself from scent's
# snapshot bootstrap at 19e0148061df). The package list is hoard's unchanged,
# so the package closure digest in huddle-oracle.toml is the one hoard measured.
COPY bootstrap/ca-certificates_20260816ubuntu0.24.04.2_all.deb /pins/ca.deb
# The snapshot mirror sometimes answers 503 or stalls. Each network fetch is
# retried by ci/apt-retry (5 attempts, pauses 30+60+90+120 s) and every
# attempt is bounded by timeout: the index update 240 s, the package fetch
# 900 s, each plus 30 s to kill. Worst case 2 ladders:
# 5*270+300 + 5*930+300 = 6600 s (110 min); the last failure names itself as
# a fetch failure (exit 75), never a job cancelled at its time limit. Fetched
# archives stay between attempts, so a slow mirror's progress is kept, and the
# install itself only unpacks them (--no-download). The package list is
# unchanged. ci/oracle-image-test.py holds the CI image step's budget to this
# ladder (molt 81fa259's shape).
COPY apt-retry /pins/apt-retry
ENV TMPDIR=/work-tmp LC_ALL=C TZ=UTC SHELL=/bin/sh
RUN mkdir -p /work-tmp /build-home /etc/ssl/certs && \
    printf '%s\n' 'Acquire::Retries "3";' 'Acquire::http::Timeout "60";' 'Acquire::https::Timeout "60";' > /etc/apt/apt.conf.d/80-retries && \
    for pass in 1 2; do printf '%s  %s\n' f9fbacd417b515450b831032cc39d18059e9874e67525679a43c16071dabf9a0 /pins/ca.deb | sha256sum -c -; done && \
    dpkg-deb -x /pins/ca.deb /pins/ca && \
    find /pins/ca/usr/share/ca-certificates -name '*.crt' -type f -exec cat {} + > /etc/ssl/certs/ca-certificates.crt && \
    test -s /etc/ssl/certs/ca-certificates.crt && \
    packages='build-essential binutils clang lld ca-certificates curl gnupg texinfo info python3 time bzip2 xz-utils zstd libacl1-dev libattr1-dev libselinux1-dev' && \
    sh /pins/apt-retry 5 timeout --kill-after=30 240 apt-get -o Dir::Temp=/work-tmp -o APT::Update::Error-Mode=any update --snapshot 20261129T000000Z && \
    DEBIAN_FRONTEND=noninteractive sh /pins/apt-retry 5 timeout --kill-after=30 900 apt-get -o Dir::Temp=/work-tmp --snapshot 20261129T000000Z install --download-only -y --no-install-recommends $packages && \
    DEBIAN_FRONTEND=noninteractive apt-get -o Dir::Temp=/work-tmp --snapshot 20261129T000000Z install --no-download -y --no-install-recommends $packages && \
    dpkg-query -W > /opt/oracle-packages.tsv && \
    rm -rf /var/lib/apt/lists/* /pins
ENV HOME=/build-home
WORKDIR /work
