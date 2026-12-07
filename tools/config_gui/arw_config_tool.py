# -*- coding: utf-8 -*-
"""
ARW97521 相控阵 TR 芯片配置工具

功能：
1. 输入端口 / 频率(GHz) / θs / φs / TX-RX 模式
2. 把频率、θs、φs 写入"phase_weights.xlsx"的 C3/C4/C5，
   用 Excel COM 重算并读取 P/Q 列相位（相位完全取自表格计算结果，
   不在程序内复现公式；后续修改表格公式会自动生效）
3. 生成 199 行纯命令配置，保存到 pattern 文件夹，
   命名：TR芯片_TX_θs{θ}_φs{φ}_{freq}GHz_配置指令.txt
4. 点"启动测试"用 pyserial 逐行下发，等待 MCU-> 提示符，
   日志保存到 pattern 文件夹
"""
import io
import os
import re
import time
import threading
import queue

BASE = os.path.dirname(os.path.abspath(__file__))
XLSX = os.path.join(BASE, "phase_weights.xlsx")
PATTERN = os.path.join(BASE, "pattern")

# Beam register bases used by this board's serial shell.
# Confirm against your licensed datasheet before reuse.
PH_REG = {1: "0x001", 2: "0x002", 3: "0x003", 4: "0x004"}
DS_REG = {1: "0x005", 2: "0x006", 3: "0x007", 4: "0x008"}
RX_PH_REG = {1: "0x009", 2: "0x00A", 3: "0x00B", 4: "0x00C"}
RX_DS_REG = {1: "0x00D", 2: "0x00E", 3: "0x00F", 4: "0x010"}

# Optional vendor init pairs: load from init_table.json next to this script if present.
# Public tree ships without that file on purpose.


# ---------------------------------------------------------------------------
# 表格：写 C3/C4/C5 -> 重算 -> 读取相位与地址
# ---------------------------------------------------------------------------
def read_sheet_cached(path):
    """用 openpyxl 读取当前缓存值（公式结果）"""
    from openpyxl import load_workbook
    wb = load_workbook(path, data_only=True, read_only=True)
    try:
        ws = wb["Sheet1"]
        addr = {}
        for r in range(5, 22):
            ref, hv = ws["AK%d" % r].value, ws["AO%d" % r].value
            if ref and hv:
                addr[str(ref).strip()] = "0x%02X" % int(str(hv).strip(), 16)
        cells = {}
        for r in range(8, 72):
            cells[r] = {
                "ref": ws["B%d" % r].value,
                "C": ws["C%d" % r].value,
                "D": ws["D%d" % r].value,
                "E": ws["E%d" % r].value,
                "F": ws["F%d" % r].value,
                "P": ws["P%d" % r].value,
                "Q": ws["Q%d" % r].value,
            }
        return addr, cells
    finally:
        wb.close()


def write_and_recalc_excel(path, freq, theta, phi):
    """用 Excel COM 写入 C3/C4/C5 并重算；返回 (addr, cells) 或抛异常"""
    import win32com.client as win32
    excel = win32.Dispatch("Excel.Application")
    excel.Visible = False
    excel.DisplayAlerts = False
    book = None
    try:
        book = excel.Workbooks.Open(os.path.abspath(path))
        ws = book.Worksheets("Sheet1")
        ws.Range("C3").Value = float(freq)
        ws.Range("C4").Value = float(theta)
        ws.Range("C5").Value = float(phi)
        excel.CalculateFull()
        book.Save()
        book.Close()
        book = None
        return read_sheet_cached(path)
    finally:
        if book is not None:
            try:
                book.Close(SaveChanges=False)
            except Exception:
                pass
        excel.Quit()


def to_hex(v):
    if isinstance(v, (int, float)):
        return "0x%02X" % int(v)
    s = str(v).strip().lower()
    if s.startswith("0x"):
        return "0x%02X" % int(s, 16)
    raise ValueError("unexpected phase value %r" % v)


def build_commands(addr, cells, mode, freq):
    """根据地址表和相位缓存生成 199 行纯命令"""
    phase = {}
    for r, d in cells.items():
        m = re.match(r"^(U\d+)-(\d)$", str(d["ref"]).strip())
        if not m:
            raise ValueError("B%d=%r" % (r, d["ref"]))
        col = "P" if mode == "TX" else "Q"
        phase[(m.group(1), int(m.group(2)))] = to_hex(d[col])
    assert len(phase) == 64, len(phase)
    assert addr.get("U19") == "0x10", addr

    phreg = PH_REG if mode == "TX" else RX_PH_REG
    dsreg = DS_REG if mode == "TX" else RX_DS_REG
    lines = []

    def emit(s):
        lines.append(s)

    emit("arw wr %s 0x000 0x80" % addr["U19"])
    emit("arw latch both")
    emit("arw tr %s" % mode.lower())
    emit("arw wr %s 0x011 0x0E" % addr["U19"])
    emit("arw wr %s %s 0x00" % (addr["U19"], phreg[1]))
    emit("arw wr %s %s 0x0A" % (addr["U19"], dsreg[1]))

    face = sorted((k for k in addr if k != "U19"), key=lambda k: int(addr[k], 16))
    for ref in face:
        a = addr[ref]
        emit("arw wr %s 0x000 0x80" % a)
        emit("arw latch both")
        emit("arw tr %s" % mode.lower())
        emit("arw wr %s 0x011 0x00" % a)
        for ch in (1, 2, 3, 4):
            emit("arw wr %s %s %s" % (a, phreg[ch], phase[(ref, ch)]))
        for ch in (1, 2, 3, 4):
            emit("arw wr %s %s 0x00" % (a, dsreg[ch]))
    emit("arw latch %s" % mode.lower())
    return lines


