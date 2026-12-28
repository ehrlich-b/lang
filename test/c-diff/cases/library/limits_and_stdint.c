#include <stdio.h>
#include <limits.h>
#include <stdint.h>
int main(void) {
    printf("%d %d %u %ld %lu\n", INT_MIN, SCHAR_MIN, UINT_MAX, LONG_MIN, ULONG_MAX);
    printf("%d %d %d %ld\n", INT8_MIN, INT16_MAX, INT32_MAX, INT64_MIN);
    printf("%u %lu %lu %lu\n", UINT32_MAX, UINT64_MAX, SIZE_MAX, (unsigned long)UINT64_C(1) << 40);
    printf("%d %d %d %d\n", CHAR_BIT, CHAR_MAX, SHRT_MIN, USHRT_MAX);
    return 0;
}
