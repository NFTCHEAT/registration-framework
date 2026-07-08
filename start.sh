#!/bin/bash
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"
export PYTHONPATH="$DIR:$PYTHONPATH"

for arg in "$@"; do
  case "$arg" in --proxy=*) export PROXY="${arg#*=}" ;; esac
done

case "${1:-help}" in
  solve)
    sitekey="${2:-$SITEKEY}"
    url="${3:-$URL}"
    [ -z "$sitekey" ] || [ -z "$url" ] && {
      echo "Использование: bash start.sh solve SITEKEY URL"
      exit 1
    }
    python3 main.py solve --sitekey "$sitekey" --url "$url" ${PROXY:+--proxy "$PROXY"}
    ;;
  register)
    if [ "$2" = "--service" ] || [ "${3:0:1}" != "-" ] 2>/dev/null; then
      # register --service NAME  или  register SERVICE_NAME
      svc="${3}"
      [ "$2" = "--service" ] && svc="${3}"
      [ -z "$svc" ] && svc="$2"
      echo "[*] Регистрация через config: $svc"
      python3 main.py register --service "$svc" ${PROXY:+--proxy "$PROXY"}
    else
      url="${2:-$URL}"
      sitekey="${3:-$SITEKEY}"
      [ -z "$url" ] && {
        echo "Использование: bash start.sh register URL [SITEKEY]"
        exit 1
      }
      echo "[*] Регистрация на $url"
      python3 main.py register --url "$url" ${sitekey:+--sitekey "$sitekey"} ${PROXY:+--proxy "$PROXY"}
    fi
    ;;
  services)
    python3 main.py services
    ;;
  api)
    port="${2:-${PORT:-8000}}"
    python3 main.py api --port "$port"
    ;;
  test)
    python3 main.py test
    ;;
  help|*)
    echo "
  Turnstile Solver + Email Verify
  ================================
  bash start.sh solve SITEKEY URL          — решить Turnstile
  bash start.sh register SERVICE_NAME      — регистрация по имени из config
  bash start.sh register URL [SITEKEY]     — регистрация с прямыми параметрами
  bash start.sh services                   — список сервисов
  bash start.sh api [PORT]                 — API сервер
  bash start.sh test                       — проверка

  Пример:
    bash start.sh register SERVICE_NAME
    bash start.sh solve 0x4AAAA... https://example.com
    bash start.sh api 8080

  Переменные: CAPZY_KEY, PROXY, SITEKEY, URL, PORT
    "
    ;;
esac
