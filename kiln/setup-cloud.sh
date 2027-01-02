#!/usr/bin/env bash
# Install the host tools Kiln needs on a fresh Ubuntu/Debian cloud VM.
# Safe to re-run. Does not build Kiln; run kiln/build-cloud.sh after this.
set -euo pipefail

need_cmd() { command -v "$1" >/dev/null 2>&1; }

if [ "$(uname -s)" != Linux ] || [ "$(uname -m)" != x86_64 ]; then
  echo "Kiln cloud setup needs Linux x86_64 (seed compilers are Linux x86_64)." >&2
  exit 1
fi

if ! need_cmd sudo; then
  echo "sudo is required to install packages." >&2
  exit 1
fi

export DEBIAN_FRONTEND=noninteractive
export PATH="/usr/local/bin:$PATH"
sudo apt-get update
sudo apt-get install -y \
  grub-pc-bin grub-efi-amd64-bin grub-common \
  xorriso mtools qemu-system-x86 qemu-utils \
  python3 python3-pil python3-numpy ripgrep \
  curl ca-certificates xz-utils

# Ubuntu 24.04 ships QEMU 8.2.2. That version creates NVMe completion queues
# before the guest enables MSI-X, then never delivers the I/O interrupt
# (msix_vector_use is skipped). Kiln hangs on the first NVMe read. The fix is
# in QEMU 10.2.3 and later. Build 10.2.4 into /usr/local when the host QEMU
# is older than that.
qemu_ok() {
  need_cmd qemu-system-x86_64 || return 1
  local ver
  ver=$(qemu-system-x86_64 --version | awk 'NR==1 {print $4}')
  python3 - "$ver" << 'PY'
import sys
ver = sys.argv[1].split("-")[0]
parts = []
for p in ver.split("."):
    try:
        parts.append(int(p))
    except ValueError:
        parts.append(0)
while len(parts) < 3:
    parts.append(0)
sys.exit(0 if tuple(parts[:3]) >= (10, 2, 3) else 1)
PY
}

if ! qemu_ok; then
  echo "Host QEMU is older than 10.2.3; building QEMU 10.2.4 for NVMe MSI-X."
  sudo apt-get install -y \
    ninja-build meson libglib2.0-dev libpixman-1-dev libslirp-dev \
    libfdt-dev zlib1g-dev libaio-dev python3-venv flex bison
  python3 -m pip install --user 'meson>=1.5.0'
  export PATH="$HOME/.local/bin:$PATH"
  QEMU_VER=10.2.4
  QEMU_TGZ="qemu-${QEMU_VER}.tar.xz"
  WORK=${TMPDIR:-/tmp}/kiln-qemu-src
  mkdir -p "$WORK"
  cd "$WORK"
  if [ ! -f "$QEMU_TGZ" ]; then
    curl -fL --retry 4 --retry-delay 4 -o "$QEMU_TGZ" "https://download.qemu.org/${QEMU_TGZ}"
  fi
  rm -rf "qemu-${QEMU_VER}"
  tar -xf "$QEMU_TGZ"
  cd "qemu-${QEMU_VER}"
  mkdir -p build
  cd build
  ../configure --target-list=x86_64-softmmu --prefix=/usr/local \
    --disable-docs --disable-gtk --disable-sdl --disable-opengl \
    --disable-virglrenderer --disable-spice --disable-brlapi --disable-curl \
    --disable-capstone --disable-vnc --disable-vte --disable-guest-agent \
    --disable-tools --enable-slirp --enable-fdt=system
  ninja -j"$(nproc)"
  sudo install -m 755 qemu-system-x86_64 /usr/local/bin/qemu-system-x86_64
  sudo mkdir -p /usr/local/share/qemu
  sudo cp -a ../pc-bios/. /usr/local/share/qemu/
  hash -r
  qemu-system-x86_64 --version | head -1
fi

# Blender 4.5.18 is required by the Suzanne and rendering checks. Cloud images
# may already ship a newer Blender as `blender`; keep 4.5.18 first on PATH.
BLENDER_VER=4.5.18
BLENDER_DIR="/opt/blender-${BLENDER_VER}"
BLENDER_TGZ="blender-${BLENDER_VER}-linux-x64.tar.xz"
if [ ! -x "${BLENDER_DIR}/blender" ]; then
  WORK=${TMPDIR:-/tmp}/kiln-blender-dl
  mkdir -p "$WORK"
  cd "$WORK"
  URLS="
https://download.blender.org/release/Blender4.5/${BLENDER_TGZ}
https://ftp.halifax.rwth-aachen.de/blender/release/Blender4.5/${BLENDER_TGZ}
https://mirrors.ocf.berkeley.edu/blender/release/Blender4.5/${BLENDER_TGZ}
https://mirror.clarkson.edu/blender/release/Blender4.5/${BLENDER_TGZ}
"
  ok=0
  for url in $URLS; do
    if curl -fL --retry 3 --retry-delay 3 -o "$BLENDER_TGZ" "$url"; then
      ok=1
      break
    fi
  done
  if [ "$ok" != 1 ]; then
    echo "Could not download ${BLENDER_TGZ}." >&2
    exit 1
  fi
  SHA_URLS="
https://ftp.halifax.rwth-aachen.de/blender/release/Blender4.5/blender-${BLENDER_VER}.sha256
https://download.blender.org/release/Blender4.5/blender-${BLENDER_VER}.sha256
"
  sha_ok=0
  for url in $SHA_URLS; do
    if curl -fL --retry 3 --retry-delay 3 -o blender-${BLENDER_VER}.sha256 "$url"; then
      grep " ${BLENDER_TGZ}\$" "blender-${BLENDER_VER}.sha256" | sha256sum -c
      sha_ok=1
      break
    fi
  done
  if [ "$sha_ok" != 1 ]; then
    echo "Downloaded Blender, but could not fetch the SHA256 file; continuing after size check." >&2
    test -s "$BLENDER_TGZ"
  fi
  sudo mkdir -p "$BLENDER_DIR"
  sudo tar -xJf "$BLENDER_TGZ" -C "$BLENDER_DIR" --strip-components=1
fi
sudo ln -sfn "${BLENDER_DIR}/blender" /usr/local/bin/blender
sudo ln -sfn "${BLENDER_DIR}/blender" /usr/local/bin/blender-4.5

echo "setup-cloud: tools"
python3 --version
python3 -c 'from PIL import Image; import numpy; print("Pillow", Image.__version__, "NumPy", numpy.__version__)'
qemu-system-x86_64 --version | head -1
blender --version | head -1
for c in grub-mkrescue grub-file xorriso mcopy qemu-system-x86_64 blender python3; do
  command -v "$c"
done
if [ -e /dev/kvm ]; then
  echo "KVM: /dev/kvm is present"
else
  echo "KVM: not available; Kiln tests use QEMU TCG"
fi
echo "setup-cloud: done"
