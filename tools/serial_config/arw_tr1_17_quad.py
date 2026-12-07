# -*- coding: utf-8 -*-
"""TR1..TR17：四个收发通道，衰减 0/5/10 dB，相位按芯片固定。

TR1 = 0°，TR2 = 90°，TR3 = 180°，TR4 = 270°，TR5 再从 0° 开始。
同一颗芯片的 TX1..TX4、RX1..RX4 用同一个角度。
每行命令间隔 5 秒。先关掉 RYCOM，再加 --port 发送。

  D:\\python\\python.exe arw_tr1_17_quad.py
  D:\\python\\python.exe arw_tr1_17_quad.py --port COM6
"""

from __future__ import print_function

import argparse
import os
import sys

import arw_rycom_sweep as base

QUAD_DEGREES = (0, 90, 180, 270)
ATTENS = (0.0, 5.0, 10.0)
CHANNELS = (1, 2, 3, 4)
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_OUT = os.path.join(SCRIPT_DIR, "arw_tr1_17_quad.txt")


def chip_degree(name):
    number = int(name[2:])
    return QUAD_DEGREES[(number - 1) % 4]


def side_commands(ca, side, degree):
    lines = ["arw tr {0}".format(side)]
    degree_text = base.fmt_num(degree)
    for channel in CHANNELS:
        mask = 1 << (channel - 1)
        lines.append(base.wr(ca, 0x011, mask))
        lines.append("arw phase 0x{0:02X} {1} {2} {3}".format(
            ca, channel, side, degree_text))
        for db in ATTENS:
            lines.append("arw dsa 0x{0:02X} {1} {2} {3}".format(
                ca, channel, side, base.fmt_num(db)))
            lines.append("arw latch {0}".format(side))
        lines.append(base.wr(ca, 0x011, 0x00))
        lines.append("arw latch {0}".format(side))
    return lines


def build_commands(selected, everyone):
    lines = []
    for chip in everyone:
        lines.append(base.wr(chip["ca"], 0x011, 0x00))
    for chip in selected:
        degree = chip_degree(chip["names"][0])
        chip["degree"] = degree
        lines.extend(side_commands(chip["ca"], "tx", degree))
        lines.extend(side_commands(chip["ca"], "rx", degree))
    return lines


def main():
    parser = argparse.ArgumentParser(
        description="TR1..TR17 按 0/90/180/270 度配置全部收发通道")
    parser.add_argument("--xlsx", default=base.DEFAULT_XLSX)
    parser.add_argument("--out", default=DEFAULT_OUT)
    parser.add_argument("--interval", type=float, default=5.0)
    parser.add_argument("--port", help="例如 COM6。不写则只生成 txt")
    args = parser.parse_args()

    rows = base.load_address_rows(args.xlsx)
    everyone, _missing = base.select_chips(rows, base.parse_chip_filter("TR1-TR19"))
    selected, missing = base.select_chips(rows, base.parse_chip_filter("TR1-TR17"))
    if missing or len(selected) != 17:
        raise SystemExit("地址表里 TR1..TR17 不完整: " + ", ".join(missing))
    lines = build_commands(selected, everyone)

    with open(args.out, "w", encoding="ascii", newline="") as handle:
        handle.write("\r\n".join(lines) + "\r\n")

    print("相位：TR1=0°，之后每颗加 90°，四颗一循环")
    for chip in selected:
        print("  {0:<6} {1:>3}°   ADD {2}  命令 CA 0x{3:02X}".format(
            chip["label"], chip["degree"], chip["bits"], chip["ca"]))
    minutes = len(lines) * args.interval / 60.0
    print("指令 {0} 行，已写入 {1}".format(len(lines), args.out))
    print("每行间隔 {0:g} 秒，全部发完约 {1:.0f} 分钟".format(args.interval, minutes))
    print("TX1..TX4、RX1..RX4 都写该芯片的角度，衰减依次为 0 dB、5 dB、10 dB")
    if not args.port:
        print("本次没有打开串口。关掉 RYCOM 后执行：")
        print('  D:\\python\\python.exe "{0}" --port COM6'.format(
            os.path.abspath(__file__)))
        return 0
    base.send_lines(args.port, lines, args.interval)
    return 0


if __name__ == "__main__":
    sys.exit(main())
