#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern void probe_bytes(uintptr_t);
extern void probe_pair(uintptr_t);

enum { GUARD = 8, PAYLOAD = 32 };
static _Alignas(8) unsigned char storage[GUARD + PAYLOAD + GUARD];
static unsigned char *const base = storage + GUARD;

static void hex(const unsigned char *p, size_t n) {
    for (size_t i = 0; i < n; ++i) printf("%02x", (unsigned)p[i]);
}

static void reset(const char *name, unsigned fill) {
    memset(storage, 0xa5, GUARD);
    memset(base, fill, PAYLOAD);
    memset(base + PAYLOAD, 0x5a, GUARD);
    printf("%s %02x", name, fill);
}

// Only C subtracts addresses. The first offset checks the Lang base itself.
void layout_addresses(uintptr_t first, uintptr_t b, uintptr_t second,
                      uintptr_t a, uintptr_t step) {
    uintptr_t origin = (uintptr_t)base;
    printf(" offsets=%" PRIuPTR ",%" PRIuPTR ",%" PRIuPTR ",%" PRIuPTR ",%" PRIuPTR
           " alias=%d", first - origin, b - origin, second - origin,
           a - origin, step - origin, b == a);
}

// Each callback appends one complete image before Lang can do another store.
void layout_snapshot(uint64_t b, uint64_t a) {
    unsigned char image[sizeof storage];
    memcpy(image, storage, sizeof image);
    printf(" reads=%" PRIu64 ",%" PRIu64 " guard=", b, a);
    hex(image, GUARD);
    putchar(',');
    hex(image + GUARD + PAYLOAD, GUARD);
    printf(" bytes=");
    hex(image + GUARD, PAYLOAD);
}

// Isolated C replay of the zero-filled Pair row, then a disjoint copy.
// Each invocation changes at most one operation.
static int control(const char *fault) {
    reset("Pair", 0);
    unsigned char *next = base + (strcmp(fault, "stride") == 0 ? 8 : 16);
    layout_addresses((uintptr_t)base, (uintptr_t)(base + 8), (uintptr_t)next,
                     (uintptr_t)next, (uintptr_t)next);
    if (strcmp(fault, "guard") == 0) storage[0] ^= 1;
    next[0] = 17;
    layout_snapshot(base[8], next[0]);
    base[8] = 42;
    layout_snapshot(base[8], next[0]);
    unsigned char source[16], dest[16];
    for (size_t i = 0; i < sizeof source; ++i) source[i] = (unsigned char)(i + 1);
    memset(dest, 0xcc, sizeof dest);
    memcpy(dest, source, strcmp(fault, "copy") == 0 ? 8 : sizeof dest);
    printf("\ncopy=");
    hex(dest, sizeof dest);
    putchar('\n');
    return 0;
}

int64_t layout_run(void) {
    const char *fault = getenv("NATIVE_LAYOUT_CONTROL");
    if (fault) return control(fault);
    for (int kind = 0; kind < 2; ++kind) {
        const unsigned fills[] = {0, 0xcc};
        for (size_t i = 0; i < sizeof fills / sizeof fills[0]; ++i) {
            reset(kind ? "Pair" : "Bytes", fills[i]);
            if (kind) probe_pair((uintptr_t)base);
            else probe_bytes((uintptr_t)base);
            putchar('\n');
        }
    }
    return 0;
}
