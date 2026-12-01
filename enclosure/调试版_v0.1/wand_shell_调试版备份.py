# magic_RB 魔法棒外壳 v0.1 —— FreeCAD 参数化建模脚本
# 坐标：握柄内腔前端 X=0，向尾部为正；Y 为宽度方向（握柄中心 Y=0）；Z 向上（分模面 Z=0）。单位 mm。
# 与 MW-ME-001 v0.3 一致：主板 X 15–77、IMU 82–113、电池 121–181、尾板 189–207，内腔 212×28×20，壁厚 2。
import FreeCAD as App, Part, os
V = App.Vector
OUT = 'E:/magic_RB/02_设计/03_结构设计/01_魔法棒外壳/'
STEPS = 'E:/magic_RB/02_设计/02_硬件设计/03_原理图与PCB输出/'

# ---------------- 参数 ----------------
L_IN, W_IN, H_IN, T = 212.0, 28.0, 20.0, 2.0      # 内腔与壁厚
R_SEC = 8.0                                       # 外截面圆角
PCB_Z = -5.0                                      # 主板/尾板底面高度（板厚 1.6）
MAIN_X0, TAIL_X0 = 15.0, 189.0                    # 主板、尾板局部原点 X；局部 y → Y = y - 13
LAP_H, LAP_CLR = 1.5, 0.15                        # 上下壳止口高度与间隙
STICK_OD, STICK_ID = 12.0, 8.0
SOCK_OD, SOCK_X0 = 18.0, -22.0                    # 握柄前端棒身插座（插入 20）
HEAD_D, HEAD_X0, HEAD_X1 = 27.0, -204.0, -180.0   # 棒头
STICK_X0, STICK_X1 = -186.0, -2.0                 # 棒身管（两端各插入 6 / 20）
FB_X = -193.4                                     # 前端板背面 X（板面朝 -X）

def main_xy(x, y): return MAIN_X0 + x, y - 13.0
def tail_xy(x, y): return TAIL_X0 + x, y - 13.0

def rbox(x0, y0, z0, lx, ly, lz, r_sec, r_end):
    b = Part.makeBox(lx, ly, lz, V(x0, y0, z0))
    b = b.makeFillet(r_sec, [e for e in b.Edges if abs(e.Vertexes[0].Point.x - e.Vertexes[1].Point.x) > 1e-6])
    ends = [e for e in b.Edges if all(abs(v.Point.x - x0) < 1e-6 for v in e.Vertexes) or all(abs(v.Point.x - (x0 + lx)) < 1e-6 for v in e.Vertexes)]
    return b.makeFillet(r_end, ends) if r_end > 0 else b

def cyl_x(d, x0, x1, y=0, z=0): return Part.makeCylinder(d / 2, x1 - x0, V(x0, y, z), V(1, 0, 0))
def cyl_z(d, z0, z1, x, y): return Part.makeCylinder(d / 2, z1 - z0, V(x, y, z0), V(0, 0, 1))
def cyl_y(d, y0, y1, x, z): return Part.makeCylinder(d / 2, y1 - y0, V(x, y0, z), V(0, 1, 0))
def box(x0, x1, y0, y1, z0, z1): return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))
def fuse(shapes):
    s = shapes[0]
    for o in shapes[1:]: s = s.fuse(o)
    return s.removeSplitter()

# ---------------- 握柄壳体 ----------------
outer = rbox(-T, -W_IN / 2 - T, -H_IN / 2 - T, L_IN + 2 * T, W_IN + 2 * T, H_IN + 2 * T, R_SEC, 3.0)
cavity = rbox(0, -W_IN / 2, -H_IN / 2, L_IN, W_IN, H_IN, R_SEC - T, 1.0)
shell = outer.fuse(cyl_x(SOCK_OD, SOCK_X0, -1.0)).cut(cavity)
shell = shell.cut(cyl_x(STICK_OD + 0.2, SOCK_X0 - 1, -T)).cut(cyl_x(8.0, -T - 1, 0.5))       # 插座孔 + 线束孔
shell = shell.fuse(cyl_x(STICK_OD + 0.4, -13.0, -11.8).cut(cyl_x(10.4, -14, -11)))            # 卡环（对应棒身环槽）
shell = shell.fuse(box(SOCK_X0, -14.0, -0.75, 0.75, -(STICK_OD + 0.2) / 2 - 0.5, -(STICK_OD + 0.2) / 2 + 0.8))  # 防转键

