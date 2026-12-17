#!/usr/bin/env bash
# Zorin J.A.R.V.I.S. 4.1 — script de inicialização (Zorin OS / Ubuntu)
set -e
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ "$(id -u)" -eq 0 ]; then
  echo "Por segurança, não execute o J.A.R.V.I.S. como root."
  exit 1
fi
if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 não encontrado. Instale com: sudo apt install python3"
  exit 1
fi
if ! python3 -c "import tkinter" >/dev/null 2>&1; then
  echo "Tkinter ausente. Instale com: sudo apt install python3-tk"
  exit 1
fi

cd "$ROOT"
echo "Iniciando Zorin J.A.R.V.I.S. 4.1..."
exec python3 -m app.main
