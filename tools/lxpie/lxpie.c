/* tools/lxpie/lxpie.c: static-PIE Linux test program (shared libraries, slice 1; docs/linux-compat.md).
 *
 * Built by tools/lxpie/build.sh from this source with the pinned musl (the same musl the BusyBox
 * build uses), linked as a static position-independent executable (ET_DYN, musl rcrt1.o, no
 * PT_INTERP), tagged EI_OSABI = 3 and sealed --foreign. It runs only in the compat sandbox
 * (`run lxpie`). It checks what the kernel must give a PIE: a load bias on the segments and the
 * entry, AT_PHDR / AT_PHENT / AT_PHNUM naming its own program headers in memory, AT_ENTRY equal to
 * its entry plus the bias, AT_BASE 0 (no interpreter), and that musl's startup relocated it (a
 * function pointer in a global, filled by an R_X86_64_RELATIVE relocation) and set up TLS. */
#include <stdio.h>
#include <elf.h>
#include <link.h>
#include <sys/auxv.h>
#include <stdint.h>

static int checks, fails;
static int counter;

static int bump(void) { return ++counter; }
static int (*counter_ptr)(void) = bump;  /* R_X86_64_RELATIVE: filled by the static-PIE startup */

static _Thread_local int tls_a = 41;
static _Thread_local int tls_b;

static void check(int ok, const char *what) {
    checks++;
    if (!ok) { fails++; printf("lxpie: FAIL %s\n", what); }
}

int main(int argc, char **argv) {
    unsigned long phdr = getauxval(AT_PHDR), phent = getauxval(AT_PHENT), phnum = getauxval(AT_PHNUM);
    unsigned long entry = getauxval(AT_ENTRY), base = getauxval(AT_BASE), pagesz = getauxval(AT_PAGESZ);
    printf("lxpie: argc %d argv[0] %s AT_PHDR %#lx AT_PHENT %lu AT_PHNUM %lu AT_ENTRY %#lx AT_BASE %#lx\n",
           argc, argv[0], phdr, phent, phnum, entry, base);
    check(pagesz == 4096, "AT_PAGESZ 4096");
    check(phent == sizeof(Elf64_Phdr), "AT_PHENT 56");
    check(phdr != 0 && (phdr & 7) == 0 && phnum >= 4 && phnum < 64, "AT_PHDR present");
    check(base == 0, "AT_BASE 0 (no interpreter)");
    const Elf64_Phdr *ph = (const Elf64_Phdr *)phdr;
    unsigned long bias = 0, loads = 0, dyn_va = 0, min_va = ~0UL;
    int have_dyn = 0, interp = 0;
    for (unsigned long i = 0; phdr && i < phnum; i++) {
        if (ph[i].p_type == PT_LOAD) {
            loads++;
            if (ph[i].p_vaddr < min_va) min_va = ph[i].p_vaddr;
        }
        if (ph[i].p_type == PT_DYNAMIC) { have_dyn = 1; dyn_va = ph[i].p_vaddr; }
        if (ph[i].p_type == PT_INTERP) interp = 1;
    }
    check(loads >= 2 && !interp, "program headers list PT_LOADs and no PT_INTERP");
    /* the load bias: AT_PHDR minus the link-time address of the table (e_phoff, in the first LOAD) */
    const Elf64_Ehdr *eh = (const Elf64_Ehdr *)(phdr - 64);
    check(eh->e_ident[0] == 0x7f && eh->e_ident[1] == 'E' && eh->e_type == ET_DYN && eh->e_phnum == phnum,
          "AT_PHDR sits 64 bytes after the ELF header in memory");
    bias = phdr - eh->e_phoff;
    printf("lxpie: load bias %#lx, entry in the file %#lx\n", bias, (unsigned long)eh->e_entry);
    check(bias != 0 && (bias & 0xfff) == 0, "nonzero page-aligned load bias");
    check(entry == bias + eh->e_entry, "AT_ENTRY = bias + e_entry");
    check(min_va < 0x10000, "PIE segments are linked at 0");
    /* musl's rcrt1 relocated the image: the global function pointer holds bump + bias */
    check((unsigned long)counter_ptr == (unsigned long)&bump && counter_ptr() == 1, "relocated global function pointer");
    /* and the dynamic table is where PT_DYNAMIC says, plus the bias */
    int nrel = 0;
    if (have_dyn) {
        const Elf64_Dyn *d = (const Elf64_Dyn *)(bias + dyn_va);
        for (; d->d_tag != DT_NULL; d++) if (d->d_tag == DT_RELA) nrel = 1;
    }
    check(have_dyn && nrel, "PT_DYNAMIC reachable through the bias");
    tls_b = 1;
    check(tls_a + tls_b == 42, "thread-local storage");
    if (fails) printf("lxpie: FAIL (%d of %d checks)\n", fails, checks);
    else printf("lxpie: PASS (%d checks)\n", checks);
    return fails;
}
