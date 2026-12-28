#include <stdio.h>
#include <stdlib.h>
static int f(int n) { while (1) { if (n > 5) break; n++; } printf("n %d\n", n); }
int main(void) { f(1); puts("done"); return 0; }
