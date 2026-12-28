#ifndef CX_STDDEF_H
#define CX_STDDEF_H
typedef unsigned long size_t;
typedef long ptrdiff_t;
#define NULL ((void *)0)
typedef int wchar_t;
#define offsetof(type, member) __builtin_offsetof(type, member)
#endif
