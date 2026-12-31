#!/bin/sh
# linux-apps-0260 (Phase 11 item 9): build real, popular Linux applications (Lua 5.4.7,
# SQLite 3.47.2 CLI, GNU grep 3.11, GNU Bash 5.2.37) from SHA-256-pinned upstream release
# tarballs against the pinned glibc 2.41 dynamic linker, libc.so.6 and libm.so.6.
# No network fetches; absent tarballs under $LXAPPS_SRC (default /workspace/lxapps) are
# skipped cleanly. Cached unsealed binaries in $GLIBC_CACHE carry a SHA-256 pin stamp.
# Every executable is tagged EI_OSABI = 3 and sealed --foreign with SEALKEY on every run.
# usage: tools/glibc/apps.sh OUT_DIR SEALKEY
set -e
T=$(cd "$(dirname "$0")" && pwd)
A=${LXAPPS_SRC:-/workspace/lxapps}
C=${GLIBC_CACHE:-/workspace/glibc-stage/cache}
[ -n "${1:-}" ] && [ -n "${2:-}" ] || { echo "usage: tools/glibc/apps.sh OUT_DIR SEALKEY"; exit 2; }
[ -f "$C/libc.so" ] && [ -f "$C/libm.so" ] && [ -f "$C/libc_nonshared.a" ] && [ -f "$C/ld.so" ] || exit 0
OUT=$(realpath -m "$1"); KEY=$(realpath "$2")
SEAL=$T/../../build/cudseal

LUA_TAR="lua-5.4.7.tar.gz"
LUA_SHA="9fbf5e28ef86c69858f6d3d34eccc32e911c1a28b4120ff3e84aaa70cfbf1e30"
SQLITE_TAR="sqlite-autoconf-3470200.tar.gz"
SQLITE_SHA="f1b2ee412c28d7472bc95ba996368d6f0cdcf00362affdadb27ed286c179540b"
GREP_TAR="grep-3.11.tar.xz"
GREP_SHA="1db2aedde89d0dea42b16d9528f894c8d15dae4e190b59aecc78f5a951276eab"
BASH_TAR="bash-5.2.37.tar.gz"
BASH_SHA="9599b22ecd1d5787ad7d3b7bf0c59f312b3396d1e281175dd1f8a4014da621ff"

make_linklib() {
    LDIR="$1"
    mkdir -p "$LDIR"
    ln -sf "$C/libc.so" "$LDIR/libc.so.6"
    ln -sf "$C/libm.so" "$LDIR/libm.so.6"
    ln -sf "$C/ld.so" "$LDIR/ld-linux-x86-64.so.2"
    printf 'GROUP ( %s %s AS_NEEDED ( %s ) )\n' "$C/libc.so" "$C/libc_nonshared.a" "$C/ld.so" > "$LDIR/libc.so"
    printf 'GROUP ( %s )\n' "$C/libm.so" > "$LDIR/libm.so"
}

seal_app() {
    name="$1"
    raw="$C/$name.raw"
    readelf -lW "$raw" | grep -q "/efi/incudela/lib/ld-linux-x86-64.so.2" || { echo "$name: missing PT_INTERP"; exit 3; }
    python3 -c "import sys; d=bytearray(open(sys.argv[1],'rb').read()); d[7]=3; open(sys.argv[2],'wb').write(d)" "$raw" "$OUT/$name.elf"
    "$SEAL" --foreign "$OUT/$name.elf" "$KEY" >/dev/null
}

built=""

# 1. Lua 5.4.7
if [ -f "$A/$LUA_TAR" ]; then
    echo "$LUA_SHA  $A/$LUA_TAR" | sha256sum -c --quiet - || { echo "lua: tarball SHA-256 mismatch"; exit 3; }
    PIN=$(sha256sum "$T/apps.sh" "$A/$LUA_TAR" "$C/libc.so" "$C/libm.so" | sha256sum | awk '{print $1}')
    if [ ! -f "$C/lua.raw" ] || [ "$(cat "$C/lua.pin" 2>/dev/null || true)" != "$PIN" ]; then
        W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
        make_linklib "$W/lib"
        LINKFLAGS="-pie -Wl,--build-id=none -Wl,--dynamic-linker,/efi/incudela/lib/ld-linux-x86-64.so.2 -Wl,-rpath,/efi/incudela/lib -L$W/lib"
        tar -C "$W" -xzf "$A/$LUA_TAR"
        (cd "$W/lua-5.4.7/src" && make -j8 posix MYCFLAGS="-fPIE -O2 -DLUA_USE_POSIX" MYLDFLAGS="$LINKFLAGS" MYLIBS="-lm" >build.log 2>&1 || { tail -30 build.log; exit 5; })
        cp "$W/lua-5.4.7/src/lua" "$C/lua.raw"
        printf '%s\n' "$PIN" > "$C/lua.pin"
        rm -rf "$W"; trap - EXIT
    fi
    seal_app lua
    built="$built lua.elf"
fi

