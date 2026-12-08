"""Follow Explorer workspace changes independently of the shortcut used."""

import logging

from .wallpaper import restore_rendered


def current_workspace():
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\VirtualDesktops") as key:
            value, kind = winreg.QueryValueEx(key, "CurrentVirtualDesktop")
            if kind == winreg.REG_BINARY and len(value) == 16:
                return value
    except OSError:
        # Explorer may not expose this value, particularly during startup.
        pass
    return None


class WorkspaceWatcher:
    def __init__(self, desktop):
        self.desktop = desktop
        self.last = current_workspace()
        self.remaining = 0
        self.desktop.root.after(750, self.check)

    def check(self):
        current = current_workspace()
        if current is not None and current != self.last:
            self.last = current
            # Let Explorer finish restoring the workspace before setting its wallpaper.
            self.remaining = 3
        elif current is not None and self.remaining:
            self.remaining -= 1
            if not self.desktop.auto:
                self.remaining = 0
            else:
                try:
                    if restore_rendered(self.desktop.directory):
                        self.remaining = 0
                except OSError:
                    if not self.remaining:
                        logging.getLogger(__name__).warning("Could not restore workspace wallpaper")
        self.desktop.root.after(350 if self.remaining else 750, self.check)
