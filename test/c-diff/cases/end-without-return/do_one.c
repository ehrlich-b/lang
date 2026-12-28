#include <stdio.h>
#include <stdlib.h>
static int f(int n) { do { if (n > 5) return n; n++; } while (1); }
int main(void) { printf("%d\n", f(1)); return 0; }
