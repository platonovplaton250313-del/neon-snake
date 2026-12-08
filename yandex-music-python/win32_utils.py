"""Small Win32 helpers used by the window chrome and media keys."""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
try:
    dwmapi = ctypes.WinDLL("dwmapi", use_last_error=True)
except OSError:
    dwmapi = None

HWND_TOPMOST = -1
HWND_NOTOPMOST = -2
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SW_RESTORE = 9
ERROR_ALREADY_EXISTS = 183

VK_MEDIA_NEXT_TRACK = 0xB0
VK_MEDIA_PREV_TRACK = 0xB1
VK_MEDIA_STOP = 0xB2
VK_MEDIA_PLAY_PAUSE = 0xB3
KEYEVENTF_KEYUP = 0x0002

user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.FindWindowW.restype = wintypes.HWND
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.ShowWindow.restype = wintypes.BOOL
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.SetForegroundWindow.restype = wintypes.BOOL
user32.BringWindowToTop.argtypes = [wintypes.HWND]
user32.BringWindowToTop.restype = wintypes.BOOL
user32.SetWindowPos.argtypes = [
    wintypes.HWND,
    wintypes.HWND,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_uint,
]
user32.SetWindowPos.restype = wintypes.BOOL
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetWindowRect.restype = wintypes.BOOL
user32.SetWindowRgn.argtypes = [wintypes.HWND, wintypes.HRGN, wintypes.BOOL]
user32.SetWindowRgn.restype = ctypes.c_int
user32.keybd_event.argtypes = [wintypes.BYTE, wintypes.BYTE, wintypes.DWORD, ctypes.c_size_t]
user32.keybd_event.restype = None

gdi32.CreateRoundRectRgn.argtypes = [
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
]
gdi32.CreateRoundRectRgn.restype = wintypes.HRGN
gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
gdi32.DeleteObject.restype = wintypes.BOOL

kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.CreateMutexW.restype = wintypes.HANDLE
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL

shell32.SetCurrentProcessExplicitAppUserModelID.argtypes = [wintypes.LPCWSTR]
shell32.SetCurrentProcessExplicitAppUserModelID.restype = ctypes.c_long

if dwmapi is not None:
    dwmapi.DwmSetWindowAttribute.argtypes = [
        wintypes.HWND,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
    ]
    dwmapi.DwmSetWindowAttribute.restype = ctypes.c_long


def is_windows_11() -> bool:
    return sys.getwindowsversion().build >= 22000


def set_app_user_model_id(app_id: str) -> None:
    try:
        shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:
        pass


def create_single_instance(name: str) -> tuple[wintypes.HANDLE | None, bool]:
    """Return (mutex handle, already_running). Keep the handle alive."""
    handle = kernel32.CreateMutexW(None, False, name)
    already = ctypes.get_last_error() == ERROR_ALREADY_EXISTS
    return handle, already


def close_handle(handle) -> None:
    if handle:
        try:
            kernel32.CloseHandle(handle)
        except Exception:
            pass


def find_window(title: str) -> int:
    handle = user32.FindWindowW(None, title)
    return int(handle or 0)


def restore_window(hwnd: int) -> bool:
    if not hwnd:
        return False
    try:
        user32.ShowWindow(hwnd, SW_RESTORE)
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
        return True
    except Exception:
        return False


def set_topmost(hwnd: int, enabled: bool) -> None:
    if not hwnd:
        return
    insert_after = HWND_TOPMOST if enabled else HWND_NOTOPMOST
    user32.SetWindowPos(
        hwnd,
        insert_after,
        0,
        0,
        0,
        0,
        SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE,
    )


def style_titlebar(hwnd: int) -> None:
    """Dark title bar; on Windows 11 also tint it to match the app."""
    if not hwnd or dwmapi is None:
        return
    try:
        dark = ctypes.c_int(1)
        dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark), ctypes.sizeof(dark))
    except Exception:
        pass
    if not is_windows_11():
        return

    def colorref(red: int, green: int, blue: int) -> int:
        return red | (green << 8) | (blue << 16)

    attributes = (
        (35, colorref(10, 11, 23)),   # DWMWA_CAPTION_COLOR
        (36, colorref(243, 245, 255)),  # DWMWA_TEXT_COLOR
        (34, colorref(30, 34, 56)),   # DWMWA_BORDER_COLOR
    )
    for attribute, value in attributes:
        data = ctypes.c_int(value)
        try:
            dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(data), ctypes.sizeof(data))
        except Exception:
            pass


def set_rounded_region(hwnd: int, radius: int = 14) -> bool:
    """Round a window on Windows 10 where DWM corners are unavailable."""
    if not hwnd:
        return False
    rect = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return False
    width = rect.right - rect.left
    height = rect.bottom - rect.top
    if width <= 0 or height <= 0:
        return False
    diameter = max(4, radius * 2)
    region = gdi32.CreateRoundRectRgn(0, 0, width + 1, height + 1, diameter, diameter)
    if not region:
        return False
    # After a successful SetWindowRgn call Windows owns the region.
    if not user32.SetWindowRgn(hwnd, region, True):
        gdi32.DeleteObject(region)
        return False
    return True


def clear_region(hwnd: int) -> None:
    if hwnd:
        user32.SetWindowRgn(hwnd, None, True)


def apply_window_rounding(hwnd: int, enabled: bool, radius: int = 14) -> None:
    """Use native DWM rounding on Windows 11, a GDI region on Windows 10."""
    if not hwnd:
        return
    if enabled and is_windows_11() and dwmapi is not None:
        preference = ctypes.c_int(2)  # DWMWCP_ROUND
        try:
            dwmapi.DwmSetWindowAttribute(
                hwnd, 33, ctypes.byref(preference), ctypes.sizeof(preference)
            )
        except Exception:
            pass
        clear_region(hwnd)
    elif enabled:
        set_rounded_region(hwnd, radius)
    else:
        clear_region(hwnd)


def send_media_key(vk: int) -> None:
    user32.keybd_event(vk, 0, 0, 0)
    user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)


def media_play_pause() -> None:
    send_media_key(VK_MEDIA_PLAY_PAUSE)


def media_next() -> None:
    send_media_key(VK_MEDIA_NEXT_TRACK)


def media_previous() -> None:
    send_media_key(VK_MEDIA_PREV_TRACK)
