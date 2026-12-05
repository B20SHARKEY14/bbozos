#ifndef BOZOPKG_H
#define BOZOPKG_H

#include <stddef.h>

#define BOZOPKG_VERSION "0.6.0"
#define MAX_STR 4096
#define MAX_DEPS 32

typedef struct {
    char pkgname[128];
    char pkgver[64];
    char pkgrel[32];
    char pkgdesc[512];
    char arch[32];
    char source[MAX_STR];
    char depends[MAX_DEPS][128];
    int dep_count;
} Recipe;

extern char g_root[MAX_STR];
extern char g_bozo_base[MAX_STR];

void init_paths(const char *root_override);
int parse_recipe(const char *pkgname, Recipe *out);
int build_package(const char *pkgname, char *out_bozo, size_t out_sz);

int cmd_install(const char *target);
int cmd_fix(const char *pkgname);
int cmd_update(const char *target);
int cmd_add(const char *url, const char *name);
int cmd_sync(void);
int cmd_remove(const char *pkgname);
int cmd_list(void);
int cmd_avail(const char *query);
int cmd_info(const char *pkgname);
int cmd_verify(const char *target);

#endif
