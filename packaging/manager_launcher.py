"""Battlegrounds Manager.exe: runs BattlegroundsManager\portal_app.pyw (next to the exe) with the
Python inside the exe, so nobody needs to install Python. The Manager's own files stay readable
and editable in BattlegroundsManager\."""
import os
import runpy
import sys

# what the Manager uses from Python's standard library, so PyInstaller packs it in
import argparse, base64, ctypes, ctypes.wintypes, http.server, json, queue, secrets, shutil  # noqa: E401,F401
import socket, struct, subprocess, threading, time, tkinter, traceback, urllib.parse, webbrowser  # noqa: E401,F401
import zlib  # noqa: F401

APP = os.path.join(os.path.dirname(sys.executable), 'BattlegroundsManager')
MAIN = os.path.join(APP, 'portal_app.pyw')
if not os.path.exists(MAIN):
    ctypes.windll.user32.MessageBoxW(None, 'The BattlegroundsManager folder must be next to this program.',
                                     'Battlegrounds Manager', 0x10)
    sys.exit(1)
sys.path.insert(0, APP)
runpy.run_path(MAIN, run_name='__main__')
