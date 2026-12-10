FROM docker.io/library/ubuntu:24.04@sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b
# The packages are hoard's list (ci/oracle.Containerfile at 043449f2) at Ubuntu's
# snapshot 20261129T000000Z, so the closure is the one huddle-oracle.toml's
# packages_sha256 pins. The image fetches nothing: every .deb it installs is a
# file of ci/oracle-inputs.lock, which names each by its size and SHA512 from
# Ubuntu's signed Packages index, fetched before the build by ci/oracle-inputs
# (the Actions cache, Launchpad's librarian, the snapshot or the archive's
# pool) into ci/inputs/debs/. ci/oracle-image builds this with --network=none.
COPY inputs/debs/ /pins/debs/
ENV TMPDIR=/work-tmp LC_ALL=C TZ=UTC SHELL=/bin/sh
RUN mkdir -p /work-tmp /build-home && \
    DEBIAN_FRONTEND=noninteractive apt-get -o Dir::Temp=/work-tmp install --no-download -y --no-install-recommends /pins/debs/*.deb && \
    dpkg-query -W > /opt/oracle-packages.tsv && \
    rm -rf /var/lib/apt/lists/* /pins
ENV HOME=/build-home
WORKDIR /work
