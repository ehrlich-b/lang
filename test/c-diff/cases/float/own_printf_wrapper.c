#include <stdio.h>
#include <stdarg.h>
void say(const char *f, ...) { va_list ap, copy; va_start(ap, f); va_copy(copy, ap); vprintf(f, ap); vfprintf(stdout, f, copy); va_end(copy); va_end(ap); }
int main(void) {
    say("%g %d %s %.3f\n", 1.5, 2, "three", 4.0f);
    say("none\n");
    return 0;
}
