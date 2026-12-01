# magic_RB 魔法棒外壳 v0.1 —— FreeCAD 参数化建模脚本
# 坐标：握柄内腔前端 X=0，向尾部为正；Y 为宽度方向（握柄中心 Y=0）；Z 向上（分模面 Z=0）。单位 mm。
# 与 MW-ME-001 v0.3 一致：主板 X 15–77、IMU 82–113、电池 121–181、尾板 189–207，内腔 212×28×20，壁厚 2。
# v0.4：主板区 J2/J3/J4/J5（JST PH-K-S）对插件+线材让位整改，见 MAIN_POSTS / SCREWS 注释（2026-11-23）。
import FreeCAD as App, Part, os
V = App.Vector
STYLE = globals().get('STYLE', 'debug')            # 'debug' 调试版 v0.1（烧写口外露）/ 'toy' 外观版 v0.4（烧写口内藏；v0.4 = v0.3 + 主板腔体接头让位整改）
OUT = 'E:/magic_RB/02_设计/03_结构设计/01_魔法棒外壳/' + ('调试版_v0.1/' if STYLE == 'debug' else '外观版_v0.4/')
import math
STEPS = 'E:/magic_RB/02_设计/02_硬件设计/03_原理图与PCB输出/'

# ---------------- 参数 ----------------
L_IN, W_IN, H_IN, T = 212.0, 28.0, 20.0, 2.0      # 内腔与壁厚
R_SEC = 8.0                                       # 外截面圆角
PCB_Z = -5.0                                      # 主板/尾板底面高度（板厚 1.6）
MAIN_X0, TAIL_X0 = 15.0, 189.0                    # 主板、尾板局部原点 X；局部 y → Y = y - 13
LAP_H, LAP_CLR = 1.5, 0.15                        # 上下壳止口高度与间隙
TOY = STYLE == 'toy'
# 外观版 v0.3 壁厚整改（打印厂要求 ≥1 mm，按 ≥1.2 mm 设计）：止口加厚到 1.2；棒身内孔 Ø7.6（棒尖 Ø10 处壁厚 1.2）；
# 握柄插座底前移 0.6 mm，前壁 2.6 = 止口 1.2 + 间隙 0.15 + 外裙 1.25
LAP_T = 1.2 if TOY else T / 2                     # 止口（底壳内半壁）厚度
STICK_OD, STICK_ID = 12.0, (7.6 if TOY else 8.0)
SOCK_OD, SOCK_X0 = 18.0, -22.0                    # 握柄前端棒身插座（插入 20）
HEAD_D, HEAD_X0, HEAD_X1 = 27.0, -204.0, -180.0   # 棒头
STICK_X0, STICK_X1 = -186.0, (-2.6 if TOY else -2.0)   # 棒身管（两端各插入 6 / 20，外观版握柄端 19.4）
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
cavity = rbox(0, -W_IN / 2, -H_IN / 2, L_IN, W_IN, H_IN, R_SEC - T, 1.0)
EA, EB = 18.0, 14.0                                   # 外观版握柄椭圆截面半轴（宽 36 × 高 28）
def surf_top(y): return EB * math.sqrt(max(0.0, 1 - (y / EA) ** 2))
def ell_wire(x, a, b):
    return Part.Wire(Part.Edge(Part.Ellipse(V(x, a, 0), V(x, 0, b), V(x, 0, 0))))
def loft(secs, ruled=False):
    return Part.makeLoft([ell_wire(x, a, b) for x, a, b in secs], True, ruled)
if STYLE == 'toy':
    collar = loft([(STICK_X1, 16.0, 12.0), (-0.6, 19.0, 15.0), (1.0, 19.8, 15.8), (4.5, 19.8, 15.8), (6.5, 18.6, 14.6), (8.0, EA, EB)])
    grip = Part.Face(ell_wire(8.0, EA, EB)).extrude(V(188.0, 0, 0))
    pommel = loft([(196.0, EA, EB), (201.0, 18.6, 14.6), (206.0, 20.2, 16.2), (210.5, 20.6, 16.6), (215.0, 19.4, 15.4), (219.0, 15.5, 11.8), (222.0, 9.5, 7.2), (223.6, 3.0, 2.3)])
    rings = []
    for xr in (20.0, 24.0, 174.0, 178.0):              # 握持区两组装饰凸环：用截面放样做平滑鼓包（不用圆角，底部削平时不会切出碎面）
        rings.append(loft([(xr, EA - 0.3, EB - 0.3), (xr + 0.5, EA + 0.6, EB + 0.6), (xr + 1.0, EA + 0.9, EB + 0.9),
                           (xr + 1.5, EA + 0.6, EB + 0.6), (xr + 2.0, EA - 0.3, EB - 0.3)]))
    neck = Part.makeCone(8.6, 12.5, 21.0, V(SOCK_X0, 0, 0), V(1, 0, 0))   # 锥形颈部接棒身
    outer = collar.fuse([grip, pommel, neck] + rings).removeSplitter()
    outer = outer.cut(box(-40, 240, -30, 30, -30, -EB + 0.6))            # 底部削平 0.6 mm，放桌上不滚、好打印
    shell = outer.cut(cavity)
