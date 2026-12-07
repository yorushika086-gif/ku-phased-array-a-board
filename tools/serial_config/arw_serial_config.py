# -*- coding: utf-8 -*-
"""Talk to the STM32 shell and configure one ARW97521.

Close the serial assistant before running. The shell is USART1, 115200 8N1.

Examples:
  python arw_serial_config.py --port COM6 --scan-only
  python arw_serial_config.py --port COM6
  python arw_serial_config.py --port COM6 --ca 0x1F
"""

from __future__ import print_function

import argparse
import ctypes
import re
import sys
import time
from ctypes import wintypes

KERNEL32 = ctypes.WinDLL("kernel32", use_last_error=True)

GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
OPEN_EXISTING = 3
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

# TR19 ADD4..ADD0 = 01110. The shell writes this number straight into the
# SPI CA field and does not invert, so the command address is ~01110 = 10001.
TR19_CA = 0x11

# Proprietary vendor init register/value pairs are omitted from this public tree.
# Fill this list from your licensed datasheet / FAE bring-up note before use.
# Each item is (reg, value). Soft-reset and channel-enable commands stay separate.
INIT_TABLE = (
    # (reg, value),
)

# Expected read-back pairs omitted (depend on vendor init).
READBACK = ()

READ_RE = re.compile(
    r"CA\s+0x([0-9A-Fa-f]+)\s+reg\s+0x([0-9A-Fa-f]+)\s+=\s+0x([0-9A-Fa-f]+)",
    re.IGNORECASE,
)


class DCB(ctypes.Structure):
    _fields_ = [
        ("DCBlength", wintypes.DWORD),
        ("BaudRate", wintypes.DWORD),
        ("fBinary", wintypes.DWORD, 1),
        ("fParity", wintypes.DWORD, 1),
        ("fOutxCtsFlow", wintypes.DWORD, 1),
        ("fOutxDsrFlow", wintypes.DWORD, 1),
        ("fDtrControl", wintypes.DWORD, 2),
        ("fDsrSensitivity", wintypes.DWORD, 1),
        ("fTXContinueOnXoff", wintypes.DWORD, 1),
        ("fOutX", wintypes.DWORD, 1),
        ("fInX", wintypes.DWORD, 1),
        ("fErrorChar", wintypes.DWORD, 1),
        ("fNull", wintypes.DWORD, 1),
        ("fRtsControl", wintypes.DWORD, 2),
        ("fAbortOnError", wintypes.DWORD, 1),
        ("fDummy2", wintypes.DWORD, 17),
        ("wReserved", wintypes.WORD),
        ("XonLim", wintypes.WORD),
        ("XoffLim", wintypes.WORD),
        ("ByteSize", wintypes.BYTE),
        ("Parity", wintypes.BYTE),
        ("StopBits", wintypes.BYTE),
        ("XonChar", ctypes.c_char),
        ("XoffChar", ctypes.c_char),
        ("ErrorChar", ctypes.c_char),
        ("EofChar", ctypes.c_char),
        ("EvtChar", ctypes.c_char),
        ("wReserved1", wintypes.WORD),
    ]


class COMMTIMEOUTS(ctypes.Structure):
    _fields_ = [
        ("ReadIntervalTimeout", wintypes.DWORD),
        ("ReadTotalTimeoutMultiplier", wintypes.DWORD),
        ("ReadTotalTimeoutConstant", wintypes.DWORD),
        ("WriteTotalTimeoutMultiplier", wintypes.DWORD),
        ("WriteTotalTimeoutConstant", wintypes.DWORD),
    ]


KERNEL32.CreateFileW.argtypes = [
    wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
    ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
]
KERNEL32.CreateFileW.restype = wintypes.HANDLE
KERNEL32.CloseHandle.argtypes = [wintypes.HANDLE]
KERNEL32.CloseHandle.restype = wintypes.BOOL
KERNEL32.ReadFile.argtypes = [
    wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p,
]
KERNEL32.ReadFile.restype = wintypes.BOOL
KERNEL32.WriteFile.argtypes = [
    wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p,
]
KERNEL32.WriteFile.restype = wintypes.BOOL
KERNEL32.GetCommState.argtypes = [wintypes.HANDLE, ctypes.POINTER(DCB)]
KERNEL32.GetCommState.restype = wintypes.BOOL
KERNEL32.SetCommState.argtypes = [wintypes.HANDLE, ctypes.POINTER(DCB)]
KERNEL32.SetCommState.restype = wintypes.BOOL
KERNEL32.SetCommTimeouts.argtypes = [wintypes.HANDLE, ctypes.POINTER(COMMTIMEOUTS)]
KERNEL32.SetCommTimeouts.restype = wintypes.BOOL
KERNEL32.PurgeComm.argtypes = [wintypes.HANDLE, wintypes.DWORD]
KERNEL32.PurgeComm.restype = wintypes.BOOL


