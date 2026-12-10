"""Room-scoped computer identity shared by host capture and guest clients."""
import hashlib
import socket


def machine_identity(room_code):
    try:
        import winreg
        flags = winreg.KEY_READ | winreg.KEY_WOW64_64KEY
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\Microsoft\Cryptography', 0, flags) as key:
            machine = winreg.QueryValueEx(key, 'MachineGuid')[0]
    except (ImportError, OSError):
        machine = socket.gethostname()
    return hashlib.sha256(f'veyra-room:{room_code}:{machine}'.encode()).hexdigest()
