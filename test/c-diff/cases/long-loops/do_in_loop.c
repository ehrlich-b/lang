#include <stdio.h>
int main(void) {
    long s = 0;
    int i = 0;
    while (i < 1000000) { do { char c = i; s += c; } while (0); i++; }
    printf("%ld\n", s);
    return 0;
}
