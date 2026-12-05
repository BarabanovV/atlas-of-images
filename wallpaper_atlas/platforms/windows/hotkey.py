from concurrent.futures import Future
import ctypes
from ctypes import wintypes
from dataclasses import dataclass
from queue import Empty, Queue, SimpleQueue
from string import ascii_uppercase, digits
from threading import Thread


MODIFIERS = {"Ctrl+Alt": 0x0003, "Ctrl+Shift": 0x0006,
             "Alt+Shift": 0x0005, "Ctrl+Alt+Shift": 0x0007}
KEYS = {key: ord(key) for key in ascii_uppercase + digits}
KEYS.update({f"F{number}": 0x6F + number for number in range(1, 12)})
WM_HOTKEY = 0x0312
MOD_NOREPEAT = 0x4000
PM_REMOVE = 0x0001


@dataclass(frozen=True)
class Shortcut:
    modifier: str
    key: str

    @classmethod
    def parse(cls, value: str | None):
        modifier, _, key = (value or "").rpartition("+")
        return cls(modifier, key) if modifier in MODIFIERS and key in KEYS else None

    def __str__(self):
        return f"{self.modifier}+{self.key}"


class WallpaperHotkey:
    def __init__(self, root, command):
        self.root = root
        self.command = command
        self.shortcut = None
        self.registration = None
        self.requests = Queue()
        self.pressed = SimpleQueue()

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.register = user32.RegisterHotKey
        self.register.argtypes = (wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT)
        self.register.restype = wintypes.BOOL
        self.unregister = user32.UnregisterHotKey
        self.unregister.argtypes = (wintypes.HWND, ctypes.c_int)
        self.unregister.restype = wintypes.BOOL

        self.peek = user32.PeekMessageW
        self.peek.argtypes = (ctypes.POINTER(wintypes.MSG), wintypes.HWND,
                              wintypes.UINT, wintypes.UINT, wintypes.UINT)
        self.peek.restype = wintypes.BOOL
        self.thread = Thread(target=self.listen, name="wallpaper-hotkey", daemon=True)
        self.thread.start()
        self.poll_job = root.after(100, self.poll)

    def listen(self):
        # A thread-owned hotkey uses its own Win32 queue, separate from Tk.
        message = wintypes.MSG()
        while True:
            while self.peek(ctypes.byref(message), None, WM_HOTKEY, WM_HOTKEY, PM_REMOVE):
                self.pressed.put(message.wParam)
            try:
                request = self.requests.get(timeout=0.05)
            except Empty:
                continue
            if request is None:
                return
            operation, args, result = request
            result.set_result((operation(None, *args), ctypes.get_last_error()))

    def call(self, operation, *args):
        result = Future()
        self.requests.put((operation, args, result))
        return result.result()

    def poll(self):
        self.poll_job = self.root.after(100, self.poll)
        activated = False
        while True:
            try:
                if self.pressed.get_nowait() == self.registration:
                    activated = True
            except Empty:
                break
        if activated and self.root.grab_current() is None:
            self.command()

    def change(self, shortcut, save=None):
        if shortcut == self.shortcut:
            if save is not None:
                save(str(shortcut) if shortcut else "")
            return
        new_id = None
        if shortcut is not None:
            new_id = 2 if self.registration == 1 else 1
            modifiers = MODIFIERS[shortcut.modifier] | MOD_NOREPEAT
            registered, error = self.call(self.register, new_id, modifiers, KEYS[shortcut.key])
            if not registered:
                raise ctypes.WinError(error)
        try:
            if save is not None:
                save(str(shortcut) if shortcut else "")
        except Exception:
            if new_id is not None:
                self.call(self.unregister, new_id)
            raise
        if self.registration is not None:
            self.call(self.unregister, self.registration)
        self.registration, self.shortcut = new_id, shortcut

    def close(self):
        if self.poll_job is not None:
            self.change(None)
            self.root.after_cancel(self.poll_job)
            self.poll_job = None
            self.requests.put(None)
            self.thread.join()
