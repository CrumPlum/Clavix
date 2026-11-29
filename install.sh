#!/bin/sh
set -eu

src=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

if [ "$(id -u)" -ne 0 ]; then
    echo "Запустіть: sudo $0" >&2
    exit 1
fi

install -d /usr/local/lib/clavix
install -m 644 "$src/core.py" "$src/keyd_keys.py" "$src/app.py" "$src/default_profile.json" /usr/local/lib/clavix/
install -Dm 755 "$src/launcher.py" /usr/local/bin/clavix
install -Dm 755 "$src/keyd-insert-text" /usr/local/bin/keyd-insert-text
install -Dm 755 "$src/clavix-apply" /usr/local/libexec/clavix-apply
install -Dm 644 "$src/net.local.clavix.apply.policy" /usr/share/polkit-1/actions/net.local.clavix.apply.policy
install -Dm 644 "$src/net.local.clavix.desktop" /usr/local/share/applications/net.local.clavix.desktop
install -Dm 644 "$src/keyd-restart.conf" /etc/systemd/system/keyd.service.d/10-restart.conf
systemctl daemon-reload

if [ ! -e /etc/keyd/default.conf.orig ] && [ -e /etc/keyd/default.conf ]; then
    cp -p /etc/keyd/default.conf /etc/keyd/default.conf.orig
fi

update-desktop-database /usr/local/share/applications 2>/dev/null || true
echo "Clavix встановлено: /usr/local/bin/clavix"
