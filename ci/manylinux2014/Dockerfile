# Dependency image for the manylinux2014 IMAS-Core wheel.
#
# Replaces the (slow) source builds that used to run in CIBW_BEFORE_ALL_LINUX
# on every wheel build. Derived from the official manylinux2014 image so that
# AUDITWHEEL_PLAT, /opt/python and auditwheel are inherited unchanged;
# cibuildwheel relies on all three for a custom image.
#
# UDA is built here as well. It releases rarely, so the wheel leg no longer
# needs a UDA build of its own; bumping UDA_VERSION in build-deps.sh changes
# the image's content tag.
#
# BASE_IMAGE is passed by .github/workflows/manylinux2014-deps.yml, which holds
# the pinned release tag (resolved there to a manifest digest). It is the single
# source of truth for the base image version. A local build must pass it too:
#   docker build --build-arg BASE_IMAGE=quay.io/pypa/manylinux2014_x86_64:<tag> .

ARG BASE_IMAGE
FROM ${BASE_IMAGE}

# CentOS 7 is end-of-life: point yum at the vault mirror before using it.
RUN sed -i 's/mirrorlist/#mirrorlist/g' /etc/yum.repos.d/CentOS-* \
 && sed -i 's|#baseurl=http://mirror.centos.org|baseurl=http://vault.centos.org|g' /etc/yum.repos.d/CentOS-* \
 && yum update -y \
 && yum install -y wget openssl-devel libxml2-devel libtirpc-devel libxslt-devel zlib-devel \
 && yum clean all \
 && rm -rf /var/cache/yum

# The dependencies are installed under /usr/local; make CMake and pkg-config see
# them without the wheel matrix having to set anything. Listed explicitly rather
# than appended so an unset variable cannot introduce an empty search entry
# (which pkg-config would read as the current directory).
ENV CMAKE_PREFIX_PATH=/usr/local:/usr
ENV PKG_CONFIG_PATH=/usr/local/lib64/pkgconfig:/usr/local/lib/pkgconfig:/usr/lib64/pkgconfig:/usr/share/pkgconfig

COPY build-deps.sh /tmp/build-deps.sh
RUN bash /tmp/build-deps.sh && rm -f /tmp/build-deps.sh

# New shared libraries live in /usr/local/lib64; refresh the linker cache.
RUN ldconfig