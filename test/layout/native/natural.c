#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

struct Bytes { uint8_t a, b; };
struct Pair { int64_t a, b; };

struct Nested { int64_t head; struct Bytes inner; int64_t tail; };

int main(void) {
    printf("Bytes %zu/%zu/%zu,%zu\n", sizeof(struct Bytes), _Alignof(struct Bytes),
           offsetof(struct Bytes, a), offsetof(struct Bytes, b));
    printf("Pair %zu/%zu/%zu,%zu\n", sizeof(struct Pair), _Alignof(struct Pair),
           offsetof(struct Pair, a), offsetof(struct Pair, b));
    printf("Nested %zu/%zu/%zu,%zu,%zu\n", sizeof(struct Nested), _Alignof(struct Nested),
           offsetof(struct Nested, head), offsetof(struct Nested, inner), offsetof(struct Nested, tail));
    return 0;
}
