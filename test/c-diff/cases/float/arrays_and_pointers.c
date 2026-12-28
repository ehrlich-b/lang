#include <stdio.h>
int main(void) {
    float a[5] = {1, 2.5f, 3}; double b[] = {0.1, 0.2, 0.3}; float *p = a; double *q = b + 1;
    for (int i = 0; i < 5; i++) *(p + i) += 0.5f;
    double s = 0; for (int i = 0; i < 5; i++) s += a[i];
    *q = s; q[1] = p[1] * 2;
    printf("%a %a %a %a %d\n", s, b[1], b[2], *p, (int)(sizeof a + sizeof b));
    return 0;
}
