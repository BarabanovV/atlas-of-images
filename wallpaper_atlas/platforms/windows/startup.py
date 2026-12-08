import ctypes
import os
from pathlib import Path
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "Wallpaper Atlas"


async def _task_state(task, states, enabled):
    state = task.state
    if enabled is True and state == states.DISABLED:
        state = await task.request_enable_async()
    elif enabled is False and state == states.ENABLED:
        task.disable()
        state = task.state
    if state not in (states.DISABLED, states.ENABLED):
        return None  # Only Windows can change a user or policy override.
    return state == states.ENABLED


def _packaged_startup(enabled):
    import asyncio
    from winrt.runtime import ApartmentType, init_apartment, uninit_apartment
    from winrt.windows.applicationmodel import StartupTask, StartupTaskState

    async def update():
        task = await StartupTask.get_async("WallpaperAtlasStartup")
        return await _task_state(task, StartupTaskState, enabled)

    init_apartment(ApartmentType.MULTI_THREADED)
    try:
        return asyncio.run(asyncio.wait_for(update(), timeout=3))
    finally:
        uninit_apartment()


def packaged_startup(enabled=None):
    # WinRT blocking waits need an MTA thread, independent of Tk's apartment.
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(_packaged_startup, enabled).result()
    except (ImportError, OSError, RuntimeError, AttributeError, ValueError, TypeError):
        import logging
        logging.getLogger(__name__).exception("Windows startup settings unavailable")
        return None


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
        if packaged_startup(enabled) is not enabled:
            raise OSError("Change startup through Windows Settings.")
        return
    if enabled:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, startup_command(directory))
    else:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, VALUE_NAME)
        except FileNotFoundError:
            pass
