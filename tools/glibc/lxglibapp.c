/* tools/glibc/lxglibapp.c -- next-0250 (shared libraries, slice 4): multi-library dynamically
 * linked glibc 2.41 application for Incudela's Linux compatibility sandbox. Links against both
 * libfcodec.so and libc.so.6 through ld-linux-x86-64.so.2 (RUNPATH /efi/incudela/lib) under strict
 * W^X and per-exec ASLR. Exercises real stdio file I/O on granted /efi/incudela/docs files (LFN
 * text + 96 KiB big.bin), cross-DSO LZSS compression/decompression + CRC-32 byte-for-byte round-trip
 * via libfcodec.so, and heap allocation + qsort via libc.so.6. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/auxv.h>

extern uint32_t fcodec_crc32(const uint8_t *data, size_t len);
extern size_t fcodec_compress(const uint8_t *in, size_t in_len, uint8_t **out_buf);
extern size_t fcodec_decompress(const uint8_t *in, size_t in_len, uint8_t **out_buf);
extern void fcodec_free(void *p);

static int checks = 0;
static int fails = 0;

static void check(int ok, const char *what) {
    checks++;
    if (!ok) {
        fails++;
        printf("lxglibapp: FAIL %s\n", what);
    }
}

typedef struct {
    uint32_t key;
    uint32_t idx;
} Rec;

static int cmp_rec(const void *a, const void *b) {
    uint32_t ka = ((const Rec *)a)->key;
    uint32_t kb = ((const Rec *)b)->key;
    return (ka > kb) - (ka < kb);
}

int main(void) {
    unsigned long at_base = getauxval(AT_BASE);
    unsigned long at_phdr = getauxval(AT_PHDR);
    unsigned long pie_bias = at_phdr ? (at_phdr - 64UL) : 0UL;
    unsigned long dso_addr = (unsigned long)(uintptr_t)&fcodec_crc32;

    /* 1. ASLR windows and multi-library placement */
    check(at_base >= 0x00007f0000000000UL && at_base < 0x00007f8000000000UL && (at_base & 0x1fffffUL) == 0,
          "AT_BASE in interpreter ASLR window");
    check(pie_bias >= 0x400000UL && pie_bias < 0x0000100000000000UL && (pie_bias & 0x1fffffUL) == 0,
          "PIE load bias in ASLR window");
    check(dso_addr >= 0x0000700000000000UL && dso_addr < 0x00007f0000000000UL,
          "libfcodec.so resolved inside mmap arena");

    /* 2. Stdio read of granted LFN text file */
    FILE *nf = fopen("/efi/incudela/docs/Long File Name Notes.txt", "rb");
    int notes_ok = 0;
    if (nf) {
        if (fseek(nf, 0, SEEK_END) == 0) {
            long nsz = ftell(nf);
            if (nsz > 20 && nsz < 4096 && fseek(nf, 0, SEEK_SET) == 0) {
                char *nbuf = (char *)malloc((size_t)nsz + 1);
                if (nbuf) {
                    size_t nr = fread(nbuf, 1, (size_t)nsz, nf);
                    nbuf[nr] = 0;
                    if (nr == (size_t)nsz && strstr(nbuf, "Forge long file name test") != NULL)
                        notes_ok = 1;
                    free(nbuf);
                }
            }
        }
        fclose(nf);
    }
    check(notes_ok, "stdio fopen/fseek/ftell/fread on granted LFN text file");

    /* 3. Stdio read of 96 KiB binary file + deterministic pattern check */
    FILE *bf = fopen("/efi/incudela/docs/big.bin", "rb");
    size_t blen = 0;
    uint8_t *big = NULL;
    int pat_ok = 0;
    if (bf) {
        if (fseek(bf, 0, SEEK_END) == 0) {
            long bsz = ftell(bf);
            if (bsz == 98304 && fseek(bf, 0, SEEK_SET) == 0) {
                big = (uint8_t *)malloc((size_t)bsz);
                if (big && fread(big, 1, (size_t)bsz, bf) == (size_t)bsz) {
                    blen = (size_t)bsz;
                    pat_ok = 1;
                    for (size_t i = 0; i < blen; i++) {
                        if (big[i] != (uint8_t)((i * 7 + (i >> 9)) & 255)) {
                            pat_ok = 0;
                            break;
                        }
                    }
                }
            }
        }
        fclose(bf);
    }
    check(blen == 98304 && pat_ok, "stdio read + verify 98304-byte big.bin");

    /* 4. Compress + decompress round-trip + CRC-32 via libfcodec.so */
    uint32_t crc_orig = big ? fcodec_crc32(big, blen) : 0;
    uint8_t *comp = NULL;
    size_t clen = big ? fcodec_compress(big, blen, &comp) : 0;
    check(clen > 8 && clen < blen / 2, "libfcodec.so LZSS compressed big.bin by >2x");

    uint8_t *decomp = NULL;
    size_t dlen = comp ? fcodec_decompress(comp, clen, &decomp) : 0;
    uint32_t crc_dec = decomp ? fcodec_crc32(decomp, dlen) : 0;
    check(dlen == blen && decomp && memcmp(big, decomp, blen) == 0 && crc_dec == crc_orig,
          "libfcodec.so decompress byte-for-byte + CRC-32 match");

    printf("lxglibapp: compressed %lu -> %lu bytes, roundtrip OK, crc32 0x%08x\n",
           (unsigned long)blen, (unsigned long)clen, crc_orig);
    fcodec_free(comp);
    fcodec_free(decomp);
    free(big);

    /* 5. Heap + qsort stress via libc.so.6 */
    const size_t N = 512;
    Rec *recs = (Rec *)malloc(N * sizeof(Rec));
    int sort_ok = 0;
    if (recs) {
        uint32_t st = 0x12345678u;
        for (size_t i = 0; i < N; i++) {
            st = st * 1664525u + 1013904223u;
            recs[i].key = st;
            recs[i].idx = (uint32_t)i;
        }
        qsort(recs, N, sizeof(Rec), cmp_rec);
        sort_ok = 1;
        for (size_t i = 1; i < N; i++) {
            if (recs[i - 1].key > recs[i].key) { sort_ok = 0; break; }
        }
        free(recs);
    }
    check(sort_ok, "malloc + qsort 512 records");

    if (fails == 0)
        printf("lxglibapp: PASS (%d checks)\n", checks);
    else
        printf("lxglibapp: FAILED (%d of %d checks)\n", fails, checks);
    return fails == 0 ? 0 : 1;
}
