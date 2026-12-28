#include <stdio.h>
int f(void){ static int k = 3 ? 4 : 5; static double d = 1 ? 2.5 : 3; static int a[3] = {1?7:8, 2}; static const char *s = "x"; k++; d+=k; return k+(int)d+a[0]+*s; }
int main(void){ long s=0; for(int i=0;i<300000;i++){ int v[8]={i,1}; double x = i&1 ? 0.5 : i; int *p=(int[]){i,2,3}; do { char c=i; s+=c; } while(0); s+=f()+v[0]+p[1]+(long)x; if(!i) printf("%d\n",f()); } printf("%ld\n",s); return 0; }
