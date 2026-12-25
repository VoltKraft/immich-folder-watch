#!/bin/bash
set -euo pipefail
umask 077
cd /mnt/ifw
trial=$(cat trial-id)
mkdir /report /mnt/desktop
mount LABEL=IFWMENU /report
trap 'cd / && umount /report' EXIT
chmod 0700 /report
(
  set -e
  test "$(ls /sys/class/net)" = lo
  test "$(findmnt -no LABEL -T /mnt/ifw)" = cidata
  test "$(findmnt -no LABEL -T /report)" = IFWMENU
  sha256sum --strict -c inputs.sha256
  test "$(blockdev --getro /dev/vdc)" = 1
  sha256sum --strict -c system.sha256
  mount -t squashfs -o ro,nosuid,nodev /dev/vdc /mnt/desktop
  modprobe fuse
  test -c /dev/fuse
  udevadm settle
  test "$(cat guest-kind)" = fedora-cloud
  python3 -IB fedora.py
  python3 -IB guest.py
  test "$(cat /sys/fs/selinux/enforce)" = 1
  umount /mnt/desktop
  printf '%s\n' "$trial" > /report/complete
) > /report/guest.log 2>&1
cd /
umount /report
trap - EXIT
echo "IFW-MENU-UNMOUNTED-$trial" > /dev/ttyS0
