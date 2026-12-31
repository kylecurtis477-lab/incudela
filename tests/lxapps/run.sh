#!/bin/bash
# tests/lxapps/run.sh (linux-apps-0260): host-only checks for real dynamically linked Linux applications
# (Lua 5.4.7, SQLite 3.47.2 CLI, GNU grep 3.11, GNU Bash 5.2.37) built by tools/glibc/apps.sh against
# pinned glibc 2.41, plus kernel ABI checks for the four syscalls added for them (getrusage 98,
# getgroups 115, sigaltstack 131 + SA_ONSTACK, fadvise64 221). Boot checks are in tests/os/run.sh.
# No QEMU here.
# desktop-0262: when LXAPPS_SRC is set and holds the four pinned tarballs (as in every gate), the staged images and
# the cached unsealed binaries must exist: checks 3 and 4 FAIL instead of skipping. run_tests.sh runs this as item
# t_lxapps at the end of lane S, after the builds that fill GLIBC_CACHE.
cd "$(dirname "$0")/../.."
fail=0
ok() { echo "PASS lxapps-$1"; }
bad() { echo "FAIL lxapps-$1: $2"; fail=1; }
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT

# 1. Kernel syscall ABI constants match host Linux headers
cat > "$T/abi.c" <<'C'
#define _GNU_SOURCE
#include <signal.h>
#include <stdio.h>
#include <sys/syscall.h>
int main(void) {
    printf("getrusage %d\ngetgroups %d\nsigaltstack %d\nfadvise64 %d\n",
           SYS_getrusage, SYS_getgroups, SYS_sigaltstack, SYS_fadvise64);
    printf("SA_ONSTACK = 0x%08x\nSS_DISABLE = %d\n", SA_ONSTACK, SS_DISABLE);
    return 0;
}
C
if cc -O2 -Wall -Werror -o "$T/abi" "$T/abi.c" && "$T/abi" > "$T/abi.txt"; then
  if python3 - examples/kernel/linux.cudi "$T/abi.txt" <<'PY'
import sys
lx = open(sys.argv[1]).read()
miss = []
for l in open(sys.argv[2]).read().splitlines():
    if l.startswith("getrusage "):
        if "if nr == %s:\n        return lx_getrusage(a, b)" % l.split()[1] not in lx:
            miss.append(l)
    elif l.startswith("getgroups "):
        if "if nr == %s:\n        return lx_getgroups(a, b)" % l.split()[1] not in lx:
            miss.append(l)
    elif l.startswith("sigaltstack "):
        if "if nr == %s:\n        return lx_sigaltstack(a, b)" % l.split()[1] not in lx:
            miss.append(l)
    elif l.startswith("fadvise64 "):
        if "elif nr == %s:\n            r = lx_fadvise64(a, b, c, d)" % l.split()[1] not in lx:
            miss.append(l)
    elif l + "\n" not in lx:
        miss.append(l)
if miss:
    sys.exit("differs: " + "; ".join(miss))
PY
  then ok "abi (syscalls 98/115/131/221, SA_ONSTACK, SS_DISABLE)"; else bad abi "kernel constants"; fi
else
  bad abi "host header probe failed"
fi

# 2. Least-privilege manifests: only /efi/incudela/lib and /efi/incudela/docs
mf_bad=""
for app in lua sqlite3 grep bash; do
  f="examples/apps/$app.mf"
  if [ ! -f "$f" ]; then mf_bad="$mf_bad $app(missing)"; continue; fi
  grants=$(grep -v '^[[:space:]]*#' "$f" | grep -v '^[[:space:]]*$' | sort | tr '\n' '|')
  if [ "$grants" != "dir /efi/incudela/docs|dir /efi/incudela/lib|" ]; then
    mf_bad="$mf_bad $app($grants)"
  fi
done
if [ -z "$mf_bad" ]; then ok "manifests (lua, sqlite3, grep, bash least-privilege lib+docs only)"; else bad manifests "$mf_bad"; fi

# 3. Sealed ELF invariants on built images (when staged)
C=${GLIBC_CACHE:-/workspace/glibc-stage/cache}
need=""
if [ -n "${LXAPPS_SRC:-}" ] && [ -f "$LXAPPS_SRC/lua-5.4.7.tar.gz" ] && [ -f "$LXAPPS_SRC/sqlite-autoconf-3470200.tar.gz" ] \
   && [ -f "$LXAPPS_SRC/grep-3.11.tar.xz" ] && [ -f "$LXAPPS_SRC/bash-5.2.37.tar.gz" ]; then
  need="LXAPPS_SRC=$LXAPPS_SRC holds the pinned tarballs"
