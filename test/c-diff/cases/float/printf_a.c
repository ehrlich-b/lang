#include <stdio.h>
int main(void) {
    printf("[%a][%A][%.3a][%20a][%-20a][%+a][%#a][%.0a]\n", 1.0, 3.14, 0.1, -2.5, 0.0, 1.5, 2.0, 1.5);
    return 0;
}
