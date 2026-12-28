/* The reader's calls carry every value as a 64-bit integer. These wrappers move
 * floating values and variadic arguments into the registers libc expects. */
#define _GNU_SOURCE
#include <emmintrin.h>
#include <math.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static double d(long bits) { double value; memcpy(&value, &bits, 8); return value; }
static float f(long bits) { unsigned low = bits; float value; memcpy(&value, &low, 4); return value; }
static long from_d(double value) { long bits; memcpy(&bits, &value, 8); return bits; }
static long from_f(float value) { unsigned bits; memcpy(&bits, &value, 4); return bits; }

/* Out of range is undefined in C; these give what gcc's x86-64 code gives. */
long __c_to_i32(long x) { return _mm_cvttsd_si32(_mm_set_sd(d(x))); }
long __c_to_i64(long x) { return _mm_cvttsd_si64(_mm_set_sd(d(x))); }
long __c_to_u64(long x) {
    double value = d(x), half = 9223372036854775808.0;
    if (value < half) return _mm_cvttsd_si64(_mm_set_sd(value));
    return _mm_cvttsd_si64(_mm_set_sd(value - half)) ^ (long)(1UL << 63);
}

void __c_copy(void *dest, const void *source, size_t size) { memmove(dest, source, size); }

#define D_D(name) long __c_f_##name(long x) { return from_d(name(d(x))); }
#define F_F(name) long __c_f_##name(long x) { return from_f(name(f(x))); }
#define D_DD(name) long __c_f_##name(long x, long y) { return from_d(name(d(x), d(y))); }
#define F_FF(name) long __c_f_##name(long x, long y) { return from_f(name(f(x), f(y))); }
#define L_D(name) long __c_f_##name(long x) { return name(d(x)); }
#define L_F(name) long __c_f_##name(long x) { return name(f(x)); }

D_D(sin) D_D(cos) D_D(tan) D_D(asin) D_D(acos) D_D(atan) D_D(sinh) D_D(cosh) D_D(tanh)
D_D(exp) D_D(exp2) D_D(expm1) D_D(log) D_D(log2) D_D(log10) D_D(log1p) D_D(sqrt) D_D(cbrt)
D_D(asinh) D_D(acosh) D_D(atanh) D_D(erf) D_D(erfc) D_D(tgamma) D_D(lgamma)
F_F(asinhf) F_F(acoshf) F_F(atanhf) F_F(erff) F_F(erfcf) F_F(tgammaf) F_F(lgammaf)
D_D(fabs) D_D(floor) D_D(ceil) D_D(trunc) D_D(round) D_D(rint) D_D(nearbyint) D_D(logb)
F_F(sinf) F_F(cosf) F_F(tanf) F_F(asinf) F_F(acosf) F_F(atanf) F_F(sinhf) F_F(coshf) F_F(tanhf)
F_F(expf) F_F(exp2f) F_F(expm1f) F_F(logf) F_F(log2f) F_F(log10f) F_F(log1pf) F_F(sqrtf) F_F(cbrtf)
F_F(fabsf) F_F(floorf) F_F(ceilf) F_F(truncf) F_F(roundf) F_F(rintf) F_F(nearbyintf) F_F(logbf)
D_DD(atan2) D_DD(pow) D_DD(hypot) D_DD(fmod) D_DD(remainder) D_DD(copysign)
D_DD(fdim) D_DD(nextafter)
F_FF(atan2f) F_FF(powf) F_FF(hypotf) F_FF(fmodf) F_FF(remainderf) F_FF(copysignf)
F_FF(fdimf) F_FF(nextafterf)
/* C allows either sign when the arguments are opposite zeros. We keep
 * the first argument on ties. Other compilers can make a different choice. */
#define PICK(name, type, in, out) \
    long __c_f_##name(long x, long y) { type a = in(x), b = in(y); return out(a == b ? a : name(a, b)); }
PICK(fmin, double, d, from_d) PICK(fmax, double, d, from_d)
PICK(fminf, float, f, from_f) PICK(fmaxf, float, f, from_f)
L_D(lrint) L_D(llrint) L_D(lround) L_D(llround) L_F(lrintf) L_F(llrintf) L_F(lroundf) L_F(llroundf)

