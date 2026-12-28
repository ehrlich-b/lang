#include <stdio.h>
#include <stdarg.h>
double total(int n, ...) { va_list ap; va_start(ap, n); double s = 0; for (int i = 0; i < n; i++) s += va_arg(ap, double); va_end(ap); return s; }
int isum(int n, ...) { va_list ap; va_start(ap, n); int s = 0; while (n--) s += va_arg(ap, int); va_end(ap); return s; }
double mix(const char *f, ...) { va_list ap; va_start(ap, f); double s = 0; for (; *f; f++) { if (*f == 'i') s += va_arg(ap, int); else if (*f == 'd') s += va_arg(ap, double); else printf("%s\n", va_arg(ap, char *)); } va_end(ap); return s; }
int main(void) {
    printf("%a\n", total(4, 1.5, 2.0f, 3.25, 4.0));
    printf("%d %g\n", isum(3, 10, 'a', 30), mix("idis", 1, 2.5, 3, "end"));
    printf("%g\n", total(0));
    return 0;
}
