#include <stdio.h>
int main(void) {
    long s = 0;
    int i = 0;
again:
    switch (i % 3) {
    case 0: s += i > 5 ? 1 : 2; break;
    case 1: { int t = i; s += t ? t & 7 : 0; break; }
    default: for (int k = 0; k < 2; k++) s += k;
    }
    if (++i < 1000000) goto again;
    printf("%ld\n", s);
    return 0;
}