else:
    outer = rbox(-T, -W_IN / 2 - T, -H_IN / 2 - T, L_IN + 2 * T, W_IN + 2 * T, H_IN + 2 * T, R_SEC, 3.0)
    shell = outer.fuse(cyl_x(SOCK_OD, SOCK_X0, -1.0)).cut(cavity)
shell = shell.cut(cyl_x(STICK_OD + 0.2, SOCK_X0 - 1, STICK_X1)).cut(cyl_x(8.0, STICK_X1 - 1, 0.5))   # 插座孔 + 线束孔
shell = shell.fuse(cyl_x(STICK_OD + 0.4, -13.0, -11.8).cut(cyl_x(10.4, -14, -11)))            # 卡环（对应棒身环槽）
shell = shell.fuse(box(SOCK_X0, -14.0, -0.75, 0.75, -(STICK_OD + 0.2) / 2 - 0.5, -(STICK_OD + 0.2) / 2 + 0.5))  # 防转键（槽底让出 0.4）

ZF, ZR = -H_IN / 2, H_IN / 2          # 内底 / 内顶
inner_feats_bot, inner_feats_top, cuts = [], [], []
# 主板支撑柱（底壳）与压板柱（上盖），位置避开两面器件与插针（沿用 EDA 调试外壳核对过的点）
MAIN_POSTS = [(1.6, 1.6), (1.6, 24.4), (27.5, 17), (47, 24.5), (36, 18)]
# v0.4：原 (61.2,6.85) 压板柱（夹在 J4 与 SW3 之间，柱径已缩到 2.4）删除。
# 实测装配后 J2/J3/J4/J5（JST PH-K-S 插座）插上对插胶壳 + 线材后，顶部比裸插座高出不少（裸插座顶 Z≈2.6，
# 对插后另加约 4 mm 弹性空间才够线材走），这根柱子正好压在 J4 对插件的位置上，上盖合不拢（2026-11-23 实测）。
# 删除后仅靠其余 5 根支撑柱 + 8 颗外壳螺丝柱固定 PCB，手持玩具无持续振动载荷，强度足够。
TAIL_POSTS = [(1.5, 1.5), (16.5, 1.5), (1.5, 22.5), (16.5, 22.5)]   # 充电口一侧两柱内移 2 mm，避开 USB-C 插头让位槽（原来被切成薄片）
for fn, pts in ((main_xy, MAIN_POSTS), (tail_xy, TAIL_POSTS)):
    for x, y in pts:
        X, Y = fn(x, y)
        d = 2.4 if (x, y) == (61.2, 6.85) else 3.5
        inner_feats_bot.append(cyl_z(d, ZF - 0.5, PCB_Z, X, Y))
        inner_feats_top.append(cyl_z(d, PCB_Z + 1.6 + 0.1, ZR + 0.5, X, Y))
# 上下壳连接螺丝柱 M2 自攻（前端天线区不放金属螺丝）
SY2 = 10.5 if TOY else 12.5                       # 外观版椭圆截面在 ±12.5 处太陡，沉头孔会穿出侧面：电池前后两组内移到 ±10.5
SCREWS = [(79.5, 10, 4.5), (81.0, -10, 4.5), (117, SY2, 4.5), (117, -SY2, 4.5),
          (186.5, SY2, 4.5), (186.5, -SY2, 4.5), (209.5, 10, 4.5), (209.5, -10, 4.5)]
