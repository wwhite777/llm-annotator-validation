#!/usr/bin/env bash
# §11.2 — the ONLY sanctioned encrypt/decrypt path.
#
# The passphrase is read from ~/.paper_vault_pass (chmod 600) and is NEVER
# accepted as an argument, an environment variable, or stdin. That is not
# ceremony: an argument lands in ps output and shell history, and this project
# has already had one passphrase exposed in a chat transcript.
#
#   vault.sh lock   <file>       -> <file>.gpg   (source left in place)
#   vault.sh unlock <file.gpg>   -> stdout
#
# §11.3: delete decrypted plaintext as soon as you are done with it.
set -euo pipefail

PASSFILE="${HOME}/.paper_vault_pass"
usage() { echo "usage: vault.sh lock|unlock <file>" >&2; exit 2; }
[ $# -eq 2 ] || usage
op="$1"; target="$2"

if [ ! -f "$PASSFILE" ]; then
  echo "vault.sh: ${PASSFILE} is absent." >&2
  echo "  Only the owner creates it (AGENTS.md §13.3); an agent must not." >&2
  exit 3
fi
perm=$(stat -c '%a' "$PASSFILE")
if [ "$perm" != "600" ]; then
  echo "vault.sh: REFUSING -- ${PASSFILE} is mode ${perm}, must be 600." >&2
  exit 4
fi
[ -e "$target" ] || { echo "vault.sh: no such file: $target" >&2; exit 5; }

case "$op" in
  lock)
    [ -e "${target}.gpg" ] && { echo "vault.sh: ${target}.gpg exists" >&2; exit 6; }
    gpg --batch --yes --quiet --symmetric --cipher-algo AES256 \
        --passphrase-file "$PASSFILE" --pinentry-mode loopback \
        --output "${target}.gpg" "$target"
    echo "locked -> ${target}.gpg" >&2 ;;
  unlock)
    gpg --batch --quiet --decrypt --passphrase-file "$PASSFILE" \
        --pinentry-mode loopback "$target" ;;
  *) usage ;;
esac