def win_error(prefix):
    code = ctypes.get_last_error()
    raise OSError("{0} failed, Windows error {1}".format(prefix, code))


class SerialPort(object):
    def __init__(self, name, baud=115200):
        path = name if name.startswith("\\\\.\\") else "\\\\.\\" + name
        self.handle = KERNEL32.CreateFileW(
            path, GENERIC_READ | GENERIC_WRITE, 0, None, OPEN_EXISTING, 0, None
        )
        if self.handle == INVALID_HANDLE_VALUE or self.handle is None:
            win_error("CreateFile " + name)
        dcb = DCB()
        dcb.DCBlength = ctypes.sizeof(DCB)
        if not KERNEL32.GetCommState(self.handle, ctypes.byref(dcb)):
            win_error("GetCommState")
        dcb.BaudRate = baud
        dcb.fBinary = 1
        dcb.fParity = 0
        dcb.fOutxCtsFlow = 0
        dcb.fOutxDsrFlow = 0
        dcb.fDtrControl = 0
        dcb.fOutX = 0
        dcb.fInX = 0
        dcb.fRtsControl = 0
        dcb.fAbortOnError = 0
        dcb.ByteSize = 8
        dcb.Parity = 0
        dcb.StopBits = 0
        if not KERNEL32.SetCommState(self.handle, ctypes.byref(dcb)):
            win_error("SetCommState")
        timeouts = COMMTIMEOUTS(50, 0, 200, 0, 1000)
        if not KERNEL32.SetCommTimeouts(self.handle, ctypes.byref(timeouts)):
            win_error("SetCommTimeouts")
        KERNEL32.PurgeComm(self.handle, 0x000F)

    def close(self):
        if self.handle:
            KERNEL32.CloseHandle(self.handle)
            self.handle = None

    def write(self, data):
        buf = ctypes.create_string_buffer(data)
        written = wintypes.DWORD(0)
        ok = KERNEL32.WriteFile(
            self.handle, buf, len(data), ctypes.byref(written), None
        )
        if not ok or written.value != len(data):
            win_error("WriteFile")

    def read_some(self):
        buf = ctypes.create_string_buffer(512)
        got = wintypes.DWORD(0)
        ok = KERNEL32.ReadFile(self.handle, buf, 512, ctypes.byref(got), None)
        if not ok:
            win_error("ReadFile")
        return buf.raw[:got.value]


def list_ports():
    import winreg
    ports = []
    path = r"HARDWARE\DEVICEMAP\SERIALCOMM"
    try:
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path)
    except OSError:
        return ports
    index = 0
    while True:
        try:
            device, name, _typ = winreg.EnumValue(key, index)
        except OSError:
            break
        ports.append((name, device))
        index += 1
    winreg.CloseKey(key)
    return ports


def choose_port(requested):
    ports = list_ports()
    if requested:
        return requested
    usable = [(name, device) for name, device in ports if "Bth" not in device]
    print("串口：")
    for name, device in ports:
        mark = "蓝牙" if "Bth" in device else "可用"
        print("  {0}  {1}  {2}".format(name, mark, device))
    if len(usable) == 1:
        print("使用 {0}".format(usable[0][0]))
        return usable[0][0]
    raise SystemExit("请用 --port COMx 指定 USB 转串口，不要选蓝牙口")


