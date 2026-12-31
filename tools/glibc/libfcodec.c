/* tools/glibc/libfcodec.c -- next-0250 (shared libraries, slice 4): shared library (libfcodec.so)
 * built against pinned glibc 2.41 for Incudela's Linux compatibility sandbox. Exports an IEEE 802.3
 * CRC-32 and an LZSS sliding-window compressor / decompressor backed by glibc malloc/realloc/free,
 * so lxglibapp exercises multi-library dynamic linking (DT_NEEDED libfcodec.so + libc.so.6) and
 * cross-DSO PLT/GOT symbol resolution through ld-linux-x86-64.so.2 under strict W^X. */
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

uint32_t fcodec_crc32(const uint8_t *data, size_t len) {
    uint32_t crc = 0xFFFFFFFFu;
    for (size_t i = 0; i < len; i++) {
        crc ^= (uint32_t)data[i];
        for (int b = 0; b < 8; b++) {
            uint32_t mask = -(crc & 1u);
            crc = (crc >> 1) ^ (0xEDB88320u & mask);
        }
    }
    return ~crc;
}

static size_t ensure_cap(uint8_t **buf, size_t *cap, size_t need) {
    if (need <= *cap) return 1;
    size_t ncap = *cap ? *cap : 4096;
    while (ncap < need) ncap *= 2;
    uint8_t *nb = (uint8_t *)realloc(*buf, ncap);
    if (!nb) return 0;
    *buf = nb;
    *cap = ncap;
    return 1;
}

static uint32_t hash3(const uint8_t *p) {
    uint32_t v = ((uint32_t)p[0] << 16) | ((uint32_t)p[1] << 8) | (uint32_t)p[2];
    return (v * 2654435761u) >> 20; /* 12-bit index (4096 entries) */
}

size_t fcodec_compress(const uint8_t *in, size_t in_len, uint8_t **out_buf) {
    if (!in || !out_buf || in_len == 0 || in_len > 0x1000000u) return 0;
    int32_t *ht = (int32_t *)malloc(4096 * sizeof(int32_t));
    if (!ht) return 0;
    for (size_t i = 0; i < 4096; i++) ht[i] = -1;

    size_t cap = in_len / 2 + 64;
    uint8_t *out = (uint8_t *)malloc(cap);
    if (!out) {
        free(ht);
        return 0;
    }
    /* 8-byte header: magic "FC01" + little-endian uint32_t orig_len */
    out[0] = 'F'; out[1] = 'C'; out[2] = '0'; out[3] = '1';
    out[4] = (uint8_t)(in_len & 0xFFu);
    out[5] = (uint8_t)((in_len >> 8) & 0xFFu);
    out[6] = (uint8_t)((in_len >> 16) & 0xFFu);
    out[7] = (uint8_t)((in_len >> 24) & 0xFFu);
    size_t opos = 8;
    size_t ipos = 0;

    while (ipos < in_len) {
        if (!ensure_cap(&out, &cap, opos + 20)) {
            free(out);
            free(ht);
            return 0;
        }
        size_t flag_pos = opos++;
        uint8_t flags = 0;
        for (int bit = 0; bit < 8 && ipos < in_len; bit++) {
            size_t best_len = 0;
            size_t best_dist = 0;
            if (ipos + 3 <= in_len) {
                uint32_t h = hash3(in + ipos);
                int32_t prev = ht[h];
                ht[h] = (int32_t)ipos;
                if (prev >= 0 && ipos - (size_t)prev <= 4095) {
                    size_t dist = ipos - (size_t)prev;
                    size_t maxl = in_len - ipos;
                    if (maxl > 18) maxl = 18;
                    size_t ml = 0;
                    while (ml < maxl && in[(size_t)prev + ml] == in[ipos + ml]) ml++;
                    if (ml >= 3) {
                        best_len = ml;
                        best_dist = dist;
                    }
                }
            }
            if (best_len >= 3) {
                flags |= (uint8_t)(1u << bit);
                uint16_t tok = (uint16_t)(((best_dist & 0x0FFFu) << 4) | ((best_len - 3) & 0x0Fu));
                out[opos++] = (uint8_t)(tok & 0xFFu);
                out[opos++] = (uint8_t)((tok >> 8) & 0xFFu);
                for (size_t k = 1; k < best_len && ipos + k + 3 <= in_len; k++)
                    ht[hash3(in + ipos + k)] = (int32_t)(ipos + k);
                ipos += best_len;
            } else {
                out[opos++] = in[ipos++];
            }
        }
        out[flag_pos] = flags;
    }

    free(ht);
    *out_buf = out;
    return opos;
}

size_t fcodec_decompress(const uint8_t *in, size_t in_len, uint8_t **out_buf) {
    if (!in || !out_buf || in_len < 8) return 0;
    if (in[0] != 'F' || in[1] != 'C' || in[2] != '0' || in[3] != '1') return 0;
    uint32_t orig_len = (uint32_t)in[4] | ((uint32_t)in[5] << 8) |
                        ((uint32_t)in[6] << 16) | ((uint32_t)in[7] << 24);
    if (orig_len == 0 || orig_len > 0x1000000u) return 0;

    uint8_t *out = (uint8_t *)malloc(orig_len);
    if (!out) return 0;
    size_t ipos = 8;
    size_t opos = 0;

    while (opos < orig_len) {
        if (ipos >= in_len) { free(out); return 0; }
        uint8_t flags = in[ipos++];
        for (int bit = 0; bit < 8 && opos < orig_len; bit++) {
            if (flags & (uint8_t)(1u << bit)) {
                if (ipos + 2 > in_len) { free(out); return 0; }
                uint16_t tok = (uint16_t)in[ipos] | ((uint16_t)in[ipos + 1] << 8);
                ipos += 2;
                size_t dist = (size_t)(tok >> 4);
                size_t ml = (size_t)(tok & 0x0Fu) + 3;
                if (dist == 0 || dist > opos || opos + ml > orig_len) {
                    free(out);
                    return 0;
                }
                for (size_t k = 0; k < ml; k++)
                    out[opos + k] = out[opos - dist + k];
                opos += ml;
            } else {
                if (ipos >= in_len) { free(out); return 0; }
                out[opos++] = in[ipos++];
            }
        }
    }

    *out_buf = out;
    return opos;
}

void fcodec_free(void *p) {
    free(p);
}
