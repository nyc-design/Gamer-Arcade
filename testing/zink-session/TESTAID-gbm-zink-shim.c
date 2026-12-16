/* Test aid: MESA_LOADER_DRIVER_OVERRIDE=zink only when the lookup comes through libgbm (a frame in
 * libgbm.so or dri_gbm.so); VA-API's pipe loader sees no override and stays on virgl.
 * Build: cc -shared -fPIC -O2 -o /opt/gbmzink.so TESTAID-gbm-zink-shim.c -ldl */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <execinfo.h>
#include <string.h>
#include <stdio.h>
#include <stdlib.h>

char *getenv(const char *name)
{
   static char *(*real)(const char *);
   if (!real)
      real = (char *(*)(const char *))dlsym(RTLD_NEXT, "getenv");
   if (name && !strcmp(name, "MESA_LOADER_DRIVER_OVERRIDE")) {
      void *frames[24];
      int n = backtrace(frames, 24);
      for (int i = 1; i < n; i++) {
         Dl_info info;
         if (dladdr(frames[i], &info) && info.dli_fname &&
             (strstr(info.dli_fname, "libgbm.so") || strstr(info.dli_fname, "dri_gbm.so"))) {
            fprintf(stderr, "gbmzink: zink for libgbm\n");
            return "zink";
         }
      }
      fprintf(stderr, "gbmzink: no override (not libgbm)\n");
      return NULL;
   }
   return real(name);
}
