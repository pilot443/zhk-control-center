#!/bin/bash
cd "$(dirname "$0")" || exit 1

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 не найден. Установите Python с https://www.python.org/downloads/macos/"
  read -r -p "Нажмите Enter, чтобы закрыть..." _
  exit 1
fi

if ! python3 -c 'import tkinter; import _tkinter' >/dev/null 2>&1; then
  echo "В выбранном Python нет Tkinter. Установите Python с поддержкой Tk (например, с python.org)."
  read -r -p "Нажмите Enter, чтобы закрыть..." _
  exit 1
fi

echo "Запускаю центр управления..."
python3 center_app.py &
CENTER_PID=$!
sleep 2
echo "Запускаю эмулятор..."
python3 emulator_app.py &
EMU_PID=$!

echo "Оба окна запущены. Закройте их для завершения приложения."
wait "$CENTER_PID"
wait "$EMU_PID"
