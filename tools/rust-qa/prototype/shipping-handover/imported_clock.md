# Restart after setting the clock back on Linux

The [observer](imported_clock.c) advances `CLOCK_REALTIME` by one hour
only in the first scan process after each import. The [fixture](imported_clock.py)
compares its saved sequence against real times on either side of that scan.
The host clock and monotonic timers remain unchanged. The four subsequent
worker invocations use the ordinary clock without the observer.

Use an empty private `checks` directory and the absolute path of a verified
Linux x64 `worker`. Run from the repository root with Bubblewrap, GCC,
OSTree and Python 3.11 or later. Use the original `a98ebe9e` worker with
`--control`. For the corrected worker use a separate output directory
and omit `--control`.

```sh
set -eu
umask 077
qa=tools/rust-qa/prototype/shipping-handover
/usr/bin/gcc -fPIC -shared -O2 -Wall -Wextra -Werror \
  "$qa/imported_clock.c" -o "$checks/clock.so"
bwrap --unshare-all --die-with-parent --clearenv --setenv PATH /usr/bin \
  --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
  --ro-bind /etc /etc --proc /proc --dev /dev --size 67108864 --tmpfs /tmp \
  --ro-bind "$worker" /worker --ro-bind "$checks/clock.so" /clock.so \
  --ro-bind "$qa/imported_clock.py" /fixture.py --ro-bind "$qa/first_claim.py" /first_claim.py \
  --ro-bind "$qa/../connection_stop.py" /connection_stop.py \
  --ro-bind "$qa/../connection_status.py" /connection_status.py --chdir /tmp \
  python3 -IB /fixture.py --control > "$checks/result.json"
```

The two profiles each upload one synthetic pixel to a loopback peer.
The first ordinary restart runs `scan` in one case and `scan --checkpoint`
in the other. The control must fail on the second restart with
`backup destination already exists`. The first restart already occupied
the original sequence plus one. The checkpoint case also occupied
the original sequence plus two.

On the correction, require four successful restarts per profile, two
with an explicit checkpoint. Check all seven sealed generations in order,
the unchanged donor, the saved import marker, the original mapping and
account time, and exactly one upload per profile. A missing seal, changed
generation or repeated transfer fails the run. The temporary profiles and
media disappear with the 64 MiB private tmpfs. The JSON report and the
test-only clock library stay in `checks`.
