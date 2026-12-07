# -*- coding: utf-8 -*-
"""Open all channels of one chip, write the beam phases, step attenuation, read back.

Phase codes come from 天线阵列权值相位计算.xlsx. They are already in 5.625° steps.
The chip-address column in that sheet is the ADD pin value. The shell writes the
typed number straight into the SPI CA field, so each command uses ~ADD.

One chip at a time: its four channels are enabled together, the other chips are off.
Attenuation on those channels is 0 dB, then 5 dB, then 10 dB.
After each step the script reads the channel, phase and attenuation registers back.

Close RYCOM before sending. RYCOM can only hold the serial port alone, and its
file-send writes the whole file in one shot.

  D:\\python\\python.exe arw_beam_channels.py
  D:\\python\\python.exe arw_beam_channels.py --port COM6 --chip TR1
  D:\\python\\python.exe arw_beam_channels.py --port COM6
"""

from __future__ import print_function

import argparse
import os
import re
import sys
import zipfile

import arw_rycom_sweep as base

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PHASE = r"C:\Users\123\Desktop\天线阵列权值相位计算.xlsx"
DEFAULT_MAP = r"C:\Users\123\Desktop\天线阵列权值映射(1).xlsx"
DEFAULT_OUT = os.path.join(SCRIPT_DIR, "arw_beam_channels.txt")
ATTENS = (0.0, 5.0, 10.0)
READ_RE = re.compile(
    r"CA\s+0x([0-9A-Fa-f]+)\s+reg\s+0x([0-9A-Fa-f]+)\s+=\s+0x([0-9A-Fa-f]+)",
    re.IGNORECASE,
)


def workbook_rows(path, sheet_name):
    book = zipfile.ZipFile(path)
    try:
        return base.sheet_rows(book, base.shared_strings(book), sheet_name)
    finally:
        book.close()


def header_row(rows, title):
    for number in sorted(rows):
        for text in rows[number].values():
            if text == title:
                return number
    raise SystemExit("表里没有找到列: " + title)


def parse_int(text):
    text = str(text).strip()
    if not text:
        return None
    return int(text, 0)


def phase_code(dec_text, hex_text):
    dec = parse_int(dec_text)
    hex_value = parse_int(hex_text)
    if dec is None and hex_value is None:
        raise SystemExit("相位码是空的")
    raw = dec if dec is not None else hex_value
    wrapped = raw & 0x3F
    if hex_value is not None and (hex_value & 0x3F) != wrapped:
        wrapped = hex_value & 0x3F
    return raw, wrapped


def load_elements(phase_path):
    rows = workbook_rows(phase_path, "Sheet1")
    title_row = header_row(rows, "Ant ID")
    columns = {}
    for index, text in rows[title_row].items():
        if text and text not in columns:
            columns[text] = index
    needed = (
        "RefDes+Channel ID",
        "TX LHCP PS config(dec)",
        "RX RHCP PS config(dec)",
        "chip address",
        "TX PS address",
        "RX PS address",
        "TX LHCP PS config(hex)",
        "RX RHCP PS config(hex)",
    )
    for name in needed:
        if name not in columns:
            raise SystemExit("相位表缺少列: " + name)
    elements = []
    for number in sorted(rows):
        if number <= title_row:
            continue
        row = rows[number]
        ref = row.get(columns["RefDes+Channel ID"], "")
        if "-" not in ref or not ref.startswith("U"):
            continue
        designator, channel_text = ref.rsplit("-", 1)
        channel = int(channel_text)
        add_value = parse_int(row.get(columns["chip address"], ""))
        tx_raw, tx_code = phase_code(
            row.get(columns["TX LHCP PS config(dec)"], ""),
            row.get(columns["TX LHCP PS config(hex)"], ""),
        )
        rx_raw, rx_code = phase_code(
            row.get(columns["RX RHCP PS config(dec)"], ""),
            row.get(columns["RX RHCP PS config(hex)"], ""),
        )
        tx_reg = parse_int(row.get(columns["TX PS address"], "").replace("REG_ADDR_", ""))
        rx_reg = parse_int(row.get(columns["RX PS address"], "").replace("REG_ADDR_", ""))
        elements.append({
            "ref": ref,
            "designator": designator,
            "channel": channel,
            "add": add_value,
            "tx_raw": tx_raw,
            "rx_raw": rx_raw,
            "tx_code": tx_code,
            "rx_code": rx_code,
            "tx_reg": tx_reg,
            "rx_reg": rx_reg,
        })
    if not elements:
        raise SystemExit("相位表里没有通道")
    return elements


def load_map_refs(map_path):
    rows = workbook_rows(map_path, "Sheet1")
    title_row = header_row(rows, "器件位号+通道号")
    column = None
    for index, text in rows[title_row].items():
        if text == "器件位号+通道号":
            column = index
    found = set()
    for number, row in rows.items():
        if number == title_row:
            continue
        ref = row.get(column, "")
        if ref:
            found.add(ref)
    return found


