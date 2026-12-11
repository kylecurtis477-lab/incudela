/* tools/lxpie/dyn.c: a dynamically linked Linux test program (shared libraries, slice 1 negative case;
 * docs/linux-compat.md). Built by tools/lxpie/build.sh against the pinned musl as a PIE with a
 * PT_INTERP (/lib/ld-musl-x86_64.so.1), tagged EI_OSABI = 3 and sealed --foreign. Until the
 * interpreter is loaded (a later slice) the kernel must refuse it at exec, never start it at its
 * unrelocated entry. It runs on the host, so a boot that ever reaches its main prints "lxdyn: ran". */
#include <stdio.h>
int main(void) {
    printf("lxdyn: ran (a dynamically linked program started)\n");
    return 0;
}