ZF, ZR = -H_IN / 2, H_IN / 2          # 内底 / 内顶
inner_feats_bot, inner_feats_top, cuts = [], [], []
# 主板支撑柱（底壳）与压板柱（上盖），位置避开两面器件与插针（沿用 EDA 调试外壳核对过的点）
MAIN_POSTS = [(1.6, 1.6), (1.6, 24.4), (61.2, 6.85), (27.5, 17), (47, 24.5), (36, 18)]   # (61.2,6.85) 夹在 J4 与 SW3 之间，柱径缩到 2.4
TAIL_POSTS = [(1.5, 1.5), (16.5, 1.5), (1.5, 24.5), (16.5, 24.5)]
for fn, pts in ((main_xy, MAIN_POSTS), (tail_xy, TAIL_POSTS)):
    for x, y in pts:
        X, Y = fn(x, y)
        d = 2.4 if (x, y) == (61.2, 6.85) else 3.5
        inner_feats_bot.append(cyl_z(d, ZF - 0.5, PCB_Z, X, Y))
        inner_feats_top.append(cyl_z(d, PCB_Z + 1.6 + 0.1, ZR + 0.5, X, Y))
# 上下壳连接螺丝柱 M2 自攻（前端天线区不放金属螺丝）
SCREWS = [(79.5, 10, 4.5), (79.5, -10, 4.5), (117, 12.5, 4.5), (117, -12.5, 4.5),
          (186.5, 12.5, 4.5), (186.5, -12.5, 4.5), (209.5, 10, 4.5), (209.5, -10, 4.5)]
for X, Y, d in SCREWS:
    inner_feats_bot.append(cyl_z(d, ZF - 0.5, 0, X, Y))
    inner_feats_top.append(cyl_z(d, 0, ZR + 0.5, X, Y))
    cuts += [cyl_z(1.7, 0, 7.0, X, Y), cyl_z(2.3, ZF - T - 1, 0, X, Y), cyl_z(4.2, ZF - T - 1, ZF + 0.5, X, Y)]
# 电池托（底壳）：电池 6×20×61 mm 700 mAh（两线 + 自贴 NTC），托内腔 63×21 留余量
# 两侧挡墙 + 两端中间挡块（两端挡墙会撞螺丝柱）；前端挡块中间留出线缺口
BAT_X0, BAT_L, BAT_W, BAT_T = 120.25, 63.0, 21.0, 6.0   # 电池 X 121.25–182.25，前后到螺丝柱各 2 mm（NFR-037）
for sy in (1, -1):
    inner_feats_bot.append(box(BAT_X0 + 1.0, BAT_X0 + BAT_L - 2.0, sorted((sy * BAT_W / 2, sy * (BAT_W / 2 + 1.2)))[0], sorted((sy * BAT_W / 2, sy * (BAT_W / 2 + 1.2)))[1], ZF - 0.5, ZF + 3.0))
for y0, y1 in ((-6.0, -3.0), (3.0, 6.0)):
    inner_feats_bot.append(box(BAT_X0 - 1.2, BAT_X0, y0, y1, ZF - 0.5, ZF + 3.0))
inner_feats_bot.append(box(BAT_X0 + BAT_L, BAT_X0 + BAT_L + 1.2, -5.0, 5.0, ZF - 0.5, ZF + 3.0))
# 内腔底部圆角只有中间 16 mm 是平的，20 mm 宽电池会压在圆角上：加两条 0.5 mm 垫条把电池抬起
BAT_Z0 = ZF + 0.5
for y0, y1 in ((-7.0, -4.0), (4.0, 7.0)):
    inner_feats_bot.append(box(BAT_X0 + 2, BAT_X0 + BAT_L - 2, y0, y1, ZF - 0.5, BAT_Z0))
# 上盖压电池筋：筋底在电池顶面上方 2 mm（NFR-037 膨胀空间），中间垫 2 mm 软泡棉
for xr in (BAT_X0 + 14, BAT_X0 + BAT_L - 14):
    inner_feats_top.append(box(xr - 0.6, xr + 0.6, -8.0, 8.0, BAT_Z0 + BAT_T + 2.0, ZR + 0.5))