# 2. SQLite 3.47.2 CLI (sqlite3)
if [ -f "$A/$SQLITE_TAR" ]; then
    echo "$SQLITE_SHA  $A/$SQLITE_TAR" | sha256sum -c --quiet - || { echo "sqlite3: tarball SHA-256 mismatch"; exit 3; }
    PIN=$(sha256sum "$T/apps.sh" "$A/$SQLITE_TAR" "$C/libc.so" "$C/libm.so" | sha256sum | awk '{print $1}')
    if [ ! -f "$C/sqlite3.raw" ] || [ "$(cat "$C/sqlite3.pin" 2>/dev/null || true)" != "$PIN" ]; then
        W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
        make_linklib "$W/lib"
        LINKFLAGS="-pie -Wl,--build-id=none -Wl,--dynamic-linker,/efi/incudela/lib/ld-linux-x86-64.so.2 -Wl,-rpath,/efi/incudela/lib -L$W/lib"
        tar -C "$W" -xzf "$A/$SQLITE_TAR"
        (
            cd "$W/sqlite-autoconf-3470200"
            gcc -fPIE -O2 -DSQLITE_OMIT_LOAD_EXTENSION=1 -DSQLITE_THREADSAFE=1 -DSQLITE_ENABLE_FTS5 -DSQLITE_ENABLE_JSON1 -DSQLITE_DQS=0 -c sqlite3.c -o sqlite3.o
            gcc -fPIE -O2 -DSQLITE_OMIT_LOAD_EXTENSION=1 -DSQLITE_THREADSAFE=1 -c shell.c -o shell.o
            gcc $LINKFLAGS -o sqlite3 shell.o sqlite3.o -lm
        )
        cp "$W/sqlite-autoconf-3470200/sqlite3" "$C/sqlite3.raw"
        printf '%s\n' "$PIN" > "$C/sqlite3.pin"
        rm -rf "$W"; trap - EXIT
    fi
    seal_app sqlite3
    built="$built sqlite3.elf"
fi

# 3. GNU grep 3.11
if [ -f "$A/$GREP_TAR" ]; then
    echo "$GREP_SHA  $A/$GREP_TAR" | sha256sum -c --quiet - || { echo "grep: tarball SHA-256 mismatch"; exit 3; }
    PIN=$(sha256sum "$T/apps.sh" "$A/$GREP_TAR" "$C/libc.so" | sha256sum | awk '{print $1}')
    if [ ! -f "$C/grep.raw" ] || [ "$(cat "$C/grep.pin" 2>/dev/null || true)" != "$PIN" ]; then
        W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
        make_linklib "$W/lib"
        LINKFLAGS="-pie -Wl,--build-id=none -Wl,--dynamic-linker,/efi/incudela/lib/ld-linux-x86-64.so.2 -Wl,-rpath,/efi/incudela/lib -L$W/lib"
        tar -C "$W" -xJf "$A/$GREP_TAR"
        (
            cd "$W/grep-3.11"
            ./configure --disable-nls --disable-perl-regexp CFLAGS="-fPIE -O2" >cfg.log 2>&1 || { tail -30 cfg.log; exit 5; }
            make -j8 LDFLAGS="$LINKFLAGS" >build.log 2>&1 || { tail -30 build.log; exit 5; }
        )
        cp "$W/grep-3.11/src/grep" "$C/grep.raw"
        printf '%s\n' "$PIN" > "$C/grep.pin"
        rm -rf "$W"; trap - EXIT
    fi
    seal_app grep
    built="$built grep.elf"
fi

# 4. GNU Bash 5.2.37
if [ -f "$A/$BASH_TAR" ]; then
    echo "$BASH_SHA  $A/$BASH_TAR" | sha256sum -c --quiet - || { echo "bash: tarball SHA-256 mismatch"; exit 3; }
    PIN=$(sha256sum "$T/apps.sh" "$A/$BASH_TAR" "$C/libc.so" | sha256sum | awk '{print $1}')
    if [ ! -f "$C/bash.raw" ] || [ "$(cat "$C/bash.pin" 2>/dev/null || true)" != "$PIN" ]; then
        W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
        make_linklib "$W/lib"
        LINKFLAGS="-pie -Wl,--build-id=none -Wl,--dynamic-linker,/efi/incudela/lib/ld-linux-x86-64.so.2 -Wl,-rpath,/efi/incudela/lib -L$W/lib"
        tar -C "$W" -xzf "$A/$BASH_TAR"
        (
            cd "$W/bash-5.2.37"
            ./configure --without-bash-malloc --disable-nls --disable-readline --disable-history --disable-bang-history --disable-progcomp CFLAGS="-fPIE -O2" >cfg.log 2>&1 || { tail -30 cfg.log; exit 5; }
            make -j8 >build.log 2>&1 || { tail -30 build.log; exit 5; }
            rm -f bash
            make bash LOCAL_LDFLAGS="$LINKFLAGS" >link.log 2>&1 || { tail -30 link.log; exit 5; }
        )
        cp "$W/bash-5.2.37/bash" "$C/bash.raw"
        printf '%s\n' "$PIN" > "$C/bash.pin"
        rm -rf "$W"; trap - EXIT
    fi
    seal_app bash
    built="$built bash.elf"
fi

if [ -n "$built" ]; then
    echo "lxapps: staged$built (sealed) from pinned upstream sources"
fi
