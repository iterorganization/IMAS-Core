#!/usr/bin/env bash
# Build the C++ dependencies of the IMAS-Core manylinux2014 wheel into
# /usr/local. Mirrors the former CIBW_BEFORE_ALL_LINUX block, minus spdlog
# (only UDA's server2 uses it, and the wheel builds are CLIENT_ONLY).
#
# UDA is built here too: it releases rarely, so a rebuild per wheel build is
# wasted work. Bumping UDA_VERSION changes this file and therefore the image's
# content tag.
set -euo pipefail

FMT_VERSION=10.0.0
CAPNPROTO_VERSION=0.10.4
BOOST_VERSION=1.80.0
HDF5_VERSION=1_14_3
# Any ref accepted by GitHub's archive endpoint: a tag, a branch or a commit SHA.
UDA_VERSION=2.9.3

JOBS=${JOBS:-$(nproc)}

cd /tmp

build_fmt() {
  wget -q "https://github.com/fmtlib/fmt/archive/refs/tags/${FMT_VERSION}.tar.gz"
  tar xzf "${FMT_VERSION}.tar.gz"
  cmake -S "fmt-${FMT_VERSION}" -B fmt-build \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX=/usr/local \
    -DBUILD_SHARED_LIBS=ON \
    -DFMT_TEST=OFF \
    -DFMT_DOC=OFF
  cmake --build fmt-build -j "${JOBS}" --target install
}

build_capnproto() {
  wget -q "https://github.com/capnproto/capnproto/archive/refs/tags/v${CAPNPROTO_VERSION}.tar.gz"
  tar xzf "v${CAPNPROTO_VERSION}.tar.gz"
  cmake -S "capnproto-${CAPNPROTO_VERSION}" -B capnproto-build \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
    -DCMAKE_INSTALL_PREFIX=/usr/local \
    -DBUILD_SHARED_LIBS=ON
  cmake --build capnproto-build -j "${JOBS}" --target install
}

build_boost() {
  local boost_underscored="boost_${BOOST_VERSION//./_}"
  wget -q "https://archives.boost.io/release/${BOOST_VERSION}/source/${boost_underscored}.tar.gz"
  tar xzf "${boost_underscored}.tar.gz"
  cd "${boost_underscored}"
  ./bootstrap.sh --prefix=/usr/local
  ./b2 --without-python -j"${JOBS}" --prefix=/usr/local install
  cd /tmp
}

build_hdf5() {
  wget -q "https://github.com/HDFGroup/hdf5/archive/refs/tags/hdf5-${HDF5_VERSION}.tar.gz"
  tar xzf "hdf5-${HDF5_VERSION}.tar.gz"
  cmake -S "hdf5-hdf5-${HDF5_VERSION}" -B hdf5-build \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX=/usr/local \
    -DBUILD_SHARED_LIBS=ON \
    -DBUILD_TESTING=OFF \
    -DHDF5_BUILD_CPP_LIB=OFF \
    -DHDF5_BUILD_TOOLS=OFF
  cmake --build hdf5-build -j "${JOBS}" --target install
}

build_uda() {
  wget -q "https://github.com/ukaea/UDA/archive/${UDA_VERSION}.tar.gz" -O uda.tar.gz
  mkdir udasrc; tar xzf uda.tar.gz -C udasrc --strip-components=1
  cmake -S udasrc -B uda-build \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX=/usr/local \
    -DBUILD_SHARED_LIBS=ON \
    -DSSLAUTHENTICATION=ON \
    -DCLIENT_ONLY=ON \
    -DENABLE_CAPNP=ON \
    -Wno-deprecated
  cmake --build uda-build -j "${JOBS}" --target install
}

build_fmt
build_capnproto
build_boost
build_hdf5
build_uda

cd /
rm -rf /tmp/*.tar.gz /tmp/fmt-* /tmp/capnproto-* /tmp/hdf5-* /tmp/boost_* /tmp/udasrc /tmp/*-build