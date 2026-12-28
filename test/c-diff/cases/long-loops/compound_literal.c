#include <stdio.h>
int main(void) {
    long s = 0;
    for (int i = 0; i < 500000; i++) {
        int *p = (int[]){i, 2, 3};
        s += p[0] + p[2];
    }
    printf("%ld\n", s);
    return 0;
}
