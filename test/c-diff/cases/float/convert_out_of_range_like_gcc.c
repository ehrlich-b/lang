#include <stdio.h>
int main(void) {
    volatile double big = 1e10, neg = -1.0, huge = 1e300, c = 300.0;
    printf("%u %d %d %d %ld\n", (unsigned)neg, (int)big, (char)c, (short)huge, (long)huge);
    return 0;
}
