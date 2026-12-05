#include "bozopkg.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int cmd_add(const char *url, const char *name) {
    char cmd[16384];
    const char *kind = (strstr(url, ".git") || strstr(url, "github.com")) ? "repo" : "mirror";
    snprintf(cmd, sizeof(cmd), "mkdir -p '%s' && echo '%s %s %s' >> '%s/sources.list'",
             g_bozo_base, kind, name ? name : "custom", url, g_bozo_base);
    printf("[bozopkg] Added %s: %s\n", kind, url);
    return system(cmd) == 0 ? 0 : 1;
}

int cmd_list(void) {
    char cmd[16384];
    snprintf(cmd, sizeof(cmd),
        "printf '%%-20s %%-14s %%-12s %%-10s %%s\\n' 'PACKAGE' 'VERSION' 'UPDATED' 'MIRROR' 'INSTALLED_AT'; "
        "for d in '%s/var/lib/bozopkg/db/'*; do [ -f \"$d/.PKGINFO\" ] || continue; "
        "n=$(awk -F' = ' '/^pkgname =/{print $2}' \"$d/.PKGINFO\"); v=$(awk -F' = ' '/^pkgver =/{print $2}' \"$d/.PKGINFO\"); "
        "u=$(awk -F' = ' '/^last_updated =/{print $2}' \"$d/.PKGINFO\"); m=$(awk -F' = ' '/^mirror =/{print $2}' \"$d/.PKGINFO\"); "
        "b=$(awk -F' = ' '/^built_at =/{print $2}' \"$d/.PKGINFO\"); "
        "printf '%%-20s %%-14s %%-12s %%-10s %%s\\n' \"$n\" \"${v:--}\" \"${u:-unknown}\" \"${m:--}\" \"${b:--}\"; done", g_root);
    return system(cmd) == 0 ? 0 : 1;
}

int cmd_avail(const char *query) {
    char cmd[16384];
    snprintf(cmd, sizeof(cmd),
        "printf '%%-22s %%-12s %%-12s %%-10s %%s\\n' 'PACKAGE' 'VERSION' 'UPDATED' 'MIRROR' 'STATUS'; "
        "for d in '%s/pkg/'*; do [ -f \"$d/BOZOBUILD\" ] || continue; n=$(basename \"$d\"); "
        "[ -n '%s' ] && ! echo \"$n\" | grep -qi '%s' && continue; "
        "v=$(awk -F'\"' '/^pkgver=/{print $2}' \"$d/BOZOBUILD\"); u=$(awk -F'\"' '/^last_updated=/{print $2}' \"$d/BOZOBUILD\"); "
        "m=$(awk -F'\"' '/^mirror=/{print $2}' \"$d/BOZOBUILD\"); st='available'; [ -d '%s/var/lib/bozopkg/db/'\"$n\" ] && st='installed'; "
        "printf '%%-22s %%-12s %%-12s %%-10s %%s\\n' \"$n\" \"${v:--}\" \"${u:-unknown}\" \"${m:--}\" \"$st\"; done",
        g_bozo_base, query ? query : "", query ? query : "", g_root);
    return system(cmd) == 0 ? 0 : 1;
}

int cmd_info(const char *pkgname) {
    char cmd[16384];
    snprintf(cmd, sizeof(cmd), "cat '%s/var/lib/bozopkg/db/%s/.PKGINFO'", g_root, pkgname);
    return system(cmd) == 0 ? 0 : 1;
}

int cmd_verify(const char *target) {
    char chk[MAX_STR], cmd[16384];
    if (!target) {
        snprintf(cmd, sizeof(cmd), "for d in '%s/var/lib/bozopkg/db/'*; do [ -d \"$d\" ] && bozopkg verify \"$(basename \"$d\")\"; done", g_root);
        return system(cmd) == 0 ? 0 : 1;
    }
    snprintf(chk, sizeof(chk), "%s/var/lib/bozopkg/db/%s/.FILES", g_root, target);
    if (access(chk, F_OK) != 0) { fprintf(stderr, "ERROR: Not installed: %s\n", target); return 1; }
    snprintf(cmd, sizeof(cmd), "(cd '%s' && grep -v '^SYMLINK ' '%s' | sha256sum -c -) && echo '[OK] Verified.'", g_root, chk);
    return system(cmd) == 0 ? 0 : 1;
}
