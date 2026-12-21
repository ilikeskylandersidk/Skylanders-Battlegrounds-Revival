"""Build "Battlegrounds Manager.exe" (needs PyInstaller: py -m pip install pyinstaller).

    py packaging\build_exe.py

(the icon path is relative to packaging\build, where the spec file goes)
The exe goes in the main folder, next to BattlegroundsManager\, and uses the plain portal icon."""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
os.chdir(HERE)          # relative paths only, so no folder names of this PC end up in the exe
subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onefile', '--windowed',
                '--name', 'Battlegrounds Manager', '--icon', os.path.join('..', '..', 'BattlegroundsManager', 'portal_default.ico'),
                '--distpath', 'dist', '--workpath', 'build', '--specpath', 'build', 'manager_launcher.py'], check=True)
shutil.copy2(os.path.join('dist', 'Battlegrounds Manager.exe'), os.path.join(ROOT, 'Battlegrounds Manager.exe'))
print('wrote', os.path.join(ROOT, 'Battlegrounds Manager.exe'))
