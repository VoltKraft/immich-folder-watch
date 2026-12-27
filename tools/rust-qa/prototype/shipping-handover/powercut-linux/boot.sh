#!/bin/bash
set -eu
channel=/dev/virtio-ports/org.ifw.import
seed=/mnt/ifw
trap 'rc=$?; if test "$rc" != 0 && test -c "$channel"; then echo "{\"kind\":\"error\",\"value\":\"bootstrap failed $rc\"}" >"$channel"; fi' EXIT
test "$(cat /sys/class/dmi/id/product_name)" = IFW-Import-Powercut
test "$(cat /sys/class/dmi/id/product_serial)" = "$(cat "$seed/trial")"
stage=$(cat /sys/class/dmi/id/product_version)
case "$stage" in import|transfer|recover) ;; *) exit 2 ;; esac
udevadm settle
test "$(findmnt -no LABEL -T "$seed")" = cidata
mkdir -p /qa /tmp/home
mount -t ext4 -o noatime LABEL=IFWDEST /qa
mount -t ext4 -o noatime LABEL=IFWUSER /tmp/home
ip link set lo up
if test "$stage" = import; then
    # Install the authenticated distribution packages into this disposable overlay.
    mkdir -p /run/ifw-apt/lists/partial /run/ifw-apt/sources.list.d
    touch /run/ifw-apt/sources.list
    DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=l apt-get --no-install-recommends --no-remove -y \
        -o Dir::Etc::sourcelist=/run/ifw-apt/sources.list -o Dir::Etc::sourceparts=/run/ifw-apt/sources.list.d \
        -o Dir::State::lists=/run/ifw-apt/lists install "$seed"/debs/*.deb
    useradd --uid 19001 --no-create-home --home-dir /tmp/home ifwqa
    chown 19001:19001 /qa /tmp/home
    chmod 0700 /qa /tmp/home
    install -m 0755 "$seed/worker" /usr/local/bin/immich-folder-watch-worker
    systemctl mask systemd-networkd-wait-online.service
fi
install -m 0700 -d -o 19001 -g 19001 /run/user/19001
test -c "$channel"
if test -c /dev/virtio-ports/org.ifw.origin; then
    chown 19001:19001 /dev/virtio-ports/org.ifw.origin
    chmod 0600 /dev/virtio-ports/org.ifw.origin
fi
setpriv --reuid=19001 --regid=19001 --clear-groups env -i HOME=/tmp/home XDG_RUNTIME_DIR=/run/user/19001 \
    USER=ifwqa LOGNAME=ifwqa PATH=/usr/bin:/bin LC_ALL=C.UTF-8 dbus-run-session -- python3 -B "$seed/guest.py" "$stage" >"$channel"
test "$stage" = recover
systemctl --no-block poweroff
