#ifndef CX_STDARG_H
#define CX_STDARG_H
#include <__va.h>
typedef struct __lang_va va_list[1];
typedef struct __lang_va __gnuc_va_list[1];
void *__lang_va_next(struct __lang_va *, unsigned long);
void __lang_va_start(struct __lang_va *, void *);
#define va_start(list, ...) __lang_va_start((list), __builtin_va_slots)
#define va_arg(list, type) (*(type *)__lang_va_next((list), sizeof(type)))
#define va_end(list) ((void)(list))
#define va_copy(to, from) ((void)((to)[0] = (from)[0]))
#define __builtin_va_list va_list
#define __builtin_va_start(list, ...) va_start(list)
#define __builtin_va_arg(list, type) va_arg(list, type)
#define __builtin_va_end(list) va_end(list)
#define __builtin_va_copy(to, from) va_copy(to, from)
#endif
