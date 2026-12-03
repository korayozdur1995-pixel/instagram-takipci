#!/bin/zsh
# Canlı uygulamanın API'si için yardımcı. Token macOS Anahtar Zinciri'nden okunur, ekrana yazılmaz.
#   ig_api.sh profiles                      -> takipteki kullanıcı adları (JSON)
#   ig_api.sh post <kullanici> <sayi>       -> takipçi sayısını kaydet (sayı "12,345" ya da "12.5K" olabilir)
#   ig_api.sh error <kullanici> <mesaj>     -> o profil için okunamadı kaydı
set -eu
BASE="${IG_APP_URL:-https://instagram-takipci.neurhost.com}"
TOKEN=$(security find-generic-password -s instagram-takipci-ingest -a ingest -w 2>/dev/null) || {
  echo "Anahtar Zinciri'nde instagram-takipci-ingest bulunamadı" >&2; exit 2; }

json() { python3 -c 'import json,sys; print(json.dumps(dict(zip(sys.argv[1::2], sys.argv[2::2]))))' "$@"; }

case "${1:-}" in
  profiles) curl -sS --fail-with-body -H "Authorization: Bearer $TOKEN" "$BASE/api/profiles" ;;
  post)     curl -sS --fail-with-body -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
              -d "$(json username "$2" followers "$3")" "$BASE/api/checks" ;;
  error)    curl -sS --fail-with-body -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
              -d "$(json username "$2" error "$3")" "$BASE/api/checks" ;;
  *) echo "kullanım: $0 profiles | post <kullanici> <sayi> | error <kullanici> <mesaj>" >&2; exit 1 ;;
esac
echo
