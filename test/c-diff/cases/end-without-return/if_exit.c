#include <stdio.h>
#include <stdlib.h>
static int f(int n) { if (n > 0) return n; exit(1); }
int main(void) { printf("%d\n", f(1)); return 0; }
