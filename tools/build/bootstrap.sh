#!/bin/sh
# Clean build of the ARM32 prefixes and minimal example. No client inputs.
set -eu
root=${BH3_BUILD_ROOT:?Set BH3_BUILD_ROOT to an absolute, disposable workspace}
image=${TOOLCHAIN_IMAGE:-ghcr.io/vita2hos/devcontainer/vita2hos@sha256:3860772020f697865b0476ef72d680230b6b4f40d3f84659f546159b32f859d6}
case "$root" in /*) ;; *) echo 'BH3_BUILD_ROOT must be absolute' >&2; exit 2;; esac
repo="$root/BH-NX-Ferculum"
test -f "$repo/manifests/sources.sha256"
for d in libnx32 mesa32 python32-probe ffmpeg32-src; do
    if [ -e "$root/$d" ]; then echo "Need a fresh workspace: $d exists" >&2; exit 1; fi
done
docker run --rm --pull=never --network=none --platform linux/amd64 \
  -v "$root:/build" -w /build "$image" bash -euc '
  (cd sources && sha256sum -c ../BH-NX-Ferculum/manifests/sources.sha256)
  mkdir libnx32 mesa32 python32-probe ffmpeg32-src
  tar -xf sources/libnx32.tar.gz -C libnx32 --strip-components=1
  tar -xf sources/mesa32.tar.gz -C mesa32 --strip-components=1
  mkdir -p mesa32/build/libdrm_nouveau-1.0.1
  tar -xf sources/drm.tar.gz -C mesa32/build/libdrm_nouveau-1.0.1 --strip-components=1
  cp sources/{Python-3.11.18.tar.xz,zlib-1.3.2.tar.xz} python32-probe/
  cp BH-NX-Ferculum/tools/ffmpeg32/build_ffmpeg32.sh sources/ffmpeg-7.1.1.tar.xz ffmpeg32-src/
  cd libnx32 && bash ./build_libnx32.sh
'
nx="$root/libnx32/prefix"
sdk=/opt/devkitpro/libnx32
docker run --rm --pull=never --network=none --platform linux/amd64 \
  -v "$root:/build" -v "$root/python32-probe:/py" -v "$nx:/nx:ro" \
  -v "$nx/include/switch:$sdk/include/switch:ro" -v "$nx/include/switch.h:$sdk/include/switch.h:ro" \
  -v "$nx/lib/libnx.a:$sdk/lib/libnx.a:ro" -v "$nx/lib/libnxd.a:$sdk/lib/libnxd.a:ro" \
  -v "$nx/switch32.ld:$sdk/switch32.ld:ro" -w /build "$image" bash -euc '
  repo=/build/BH-NX-Ferculum
  cd /build/mesa32
  for step in drm mesa-setup mesa install; do bash ./build_mesa32.sh "$step"; done
  cd /build/ffmpeg32-src
  export FFMPEG_COMPONENTS="--enable-demuxer=mov --enable-decoder=h264 --enable-parser=h264 --enable-decoder=aac --enable-parser=aac"
  bash ./build_ffmpeg32.sh reconfigure
  cd /py
  mkdir build-tools
  cp "$repo"/poc/python32_probe/{cython,numpy-cc,numpy-cpp,numpy-python} build-tools/
  chmod +x build-tools/*
  cp "$repo"/poc/python32_probe/numpy-cross.ini .
  tar -xf /build/sources/numpy-1.26.2.tar.gz
  tar -xf /build/sources/cython-3.0.12.tar.gz -C build-tools
  bash "$repo/tools/build_python32_probe.sh" /py
  bash "$repo/poc/python32_probe/configure_numpy.sh"
  bash "$repo/poc/python32_probe/build_numpy.sh"
  python3 "$repo/poc/python32_probe/numpy_static.py"
'
LIBNX32="$nx" PORTLIBS="$root/mesa32/prefix" RUNTIME_DIR="$repo/third_party/android32" \
  TOOLCHAIN_IMAGE="$image" sh "$repo/examples/minimal-app/build.sh"