# v0.4：(79.5,-10) 螺丝柱沿 X 移到 81.0（+1.5，仍在主板/IMU 间 5 mm 空隙内，IMU 前沿 X=82 留 1 mm）。
# 原位置离 J4 对插件实测会顶住（与上面删除的压板柱是同一处挤压点），同干涉检查见本文件 git / 测试记录。
for X, Y, d in SCREWS:
    inner_feats_bot.append(cyl_z(d, ZF - 0.5, 0, X, Y))
    inner_feats_top.append(cyl_z(d, 0, ZR + 0.5, X, Y))
    if TOY:
        # 沉头孔顶面：取外表面在孔外沿再往外 1.6 mm 处的高度，保证孔壁到斜外表面 ≥1.2；
        # 孔顶高于内腔底时，底壳柱下段加粗到 Ø6.6 包住沉头孔（孔壁 1.2）
        cb_top = -EB * math.sqrt(1 - ((abs(Y) + 2.1 + 1.6) / EA) ** 2)
        inner_feats_bot.append(cyl_z(4.2 + 2.4, ZF - 0.5, cb_top + 1.2, X, Y))
    else:
        cb_top = ZF + 0.5
    cuts += [cyl_z(1.7, 0, 7.0, X, Y), cyl_z(2.3, ZF - T - 6, 0, X, Y), cyl_z(4.2, ZF - T - 6, cb_top, X, Y)]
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
cuts += [cyl_z(6.6, 0, 30, *SW1), cyl_z(3.05, 0, 30, *LED1)]
if STYLE == 'debug':
    cuts += [cyl_z(2.0, 0, 20, *SW2), cyl_z(2.0, 0, 20, *SW3)]      # 外观版 BOOT/RST 藏在壳内
SW1_TOP = (surf_top(SW1[1]) if STYLE == 'toy' else ZR + T)          # 采集键处外表面高度
LED_TOP = (surf_top(LED1[1]) if STYLE == 'toy' else ZR + T)
if STYLE == 'toy':                                                   # 采集键"宝石座"装饰凸台
    # v0.3：状态灯孔原来斜穿宝石座边缘和斜外表面，切出 0 厚薄片 → 宝石座旁并一个 Ø6.6 小凸台把灯孔包进平顶（孔壁 ≥1.3）
    # 凸台从 Z=5 起长（在外表面以内，去掉内腔部分），侧面直接从斜外表面长出，不悬空
    bt = SW1_TOP + 0.8
    bez = cyl_z(13.0, 5.0, bt, *SW1).fuse(cyl_z(6.6, 5.0, bt, *LED1)).removeSplitter()
    try: bez = bez.makeFillet(0.6, [e for e in bez.Edges if all(abs(v.Point.z - bt) < 1e-6 for v in e.Vertexes)])
    except Exception as ex: print('bezel fillet skipped', ex)
    inner_feats_top.append(bez.cut(cavity)); SW1_TOP = LED_TOP = bt
# 侧壁 USB-C 开孔（插头外壳 12.8×7.0 整个穿过侧壁，保证插到底）
J10X, _ = main_xy(30.5, 0); J10Z = PCB_Z - 1.22   # 按 3D 模型插座实际中心（板底下 1.22）
J1X, _ = tail_xy(9, 0); J1Z = PCB_Z + 2.82
def usb_slot(X, Z, y0, y1, z1=None):
    # z1：槽顶高度。尾部充电口槽顶原在 Z=1.32，把 1.5 高的止口削成 0.18 薄片，并在分模面切出尖角：
    # 槽顶提到止口以上，只倒下面两条边
    s = box(X - 6.4, X + 6.4, y0, y1, Z - 3.5, Z + 3.5 if z1 is None else z1)
    zb = Z - 3.5 if z1 is not None else None
    return s.makeFillet(2.0, [e for e in s.Edges if abs(e.Vertexes[0].Point.y - e.Vertexes[1].Point.y) > 1e-6
                              and (zb is None or abs(e.Vertexes[0].Point.z - zb) < 1e-6)])
