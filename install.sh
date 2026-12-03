#!/usr/bin/env bash
# GameFix · lo ejecuta QAM Rail al instalar (como usuario, sin sudo, idempotente). Sin dependencias: solo python3 del sistema.
set -e
cd "$(dirname "$0")"
chmod +x bin/gamefix
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' || { echo "GameFix necesita Python 3.10 o más nuevo" >&2; exit 1; }
python3 -m gamefix --version
