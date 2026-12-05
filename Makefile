SYSROOT ?= $(CURDIR)/rootfs
KERNEL_VER ?= 7.3.7
JOBS ?= $(shell nproc)

.PHONY: all bozopkg kernel audit qemu iso clean-bozo

all: bozopkg audit

bozopkg:
	$(MAKE) -C bozopkg SYSROOT=$(SYSROOT) install
	ldconfig -r $(SYSROOT) 2>/dev/null || true

kernel:
	mkdir -p src
	[ -d src/linux-$(KERNEL_VER) ] || tar -xf bozopkg/archives/linux-$(KERNEL_VER).tar.xz -C src
	cp configs/kernel.config src/linux-$(KERNEL_VER)/.config
	$(MAKE) -C src/linux-$(KERNEL_VER) olddefconfig
	$(MAKE) -C src/linux-$(KERNEL_VER) -j$(JOBS) bzImage
	cp src/linux-$(KERNEL_VER)/arch/x86/boot/bzImage ./bzImage

audit:
	./scripts/audit-rootfs.sh

qemu:
	./scripts/run-qemu.sh

iso:
	./scripts/make-iso.sh

clean-bozo:
	rm -rf /tmp/bozopkg-*