long __c_f_ilogb(long x) { return ilogb(d(x)); }
long __c_f_ilogbf(long x) { return ilogbf(f(x)); }
long __c_f_fma(long x, long y, long z) { return from_d(fma(d(x), d(y), d(z))); }
long __c_f_fmaf(long x, long y, long z) { return from_f(fmaf(f(x), f(y), f(z))); }
long __c_f_ldexp(long x, int n) { return from_d(ldexp(d(x), n)); }
long __c_f_ldexpf(long x, int n) { return from_f(ldexpf(f(x), n)); }
long __c_f_scalbn(long x, int n) { return from_d(scalbn(d(x), n)); }
long __c_f_scalbnf(long x, int n) { return from_f(scalbnf(f(x), n)); }
long __c_f_frexp(long x, int *n) { return from_d(frexp(d(x), n)); }
long __c_f_frexpf(long x, int *n) { return from_f(frexpf(f(x), n)); }
long __c_f_modf(long x, double *whole) { return from_d(modf(d(x), whole)); }
long __c_f_modff(long x, float *whole) { return from_f(modff(f(x), whole)); }
long __c_f_strtod(const char *s, char **end) { return from_d(strtod(s, end)); }
long __c_f_strtof(const char *s, char **end) { return from_f(strtof(s, end)); }
long __c_f_atof(const char *s) { return from_d(atof(s)); }
long __c_f___lang_isnan(long x) { return __builtin_isnan(d(x)); }
long __c_f___lang_isinf(long x) { return __builtin_isinf_sign(d(x)); }
long __c_f___lang_isfinite(long x) { return __builtin_isfinite(d(x)); }
long __c_f___lang_signbit(long x) { return __builtin_signbit(d(x)) != 0; }
long __c_f___lang_fpclassify(long x, int size) {
    if (size == sizeof(float)) return fpclassify((float)d(x));
    return fpclassify(d(x));
}
long __c_f___lang_isnormal(long x, int size) { return __c_f___lang_fpclassify(x, size) == FP_NORMAL; }

/* A System V va_list whose overflow area is the reader's array of 8-byte slots
 * and whose register areas are already used up. */
#define SLOTS(list, slots) \
    va_list list; \
    do { \
        struct { unsigned gp, fp; void *overflow, *save; } image = {48, 176, (slots), 0}; \
        memcpy(&list, &image, sizeof image); \
    } while (0)

long __c_v_printf(const char *format, long *slots) { SLOTS(list, slots); return vprintf(format, list); }
long __c_v_scanf(const char *format, long *slots) { SLOTS(list, slots); return vscanf(format, list); }
long __c_v_fprintf(FILE *to, const char *format, long *slots) { SLOTS(list, slots); return vfprintf(to, format, list); }
long __c_v_fscanf(FILE *from, const char *format, long *slots) { SLOTS(list, slots); return vfscanf(from, format, list); }
long __c_v_sprintf(char *to, const char *format, long *slots) { SLOTS(list, slots); return vsprintf(to, format, list); }
long __c_v_sscanf(const char *from, const char *format, long *slots) { SLOTS(list, slots); return vsscanf(from, format, list); }
long __c_v_dprintf(int to, const char *format, long *slots) { SLOTS(list, slots); return vdprintf(to, format, list); }
long __c_v_snprintf(char *to, size_t size, const char *format, long *slots) {
    SLOTS(list, slots);
    return vsnprintf(to, size, format, list);
}

/* stdarg.h and stdio.h */
void __lang_va_start(void *list, void *slots) {
    struct { unsigned gp, fp; void *overflow, *save; } image = {48, 176, slots, 0};
    memcpy(list, &image, sizeof image);
}
void *__lang_va_next(void *list, unsigned long size) {
    struct { unsigned gp, fp; char *overflow, *save; } *image = list;
    char *value = image->overflow;
    image->overflow += (size + 7) / 8 * 8;
    return value;
}
void *__lang_stdin(void) { return stdin; }
void *__lang_stdout(void) { return stdout; }
void *__lang_stderr(void) { return stderr; }
void __lang_assert_fail(const char *expression, const char *file, int line) {
    fprintf(stderr, "%s:%d: assertion failed: %s\n", file, line, expression);
    abort();
}
