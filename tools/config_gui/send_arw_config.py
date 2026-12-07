# -*- coding: utf-8 -*-
"""Send ARW97521 serial configuration line by line, waiting for the MCU prompt.

Usage:
    pip install pyserial
    python send_arw_config.py --port COM3

The command file must contain one command per line, no comments.
A ready-to-use file is: TR芯片TX配置_仅U19_U11开通道1_纯命令.txt
"""

import argparse
import io
import os
import sys
import time

DEFAULT_FILE = "TR芯片TX配置_仅U19_U11开通道1_纯命令.txt"


def parse_args():
    ap = argparse.ArgumentParser(description="Send ARW97521 config over UART")
    ap.add_argument("--port", required=True, help="Serial port, e.g. COM3 or /dev/ttyUSB0")
    ap.add_argument("--file", default=DEFAULT_FILE, help="Plain command list (one command per line)")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--prompt", default="MCU->", help="Prompt emitted by the MCU after each line")
    ap.add_argument("--timeout", type=float, default=2.0, help="Seconds to wait for prompt per line")
    ap.add_argument("--line-delay", type=float, default=0.02, help="Extra delay after prompt (seconds)")
    ap.add_argument("--newline", default="\\r\\n", choices=["\\r\\n", "\\n", "\\r"],
                    help="Line ending appended to each command")
    ap.add_argument("--dry-run", action="store_true", help="Only print commands, do not open the port")
    ap.add_argument("--log", default="", help="Log file path (default: <command file>.send.log)")
    return ap.parse_args()


def main():
    args = parse_args()
    path = args.file
    if not os.path.isfile(path):
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), args.file)
    if not os.path.isfile(path):
        sys.exit("Command file not found: " + args.file)

    with io.open(path, "r", encoding="utf-8-sig") as f:
        commands = [line.strip() for line in f if line.strip()]
    if not commands:
        sys.exit("Command file is empty")

    newline = {"\\r\\n": "\r\n", "\\n": "\n", "\\r": "\r"}[args.newline]
    log_path = args.log or (path + ".send.log")

    if args.dry_run:
        for i, cmd in enumerate(commands, 1):
            print("%3d/%d %s" % (i, len(commands), cmd))
        print("Dry run: %d commands, no serial port opened." % len(commands))
        return

    try:
        import serial
    except ImportError:
        sys.exit("pyserial not installed. Run: pip install pyserial")

    log = io.open(log_path, "w", encoding="utf-8")
    ok = 0
    timeout = 0
    ser = serial.Serial(
        port=args.port,
        baudrate=args.baud,
        bytesize=serial.EIGHTBITS,
        parity=serial.PARITY_NONE,
        stopbits=serial.STOPBITS_ONE,
        timeout=0.2,
    )
    time.sleep(0.2)
    ser.reset_input_buffer()

    try:
        for i, cmd in enumerate(commands, 1):
            ser.write((cmd + newline).encode("ascii"))
            ser.flush()

            buf = ""
            deadline = time.monotonic() + args.timeout
            while time.monotonic() < deadline:
                n = ser.in_waiting
                data = ser.read(n if n > 0 else 1)
                if data:
                    buf += data.decode("utf-8", errors="replace")
                    if args.prompt in buf:
                        break
            else:
                timeout += 1

            if args.line_delay > 0:
                time.sleep(args.line_delay)

            if args.prompt in buf:
                ok += 1
                state = "OK"
            else:
                state = "TIMEOUT"

            reply = " | ".join(x.strip() for x in buf.splitlines() if x.strip())
            line = "%3d/%d [%s] %s  <= %s" % (i, len(commands), state, cmd, reply)
            print(line)
            log.write(line + "\n")
            log.flush()
    except KeyboardInterrupt:
        print("\nInterrupted by user.")
    finally:
        ser.close()
        log.write("Summary: total=%d ok=%d timeout=%d\n" % (len(commands), ok, timeout))
        log.close()

    print("Done: total=%d ok=%d timeout=%d" % (len(commands), ok, timeout))
    print("Log: " + log_path)
    if timeout:
        sys.exit("Warning: %d lines did not return the prompt; check the log." % timeout)


if __name__ == "__main__":
    main()
