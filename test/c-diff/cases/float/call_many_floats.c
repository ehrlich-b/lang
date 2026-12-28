#include <stdio.h>
double many(int a, float b, int c, double d, int e, double f, int g, float h, int i, double j, int k, double l) { return a + b*2 + c*3 + d*4 + e*5 + f*6 + g*7 + h*8 + i*9 + j*10 + k*11 + l*12; }
int main(void) {
    printf("%a\n", many(1, 2.5f, 3, 4.25, 5, 6.5, 7, 8.75f, 9, 10.5, 11, 12.25));
    return 0;
}
