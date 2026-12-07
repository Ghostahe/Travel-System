# -*- coding: utf-8 -*-
"""
旅游推荐系统 - 一键启动器（替代 bat 脚本）
双击运行本文件即可（如果 .py 关联了 Python）
或在命令行执行: python 一键启动.py
"""
import os
import sys
import time
import socket
import subprocess

BASE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.join(BASE, "Travel")
VENV_PY = os.path.join(BASE, "env", "Scripts", "python.exe")
MYSQL_HOME = r"F:\tools\mysql8\mysql-8.0.29-winx64"
MYSQLD = os.path.join(MYSQL_HOME, "bin", "mysqld.exe")
MY_INI = os.path.join(MYSQL_HOME, "my.ini")


def port_open(port, host="127.0.0.1", timeout=0.5):
    s = socket.socket()
    s.settimeout(timeout)
    try:
        s.connect((host, port))
        return True
    except Exception:
        return False
    finally:
        s.close()


def main():
    print("=" * 50)
    print("  Travel Recommendation System - Launcher")
    print("=" * 50)

    if not os.path.exists(VENV_PY):
        print("[ERROR] Virtual env not found:", VENV_PY)
        input("Press Enter to exit...")
        return

    if not os.path.exists(os.path.join(PROJ, "manage.py")):
        print("[ERROR] manage.py not found")
        input("Press Enter to exit...")
        return

    # 1) 启动 MySQL 8（3307）
    if port_open(3307):
        print("[1/2] MySQL 8 already running on port 3307.")
    else:
        print("[1/2] Starting MySQL 8 on port 3307 ...")
        # CREATE_NO_WINDOW 让 mysqld 脱离控制台独立运行
        creation_flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        subprocess.Popen(
            [MYSQLD, "--defaults-file=" + MY_INI],
            cwd=MYSQL_HOME,
            creationflags=creation_flags,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(20):
            time.sleep(1)
            if port_open(3307):
                print("      MySQL is ready.")
                break
        else:
            print("      [WARN] MySQL not responding yet, continuing anyway.")

    # 2) 启动 Django
    print("[2/2] Starting Django server ...")
    print("")
    print("  *** Open this address in your browser:  http://127.0.0.1:8000  ***")
    print("  *** Do NOT use 0.0.0.0 - it is not a valid browser address!    ***")
    print("")
    print("      Press Ctrl+C to stop.")
    print("-" * 50)
    try:
        subprocess.run(
            [VENV_PY, "manage.py", "runserver", "127.0.0.1:8000"],
            cwd=PROJ,
        )
    except KeyboardInterrupt:
        print("\nServer stopped.")


if __name__ == "__main__":
    main()
