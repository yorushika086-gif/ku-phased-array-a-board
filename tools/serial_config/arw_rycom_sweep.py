# -*- coding: utf-8 -*-
"""Build and send the TR1..TR19 TX/RX atten and phase script.

The address bits come from the workbook sheet "芯片地址位".
That column is ADD4..ADD0. The shell copies the typed number into the
SPI CA field and does not invert it. The workbook note says a chip answers
only when CA is the bitwise inverse of ADD4..ADD0, so this script sends ~ADD.

RYCOM 2.6.5 can open a txt, but "打开文件" writes the whole file in one shot,
and "多行循环发送" only has 10 rows. Close RYCOM, then run this script to
send one command every 5 seconds.

Examples:
  python arw_rycom_sweep.py
  python arw_rycom_sweep.py --port COM6
  python arw_rycom_sweep.py --port COM6 --chips TR19
"""

from __future__ import print_function

import argparse
import ctypes
import os
import sys
import time
import zipfile
import xml.etree.ElementTree as ET
from ctypes import wintypes

KERNEL32 = ctypes.WinDLL("kernel32", use_last_error=True)

GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
OPEN_EXISTING = 3
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"

DEFAULT_XLSX = (
    r"D:\WeChat\xwechat_files\wxid_35x2ho413lwb22_f6c8\msg\file"
    r"\2026-11\天线阵列权值映射(1).xlsx"
)
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_OUT = os.path.join(SCRIPT_DIR, "arw_tr1_19_rycom.txt")

