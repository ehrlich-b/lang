#include <stdio.h>
#define N 4
static int sum(int n, int a[n]) { int s = 0; for (int i = 0; i < n; i++) s += a[i]; return s; }
static int first(int a[static N]) { return a[0]; }
static int last(int n, int a[n - 1 + 1]) { return a[n - 1]; }
int main(void) {
    int v[N] = {3, 5, 7, 11};
    printf("%d %d %d\n", sum(N, v), first(v), last(N, v));
    return 0;
}
