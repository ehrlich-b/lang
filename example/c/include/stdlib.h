#ifndef CX_STDLIB_H
#define CX_STDLIB_H
#include <stddef.h>
void *malloc(size_t);
void *calloc(size_t, size_t);
void *realloc(void *, size_t);
void free(void *);
void exit(int);
void _Exit(int);
void abort(void);
int atoi(const char *);
long atol(const char *);
long atoll(const char *);
double atof(const char *);
long strtol(const char *, char **, int);
long strtoll(const char *, char **, int);
unsigned long strtoul(const char *, char **, int);
unsigned long strtoull(const char *, char **, int);
double strtod(const char *, char **);
float strtof(const char *, char **);
int abs(int);
long labs(long);
long llabs(long);
int rand(void);
void srand(unsigned int);
void qsort(void *, size_t, size_t, int (*)(const void *, const void *));
void *bsearch(const void *, const void *, size_t, size_t, int (*)(const void *, const void *));
char *getenv(const char *);
#define EXIT_SUCCESS 0
#define EXIT_FAILURE 1
#define RAND_MAX 2147483647
#endif