def build_chips(elements, address_rows, map_refs):
    by_add = {}
    for name, _bits, add_value in address_rows:
        by_add.setdefault(add_value, []).append(name)
    grouped = {}
    for element in elements:
        grouped.setdefault(element["add"], []).append(element)
    def chip_order(add_value):
        names = by_add.get(add_value, [])
        if not names:
            return 99
        digits = "".join(ch for ch in names[0] if ch.isdigit())
        return int(digits) if digits else 99

    chips = []
    for add_value in sorted(grouped, key=chip_order):
        items = sorted(grouped[add_value], key=lambda item: item["channel"])
        names = by_add.get(add_value, [])
        label = "/".join(names) if names else items[0]["designator"]
        designators = []
        for item in items:
            if item["designator"] not in designators:
                designators.append(item["designator"])
        chips.append({
            "label": label,
            "names": names,
            "designator": "/".join(designators),
            "add": add_value,
            "ca": (~add_value) & 0x1F,
            "channels": items,
        })
    missing_in_map = sorted(item["ref"] for item in elements if item["ref"] not in map_refs)
    phase_refs = set(item["ref"] for item in elements)
    missing_in_phase = sorted(ref for ref in map_refs if ref not in phase_refs)
    return chips, missing_in_map, missing_in_phase


def select_chips(chips, text):
    if not text:
        return chips
    wanted = text.strip().upper()
    chosen = []
    for chip in chips:
        names = [name.upper() for name in chip["names"]]
        designators = chip["designator"].upper().split("/")
        if wanted in names or wanted in designators:
            chosen.append(chip)
    if not chosen:
        raise SystemExit("没有这颗芯片，或它在相位表里没有通道: " + text)
    return chosen


def wr(ca, reg, value):
    return "arw wr 0x{0:02X} 0x{1:03X} 0x{2:02X}".format(ca, reg, value)


def rd(ca, reg):
    return "arw rd 0x{0:02X} 0x{1:03X}".format(ca, reg)


def atten_code(db):
    return int(round(db * 2.0))


def dsa_reg(channel, rx):
    base_reg = 0x00D if rx else 0x005
    return base_reg + channel - 1


def degree_text(code):
    return "{0:.3f}".format(code * 5.625).rstrip("0").rstrip(".")


def build_plan(chips, everyone):
    """Return command entries. A read entry carries the expected byte."""
    plan = [{"line": "arw tr tx", "expect": None, "note": "切换到发射"}]
    for chip in everyone:
        plan.append({
            "line": wr(chip["ca"], 0x011, 0x00),
            "expect": None,
            "note": "{0} 通道先关掉".format(chip["label"]),
        })
    for chip in chips:
        ca = chip["ca"]
        mask = 0
        for item in chip["channels"]:
            mask |= 1 << (item["channel"] - 1)
        plan.append({
            "line": wr(ca, 0x011, mask),
            "expect": None,
            "note": "{0} 打开通道 0x{1:02X}".format(chip["label"], mask),
        })
        for item in chip["channels"]:
            plan.append({
                "line": wr(ca, item["tx_reg"], item["tx_code"]),
                "expect": None,
                "note": "{0} TX{1} 相位码 0x{2:02X} = {3}°".format(
                    item["ref"], item["channel"], item["tx_code"], degree_text(item["tx_code"])),
            })
            plan.append({
                "line": wr(ca, item["rx_reg"], item["rx_code"]),
                "expect": None,
                "note": "{0} RX{1} 相位码 0x{2:02X} = {3}°".format(
                    item["ref"], item["channel"], item["rx_code"], degree_text(item["rx_code"])),
            })
        for db in ATTENS:
            code = atten_code(db)
            for item in chip["channels"]:
                plan.append({
                    "line": wr(ca, dsa_reg(item["channel"], False), code),
                    "expect": None,
                    "note": "{0} TX{1} 衰减 {2:g} dB".format(item["ref"], item["channel"], db),
                })
                plan.append({
                    "line": wr(ca, dsa_reg(item["channel"], True), code),
                    "expect": None,
                    "note": "{0} RX{1} 衰减 {2:g} dB".format(item["ref"], item["channel"], db),
                })
            plan.append({"line": "arw latch both", "expect": None, "note": "相位和衰减一起生效"})
            checks = [("0x011 通道开关", 0x011, mask)]
            for item in chip["channels"]:
                checks.append((
                    "{0} TX 相位".format(item["ref"]), item["tx_reg"], item["tx_code"]))
                checks.append((
                    "{0} RX 相位".format(item["ref"]), item["rx_reg"], item["rx_code"]))
                checks.append((
                    "{0} TX 衰减 {1:g} dB".format(item["ref"], db),
                    dsa_reg(item["channel"], False), code))
                checks.append((
                    "{0} RX 衰减 {1:g} dB".format(item["ref"], db),
                    dsa_reg(item["channel"], True), code))
            for note, reg, expect in checks:
                plan.append({
                    "line": rd(ca, reg),
                    "expect": (ca, reg, expect),
                    "note": "回读 " + note,
                })
        plan.append({
            "line": wr(ca, 0x011, 0x00),
            "expect": None,
            "note": "{0} 测完关掉".format(chip["label"]),
        })
    return plan


