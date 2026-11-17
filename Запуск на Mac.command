#!/bin/bash
cd "$(dirname "$0")" || exit 1

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 не найден. Установите Python с https://www.python.org/downloads/macos/"
  read -r -p "Нажмите Enter, чтобы закрыть..." _
  exit 1
fi

if ! python3 -c 'import PySide6' >/dev/null 2>&1; then
  echo "Не найдена библиотека PySide6. Установите её командой: pip3 install PySide6"
  read -r -p "Нажмите Enter, чтобы закрыть..." _
  exit 1
fi

exec python3 cabinet_app.py
