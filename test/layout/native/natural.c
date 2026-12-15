#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

struct Bytes { uint8_t a, b; };
struct Pair { int64_t a, b; };

int main(void) {
    printf("Bytes %zu/%zu/%zu,%zu\n", sizeof(struct Bytes), _Alignof(struct Bytes),
           offsetof(struct Bytes, a), offsetof(struct Bytes, b));
    printf("Pair %zu/%zu/%zu,%zu\n", sizeof(struct Pair), _Alignof(struct Pair),
           offsetof(struct Pair, a), offsetof(struct Pair, b));
    return 0;
}
