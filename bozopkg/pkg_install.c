#include "bozopkg.h"
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

static int audit_installed_elfs(const char *files_list) {
    char cmd[16384];
    snprintf(cmd, sizeof(cmd),
        "err=0; while read -r sum rel _; do "
        "[ -z \"$rel\" ] && continue; f='%s/'\"$rel\"; [ -f \"$f\" ] && [ ! -L \"$f\" ] || continue; "
        "head -c 4 \"$f\" 2>/dev/null | grep -q $'\\x7fELF' || continue; "
        "for lib in $(readelf -d \"$f\" 2>/dev/null | awk '/\\(NEEDED\\)/{gsub(/\\[|\\]/,\"\",$5); print $5}'); do "
        "[ -e '%s/lib/'\"$lib\" ] || [ -e '%s/lib64/'\"$lib\" ] || [ -e '%s/usr/lib/'\"$lib\" ] || [ -e '%s/usr/lib64/'\"$lib\" ] || "
        "{ echo \"[AUDIT FAIL] /$rel missing $lib\"; err=1; }; done; done < '%s'; exit $err",
        g_root, g_root, g_root, g_root, g_root, files_list);
    if (system(cmd) != 0) { fprintf(stderr, "[bozopkg] WARNING: Missing .so libraries!\n"); return -1; }
    printf("[bozopkg] Built-in audit passed (0 missing .so links).\n");
    return 0;
}

int cmd_install(const char *target) {
    Recipe r;
    if (parse_recipe(target, &r) != 0) return 1;
    for (int i = 0; i < r.dep_count; i++) {
        char dep_db[MAX_STR];
        snprintf(dep_db, sizeof(dep_db), "%s/var/lib/bozopkg/db/%s", g_root, r.depends[i]);
        if (access(dep_db, F_OK) != 0 && cmd_install(r.depends[i]) != 0) return 1;
    }
    char bozo[MAX_STR];
    snprintf(bozo, sizeof(bozo), "%s/pkg/%s/%s-%s-%s-%s.bozo", g_bozo_base, r.pkgname, r.pkgname, r.pkgver, r.pkgrel, r.arch);
    if (access(bozo, F_OK) != 0 && build_package(target, bozo, sizeof(bozo)) != 0) return 1;

    char cmd[16384], flist[MAX_STR];
    snprintf(cmd, sizeof(cmd),
        "set -e; mkdir -p '%s/var/lib/bozopkg/db/%s'; "
        "tar -xJf '%s' -C '%s' --strip-components=1 data; "
        "tar -xJf '%s' -C '%s/var/lib/bozopkg/db/%s' .PKGINFO .FILES; ldconfig -r '%s' 2>/dev/null || true",
        g_root, r.pkgname, bozo, g_root, bozo, g_root, r.pkgname, g_root);
    printf("[bozopkg] Installing %s (%s-%s) -> %s\n", r.pkgname, r.pkgver, r.pkgrel, g_root);
    if (system(cmd) != 0) return 1;
    snprintf(flist, sizeof(flist), "%s/var/lib/bozopkg/db/%s/.FILES", g_root, r.pkgname);
    return audit_installed_elfs(flist);
}

int cmd_remove(const char *pkgname) {
    char db[MAX_STR], cmd[16384];
    snprintf(db, sizeof(db), "%s/var/lib/bozopkg/db/%s", g_root, pkgname);
    if (access(db, F_OK) != 0) { fprintf(stderr, "ERROR: Not installed: %s\n", pkgname); return 1; }
    snprintf(cmd, sizeof(cmd), "tac '%s/.FILES' | awk '{print $2}' | while read -r f; do [ -n \"$f\" ] && rm -f '%s/'\"$f\"; done; rm -rf '%s'; ldconfig -r '%s' 2>/dev/null || true", db, g_root, db, g_root);
    printf("[bozopkg] Removing %s...\n", pkgname);
    return system(cmd) == 0 ? 0 : 1;
}

int cmd_fix(const char *pkgname) {
    char db[MAX_STR], cmd[16384];
    snprintf(db, sizeof(db), "%s/var/lib/bozopkg/db/%s", g_root, pkgname);
    if (access(db, F_OK) == 0) cmd_remove(pkgname);
    snprintf(cmd, sizeof(cmd), "rm -f '%s/pkg/%s/'*.bozo", g_bozo_base, pkgname);
    system(cmd);
    return cmd_install(pkgname);
}

int cmd_update(const char *target) {
    if (!target) { fprintf(stderr, "Usage: bozopkg update <pkgname>\n"); return 1; }
    char db[MAX_STR], cmd[16384];
    snprintf(cmd, sizeof(cmd), "rm -f '%s/archives/%s-'* '%s/pkg/%s/'*.bozo", g_bozo_base, target, g_bozo_base, target);
    system(cmd);
    snprintf(db, sizeof(db), "%s/var/lib/bozopkg/db/%s", g_root, target);
    if (access(db, F_OK) == 0) cmd_remove(target);
    return cmd_install(target);
}
