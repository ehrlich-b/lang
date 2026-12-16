#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern void probe_bytes(uintptr_t);
extern void probe_pair(uintptr_t);

enum { GUARD = 8, CAPACITY = 144 };
static _Alignas(8) unsigned char storage[GUARD + CAPACITY + GUARD];
static unsigned char *const base = storage + GUARD;

static void hex(const unsigned char *p, size_t n) {
    for (size_t i = 0; i < n; ++i) printf("%02x", (unsigned)p[i]);
}

static size_t payload;

static void reset(const char *name, unsigned fill, size_t size) {
    if (size > CAPACITY) abort();
    payload = size;
    memset(storage, 0xa5, GUARD);
    memset(base, fill, payload);
    memset(base + payload, 0x5a, GUARD);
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
static void snapshot(const unsigned char *region) {
    unsigned char image[sizeof storage];
    memcpy(image, region, payload + 2 * GUARD);
    printf(" guard=");
    hex(image, GUARD);
    putchar(',');
    hex(image + GUARD + payload, GUARD);
    printf(" bytes=");
    hex(image + GUARD, payload);
}

void layout_snapshot(uint64_t b, uint64_t a) {
    printf(" reads=%" PRIu64 ",%" PRIu64, b, a);
    snapshot(storage);
}

extern void probe_box(uintptr_t, int64_t);
extern void probe_nested(uintptr_t, int64_t);
extern void probe_rows_bytes(uintptr_t);
extern void probe_rows_pair(uintptr_t);
extern void probe_copy_bytes(uintptr_t, uintptr_t);
extern void probe_copy_pair(uintptr_t, uintptr_t);
extern void probe_next_pair(uintptr_t);
extern void probe_pair_local(uintptr_t);
extern void probe_bytes_local(uintptr_t);

void layout_offset(uintptr_t address) {
    printf(" offset=%" PRIuPTR, address - (uintptr_t)base);
}

void layout_width(uint64_t observed, uint64_t failed, uint64_t indexed) {
    printf(" observed=%" PRIu64 " failed=%" PRIu64 " indexed=%" PRIu64,
           observed, failed, indexed);
    snapshot(storage);
}

void layout_local(uint64_t result, uint64_t a, uint64_t b) {
    printf(" result=%" PRIu64 " caller=%" PRIu64 ",%" PRIu64, result, a, b);
}

static void pattern(unsigned char *p) {
    for (size_t i = 0; i < payload; ++i) p[i] = (unsigned char)(i + 1);
}

static void copy(const char *name, size_t size, void (*probe)(uintptr_t, uintptr_t)) {
    _Alignas(8) unsigned char source[sizeof storage];
    reset(name, 0xcc, size);
    memcpy(source, storage, size + 2 * GUARD);
    pattern(source + GUARD);
    probe((uintptr_t)base, (uintptr_t)(source + GUARD));
    size_t prefix = 0;
    while (prefix < size && base[prefix] == (unsigned char)(prefix + 1)) ++prefix;
    printf(" copied=%zu/%zu source", prefix, size);
    snapshot(source);
    printf(" destination");
    snapshot(storage);
    putchar('\n');
}

static void local(const char *name, void (*probe)(uintptr_t)) {
    const uint64_t pair[] = {10, 32};
    reset(name, 0, 16);
    memcpy(base, pair, sizeof pair);
    probe((uintptr_t)base);
    snapshot(storage);
    putchar('\n');
}

static void values(void) {
    for (int i = 0; i < 2; ++i) {
        reset(i ? "Box.indexed" : "Box.direct", 0xcc, 8);
        probe_box((uintptr_t)base, i);
        putchar('\n');
    }
    for (int i = 0; i < 2; ++i) {
        reset(i ? "Nested.indirect" : "Nested.direct", 0, 32);
        probe_nested((uintptr_t)base, i);
        putchar('\n');
    }
    reset("Bytes.rows", 0, 64);
    probe_rows_bytes((uintptr_t)base);
    putchar('\n');
    reset("Pair.rows", 0, 64);
    probe_rows_pair((uintptr_t)base);
    putchar('\n');
    copy("Bytes.copy", 16, probe_copy_bytes);
    copy("Pair.copy", 16, probe_copy_pair);
    reset("Pair.next", 0, 48);
    pattern(base);
    probe_next_pair((uintptr_t)base);
    snapshot(storage);
    putchar('\n');
    local("Pair.local", probe_pair_local);
#if SAFE_BYTES_STACK
    local("Bytes.local", probe_bytes_local);
#else
    puts("Bytes.local disabled");
#endif
}

// Compare the live pointer as bytes. Only normalize an exact match in the
// snapshot, leaving the actual pointer and any overwrite untouched.
static uint64_t live;

void layout_pointer(uintptr_t address) {
    uintptr_t next = address - (uintptr_t)base;
    uintptr_t expected = (uintptr_t)&live;
    if (next > payload - sizeof expected) abort();
    int intact = memcmp(base + next, &expected, sizeof expected) == 0;
    unsigned char image[sizeof storage];
    memcpy(image, storage, payload + 2 * GUARD);
    if (intact) memset(image + GUARD + next, 0, sizeof expected);
    printf(" stride=%" PRIuPTR " intact=%d", next, intact);
    snapshot(image);
}

void layout_reset(void) {
    memset(base, 0, payload);
}

// Sizes are handwritten single-record reservations, independent of C layout.
#define READER(name, size) do { \
    extern void probe_##name(uintptr_t, uintptr_t); \
    extern void probe_copy_##name(uintptr_t, uintptr_t); \
    reset(#name, 0, 2 * (size)); \
    probe_##name((uintptr_t)base, (uintptr_t)&live); \
    putchar('\n'); \
    copy(#name ".copy", size, probe_copy_##name); \
} while (0)

static void readers(void) {
    READER(LoxRecovery, 32);
    READER(GoExpr, 64);
    READER(ZigBinding, 56);
    READER(MdHtml, 24);
    READER(MdLine, 56);
    READER(MdInline, 72);
    READER(MdBracket, 40);
}

// Isolated C replay of the zero-filled Pair row, then a disjoint copy.
// Each invocation changes at most one operation.
static int control(const char *fault) {
    reset("Pair", 0, 32);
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
            reset(kind ? "Pair" : "Bytes", fills[i], 32);
            if (kind) probe_pair((uintptr_t)base);
            else probe_bytes((uintptr_t)base);
            putchar('\n');
        }
    }
    values();
    readers();
    return 0;
}
