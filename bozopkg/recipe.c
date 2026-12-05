#include "bozopkg.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static void trim_quotes(char *s) {
    size_t n = strlen(s);
    while (n > 0 && (s[n - 1] == '\n' || s[n - 1] == '\r' || s[n - 1] == ' ')) s[--n] = '\0';
    if (n >= 2 && ((s[0] == '"' && s[n - 1] == '"') || (s[0] == '\'' && s[n - 1] == '\''))) {
        memmove(s, s + 1, n - 2);
        s[n - 2] = '\0';
    }
}

int parse_recipe(const char *pkgname, Recipe *out) {
    memset(out, 0, sizeof(*out));
    strcpy(out->pkgrel, "1");
    strcpy(out->arch, "x86_64");

    char path[MAX_STR];
    snprintf(path, sizeof(path), "%s/pkg/%s/BOZOBUILD", g_bozo_base, pkgname);
    FILE *f = fopen(path, "r");
    if (!f) { fprintf(stderr, "ERROR: Missing recipe %s\n", path); return -1; }

    char line[MAX_STR];
    while (fgets(line, sizeof(line), f)) {
        char *eq = strchr(line, '=');
        if (!eq || line[0] == '#' || line[0] == ' ' || line[0] == '\t') continue;
        *eq = '\0';
        char *val = eq + 1;
        trim_quotes(val);
        if (strcmp(line, "pkgname") == 0) snprintf(out->pkgname, sizeof(out->pkgname), "%s", val);
        else if (strcmp(line, "pkgver") == 0) snprintf(out->pkgver, sizeof(out->pkgver), "%s", val);
        else if (strcmp(line, "pkgrel") == 0) snprintf(out->pkgrel, sizeof(out->pkgrel), "%s", val);
        else if (strcmp(line, "pkgdesc") == 0) snprintf(out->pkgdesc, sizeof(out->pkgdesc), "%s", val);
        else if (strcmp(line, "arch") == 0) snprintf(out->arch, sizeof(out->arch), "%s", val);
        else if (strcmp(line, "depends") == 0 && val[0]) {
            char *tok = strtok(val, " ");
            while (tok && out->dep_count < MAX_DEPS) {
                snprintf(out->depends[out->dep_count++], 128, "%s", tok);
                tok = strtok(NULL, " ");
            }
        }
    }
    fclose(f);
    return (out->pkgname[0] && out->pkgver[0]) ? 0 : -1;
}

static int fetch_archive(const Recipe *r, char *arch_path, size_t sz) {
    const char *exts[] = {"tar.xz", "tar.gz", "tar.zst", "tar.lz", NULL};
    for (int i = 0; exts[i]; i++) {
        snprintf(arch_path, sz, "%s/archives/%s-%s.%s", g_bozo_base, r->pkgname, r->pkgver, exts[i]);
        if (access(arch_path, F_OK) == 0) return 0;
    }

    char spath[MAX_STR];
    snprintf(spath, sizeof(spath), "%s/sources.list", g_bozo_base);
    FILE *sf = fopen(spath, "r");
    if (!sf) {
        fprintf(stderr, "ERROR: %s not found. Add a mirror with: bozopkg add <url>\n", spath);
        return -1;
    }

    char kind[32], sname[128], surl[512], cmd[16384];
    while (fscanf(sf, "%31s %127s %511s", kind, sname, surl) == 3) {
        if (kind[0] == '#') continue;
        size_t ulen = strlen(surl);
        while (ulen > 0 && surl[ulen - 1] == '/') surl[--ulen] = '\0';

        for (int i = 0; exts[i]; i++) {
            snprintf(arch_path, sz, "%s/archives/%s-%s.%s", g_bozo_base, r->pkgname, r->pkgver, exts[i]);
            /* Probe <mirror>/<pkg>/<pkg>-<ver>.<ext> and <mirror>/<pkg>-<ver>.<ext>, verify real archive via tar -tf */
            snprintf(cmd, sizeof(cmd),
                "mkdir -p '%s/archives' && "
                "((curl -fsL --connect-timeout 3 --max-time 15 '%s/%s/%s-%s.%s' -o '%s' && tar -tf '%s' >/dev/null 2>&1) || "
                " (curl -fsL --connect-timeout 3 --max-time 15 '%s/%s-%s.%s' -o '%s' && tar -tf '%s' >/dev/null 2>&1))",
                g_bozo_base,
                surl, r->pkgname, r->pkgname, r->pkgver, exts[i], arch_path, arch_path,
                surl, r->pkgname, r->pkgver, exts[i], arch_path, arch_path);
            if (system(cmd) == 0) {
                printf("[bozopkg] Downloaded verified source %s-%s.%s from '%s'\n", r->pkgname, r->pkgver, exts[i], sname);
                fclose(sf);
                return 0;
            }
            unlink(arch_path);
        }
    }
    fclose(sf);
    fprintf(stderr, "ERROR: %s-%s not in %s/archives or sources.list (run: bozopkg add <url>)\n",
            r->pkgname, r->pkgver, g_bozo_base);
    return -1;
}

