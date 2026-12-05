.PHONY: audit qemu iso
audit: ; ./scripts/audit-rootfs.sh
qemu:  ; ./scripts/run-qemu.sh
iso:   ; ./scripts/make-iso.sh
