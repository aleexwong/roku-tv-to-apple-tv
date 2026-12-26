#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

ROKU_IP="${ROKU_IP:-}"
ROKU_PASS="${ROKU_PASS:-}"
RELAY_HOST="${RELAY_HOST:-}"
ZIP_PATH="${ZIP_PATH:-$ROOT_DIR/dist/roku-side-launcher-tcl535.zip}"
LAUNCH_AFTER=1

while [[ $# -gt 0 ]]; do
  case "$1" in
    --ip)
      ROKU_IP="${2:-}"
      shift 2
      ;;
    --pass)
      ROKU_PASS="${2:-}"
      shift 2
      ;;
    --relay)
      RELAY_HOST="${2:-}"
      shift 2
      ;;
    --zip)
      ZIP_PATH="${2:-}"
      shift 2
      ;;
    --no-launch)
      LAUNCH_AFTER=0
      shift
      ;;
    -h|--help)
      cat <<EOF
Usage: ROKU_IP=<TV_IP> ROKU_PASS=<DEV_PASS> ./tools/deploy.sh [options]

Options:
  --ip <ip>         TCL S535 Roku TV IP address (or set ROKU_IP)
  --pass <pass>     Developer Mode password for user 'rokudev' (or set ROKU_PASS)
  --relay <host>    Companion relay host:port to auto-configure on launch (or set RELAY_HOST)
  --zip <path>      Path to package zip (default: dist/roku-side-launcher-tcl535.zip)
  --no-launch       Do not POST /launch/dev after sideloading
EOF
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

if [[ -z "$ROKU_IP" ]]; then
  echo "Error: ROKU_IP is required (run 'npm run discover' to find your TCL S535)." >&2
  exit 1
fi

if [[ -z "$ROKU_PASS" ]]; then
  echo "Error: ROKU_PASS is required (password chosen when enabling Roku Developer Mode)." >&2
  exit 1
fi

if [[ ! -f "$ZIP_PATH" ]]; then
  echo "Package not found at $ZIP_PATH; building now..."
  python3 "$ROOT_DIR/tools/build.py"
fi

echo "Uploading $ZIP_PATH to TCL S535 at http://$ROKU_IP/plugin_install ..."
RESPONSE=$(curl -sS --max-time 20 --digest -u "rokudev:$ROKU_PASS" \
  -F "mysubmit=Install" \
  -F "archive=@$ZIP_PATH" \
  -F "passwd=" \
  "http://$ROKU_IP/plugin_install")

if echo "$RESPONSE" | grep -q "Install Success"; then
  echo "Install Success on $ROKU_IP!"
elif echo "$RESPONSE" | grep -q "Identical to previous version"; then
  echo "Notice: Identical to previous version (already installed)."
elif echo "$RESPONSE" | grep -qi "401 Unauthorized"; then
  echo "Error: Authentication failed. Verify your Developer Mode password for user 'rokudev'." >&2
  exit 1
else
  echo "Error: Unexpected response from Roku installer." >&2
  echo "$RESPONSE" | grep -i -E "install|error|fail|message" | head -n 15 >&2 || true
  exit 1
fi

if [[ "$LAUNCH_AFTER" -eq 1 ]]; then
  sleep 1
  LAUNCH_URL="http://$ROKU_IP:8060/launch/dev"
  if [[ -n "$RELAY_HOST" ]]; then
    ENCODED_RELAY="${RELAY_HOST//:/%3A}"
    LAUNCH_URL="${LAUNCH_URL}?relayHost=${ENCODED_RELAY}"
    echo "Launching sideloaded Side Launcher via ECP with relayHost=$RELAY_HOST..."
  else
    echo "Launching sideloaded Side Launcher via ECP..."
  fi
  HTTP_CODE=$(curl -sS -o /dev/null -w "%{http_code}" -X POST --max-time 5 "$LAUNCH_URL" || echo "000")
  if [[ "$HTTP_CODE" == "200" || "$HTTP_CODE" == "204" ]]; then
    echo "Side Launcher is now open on your TCL S535."
  else
    echo "Note: Launch returned HTTP $HTTP_CODE (check Control by mobile apps > Network access = Permissive, or select 'Side Launcher' on the Roku home screen)."
  fi
fi