int build_package(const char *pkgname, char *out_bozo, size_t out_sz) {
    Recipe r;
    if (parse_recipe(pkgname, &r) != 0) return -1;

    char arch_path[MAX_STR] = {0};
    if (fetch_archive(&r, arch_path, sizeof(arch_path)) != 0) return -1;

    char tmp[] = "/tmp/bozopkg-XXXXXX";
    if (!mkdtemp(tmp)) return -1;

    snprintf(out_bozo, out_sz, "%s/pkg/%s/%s-%s-%s-%s.bozo",
             g_bozo_base, r.pkgname, r.pkgname, r.pkgver, r.pkgrel, r.arch);

    char sh_path[MAX_STR];
    snprintf(sh_path, sizeof(sh_path), "%s/run.sh", tmp);
    FILE *sf = fopen(sh_path, "w");
    if (!sf) return -1;
    fprintf(sf,
        "#!/usr/bin/env bash\nset -e\n"
        "mkdir -p \"%s/src\" \"%s/pkg/data\"\n"
        "tar -xf \"%s\" -C \"%s/src\"\n"
        "export SRCDIR=\"%s/src\" PKGDIR=\"%s/pkg/data\" SYSROOT=\"/home/brus/my-gnu-linux/rootfs\"\n"
        "source \"%s/pkg/%s/BOZOBUILD\"\n"
        "(cd \"$SRCDIR\" && declare -f build >/dev/null && build || true)\n"
        "(cd \"$SRCDIR\" && package)\n"
        "printf \"pkgname = %%s\\npkgver = %%s-%%s\\npkgdesc = %%s\\nlast_updated = %%s\\nmirror = %%s\\nbuilt_at = %%s\\n\" "
        "\"$pkgname\" \"$pkgver\" \"${pkgrel:-1}\" \"$pkgdesc\" \"${last_updated:-unknown}\" \"${mirror:-local}\" \"$(date -u +%%Y-%%m-%%dT%%H:%%M:%%SZ)\" > \"%s/pkg/.PKGINFO\"\n"
        "(cd \"$PKGDIR\" && find . -mindepth 1 \\( -type f -o -type l \\) | sed 's|^\\./||' | sort | "
        "while read -r f; do [ -L \"$f\" ] && echo \"SYMLINK $f\" || sha256sum \"$f\"; done) > \"%s/pkg/.FILES\"\n"
        "tar -cJf \"%s\" -C \"%s/pkg\" .PKGINFO .FILES data\n",
        tmp, tmp, arch_path, tmp, tmp, tmp, g_bozo_base, r.pkgname, tmp, tmp, out_bozo, tmp);
    fclose(sf);

    char cmd[MAX_STR * 2];
    snprintf(cmd, sizeof(cmd), "bash '%s'; rc=$?; rm -rf '%s'; exit $rc", sh_path, tmp);
    printf("[bozopkg] Building %s-%s...\n", r.pkgname, r.pkgver);
    int rc = system(cmd);
    if (rc == 0) printf("[bozopkg] Built %s\n", out_bozo);
    return rc == 0 ? 0 : -1;
}
