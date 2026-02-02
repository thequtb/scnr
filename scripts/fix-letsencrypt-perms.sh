#!/bin/bash
# Fix Let's Encrypt cert permissions so nginx container (rootless Podman) can read them.
# Run once: sudo ./scripts/fix-letsencrypt-perms.sh
# Or install as certbot deploy hook for auto-fix on renew:
#   sudo cp scripts/fix-letsencrypt-perms.sh /etc/letsencrypt/renewal-hooks/deploy/01-fix-perms
#   sudo chmod +x /etc/letsencrypt/renewal-hooks/deploy/01-fix-perms

set -e
DOMAIN="${1:-zere.shop}"

for d in /etc/letsencrypt/live /etc/letsencrypt/archive \
         /etc/letsencrypt/live/"$DOMAIN" /etc/letsencrypt/archive/"$DOMAIN"; do
  if [[ -d "$d" ]]; then
    chmod 711 "$d"
    echo "chmod 711 $d"
  fi
done
# privkey.pem is 0600 by default; container (rootless) needs read
for f in /etc/letsencrypt/archive/"$DOMAIN"/privkey*.pem; do
  if [[ -f "$f" ]]; then
    chmod 644 "$f"
    echo "chmod 644 $f"
  fi
done
echo "Done. Nginx container should now read certs."
