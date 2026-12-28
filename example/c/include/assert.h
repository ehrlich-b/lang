#ifndef CX_ASSERT_H
#define CX_ASSERT_H
void __lang_assert_fail(const char *, const char *, int);
#endif
#undef assert
#ifdef NDEBUG
#define assert(x) ((void)0)
#else
#define assert(x) ((void)((x) || (__lang_assert_fail(#x, __FILE__, __LINE__), 0)))
#endif