# Vendor init table. 0x000 is the soft reset and is sent separately.
# 0x011 is the channel switch and is not part of this table.
# Proprietary vendor init register/value pairs are omitted from this public tree.
# Fill this list from your licensed datasheet / FAE bring-up note before use.
# Each item is (reg, value). Soft-reset and channel-enable commands stay separate.
INIT_TABLE = (
    # (reg, value),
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


class Shell(object):
    def __init__(self, port):
        self.port = port
        self.buf = ""

    def sync(self):
        self.port.write(b"\r")
        text = self._read_until_prompt(2.0)
        if "MCU->" not in text and "arw " not in text:
            raise SystemExit("没有看到 MCU-> 。先关掉 RYCOM，确认板子已上电。")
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


def col_index(ref):
    letters = ""
    for ch in ref:
        if ch.isalpha():
            letters += ch
        else:
            break
    number = 0
    for ch in letters:
        number = number * 26 + ord(ch) - 64
    return number


def shared_strings(book):
    root = ET.fromstring(book.read("xl/sharedStrings.xml"))
    values = []
    for item in root.findall(NS + "si"):
        texts = [node.text or "" for node in item.iter(NS + "t")]
        values.append("".join(texts))
    return values


def sheet_rows(book, strings, target_name):
    rels = ET.fromstring(book.read("xl/_rels/workbook.xml.rels"))
    workbook = ET.fromstring(book.read("xl/workbook.xml"))
    rel_ns = "{http://schemas.openxmlformats.org/package/2006/relationships}"
    rid_to_target = {}
    for rel in rels:
        rid_to_target[rel.get("Id")] = rel.get("Target")
    sheet_path = None
    for sheet in workbook.findall(NS + "sheets/" + NS + "sheet"):
        if sheet.get("name") == target_name:
            rid = sheet.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
            sheet_path = "xl/" + rid_to_target[rid].lstrip("/")
            break
    if sheet_path is None:
        raise SystemExit("工作簿里没有工作表: " + target_name)
    root = ET.fromstring(book.read(sheet_path))
    rows = {}
    for cell in root.iter(NS + "c"):
        ref = cell.get("r")
        row_text = ""
        for ch in ref:
            if ch.isdigit():
                row_text += ch
        row_number = int(row_text)
        value_node = cell.find(NS + "v")
        if value_node is None:
            value = ""
        elif cell.get("t") == "s":
            value = strings[int(value_node.text)]
        else:
            value = value_node.text or ""
        rows.setdefault(row_number, {})[col_index(ref)] = value.strip()
    return rows


def load_address_rows(path):
    book = zipfile.ZipFile(path)
    try:
        rows = sheet_rows(book, shared_strings(book), "芯片地址位")
    finally:
        book.close()
    header = rows.get(1, {})
    name_col = bits_col = None
    for index, text in header.items():
        if text == "位号":
            name_col = index
        elif text.startswith("地址位"):
            if bits_col is None:
                bits_col = index
    if name_col is None or bits_col is None:
        raise SystemExit("芯片地址位表头里没有找到 位号 / 地址位")
    found = []
    for row_number in sorted(rows):
        if row_number == 1:
            continue
        row = rows[row_number]
        name = row.get(name_col, "")
        bits = row.get(bits_col, "")
        if not name.startswith("TR") or not bits:
            continue
        if any(ch not in "01" for ch in bits):
            raise SystemExit("{0} 的地址位不是二进制: {1}".format(name, bits))
        found.append((name, bits, int(bits, 2)))
    if not found:
        raise SystemExit("芯片地址位表是空的")
    return found


def parse_chip_filter(text):
    names = set()
    for part in text.split(","):
        part = part.strip().upper()
        if not part:
            continue
        if "-" in part:
            left, right = part.split("-", 1)
            start = int(left.replace("TR", ""))
            stop = int(right.replace("TR", ""))
            for number in range(start, stop + 1):
                names.add("TR{0}".format(number))
        else:
            names.add(part if part.startswith("TR") else "TR" + part)
    return names


def select_chips(rows, wanted):
    chosen = []
    seen = {}
    for name, bits, add_value in rows:
        if name not in wanted:
            continue
        ca = (~add_value) & 0x1F
        if ca not in seen:
            seen[ca] = []
            chosen.append(ca)
        seen[ca].append((name, bits, add_value))
    chips = []
    for ca in chosen:
        items = seen[ca]
        chips.append({
            "names": [item[0] for item in items],
            "label": "/".join(item[0] for item in items),
            "bits": items[0][1],
            "add": items[0][2],
            "ca": ca,
        })
    missing = sorted(wanted - set(name for _ca, items in seen.items() for name, _b, _a in items),
                     key=lambda item: int(item[2:]))
    return chips, missing


def parse_float_list(text):
    values = []
    for part in text.split(","):
        part = part.strip()
        if part:
            values.append(float(part))
    if not values:
        raise SystemExit("列表是空的: " + text)
    return values


def fmt_num(value):
    text = "{0:.4f}".format(value).rstrip("0").rstrip(".")
    return text if text else "0"


def wr(ca, reg, value):
    return "arw wr 0x{0:02X} 0x{1:03X} 0x{2:02X}".format(ca, reg, value)


def side_commands(ca, side, channels, attens, phases):
    lines = ["arw tr {0}".format(side)]
    for channel in channels:
        mask = 1 << (channel - 1)
        lines.append(wr(ca, 0x011, mask))
        lines.append("arw phase 0x{0:02X} {1} {2} 0".format(ca, channel, side))
        for db in attens:
            lines.append("arw dsa 0x{0:02X} {1} {2} {3}".format(
                ca, channel, side, fmt_num(db)))
            lines.append("arw latch {0}".format(side))
        if attens[-1] != 0:
            lines.append("arw dsa 0x{0:02X} {1} {2} 0".format(ca, channel, side))
        for degree in phases:
            lines.append("arw phase 0x{0:02X} {1} {2} {3}".format(
                ca, channel, side, fmt_num(degree)))
            lines.append("arw latch {0}".format(side))
        lines.append(wr(ca, 0x011, 0x00))
        lines.append("arw latch {0}".format(side))
    return lines


def build_commands(chips, channels, attens, phases, do_init, all_chips):
    lines = []
    for chip in all_chips:
        lines.append(wr(chip["ca"], 0x011, 0x00))
    for chip in chips:
        ca = chip["ca"]
        if do_init:
            lines.append(wr(ca, 0x000, 0x80))
            lines.append(wr(ca, 0x011, 0x00))
            lines.append("arw latch both")
            for reg, value in INIT_TABLE:
                lines.append(wr(ca, reg, value))
        lines.extend(side_commands(ca, "tx", channels, attens, phases))
        lines.extend(side_commands(ca, "rx", channels, attens, phases))
    return lines


def print_map(chips, missing):
    print("片地址：表里的地址位是 ADD，命令里写的是取反后的 CA")
    for chip in chips:
        extra = ""
        if len(chip["names"]) > 1:
            extra = "  （这几颗表内地址相同，只配置一次）"
        print("  {0:<16} ADD {1} = {2:<2}  命令 CA 0x{3:02X}{4}".format(
            chip["label"], chip["bits"], chip["add"], chip["ca"], extra))
    if missing:
        print("表里没有这些位号，已跳过: " + ", ".join(missing))


def send_lines(port_name, lines, interval):
    port = SerialPort(port_name)
    try:
        shell = Shell(port)
        shell.sync()
        total = len(lines)
        started = time.time()
        for index, line in enumerate(lines, 1):
            left = (total - index) * interval
            print("[{0}/{1}] 剩余约 {2:.0f} 分  {3}".format(
                index, total, left / 60.0, line))
            shell.command(line)
            if index != total and interval > 0:
                time.sleep(interval)
        used = time.time() - started
        print("发送完成，用时 {0:.0f} 分".format(used / 60.0))
    finally:
        port.close()


def main():
    parser = argparse.ArgumentParser(description="按权值表地址生成并逐行发送 ARW97521 配置")
    parser.add_argument("--xlsx", default=DEFAULT_XLSX)
    parser.add_argument("--out", default=DEFAULT_OUT)
    parser.add_argument("--chips", default="TR1-TR19")
    parser.add_argument("--channels", default="1,2,3,4")
    parser.add_argument("--atten", default="0,5,10", help="衰减 dB，逗号分隔")
    parser.add_argument("--phase", default="0,5.625", help="相位 度，逗号分隔。5.625 是一档")
    parser.add_argument("--skip-init", action="store_true")
    parser.add_argument("--interval", type=float, default=5.0, help="每行之间等待的秒数")
    parser.add_argument("--port", help="例如 COM6。不写则只生成 txt，不打开串口")
    args = parser.parse_args()

    rows = load_address_rows(args.xlsx)
    all_chips, _all_missing = select_chips(rows, parse_chip_filter("TR1-TR19"))
    chips, missing = select_chips(rows, parse_chip_filter(args.chips))
    if not chips:
        raise SystemExit("没有选中任何芯片")
    channels = [int(part) for part in args.channels.split(",") if part.strip()]
    for channel in channels:
        if channel < 1 or channel > 4:
            raise SystemExit("通道只能是 1 到 4")
    attens = parse_float_list(args.atten)
    phases = parse_float_list(args.phase)
    lines = build_commands(chips, channels, attens, phases, not args.skip_init, all_chips)

    out_path = args.out
    if args.out == DEFAULT_OUT and args.chips.upper() != "TR1-TR19":
        safe = args.chips.replace(",", "_").replace(" ", "")
        out_path = os.path.join(SCRIPT_DIR, "arw_{0}_rycom.txt".format(safe))
    with open(out_path, "w", encoding="ascii", newline="") as handle:
        handle.write("\r\n".join(lines) + "\r\n")
    args.out = out_path

    print_map(chips, missing)
    minutes = len(lines) * args.interval / 60.0
    print("指令 {0} 行，已写入 {1}".format(len(lines), args.out))
    print("每行间隔 {0:g} 秒，全部发完约 {1:.0f} 分钟".format(args.interval, minutes))
    print("每颗芯片先写初始化表，再按 TX1..TX4、RX1..RX4 走衰减和相位")
    print("0x011 按固件：bit 为 1 打开该通道。只开 CH1 是 0x01，只开 CH3 是 0x04")
    if not args.port:
        print("本次没有打开串口。关掉 RYCOM 后执行：")
        print('  python "{0}" --port COM6'.format(os.path.abspath(__file__)))
        return 0
    send_lines(args.port, lines, args.interval)
    return 0


if __name__ == "__main__":
    sys.exit(main())
