import ctypes
import os
from pathlib import Path
import subprocess
import sys


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "Wallpaper Atlas"


def is_packaged() -> bool:
    if os.name != "nt":
        return False
    size = ctypes.c_uint()
    return ctypes.windll.kernel32.GetCurrentPackageFullName(ctypes.byref(size), None) == 122


def startup_command(directory: Path) -> str:
    from ...library import data_directory

    executable = Path(sys.executable)
    options = [] if directory.resolve() == data_directory().resolve() else ["--data-dir", str(directory)]
    if getattr(sys, "frozen", False):
        args = [str(executable)]
    else:
        windowless = executable.with_name("pythonw.exe")
        if windowless.is_file():
            executable = windowless
        entry = Path(__file__).resolve().parents[3] / "windows_entry.py"
        args = [str(executable), str(entry)] if entry.is_file() else [str(executable), "-m", "wallpaper_atlas"]
    command = subprocess.list2cmdline([*args, *options, "gui", "--startup"])
    if len(command) > 260:
        raise OSError("The Windows startup command is longer than 260 characters.")
    return command


def startup_enabled() -> bool:
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, VALUE_NAME)
            return True
    except FileNotFoundError:
        return False


def set_startup(directory: Path, enabled: bool):
    import winreg

    if is_packaged():
        raise OSError("Enable the package startup task through Windows Settings.")
    if enabled:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, startup_command(directory))
    else:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, VALUE_NAME)
        except FileNotFoundError:
            pass