fi
if [ -f build/user/lua.elf ] && [ -f build/user/sqlite3.elf ] && [ -f build/user/grep.elf ] && [ -f build/user/bash.elf ]; then
  elf_bad=""
  for app in lua sqlite3 grep bash; do
    I="build/user/$app.elf"
    if [ "$(od -An -tu1 -j7 -N1 "$I" | tr -d ' ')" != 3 ]        || [ "$(od -An -tu2 -j16 -N2 "$I" | tr -d ' ')" != 3 ]        || ! readelf -lW "$I" | grep -q "Requesting program interpreter: /efi/incudela/lib/ld-linux-x86-64.so.2]"        || ! readelf -d "$I" | grep -q "RUNPATH.*\[/efi/incudela/lib\]"; then
      elf_bad="$elf_bad $app(hdr)"
    fi
    needed=$(readelf -d "$I" | awk '/\(NEEDED\)/{gsub(/[\[\]]/, "", $5); print $5}' | sort | tr '\n' ',')
    case "$app" in
      lua|sqlite3) [ "$needed" = "libc.so.6,libm.so.6," ] || elf_bad="$elf_bad $app(needed=$needed)" ;;
      grep|bash)   [ "$needed" = "libc.so.6," ] || elf_bad="$elf_bad $app(needed=$needed)" ;;
    esac
  done
  if [ -z "$elf_bad" ]; then ok "elf (lua, sqlite3, grep, bash: OSABI 3 PIE, PT_INTERP, RUNPATH, pinned NEEDED)"; else bad elf "$elf_bad"; fi
elif [ -n "$need" ]; then
  bad elf "build/user/{lua,sqlite3,grep,bash}.elf missing ($need)"
else
  ok "elf (tarballs not staged in this run; skipped)"
fi

# 4. Host execution under pinned glibc 2.41 ld.so against the exact ESP scripts + negative EACCES checks
if [ -f "$C/ld.so" ] && [ -f "$C/libc.so" ] && [ -f "$C/libm.so" ]    && [ -f "$C/lua.raw" ] && [ -f "$C/sqlite3.raw" ] && [ -f "$C/grep.raw" ] && [ -f "$C/bash.raw" ]; then
  mkdir -p "$T/lib"
  ln -s "$C/libc.so" "$T/lib/libc.so.6"
  ln -s "$C/libm.so" "$T/lib/libm.so.6"
  touch "$T/deny" && chmod 000 "$T/deny"

  lua_out=$("$C/ld.so" --library-path "$T/lib" "$C/lua.raw" examples/efi/scripts/app_lua.lua examples/efi/scripts/hello.sh "$T/deny")
  [ "$lua_out" = "lua-app: sum=5050 str=incudela:LUA:5.4 co=14,21 sqrt=12 doc=ok deny=ok" ]     && ok "host-lua ($lua_out)" || bad host-lua "got: $lua_out"

  sql_out=$("$C/ld.so" --library-path "$T/lib" "$C/sqlite3.raw" -init examples/efi/scripts/app_sqlite.sql :memory: .quit)
  [ "$sql_out" = "sqlite-app: rows=4 sum=764 top=sqlite:db" ]     && ok "host-sqlite3 ($sql_out)" || bad host-sqlite3 "got: $sql_out"

  grep_out=$("$C/ld.so" --library-path "$T/lib" "$C/grep.raw" -En '^echo' examples/efi/scripts/hello.sh)
  grep_exp=$(printf '8:echo "5! = $f"\n13:echo "notes has $lines lines"')
  "$C/ld.so" --library-path "$T/lib" "$C/grep.raw" foo "$T/deny" >/dev/null 2>&1; grep_deny_rc=$?
  [ "$grep_out" = "$grep_exp" ] && [ "$grep_deny_rc" = 2 ]     && ok "host-grep (2 matches, EACCES rc=2)" || bad host-grep "out=$grep_out deny_rc=$grep_deny_rc"

  bash_out=$("$C/ld.so" --library-path "$T/lib" "$C/bash.raw" examples/efi/scripts/app_bash.sh /usr/bin/tr "" "$T/deny")
  [ "$bash_out" = "bash-app: sum=42 up=INCUDELA-LINUX-COMPAT match=yes deny=ok" ]     && ok "host-bash ($bash_out)" || bad host-bash "got: $bash_out"

  chmod 600 "$T/deny"
elif [ -n "$need" ]; then
  bad host-run "pinned app binaries not cached in $C ($need)"
else
  ok "host-run (pinned app binaries not cached in $C; skipped)"
fi

exit $fail
