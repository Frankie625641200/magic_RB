"""magic_RB 手势数据录制工具（M1 / M3 算法开发用）

用法：
    python record_gestures.py COM5 Z 20          # 在 COM5 上录 "Z" 手势 20 次
    python record_gestures.py COM5 circle_cw 20  # 顺时针圈
    python record_gestures.py --list             # 列出串口

每次按住魔法棒采集键比划、松开，固件会把这一次的 IMU 数据（100 Hz，6 轴）通过 USB 串口发出，
本工具保存到 data/<手势名>/<日期时间>_<序号>.csv，列：t_ms,ax,ay,az（g）,gx,gy,gz（°/s）。
不合格的采集（太短、太长、没静止、丢帧等）只提示、不保存。
"""
import os, sys, time, datetime
import serial, serial.tools.list_ports

def main():
    if len(sys.argv) >= 2 and sys.argv[1] == '--list':
        for p in serial.tools.list_ports.comports(): print(p.device, p.description)
        return
    if len(sys.argv) < 3:
        print(__doc__); return
    port, label = sys.argv[1], sys.argv[2]
    total = int(sys.argv[3]) if len(sys.argv) > 3 else 20
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', label)
    os.makedirs(out_dir, exist_ok=True)

    ser = serial.Serial(port, 115200, timeout=0.2)
    time.sleep(0.5)
    for cmd in ('mode learn', f'label {label}', 'dump on'):     # 学习模式会检查起手静止
        ser.write((cmd + '\n').encode()); time.sleep(0.1)
    print(f'录制 "{label}" {total} 次，保存到 {out_dir}')
    print('每次：按住采集键 → 先静止约 0.2 s → 比划 → 松开（0.3–2 s）。Ctrl+C 结束。\n')

    saved, buf, in_cap, last_ev = 0, [], False, ''
    try:
        while saved < total:
            line = ser.readline().decode('utf-8', 'replace').strip()
            if not line: continue
            if line.startswith('{"ev":"capture"'):
                last_ev = line
                if '"valid":0' in line:
                    reason = line.split('"reason":"')[1].split('"')[0]
                    print(f'  ✗ 不合格：{reason}，请重来')
            elif line.startswith('# CAP'):
                in_cap, buf = True, []
            elif line.startswith('# END') and in_cap:
                in_cap = False
                if '"valid":1' in last_ev and buf:
                    saved += 1
                    fn = os.path.join(out_dir, f'{datetime.datetime.now():%Y%m%d_%H%M%S}_{saved:03d}.csv')
                    with open(fn, 'w', encoding='utf-8') as f:
                        f.write('t_ms,ax,ay,az,gx,gy,gz\n'); f.write('\n'.join(buf) + '\n')
                    print(f'  ✓ 第 {saved}/{total} 次已保存（{len(buf)} 个采样）')
            elif in_cap:
                buf.append(line)
            elif line.startswith('[imu]') or line.startswith('[app]'):
                print('  ' + line)
    except KeyboardInterrupt:
        pass
    finally:
        ser.write(b'dump off\nmode execute\n'); ser.close()
    print(f'\n完成：保存 {saved} 次')

if __name__ == '__main__':
    main()