# J5 马达插座伸出板边 0.7 mm，离侧壁只剩 0.3 mm：侧壁局部让位 0.5 mm
# v0.3：插座底面以下只有板内插针，让位从板底开始（原来伸到板下 2.5 mm，外观版椭圆壁只剩 0.7）；内侧从内腔里起切，不留 0.1 薄片
J5X0, _ = main_xy(37.4, 0); J5X0 -= 0.6; J5X1, _ = main_xy(44.6, 0); J5X1 += 0.6   # v0.4：两端各加宽 0.6，覆盖对插件安全边距
# v0.4：高度由 PCB_Z+1.6+6.6（只够裸插座）加到 +10.0，让出对插胶壳+线材净空（刚好到对插需求线，不多留）；
# Y 方向由 14.5 加到 14.7（比 v0.4 首版的 14.8/+10.6 收窄，避开外壳椭圆在此处变薄导致的局部 <1mm 薄壁，实测干涉仍为 0）
cuts.append(box(J5X0, J5X1, W_IN / 2 - 1.0, W_IN / 2 + 0.7, PCB_Z, PCB_Z + 1.6 + 10.0))
j1 = usb_slot(J1X, J1Z, W_IN / 2 - 2.5, W_IN / 2 + 9, max(J1Z + 3.5, LAP_H + LAP_CLR + 0.3))   # 尾部充电口（两版都开）
if TOY:   # v0.3：槽口下沿与斜外表面相交成 0.2 mm 尖楔 → 外侧 45° 喇叭口（Y 15.4 起外扩）
    w0 = j1.slice(V(0, 1, 0), 15.4)[0]
    w1 = Part.Face(w0).makeOffset2D(5.6, 2).OuterWire; w1.translate(V(0, 5.6, 0))
    j1 = j1.fuse(Part.makeLoft([w0, w1], True, True).common(box(150, 250, 0, 30, -20, 0))).removeSplitter()   # 只在底壳（分模面以下）外扩，上盖靠止口间隙处不切薄片
cuts.append(j1)
if STYLE == 'debug':
    cuts.append(usb_slot(J10X, J10Z, -W_IN / 2 - T - 1, -W_IN / 2 + 2.5))    # 烧写口只在调试版开孔
else:
    # 外观版：外壁不开孔，只在内侧让出插座。v0.3：原让位槽按插头尺寸 12.8×7 挖，下角已挖穿椭圆外壁；
    # 改为插座外形（3D 模型 x 40.95–50.05、y ≥ -12.83、z ≥ -8.33）放 0.4 余量，再限制在外表面往里 1.05 mm 以内
    # （插座离外表面最近 1.21 mm，余 0.16 mm 间隙）
    j10 = box(40.95 - 0.4, 50.05 + 0.4, -12.83 - 0.4, -10.0, -8.33 - 0.4, -4.0)
    cuts.append(j10.common(Part.Face(ell_wire(30.0, EA - 1.05, EB - 1.05)).extrude(V(30.0, 0, 0))))


# 分模：止口在壁厚中线以内一侧（不占内腔），底壳内半壁上伸 LAP_H，上盖对应让位
def lap_box(o): return rbox(-o, -W_IN / 2 - o, -H_IN / 2 - o, L_IN + 2 * o, W_IN + 2 * o, H_IN + 2 * o, R_SEC - T + o, 1.0 + o)   # 内腔等距外扩 o
mid, mid_c = lap_box(LAP_T), lap_box(LAP_T + LAP_CLR)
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
FL_T = 1.2 if TOY else 0.9                          # 按键帽法兰厚度（v0.3 由 0.9 加厚到 1.2，向下长）
keycap = fuse([cyl_z(4.0, PCB_Z + 6.6 + 0.2, ZR - 0.7 - FL_T, *SW1), cyl_z(8.0, ZR - 0.7 - FL_T, ZR - 0.7, *SW1), cyl_z(6.2, ZR - 0.7, SW1_TOP + 1.0, *SW1)])   # 法兰压低，避开内顶圆角
lightpipe = cyl_z(3.0, PCB_Z + 1.6 + 0.8, LED_TOP + (0.3 if STYLE == 'toy' else 0.5), *LED1)   # 靠边圆角处放不下法兰，Ø3.05 孔压入/点胶
groove_x = (-13.0, -11.8)
TIP_OD = 10.0 if STYLE == 'toy' else STICK_OD          # 外观版棒身从 Ø12 渐细到 Ø10
if STYLE == 'toy':
    stick = cyl_x(STICK_OD, SOCK_X0 - 0.5, STICK_X1).fuse(Part.makeCone(TIP_OD / 2, STICK_OD / 2, (SOCK_X0 - 0.5) - STICK_X0, V(STICK_X0, 0, 0), V(1, 0, 0)))
else:
    stick = cyl_x(STICK_OD, STICK_X0, STICK_X1)