def fmt_num(v):
    """文件名用的数字：去掉末尾 .0"""
    return "%g" % float(v)


def make_filename(mode, theta, phi, freq):
    # 例：TR芯片_TX_θs0φs0_14p5GHz_配置指令.txt
    return "TR芯片_%s_θs%sφs%s_%sGHz_配置指令.txt" % (
        mode, fmt_num(theta), fmt_num(phi), fmt_num(freq))


# ---------------------------------------------------------------------------
# 串口下发（复用 send_arw_config.py 的逻辑）
# ---------------------------------------------------------------------------
def serial_send(port, commands, log_path, msgq, stop_evt):
    import serial
    ok = timeout = 0
    ihandle = io.open(log_path, "w", encoding="utf-8")
    ser = None
    try:
        ser = serial.Serial(port=port, baudrate=115200, bytesize=serial.EIGHTBITS,
                            parity=serial.PARITY_NONE, stopbits=serial.STOPBITS_ONE,
                            timeout=0.2)
        time.sleep(0.2)
        ser.reset_input_buffer()
        msgq.put(("log", "串口 %s 已打开，115200/8N1，共 %d 条命令" % (port, len(commands))))
        for i, cmd in enumerate(commands, 1):
            if stop_evt.is_set():
                msgq.put(("log", "用户中止"))
                break
            ser.write((cmd + "\r\n").encode("ascii"))
            ser.flush()
            buf = ""
            deadline = time.monotonic() + 2.0
            while time.monotonic() < deadline and not stop_evt.is_set():
                n = ser.in_waiting
                data = ser.read(n if n > 0 else 1)
                if data:
                    buf += data.decode("utf-8", errors="replace")
                    if "MCU->" in buf:
                        break
            state = "OK" if "MCU->" in buf else "TIMEOUT"
            if state == "OK":
                ok += 1
            else:
                timeout += 1
            reply = " | ".join(x.strip() for x in buf.splitlines() if x.strip())
            line = "%3d/%d [%s] %s  <= %s" % (i, len(commands), state, cmd, reply)
            ihandle.write(line + "\n")
            ihandle.flush()
            msgq.put(("log", line))
        ihandle.write("Summary: total=%d ok=%d timeout=%d\n" % (len(commands), ok, timeout))
    except Exception as e:
        msgq.put(("log", "串口错误：%s" % e))
        ihandle.write("ERROR: %s\n" % e)
    finally:
        if ser is not None:
            ser.close()
        ihandle.close()
        msgq.put(("done", "下发结束：OK=%d TIMEOUT=%d，日志：%s" % (ok, timeout, log_path)))