def print_chips(chips, wrapped, missing_in_map, missing_in_phase):
    print("表里的 chip address 是 ADD。命令里的 CA 是取反后的值。")
    for chip in chips:
        print("  {0:<12} {1:<8} ADD 0x{2:02X}  命令 CA 0x{3:02X}  {4} 个通道".format(
            chip["label"], chip["designator"], chip["add"], chip["ca"], len(chip["channels"])))
        for item in chip["channels"]:
            extra = ""
            if item["tx_raw"] != item["tx_code"] or item["rx_raw"] != item["rx_code"]:
                extra = "  表内码超过 63，已按 6 位折回"
            print("    {0:<8} TX 0x{1:02X} = {2}°   RX 0x{3:02X} = {4}°{5}".format(
                item["ref"], item["tx_code"], degree_text(item["tx_code"]),
                item["rx_code"], degree_text(item["rx_code"]), extra))
    if wrapped:
        print("这些相位码原来大于 63，一圈 64 档，已折回:")
        for ref, side, raw, code in wrapped:
            print("  {0} {1} 表内 {2} -> 0x{3:02X}".format(ref, side, raw, code))
    if missing_in_map:
        print("相位表有、映射表没有: " + ", ".join(missing_in_map))
    if missing_in_phase:
        print("映射表有、相位表没有: " + ", ".join(missing_in_phase))


def send_plan(port_name, plan):
    port = base.SerialPort(port_name)
    mismatches = []
    try:
        shell = base.Shell(port)
        shell.sync()
        total = len(plan)
        for index, entry in enumerate(plan, 1):
            print("[{0}/{1}] {2}".format(index, total, entry["line"]))
            print("    " + entry["note"])
            text = shell.command(entry["line"])
            expect = entry["expect"]
            if expect is None:
                continue
            match = READ_RE.search(text)
            ca, reg, value = expect
            if match is None:
                mismatches.append((entry["line"], "没有读数", value))
                print("    回读失败")
                continue
            got = int(match.group(3), 16)
            if got == value:
                print("    回读 0x{0:02X} 通过".format(got))
            else:
                mismatches.append((entry["line"], got, value))
                print("    回读 0x{0:02X}  期望 0x{1:02X}".format(got, value))
    finally:
        port.close()
    return mismatches


def main():
    parser = argparse.ArgumentParser(description="单芯片四通道同时打开，写入表内相位并回读")
    parser.add_argument("--phase", default=DEFAULT_PHASE)
    parser.add_argument("--map", default=DEFAULT_MAP)
    parser.add_argument("--out", default=DEFAULT_OUT)
    parser.add_argument("--chip", help="只测一颗，例如 TR1 或 U25")
    parser.add_argument("--port", help="例如 COM6。不写则只生成命令，不打开串口")
    args = parser.parse_args()

    elements = load_elements(args.phase)
    address_rows = base.load_address_rows(args.map)
    map_refs = load_map_refs(args.map)
    chips, missing_in_map, missing_in_phase = build_chips(elements, address_rows, map_refs)
    selected = select_chips(chips, args.chip)
    wrapped = []
    for chip in selected:
        for item in chip["channels"]:
            if item["tx_raw"] != item["tx_code"]:
                wrapped.append((item["ref"], "TX", item["tx_raw"], item["tx_code"]))
            if item["rx_raw"] != item["rx_code"]:
                wrapped.append((item["ref"], "RX", item["rx_raw"], item["rx_code"]))
    plan = build_plan(selected, chips)
    out_path = args.out
    if args.chip and args.out == DEFAULT_OUT:
        safe = args.chip.replace(",", "_").replace(" ", "")
        out_path = os.path.join(SCRIPT_DIR, "arw_beam_{0}.txt".format(safe))
    with open(out_path, "w", encoding="ascii", newline="") as handle:
        handle.write("\r\n".join(entry["line"] for entry in plan) + "\r\n")
    args.out = out_path

    print_chips(selected, wrapped, missing_in_map, missing_in_phase)
    print("同一时间只打开当前芯片的全部通道，衰减依次为 0 dB、5 dB、10 dB")
    print("0x011 按板上固件，bit 为 1 时通道打开。四通道同时打开是 0x0F")
    print("命令 {0} 行，已写入 {1}".format(len(plan), args.out))
    if not args.port:
        print("本次没有打开串口。关掉 RYCOM 后执行：")
        chip_arg = " --chip {0}".format(args.chip) if args.chip else ""
        print('  D:\\python\\python.exe "{0}" --port COM6{1}'.format(
            os.path.abspath(__file__), chip_arg))
        return 0
    try:
        mismatches = send_plan(args.port, plan)
    except OSError as exc:
        raise SystemExit("{0}。先关掉 RYCOM，它正占用串口。".format(exc))
    if mismatches:
        print("回读不一致 {0} 项".format(len(mismatches)))
        for line, got, value in mismatches:
            print("  {0}  读到 {1}  期望 0x{2:02X}".format(line, got, value))
        return 1
    print("回读全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
