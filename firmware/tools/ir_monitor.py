#!/usr/bin/env python3
"""魔法棒红外调试窗口（调试工具，不随产品发布）

功能：
  - 监听 N 秒（默认 20 s）红外接收：固件 `ir mon <秒>`，直接读接收头输出（前端板 v0.3 对换后为 IO16）的原始电平，
    每秒报告空闲电平和边沿数，收到一帧就打印脉宽；不经过 RMT 解码，接收链路通不通一眼可见。
  - 发射闪灯：固件 `ir blink`，发射管 38 kHz 闪约 2.4 s，用手机前置摄像头看棒头。
  - 原始串口日志全部显示，也可以手动输入任意串口命令（info / stat / ir learn …）。

判读：
  空闲电平 = 1 → 接收头已上电、输出正常（TSOP 空闲为高）
  空闲电平 = 0 → 接收头没电 / 输出被拉低 / 线束错位
  按遥控器时边沿数 > 0、出现 frame → 接收链路正常

依赖：pip install pyserial    运行：python ir_monitor.py [COM5]
注意：打开串口会让板子复位，约 2.5 s 后才接受命令（窗口里会自动等待）。
"""
import queue
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk, scrolledtext

import serial
import serial.tools.list_ports

BAUD = 115200


class App:
    def __init__(self, root, port):
        self.root = root
        self.ser = None
        self.q = queue.Queue()
        self.mon_end = 0.0
        self.ready_at = 0.0
        root.title('魔法棒 红外调试')
        root.geometry('820x620')

        top = ttk.Frame(root, padding=8)
        top.pack(fill='x')
        ttk.Label(top, text='串口').pack(side='left')
        ports = [p.device for p in serial.tools.list_ports.comports()]
        self.port = ttk.Combobox(top, values=ports, width=10)
        self.port.set(port or ('COM5' if 'COM5' in ports else (ports[0] if ports else '')))
        self.port.pack(side='left', padx=4)
        self.btn_conn = ttk.Button(top, text='连接', command=self.toggle)
        self.btn_conn.pack(side='left', padx=4)
        self.conn_lbl = ttk.Label(top, text='未连接', foreground='gray')
        self.conn_lbl.pack(side='left', padx=8)

        # 接收
        rx = ttk.LabelFrame(root, text='红外接收（监听）', padding=8)
        rx.pack(fill='x', padx=8, pady=4)
        ttk.Label(rx, text='监听秒数').grid(row=0, column=0, sticky='w')
        self.secs = tk.IntVar(value=20)
        ttk.Spinbox(rx, from_=1, to=120, textvariable=self.secs, width=5).grid(row=0, column=1, sticky='w', padx=4)
        self.btn_mon = ttk.Button(rx, text='开始监听', command=self.start_mon)
        self.btn_mon.grid(row=0, column=2, padx=4)
        ttk.Button(rx, text='停止', command=lambda: self.send('ir monstop')).grid(row=0, column=3, padx=4)
        self.count_lbl = tk.Label(rx, text='—', font=('Microsoft YaHei', 22, 'bold'), width=12)
        self.count_lbl.grid(row=0, column=4, rowspan=2, padx=12)
        self.prog = ttk.Progressbar(rx, length=300, maximum=1000)
        self.prog.grid(row=1, column=0, columnspan=4, sticky='we', pady=6)

        self.idle_lbl = tk.Label(rx, text='空闲电平：—', font=('Microsoft YaHei', 12), anchor='w')
        self.idle_lbl.grid(row=2, column=0, columnspan=3, sticky='w')
        self.edge_lbl = tk.Label(rx, text='边沿：0    帧：0', font=('Microsoft YaHei', 12), anchor='w')
        self.edge_lbl.grid(row=2, column=3, columnspan=2, sticky='w')
        self.total_edges = 0
        self.frames = 0

        # 发射
        tx = ttk.LabelFrame(root, text='红外发射', padding=8)
        tx.pack(fill='x', padx=8, pady=4)
        ttk.Label(tx, text='次数').pack(side='left')
        self.blinks = tk.IntVar(value=3)
        ttk.Spinbox(tx, from_=1, to=20, textvariable=self.blinks, width=4).pack(side='left', padx=4)
        ttk.Button(tx, text='发射闪灯（ir blink）', command=self.blink).pack(side='left', padx=4)
        ttk.Label(tx, text='每次约 2.4 s，用手机前置摄像头对准棒头看紫/白光', foreground='gray').pack(side='left', padx=8)

        # 手动命令
        cmd = ttk.Frame(root, padding=(8, 0))
        cmd.pack(fill='x')
        ttk.Label(cmd, text='命令').pack(side='left')
        self.cmd = ttk.Entry(cmd)
        self.cmd.pack(side='left', fill='x', expand=True, padx=4)
        self.cmd.bind('<Return>', lambda e: self.send_manual())
        ttk.Button(cmd, text='发送', command=self.send_manual).pack(side='left')
        for c in ('info', 'stat', 'ir learn'):
            ttk.Button(cmd, text=c, command=lambda c=c: self.send(c)).pack(side='left', padx=2)

        self.log = scrolledtext.ScrolledText(root, height=18, font=('Consolas', 10))
        self.log.pack(fill='both', expand=True, padx=8, pady=8)
        self.log.tag_config('mon', foreground='#0E7C7B')
        self.log.tag_config('frame', foreground='white', background='#0E7C7B')
        self.log.tag_config('err', foreground='red')
        self.log.tag_config('me', foreground='gray')

        root.protocol('WM_DELETE_WINDOW', self.close)
        root.after(50, self.pump)
        if self.port.get():
            root.after(200, self.toggle)

    # ---------- 串口 ----------
    def toggle(self):
        if self.ser:
            self.ser.close()
            self.ser = None
            self.conn_lbl.config(text='未连接', foreground='gray')
            self.btn_conn.config(text='连接')
            return
        try:
            self.ser = serial.Serial(self.port.get(), BAUD, timeout=0.1)
        except Exception as e:
            self.write(f'打开串口失败：{e}\n', 'err')
            return
        self.ready_at = time.time() + 2.5
        self.conn_lbl.config(text='已连接（板子复位中，2.5 s 后可用）', foreground='orange')
        self.btn_conn.config(text='断开')
        threading.Thread(target=self.reader, args=(self.ser,), daemon=True).start()

    def reader(self, s):
        buf = b''
        while self.ser is s:
            try:
                d = s.read(4096)
            except Exception as e:
                self.q.put(('err', f'串口读取错误：{e}\n'))
                break
            if d:
                buf += d
                while b'\n' in buf:
                    line, buf = buf.split(b'\n', 1)
                    self.q.put(('line', line.decode('utf-8', 'replace').rstrip('\r') + '\n'))

    def send(self, text):
        if not self.ser:
            self.write('未连接串口\n', 'err')
            return False
        wait = self.ready_at - time.time()
        if wait > 0:
            self.root.after(int(wait * 1000) + 50, lambda: self.send(text))
            return True
        self.ser.write((text + '\n').encode())
        self.write(f'> {text}\n', 'me')
        return True

    def send_manual(self):
        t = self.cmd.get().strip()
        if t:
            self.send(t)
            self.cmd.delete(0, 'end')

    # ---------- 动作 ----------
    def start_mon(self):
        n = max(1, min(120, int(self.secs.get())))
        self.total_edges = 0
        self.frames = 0
        self.edge_lbl.config(text='边沿：0    帧：0')
        self.idle_lbl.config(text='空闲电平：—', fg='black')
        self.pending_secs = n
        self.wiring_ok = False
        self.send(f'ir mon {n}')

    def blink(self):
        for i in range(max(1, int(self.blinks.get()))):
            self.root.after(i * 3200, lambda: self.send('ir blink'))

    # ---------- 界面刷新 ----------
    def write(self, text, tag=None):
        self.log.insert('end', time.strftime('%H:%M:%S ') + text, tag)
        self.log.see('end')

    def set_idle(self, lvl):
        if lvl == '1':
            self.idle_lbl.config(text='空闲电平：1（接收头上电，正常）', fg='green')
        else:
            self.idle_lbl.config(text='空闲电平：0（异常：没电 / 被拉低 / 线束错位）', fg='red')

    def handle(self, line):
        tag = None
        if line.startswith('[irmon]'):
            tag = 'mon'
            parts = dict(p.split('=', 1) for p in line.split() if '=' in p)
            if 'wiring check' in line and 'pullup' not in line:
                self.wiring_ok = '-> OK' in line
            if ' start ' in line:
                self.mon_end = time.time() + getattr(self, 'pending_secs', 20)
                self.mon_total = getattr(self, 'pending_secs', 20)
                if 'idle_level' in parts:
                    self.set_idle(parts['idle_level'][:1])
            elif ' frame ' in line:
                tag = 'frame'
                self.frames += 1
            elif ' end ' in line:
                self.mon_end = 0
                if 'idle_level' in parts:
                    self.set_idle(parts['idle_level'][:1])
                if not getattr(self, 'wiring_ok', False):
                    self.count_lbl.config(text='接线异常', fg='red')   # 悬空脚的噪声不算收到
                else:
                    ok = self.frames > 0 or self.total_edges > 0
                    self.count_lbl.config(text='收到信号' if ok else '没收到', fg='green' if ok else 'red')
            if 'level' in parts and ' t=' in line:
                self.set_idle(parts['level'])
            if 'edges' in parts and ' t=' in line:
                self.total_edges += int(parts['edges'])
            self.edge_lbl.config(text=f'边沿：{self.total_edges}    帧：{self.frames}')
        elif line.startswith('E (') or 'error' in line.lower() or '失败' in line:
            tag = 'err'
        self.write(line, tag)

    def pump(self):
        try:
            while True:
                kind, text = self.q.get_nowait()
                self.handle(text) if kind == 'line' else self.write(text, 'err')
        except queue.Empty:
            pass
        if self.ser and self.ready_at and time.time() >= self.ready_at:
            self.conn_lbl.config(text=f'已连接 {self.ser.port}', foreground='green')
            self.ready_at = 0
        if self.mon_end:
            left = self.mon_end - time.time()
            if left > 0:
                self.count_lbl.config(text=f'按遥控器 {left:4.1f}s', fg='#0E7C7B')
                self.prog['value'] = 1000 * (1 - left / max(1, self.mon_total))
            else:
                self.prog['value'] = 1000
        self.root.after(50, self.pump)

    def close(self):
        if self.ser:
            try:
                self.ser.write(b'ir monstop\n')
            except Exception:
                pass
            s, self.ser = self.ser, None
            s.close()
        self.root.destroy()


if __name__ == '__main__':
    root = tk.Tk()
    App(root, sys.argv[1] if len(sys.argv) > 1 else None)
    root.mainloop()
