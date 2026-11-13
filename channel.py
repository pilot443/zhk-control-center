import os
import sys
import time
import subprocess
import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.path.join(HERE, "обмен")
INBOX = os.path.join(FOLDER, "входящие.txt")
COMMANDS = os.path.join(FOLDER, "команды.txt")
CENTER_PULSE = os.path.join(FOLDER, "пульс-центр.txt")
EMULATOR_PULSE = os.path.join(FOLDER, "пульс-эмулятор.txt")
WAIT = 5
last_seen = {}


def prepare():
    if not os.path.exists(FOLDER):
        os.mkdir(FOLDER)


def clear(path):
    prepare()
    f = open(path, "w", encoding="utf-8")
    f.close()


def send(path, text):
    prepare()
    f = open(path, "a", encoding="utf-8")
    f.write(text + "\n")
    f.close()


def read_lines(path):
    if not os.path.exists(path):
        return []
    f = open(path, "r", encoding="utf-8")
    lines = f.readlines()
    f.close()
    return lines


def restart_commands():
    clear(COMMANDS)
    send(COMMANDS, "начало;" + str(time.time()))


def beat(path):
    prepare()
    f = open(path, "w", encoding="utf-8")
    f.write(str(time.time()))
    f.close()


def stop(path):
    if os.path.exists(path):
        os.remove(path)


def is_alive(path):
    lines = read_lines(path)
    if len(lines) > 0:
        last_seen[path] = float(lines[0])
    if path not in last_seen:
        return False
    return time.time() - last_seen[path] < WAIT


def open_program(file_name):
    subprocess.Popen([sys.executable, os.path.join(HERE, file_name)], cwd=HERE)


def cabinet_python():
    if os.name == "nt":
        venv = os.path.join(os.path.dirname(HERE), "_venv", "Scripts", "pythonw.exe")
        if os.path.exists(venv):
            return venv
    if importlib.util.find_spec("PySide6") is not None:
        return sys.executable
    return ""


def open_cabinet():
    python = cabinet_python()
    if python == "":
        return False
    subprocess.Popen([python, os.path.join(HERE, "cabinet_app.py")], cwd=HERE)
    return True
