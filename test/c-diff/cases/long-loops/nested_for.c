#include <stdio.h>
int main(void) {
    long s = 0, j;
    for (long i = 0; i < 700000; i++)
        for (j = 0; j < 2; j++) s += j;
    printf("%ld\n", s);
    return 0;
}
