#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 -c 'import sys; sys.exit(sys.version_info < (3,11))' || {
  echo "Install Python 3.11 or newer with SQLite FTS5 first." >&2
  exit 1
}
exec python3 rootcore.py setup
