#include <stdio.h>
static unsigned x[1] = { 2 };
static int total = 1;
static double d = 1.5;
static unsigned set_bit(void) { x[0] |= 128; return 1; }
static int bump(void) { total += 100; return 5; }
static double grow(void) { d *= 4; return 0.25; }
int main(void) {
    x[0] |= set_bit();
    total += bump();
    d += grow();
    printf("%u %d %g\n", x[0], total, d);
    int local = 3, *p = &local;
    *p <<= bump() - 3;
    total -= bump();
    printf("%d %d\n", local, total);
    return 0;
}
