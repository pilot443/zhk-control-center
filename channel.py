import os
import sys
import time
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.path.join(HERE, "обмен-демо" if os.environ.get("ZHK_DEMO") == "1" else "обмен")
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
    if not os.path.exists(path):
        last_seen.pop(path, None)
        return False
    lines = read_lines(path)
    if len(lines) > 0:
        last_seen[path] = float(lines[0])
    if path not in last_seen:
        return False
    return time.time() - last_seen[path] < WAIT


def open_program(file_name):
    subprocess.Popen([sys.executable, os.path.join(HERE, file_name)], cwd=HERE)