# ---------------------------------------------------------------------------
# GUI
# ---------------------------------------------------------------------------
class App:
    def __init__(self, root):
        self.root = root
        self.root.title("ARW97521 相控阵 TR 芯片配置工具")
        self.root.geometry("760x600")
        self.msgq = queue.Queue()
        self.stop_evt = threading.Event()
        self.worker = None
        self.current_file = None
        self.current_commands = None

        import tkinter as tk
        from tkinter import ttk

        frm = ttk.Frame(root, padding=10)
        frm.pack(fill="both", expand=True)

        # 端口
        row = ttk.Frame(frm)
        row.pack(fill="x", pady=3)
        ttk.Label(row, text="串口：", width=10).pack(side="left")
        self.port_var = tk.StringVar()
        ports = self._list_ports()
        self.port_combo = ttk.Combobox(row, textvariable=self.port_var, values=ports,
                                       width=18, state="normal")
        self.port_combo.pack(side="left")
        if ports:
            self.port_var.set(ports[0])
        ttk.Button(row, text="刷新", command=self._refresh_ports, width=6).pack(side="left", padx=6)
        ttk.Label(row, text="(115200, 8N1)").pack(side="left", padx=6)

        # 参数
        row = ttk.Frame(frm)
        row.pack(fill="x", pady=3)
        ttk.Label(row, text="频率(GHz)：", width=10).pack(side="left")
        self.freq_var = tk.StringVar(value="14.5")
        ttk.Entry(row, textvariable=self.freq_var, width=10).pack(side="left")
        ttk.Label(row, text="θs(°)：", width=8).pack(side="left", padx=(10, 0))
        self.theta_var = tk.StringVar(value="0")
        ttk.Entry(row, textvariable=self.theta_var, width=8).pack(side="left")
        ttk.Label(row, text="φs(°)：", width=8).pack(side="left", padx=(10, 0))
        self.phi_var = tk.StringVar(value="0")
        ttk.Entry(row, textvariable=self.phi_var, width=8).pack(side="left")

        # 模式
        row = ttk.Frame(frm)
        row.pack(fill="x", pady=3)
        ttk.Label(row, text="模式：", width=10).pack(side="left")
        self.mode_var = tk.StringVar(value="TX")
        ttk.Radiobutton(row, text="TX 发射", variable=self.mode_var, value="TX").pack(side="left")
        ttk.Radiobutton(row, text="RX 接收", variable=self.mode_var, value="RX").pack(side="left", padx=12)

        # 按钮
        row = ttk.Frame(frm)
        row.pack(fill="x", pady=8)
        self.gen_btn = ttk.Button(row, text="1. 生成配置文件", command=self.on_generate, width=18)
        self.gen_btn.pack(side="left")
        self.send_btn = ttk.Button(row, text="2. 启动测试（下发）", command=self.on_send, width=20)
        self.send_btn.pack(side="left", padx=10)
        ttk.Button(row, text="停止", command=self.on_stop, width=8).pack(side="left")

        # 状态
        self.status_var = tk.StringVar(value="就绪")
        ttk.Label(frm, textvariable=self.status_var, foreground="#0066cc").pack(fill="x", pady=2)

        # 日志
        import tkinter.scrolledtext as st
        self.log = st.ScrolledText(frm, height=22, wrap="none")
        self.log.pack(fill="both", expand=True, pady=4)
        self.log.insert("end", "欢迎使用。步骤：填参数 → 生成配置文件 → 启动测试。\n")
        self.log.configure(state="disabled")

        self.root.after(100, self._poll_queue)

    def _list_ports(self):
        found = []
        try:
            import serial.tools.list_ports as lp
            found = [p.device for p in lp.comports()]
        except Exception:
            pass
        # 始终提供 COM1~COM8 兜底，方便板子未识别时手动选择
        fallback = ["COM%d" % i for i in range(1, 9)]
        return found + [p for p in fallback if p not in found]

    def _refresh_ports(self):
        ports = self._list_ports()
        self.port_combo["values"] = ports
        if ports:
            self.port_var.set(ports[0])
        self._log("已刷新端口：" + (", ".join(ports) if ports else "未发现串口"))

    def _log(self, text):
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _poll_queue(self):
        try:
            while True:
                kind, text = self.msgq.get_nowait()
                if kind == "log":
                    self._log(text)
                else:
                    self._log(text)
                    self.status_var.set(text)
                    self.send_btn.configure(state="normal")
                    self.stop_evt.clear()
        except queue.Empty:
            pass
        self.root.after(100, self._poll_queue)

    def on_generate(self):
        try:
            freq = float(self.freq_var.get())
            theta = float(self.theta_var.get())
            phi = float(self.phi_var.get())
        except ValueError:
            self._log("错误：频率/θs/φs 必须是数字")
            return
        mode = self.mode_var.get()
        if not os.path.isdir(PATTERN):
            os.makedirs(PATTERN)

        self.status_var.set("正在写入表格并用 Excel 重算…")
        self.root.update_idletasks()
        try:
            addr, cells = write_and_recalc_excel(XLSX, freq, theta, phi)
            self._log("已写入表格 C3=%.4g C4=%.4g C5=%.4g，Excel 重算完成" % (freq, theta, phi))
        except Exception as e:
            self._log("错误：Excel 重算失败（%s）。配置未生成，请确认已安装 Excel 且表格未被占用。" % e)
            self.status_var.set("生成失败：Excel 重算失败")
            return

        commands = build_commands(addr, cells, mode, freq)
        fname = make_filename(mode, theta, phi, freq)
        fpath = os.path.join(PATTERN, fname)
        with io.open(fpath, "w", encoding="ascii", newline="\n") as f:
            f.write("\n".join(commands) + "\n")

        self.current_file = fpath
        self.current_commands = commands
        self._log("配置已生成：%s" % fpath)
        self._log("命令数：%d，相位来源：Excel 表格计算结果，校验：tr %s ×%d / latch %s ×1" %
                  (len(commands), mode.lower(),
                   sum(1 for c in commands if c == "arw tr %s" % mode.lower()),
                   mode.lower()))
        self.status_var.set("配置已生成")

    def on_send(self):
        if not self.current_commands:
            self._log("错误：请先生成配置文件")
            return
        port = self.port_var.get().strip()
        if not port:
            self._log("错误：请先选择串口")
            return
        log_path = self.current_file + ".send.log"
        self.send_btn.configure(state="disabled")
        self.stop_evt.clear()
        self.worker = threading.Thread(
            target=serial_send,
            args=(port, self.current_commands, log_path, self.msgq, self.stop_evt),
            daemon=True)
        self.worker.start()
        self.status_var.set("正在下发 %s …" % port)

    def on_stop(self):
        self.stop_evt.set()
        self._log("已请求停止")


def main():
    import tkinter as tk
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
