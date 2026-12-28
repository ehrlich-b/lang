#include <stdio.h>
#include <stdlib.h>
static int f(int n) { while (1) { if (n > 5) return n; n++; } }
int main(void) { printf("%d\n", f(1)); return 0; }