# IMU 模块 YB-MRA02（24.6×31，元件面朝上，底面两排 8 mm 高 2.54 母座）
# 接法：串口一排（RX/TX/GND/5V）插 1×4 弯排针，线焊在排针尾上、尾巴朝模块中心下方；I2C 一排不用
# 固定：4 个 Ø2.2 孔（间距 17×25.2）用 M2×5 自攻螺丝拧到底壳螺柱；排针下方加托筋防止脱出
IMU_X0, IMU_ZT = 82.0, 4.5                       # 模块前沿 X；模块 PCB 顶面 Z（PCB 厚 1.6）
def imu_xy(mx, my): return IMU_X0 + 31.0 - my, mx - 12.3   # 模块坐标 → 握柄坐标（USB-C 端朝尾部，串口排在 -Y 侧）
IMU_HOLES = [(3.8, 2.9), (20.8, 2.9), (3.8, 28.1), (20.8, 28.1)]
for mx, my in IMU_HOLES:
    X, Y = imu_xy(mx, my)
    inner_feats_bot.append(cyl_z(4.6, ZF - 0.5, IMU_ZT - 1.6, X, Y))
    cuts.append(cyl_z(1.7, IMU_ZT - 1.6 - 6.0, IMU_ZT, X, Y))
HDR_Z1 = IMU_ZT - 9.72                            # 母座底面
HDR_Z0 = HDR_Z1 - 2.5                             # 弯排针塑料底
hx0, _ = imu_xy(0, 17.5); hx1, _ = imu_xy(0, 6.9)
inner_feats_bot.append(box(hx0 + 0.8, hx1 - 0.8, -11.7, -10.3, ZF - 0.5, HDR_Z0 - 0.2))   # 排针托筋
# 线束卡位：主板与 IMU 之间的 5 mm 空隙里两根小柱，夹住 IMU 4 芯线
for cy in (-8.4, -3.6):
    inner_feats_bot.append(cyl_z(1.6, ZF - 0.5, -5.0, 79.5, cy))
# 马达座（上盖，Ø10×3 扁平马达，粘在内顶）
inner_feats_top.append(cyl_z(12.8, ZR - 3.5, ZR + 0.5, 194, 3).cut(cyl_z(10.4, ZR - 4, ZR + 1, 194, 3)))
# 上盖开孔：采集键 SW1、状态灯 LED1、BOOT/RST 针孔
# LED1/SW2/SW3 在 EDA 里没有 3D 模型，位置取封装外框中心（EDA getPrimitivesBBox），SW1 已用 3D 模型核对
SW1 = main_xy(55.5, 19.5); LED1 = main_xy(59.84, 23.92); SW2 = main_xy(53.8, 13); SW3 = main_xy(59, 13)
cuts += [cyl_z(6.6, 0, 20, *SW1), cyl_z(3.05, 0, 20, *LED1), cyl_z(2.0, 0, 20, *SW2), cyl_z(2.0, 0, 20, *SW3)]
# 侧壁 USB-C 开孔（插头外壳 12.8×7.0 整个穿过侧壁，保证插到底）
J10X, _ = main_xy(30.5, 0); J10Z = PCB_Z - 1.22   # 按 3D 模型插座实际中心（板底下 1.22）
J1X, _ = tail_xy(9, 0); J1Z = PCB_Z + 2.82
def usb_slot(X, Z, y0, y1):
    s = box(X - 6.4, X + 6.4, y0, y1, Z - 3.5, Z + 3.5)
    return s.makeFillet(2.0, [e for e in s.Edges if abs(e.Vertexes[0].Point.y - e.Vertexes[1].Point.y) > 1e-6])
# J5 马达插座伸出板边 0.7 mm，离侧壁只剩 0.3 mm：侧壁局部让位 0.5 mm
J5X0, _ = main_xy(37.4, 0); J5X1, _ = main_xy(44.6, 0)
cuts.append(box(J5X0, J5X1, W_IN / 2 - 0.1, W_IN / 2 + 0.5, PCB_Z - 2.5, PCB_Z + 1.6 + 6.6))
cuts += [usb_slot(J10X, J10Z, -W_IN / 2 - T - 1, -W_IN / 2 + 2.5), usb_slot(J1X, J1Z, W_IN / 2 - 2.5, W_IN / 2 + T + 1)]   # 向内多切 2 mm，去掉内圆角对插座的干涉


