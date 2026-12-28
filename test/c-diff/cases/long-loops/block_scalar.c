#include <stdio.h>
int main(void) {
    long s = 0;
    for (int i = 0; i < 1000000; i++) { int t = i * 2; s += t; }
    printf("%ld\n", s);
    return 0;
}
