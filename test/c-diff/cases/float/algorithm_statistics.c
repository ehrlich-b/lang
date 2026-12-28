#include <stdio.h>
#include <math.h>
int main(void) {
    float v[10]; for (int i = 0; i < 10; i++) v[i] = i * 1.1f - 3;
    float sum = 0; for (int i = 0; i < 10; i++) sum += v[i];
    float mean = sum / 10, var = 0; for (int i = 0; i < 10; i++) { float d = v[i] - mean; var += d * d; }
    double sd = sqrt(var / 9);
    printf("%a %a %a %.6f\n", sum, mean, var, sd);
    return 0;
}