class Shell(object):
    def __init__(self, port):
        self.port = port
        self.buf = ""

    def sync(self):
        self.port.write(b"\r")
        text = self._read_until_prompt(2.0)
        if "MCU->" not in text and "arw " not in text:
            raise SystemExit("没有看到 MCU-> 。确认板子已上电，并且串口助手已经关闭。")
        print("已连上串口")

    def command(self, line):
        self.port.write((line + "\r").encode("ascii"))
        text = self._read_until_prompt(2.0)
        shown = " ".join(text.split())
        if shown:
            print("  " + shown)
        if "Invalid arguments" in text or "Bad command" in text:
            raise RuntimeError("命令没有被接受: " + line)
        return text

    def read_reg(self, ca, reg):
        text = self.command("arw rd 0x{0:02X} 0x{1:03X}".format(ca, reg))
        match = READ_RE.search(text)
        if not match:
            raise RuntimeError("没有解析到读数: " + text)
        got_ca = int(match.group(1), 16)
        got_reg = int(match.group(2), 16)
        value = int(match.group(3), 16)
        if got_ca != ca or got_reg != reg:
            raise RuntimeError(
                "读回的地址不对: CA 0x{0:02X} reg 0x{1:03X}".format(got_ca, got_reg)
            )
        return value

    def _read_until_prompt(self, timeout):
        deadline = time.time() + timeout
        while time.time() < deadline:
            chunk = self.port.read_some()
            if chunk:
                self.buf += chunk.decode("latin1", "replace")
            if self.buf.count("MCU->") >= 1 and self.buf.rstrip().endswith("MCU->"):
                text = self.buf
                self.buf = ""
                return text
            if not chunk:
                time.sleep(0.02)
        text = self.buf
        self.buf = ""
        return text


def scan(shell):
    print("扫描 CA 0x00..0x1F 的寄存器 0x011")
    live = []
    for ca in range(32):
        value = shell.read_reg(ca, 0x011)
        flag = ""
        if value != 0xFF:
            live.append((ca, value))
        if value not in (0x00, 0xFF):
            flag = "  <<<"
        print("  CA 0x{0:02X}  0x011 = 0x{1:02X}{2}".format(ca, value, flag))
    return live


def prove_writable(shell, ca):
    print("向 CA 0x{0:02X} 写入 0x001=0x15 并读回".format(ca))
    shell.command("arw wr 0x{0:02X} 0x001 0x15".format(ca))
    value = shell.read_reg(ca, 0x001)
    print("  读回 0x{0:02X}".format(value))
    return value == 0x15


def configure(shell, ca):
    print("配置 CA 0x{0:02X}".format(ca))
    for reg, value in INIT_TABLE:
        shell.command("arw wr 0x{0:02X} 0x{1:03X} 0x{2:02X}".format(ca, reg, value))
    shell.command("arw phase 0x{0:02X} 1 tx 0".format(ca))
    shell.command("arw dsa 0x{0:02X} 1 tx 0".format(ca))
    shell.command("arw latch tx")


def verify(shell, ca):
    print("回读 CA 0x{0:02X}".format(ca))
    ok = True
    for reg, expect in READBACK:
        value = shell.read_reg(ca, reg)
        good = value == expect
        ok = ok and good
        print("  0x{0:03X} = 0x{1:02X}  期望 0x{2:02X}  {3}".format(
            reg, value, expect, "通过" if good else "不符"
        ))
    return ok


def main():
    parser = argparse.ArgumentParser(description="配置一颗 ARW97521 并回读")
    parser.add_argument("--port", help="例如 COM6")
    parser.add_argument("--ca", help="指定片地址，例如 0x1F。不写则先扫描")
    parser.add_argument("--scan-only", action="store_true", help="只扫描，不写入")
    args = parser.parse_args()

    port_name = choose_port(args.port)
    port = SerialPort(port_name)
    try:
        shell = Shell(port)
        shell.sync()
        if args.scan_only:
            scan(shell)
            return 0
        if args.ca:
            ca = int(args.ca, 0)
        else:
            live = scan(shell)
            real = [(item_ca, value) for item_ca, value in live if value not in (0x00, 0xFF)]
            picked = [item_ca for item_ca, _value in real if item_ca == TR19_CA]
            if picked:
                ca = TR19_CA
                print("TR19 的地址 0x11 读到了有效寄存器，配置这一颗")
            elif len(real) == 1:
                ca = real[0][0]
                print("0x11 没有有效读数。只有 CA 0x{0:02X} 返回了芯片寄存器，改配这一颗".format(ca))
            elif not real:
                print("没有读到有效寄存器。0xFF 表示没有芯片应答，0x00 不能当作这颗芯片的复位值")
                return 1
            else:
                print("有多颗芯片应答。请加上 --ca 0xNN 指定 TR19，本次不写入")
                return 1
        if not prove_writable(shell, ca):
            print("CA 0x{0:02X} 写进去的 0x15 没有读回来，停止配置".format(ca))
            return 1
        configure(shell, ca)
        if not verify(shell, ca):
            print("回读与写入不一致")
            return 1
        print("CA 0x{0:02X} 配置完成，回读通过".format(ca))
        return 0
    finally:
        port.close()


if __name__ == "__main__":
    sys.exit(main())