# 分模：止口在壁厚中线以内一侧（不占内腔），底壳内半壁上伸 LAP_H，上盖对应让位
mid = rbox(-T / 2, -W_IN / 2 - T / 2, -H_IN / 2 - T / 2, L_IN + T, W_IN + T, H_IN + T, R_SEC - T / 2, 2.0)
mid_c = rbox(-T / 2 - LAP_CLR, -W_IN / 2 - T / 2 - LAP_CLR, -H_IN / 2 - T / 2 - LAP_CLR, L_IN + T + 2 * LAP_CLR, W_IN + T + 2 * LAP_CLR, H_IN + T + 2 * LAP_CLR, R_SEC - T / 2 + LAP_CLR, 2.0 + LAP_CLR)
BIG = 400
lower = box(-BIG, BIG, -BIG / 4, BIG / 4, -BIG / 4, 0)
band = mid.cut(cavity); band_c = mid_c.cut(cavity)   # 只取内半壁那一圈，不含内腔
bot_region = lower.fuse(band.common(box(-BIG, BIG, -BIG / 4, BIG / 4, 0, LAP_H)))
top_region = box(-BIG, BIG, -BIG / 4, BIG / 4, -BIG / 4, BIG / 4).cut(lower.fuse(band_c.common(box(-BIG, BIG, -BIG / 4, BIG / 4, 0, LAP_H + LAP_CLR))))
# 内部柱子不参与止口：底壳柱只到 Z<0，上盖柱从 Z>0 起
# 壁体按分模面切开；内部柱/托各自归属（上盖压柱会伸到 Z<0，不能按高度切）
bottom = fuse([shell.common(bot_region)] + inner_feats_bot)
top = fuse([shell.common(top_region)] + inner_feats_top)
top = top.cut(band_c.common(box(-BIG, BIG, -BIG / 4, BIG / 4, 0, LAP_H + LAP_CLR)))   # 靠壁的螺丝柱让出止口
for c in cuts: bottom = bottom.cut(c); top = top.cut(c)
bottom, top = bottom.removeSplitter(), top.removeSplitter()

# ---------------- 小件 ----------------
keycap = fuse([cyl_z(4.0, PCB_Z + 6.6 + 0.2, ZR - 1.6, *SW1), cyl_z(8.0, ZR - 1.6, ZR - 0.7, *SW1), cyl_z(6.2, ZR - 0.7, ZR + T + 1.0, *SW1)])   # 法兰压低，避开内顶圆角
lightpipe = cyl_z(3.0, PCB_Z + 1.6 + 0.8, ZR + T + 0.5, *LED1)   # 靠边圆角处放不下法兰，Ø3.05 孔压入/点胶
groove_x = (-13.0, -11.8)
stick = cyl_x(STICK_OD, STICK_X0, STICK_X1).cut(cyl_x(STICK_ID, STICK_X0 - 1, STICK_X1 + 1))
stick = stick.cut(cyl_x(STICK_OD + 1, groove_x[0] - 0.1, groove_x[1] + 0.1).cut(cyl_x(10.2, groove_x[0] - 1, groove_x[1] + 1)))
stick = stick.cut(box(SOCK_X0 - 0.5, STICK_X1 + 0.1, -0.95, 0.95, -STICK_OD / 2 - 1, -STICK_OD / 2 + 1.1))   # 防转槽
# 棒头：前端透红外窗 + 压圈，前端板背面靠台阶定位
head = cyl_x(HEAD_D, HEAD_X0, HEAD_X1)
head = head.cut(cyl_x(23.6, HEAD_X0 - 1, HEAD_X0 + 1.5))                 # 窗口沉台
head = head.cut(cyl_x(21.6, HEAD_X0 + 1.4, FB_X))                       # 前腔（板角落在此孔内定心）
head = head.cut(cyl_x(19.0, FB_X - 0.1, HEAD_X1 - 7.0))                 # 后腔（台阶顶住板角）
head = head.cut(cyl_x(8.0, HEAD_X1 - 7.1, HEAD_X1 - 6.0))               # 线束孔
head = head.cut(cyl_x(STICK_OD + 0.2, HEAD_X1 - 6.0, HEAD_X1 + 1))      # 棒身插孔
for rad, xe in ((1.2, HEAD_X0), (4.0, HEAD_X1)):    # 前端薄壁小圆角，后端大圆角
    try:
        fe = [e for e in head.Edges if e.Curve.__class__.__name__ == 'Circle' and abs(e.Curve.Radius - HEAD_D / 2) < 1e-6 and abs(e.Curve.Center.x - xe) < 1e-6]
        head = head.makeFillet(rad, fe)
    except Exception as ex:
        print('head fillet skipped', xe, ex)
