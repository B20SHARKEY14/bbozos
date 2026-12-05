#include "bozopkg.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>

char g_root[MAX_STR];
char g_bozo_base[MAX_STR];

static int dir_exists(const char *p) {
    struct stat st;
    return stat(p, &st) == 0 && S_ISDIR(st.st_mode);
}

void init_paths(const char *root_override) {
    if (dir_exists("/home/brus/my-gnu-linux/bozopkg"))
        snprintf(g_bozo_base, sizeof(g_bozo_base), "/home/brus/my-gnu-linux/bozopkg");
    else
        snprintf(g_bozo_base, sizeof(g_bozo_base), "/bozopkg");

    if (root_override && root_override[0])
        snprintf(g_root, sizeof(g_root), "%s", root_override);
    else if (dir_exists("/home/brus/my-gnu-linux/rootfs/var"))
        snprintf(g_root, sizeof(g_root), "/home/brus/my-gnu-linux/rootfs");
    else
        snprintf(g_root, sizeof(g_root), "/");

    size_t len = strlen(g_root);
    while (len > 1 && g_root[len - 1] == '/') g_root[--len] = '\0';
}

static void usage(void) {
    printf("bozopkg v%s - Package Manager for bbozos GNU/Linux\n"
           "Usage: bozopkg <install|fix|update|add|sync|remove|list|info|verify> [--root=<dir>] [target]\n",
           BOZOPKG_VERSION);
    exit(1);
}

int main(int argc, char **argv) {
    if (argc < 2) usage();
    const char *cmd = argv[1];
    const char *root_arg = NULL;
    const char *args[8] = {0};
    int narg = 0;

    for (int i = 2; i < argc; i++) {
        if (strncmp(argv[i], "--root=", 7) == 0) root_arg = argv[i] + 7;
        else if (strcmp(argv[i], "--root") == 0 && i + 1 < argc) root_arg = argv[++i];
        else if (narg < 8) args[narg++] = argv[i];
    }
    init_paths(root_arg);

    if (strcmp(cmd, "install") == 0 && narg >= 1) return cmd_install(args[0]);
    if (strcmp(cmd, "fix") == 0 && narg >= 1)     return cmd_fix(args[0]);
    if (strcmp(cmd, "update") == 0)               return cmd_update(narg >= 1 ? args[0] : NULL);
    if (strcmp(cmd, "add") == 0 && narg >= 1)     return cmd_add(args[0], narg >= 2 ? args[1] : NULL);
    if (strcmp(cmd, "sync") == 0)                 return cmd_sync();
    if (strcmp(cmd, "remove") == 0 && narg >= 1)  return cmd_remove(args[0]);
    if (strcmp(cmd, "list") == 0)                 return cmd_list();
    if (strcmp(cmd, "avail") == 0)                return cmd_avail(narg >= 1 ? args[0] : NULL);
    if (strcmp(cmd, "info") == 0 && narg >= 1)    return cmd_info(args[0]);
    if (strcmp(cmd, "verify") == 0)               return cmd_verify(narg >= 1 ? args[0] : NULL);
    usage();
    return 1;
}
