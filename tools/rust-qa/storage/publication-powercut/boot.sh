#!/bin/bash
# The read-only seed can operate only inside the identified, network-isolated trial.
set -eu
umask 022
channel=/dev/virtio-ports/org.ifw.rw03
report_failure() {
    code=$?
    if test "$code" != 0 && test -c "$channel"; then
        printf '{"kind":"error","value":"guest bootstrap failed with status %s"}\n' "$code" >"$channel"
    fi
}
trap report_failure EXIT
seed=/mnt/ifw
store=/home/runner/work/immich-folder-watch/immich-folder-watch/artifacts/rust
test "$(cat /sys/class/dmi/id/product_name)" = IFW-Storage-Powercut
test "$(cat /sys/class/dmi/id/product_serial)" = "$(cat "$seed/trial")"
read -r journal stage < <(tr '-' ' ' </sys/class/dmi/id/product_version)
case "$journal/$stage" in delete/publish|delete/recover|wal/publish|wal/recover) ;; *) exit 2 ;; esac
udevadm settle
test "$(findmnt -n -o LABEL -T "$seed")" = cidata
mkdir -p "$store" /usr/local/libexec/ifw-powercut
mount -t ext4 -o noatime LABEL=IFWCUT "$store"
if test "$stage" = publish; then chown 19001:19001 "$store"; chmod 0700 "$store"; fi
for exe in storage_startup initialize_profile; do install -m 0755 "$seed/$exe" "/usr/local/libexec/ifw-powercut/$exe"; done
test -c "$channel"
setpriv --reuid=19001 --regid=19001 --clear-groups python3 -B "$seed/guest.py" "$journal" "$stage" >"$channel"
test "$stage" = recover
systemctl --no-block poweroff
