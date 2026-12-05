CC ?= gcc
CFLAGS ?= -O2 -Wall -Wextra
SYSROOT ?= /home/brus/my-gnu-linux/rootfs
SRCS = main.c recipe.c pkg_install.c pkg_query.c sync.c

.PHONY: all install clean
all: bozopkg

bozopkg: $(SRCS) bozopkg.h
	$(CC) $(CFLAGS) $(SRCS) -o bozopkg

install: all
	$(CC) $(CFLAGS) --sysroot=$(SYSROOT) $(SRCS) -o $(SYSROOT)/usr/bin/bozopkg

clean:
	rm -f bozopkg