window = cyl_x(23.4, HEAD_X0, HEAD_X0 + 1.5)
retainer = cyl_x(21.4, HEAD_X0 + 1.5, FB_X - 1.6).cut(cyl_x(19.0, HEAD_X0, FB_X))

PARTS = {'握柄上盖': top, '握柄底壳': bottom, '按键帽': keycap, '导光柱': lightpipe,
         '棒身管': stick, '棒头': head, '红外窗': window, '压圈': retainer}

# ---------------- 参考件（用于干涉检查，不打印） ----------------
BOARD_VER = {'MainBoard': 'v0.4', 'TailBoard': 'v0.3', 'FrontBoard': 'v0.3'}   # 主板 v0.4 加了 IMU 电源开关（底面 Q3/Q4/R25/R26）
def load_board(name, place):
    s = Part.Shape(); s.read(STEPS + f'magic_RB_{name}_3D_{BOARD_VER[name]}.step'); s.Placement = place; return s
M = App.Matrix
main_b = load_board('MainBoard', App.Placement(V(MAIN_X0, -13, PCB_Z), App.Rotation()))
tail_b = load_board('TailBoard', App.Placement(V(TAIL_X0, -13, PCB_Z), App.Rotation()))
rot = App.Rotation(M(0, 0, -1, 0, -1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1))  # X=-z, Y=-x, Z=y
front_b = load_board('FrontBoard', App.Placement(V(FB_X, 9.0, -5.5), rot))
REFS0 = {'主板': main_b, '尾板': tail_b, '前端板': front_b,
        'IMU模块': None, '电池': box(BAT_X0 + 1.0, BAT_X0 + 1.0 + 61.0, -10, 10, BAT_Z0, BAT_Z0 + BAT_T),
        '马达': cyl_z(10, ZR - 3, ZR, 194, 3)}
# IMU 实物模型：厂家 STEP 只有曲面壳（不是实体，直接做布尔会让 FreeCAD 崩溃），
# 这里把每个零件的外框做成方块代替（比实物略大，干涉检查偏保守）
imu_raw = Part.Shape(); imu_raw.read('G:/IMU/3D模型/YB-MRA02.STEP')
ib = imu_raw.BoundBox
blocks = []
for sh in imu_raw.Shells:
    b = sh.BoundBox
    if b.XLength < 0.2 or b.YLength < 0.2 or b.ZLength < 0.05: continue
    mx0, mx1, my0, my1 = b.XMin - ib.XMin, b.XMax - ib.XMin, b.YMin - ib.YMin, b.YMax - ib.YMin
    X0, Y0 = imu_xy(mx1, my1); X1, Y1 = imu_xy(mx0, my0)
    blocks.append(box(min(X0, X1), max(X0, X1), min(Y0, Y1), max(Y0, Y1), IMU_ZT + b.ZMin, IMU_ZT + b.ZMax))
imu = Part.makeCompound(blocks)
hdr = box(hx0, hx1, -11.8, -9.26, HDR_Z0, HDR_Z1).fuse(box(hx0, hx1, -9.26, -5.5, HDR_Z0 + 0.3, HDR_Z0 + 2.0))
REFS0['IMU模块'] = imu
REFS0['IMU排针与焊线'] = hdr
REFS = REFS0

doc = App.ActiveDocument if App.ActiveDocument and App.ActiveDocument.Name == 'magic_RB_wand' else App.newDocument('magic_RB_wand')
for o in list(doc.Objects): doc.removeObject(o.Name)
COL = {'握柄上盖': (0.55, 0.45, 0.85), '握柄底壳': (0.35, 0.3, 0.7), '棒身管': (0.85, 0.75, 0.4), '棒头': (0.6, 0.5, 0.9),
       '红外窗': (0.1, 0.1, 0.1), '按键帽': (0.9, 0.3, 0.3), '导光柱': (0.9, 0.9, 0.9), '压圈': (0.5, 0.5, 0.5)}
for n, s in list(PARTS.items()) + list(REFS.items()):
    o = doc.addObject('Part::Feature', n); o.Shape = s
    if App.GuiUp:
        o.ViewObject.ShapeColor = COL.get(n, (0.2, 0.6, 0.3))
        if n in REFS: o.ViewObject.Transparency = 0
        if n in ('握柄上盖',): o.ViewObject.Transparency = 60
doc.recompute()
RESULT = {n: (round(s.Volume / 1000, 2), s.isValid(), len(s.Solids)) for n, s in PARTS.items()}
print('parts (cm3, valid, solids):', RESULT)