stick = stick.cut(cyl_x(STICK_ID, STICK_X0 - 1, STICK_X1 + 1))
stick = stick.cut(cyl_x(STICK_OD + 1, groove_x[0] - 0.1, groove_x[1] + 0.1).cut(cyl_x(10.2, groove_x[0] - 1, groove_x[1] + 1)))
# 防转槽（v0.3 深 1.1→0.8，槽底到内孔 1.4；两侧壁外张 30°，槽口与外圆不成尖楔）
zf = -STICK_OD / 2 + 0.8; zo = -STICK_OD / 2 - 1; wo = 0.95 + (zf - zo) * math.tan(math.radians(30))
slot = Part.Face(Part.makePolygon([V(SOCK_X0 - 0.5, -0.95, zf), V(SOCK_X0 - 0.5, 0.95, zf), V(SOCK_X0 - 0.5, wo, zo), V(SOCK_X0 - 0.5, -wo, zo), V(SOCK_X0 - 0.5, -0.95, zf)]))
stick = stick.cut(slot.extrude(V(STICK_X1 + 0.1 - (SOCK_X0 - 0.5), 0, 0)))
SOCK_HEAD = (TIP_OD + 0.2) if STYLE == 'toy' else (STICK_OD + 0.2)
# 棒头：前端透红外窗 + 压圈，前端板背面靠台阶定位
if STYLE == 'toy':
    # 五角星棒头（一个角朝上），前后做斜面；红外窗在星心，发射管与接收头都从窗口出去
    RO, RI = 30.0, 15.0
    R_TIP = 2.0                                        # v0.3：五个尖角倒 R2（随截面缩放），原尖角壁厚趋于 0，打印易断
    def star_wire(x, k):
        pts = []
        for n in range(10):
            r = (RO if n % 2 == 0 else RI) * k; a = math.radians(90 + 36 * n)
            pts.append(V(x, r * math.cos(a), r * math.sin(a)))
        rt, tips = R_TIP * k, []
        for n in range(0, 10, 2):                      # 每个尖角：切点 T1 → 圆弧中点 M → 切点 T2
            P = pts[n]; ua, ub = (pts[n - 1] - P).normalize(), (pts[n + 1] - P).normalize()
            half = ua.getAngle(ub) / 2; bis = (ua + ub).normalize(); d = rt / math.tan(half)
            tips.append((P + ua * d, P + bis * (rt / math.sin(half) - rt), P + ub * d))
        edges = []
        for i, (T1, M, T2) in enumerate(tips):
            edges += [Part.Arc(T1, M, T2).toShape(), Part.makeLine(T2, pts[2 * i + 1]), Part.makeLine(pts[2 * i + 1], tips[(i + 1) % 5][0])]
        return Part.Wire(edges)
    head = Part.makeLoft([star_wire(x, k) for x, k in ((HEAD_X0, 0.86), (HEAD_X0 + 3.0, 1.0), (HEAD_X1 - 9.0, 1.0), (HEAD_X1 - 3.0, 0.80), (HEAD_X1, 0.62))], True, True)
else:
    head = cyl_x(HEAD_D, HEAD_X0, HEAD_X1)
head = head.cut(cyl_x(23.6, HEAD_X0 - 1, HEAD_X0 + 1.5))                 # 窗口沉台
head = head.cut(cyl_x(21.6, HEAD_X0 + 1.4, FB_X))                       # 前腔（板角落在此孔内定心）
HB = HEAD_X1 - (7.5 if TOY else 7.0)                                    # v0.3：后腔与棒身插孔之间隔板 1.0 → 1.5（前端板背面器件最高到 X -190，仍留 2.5）
head = head.cut(cyl_x(19.0, FB_X - 0.1, HB))                            # 后腔（台阶顶住板角）
head = head.cut(cyl_x(8.0, HB - 0.1, HEAD_X1 - 6.0))                    # 线束孔
head = head.cut(cyl_x(SOCK_HEAD, HEAD_X1 - 6.0, HEAD_X1 + 1))           # 棒身插孔
if STYLE == 'debug':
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

DOCNAME = 'magic_RB_wand' if STYLE == 'debug' else 'magic_RB_wand_toy'
doc = App.getDocument(DOCNAME) if DOCNAME in App.listDocuments() else App.newDocument(DOCNAME)
App.setActiveDocument(DOCNAME)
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
