#include <stdarg.h>
#include <stdio.h>
static int format(char *to, unsigned long size, const char *f, ...) {
    va_list ap;
    va_start(ap, f);
    int n = vsnprintf(to, size, f, ap);
    va_end(ap);
    return n;
}
static long walk(va_list ap) { long a = va_arg(ap, long); char *s = va_arg(ap, char *); printf("%s\n", s); return a; }
static long pick(int count, ...) {
    va_list ap;
    va_start(ap, count);
    long r = walk(ap) + va_arg(ap, int);
    va_end(ap);
    return r;
}
int main(void) {
    char text[64];
    int (*f)(char *, unsigned long, const char *, ...) = format;
    printf("%d %s\n", format(text, sizeof text, "%d-%s-%ld", 3, "x", 1L << 40), text);
    printf("%d %s\n", f(text, 5, "%s", "truncated"), text);
    printf("%ld\n", pick(3, 100L, "walked", 5));
    fprintf(stderr, "note %d\n", 1);
    return 0;
}
