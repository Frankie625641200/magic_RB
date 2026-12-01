"""MW-CR-003: IMU power switch + IMU connection/mounting + battery selection."""
import os
from docx import Document
from docx.shared import Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

OUT_DIR = 'E:/magic_RB/01_需求/04_需求变更'
OUT = f'{OUT_DIR}/MW-CR-003_IMU供电开关与安装方式修改记录_v1.0.docx'
FONT = '微软雅黑'
doc = Document()
sec = doc.sections[0]
sec.left_margin = sec.right_margin = Cm(2.0); sec.top_margin = sec.bottom_margin = Cm(2.0)
st = doc.styles['Normal']; st.font.name = FONT; st.font.size = Pt(10.5); st.element.rPr.rFonts.set(qn('w:eastAsia'), FONT)
for name in ('Heading 1', 'Heading 2'):
    s = doc.styles[name]; s.font.name = FONT; s.element.rPr.rFonts.set(qn('w:eastAsia'), FONT); s.font.color.rgb = RGBColor(0x1F, 0x3B, 0x73)

def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr(); sh = OxmlElement('w:shd')
    sh.set(qn('w:val'), 'clear'); sh.set(qn('w:color'), 'auto'); sh.set(qn('w:fill'), hexcolor); tcPr.append(sh)

def table(rows, widths=None, header=True, fs=9):
    t = doc.add_table(rows=len(rows), cols=len(rows[0])); t.style = 'Table Grid'; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, r in enumerate(rows):
        for j, v in enumerate(r):
            c = t.cell(i, j); c.text = ''
            run = c.paragraphs[0].add_run(str(v)); run.font.size = Pt(fs)
            if header and i == 0:
                run.bold = True; shade(c, 'D9E2F3')
            if widths: c.width = Cm(widths[j])
    doc.add_paragraph()

def h1(t): doc.add_heading(t, level=1)
def h2(t): doc.add_heading(t, level=2)
def para(t, bold=False):
    p = doc.add_paragraph(); r = p.add_run(t); r.bold = bold
def bullet(t): doc.add_paragraph(t, style='List Bullet')


tp = doc.add_paragraph(); tp.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = tp.add_run('magic_RB 魔法棒\n硬件变更记录'); r.bold = True; r.font.size = Pt(20); r.font.color.rgb = RGBColor(0x1F, 0x3B, 0x73)
sp = doc.add_paragraph(); sp.alignment = WD_ALIGN_PARAGRAPH.CENTER
sp.add_run('IMU 供电改为可关断、IMU 接线与固定方式、电池选型').font.size = Pt(12)
table([
    ['变更单号', 'MW-CR-003', '版本', 'v1.0'],
    ['项目', 'magic_RB（魔法棒家庭智能控制原型）', '变更类别', '设计更正（影响续航）/ 结构配合'],
    ['提出', '需求支撑评审 MW-REV-005；产品负责人（杜邦线接 IMU、电池选型）', '日期', '2026-10-12'],
    ['记录人', '', '状态', '已实施（主板 EDA v0.4、外壳 v0.1），待审批'],
], widths=[2.4, 7.2, 2.0, 5.4], header=False)

h1('1. 为什么要改电路（电路冻结原则下的例外说明）')
para('原则：电路定版后不再改动，除非影响功能或业务。本次修改满足这个例外条件，原因如下：')
bullet('原设计中 IMU 模块直接接在 3.3 V 上，板上没有任何开关能断开它。IMU 资料标称工作电流 11 mA，待机时也一直消耗。')
bullet('选定电池 700 mAh：即使魔法棒完全不用，约 700 ÷ 11 ≈ 64 小时（不到 3 天）电池就被 IMU 耗光。用户隔几天拿起来就没电，属于直接影响产品使用的问题，软件无法解决（软件只能让 ESP32 休眠，管不到 IMU 的电源）。')
bullet('原设计把 3.3 V 接到 IMU 的 I2C 一侧"3V3"脚。资料与厂家例程显示：模块的供电输入是"5V"脚（内部有稳压芯片），"3V3"脚是稳压后的输出，从这里灌电属于反向供电，能否可靠启动没有验证过（原 G1 风险项）。')
para('修改后：待机时可以把 IMU 完全断电，整机待机电流预计从约 11 mA 降到 0.1–0.3 mA；IMU 改由正规的"5V"输入脚供电。功能和接口逻辑不变。')

h1('2. 变更清单（含原因）')
table([
    ['编号', '变更内容', '为什么要改', '依据', '不改的后果', '影响'],
    ['CR3-01', '新增 IMU 电源开关：Q3 AO3401A（P 沟道，高边）+ Q4 AO3400A（N 沟道，驱动）+ R25 100k（Q3 栅极上拉）+ R26 100k（Q4 栅极下拉）',
     '让 IMU 在待机时彻底断电', 'IMU 资料：工作电流 11 mA；电池 700 mAh', '不用也只能待机约 2.7 天',
     '主板原理图 P3 新增 4 个元件（底面），BOM +0.50 元'],
    ['CR3-02', '开关由 ESP32 IO11（模组第 19 脚，原空闲）控制：高电平 = IMU 上电；上电复位期间 R26 把它拉低 = IMU 默认断电',
     'ESP32 的 3.3 V 电平不能直接关断接在电池电压（最高 4.4 V）上的 P 管，所以加 N 管做电平转换', 'P 管栅源电压需拉到与源极同电位才能可靠关断',
     '直接用 GPIO 驱动 P 管，充电时（VSYS 4.4 V）关不断', '固件需在需要 IMU 时拉高 IO11，并等待 5 s 启动（FR-009）'],
    ['CR3-03', 'J3 第 1 脚由 +3V3 改为 IMU_5V（经开关的电池电压 VSYS，3.0–4.4 V），接 IMU 串口一侧的"5V"脚；C10/C15 同步改到 IMU_5V',
     '"5V"脚是模块的正规供电输入，内部稳压到 3.3 V', '厂家资料"工作电压 5V 或 3.3V"；厂家 ESP32 例程把 5V 脚接 3.3 V 也能工作，电池电压 3.0–4.4 V 余量更大',
     '从 3V3 脚反灌，可靠性未验证', 'J3 线序见 §3；IMU 不再需要 I2C 一侧的线'],
    ['CR3-04', 'IMU 接线：串口一排母座插 1×4 弯排针，4 根线焊在排针尾上，另一端压 PH2.0 4P 插主板 J3（保留锁扣）',
     '产品负责人要求用杜邦方式连接、空间要够、要卡得稳；模块底面是 8 mm 高母座，直头杜邦线总高约 30 mm，握柄内高只有 20 mm 放不下', 'IMU 3D 模型 YB-MRA02.STEP',
     '直头杜邦线需把握柄局部加高到约 35 mm', '弯排针尾巴朝模块中心下方，避开握柄内腔底部圆角'],
    ['CR3-05', '外壳：IMU 用 4 颗 M2×5 自攻螺丝固定在底壳 4 根螺柱上（孔距 17 × 25.2，与模块 Ø2.2 孔对正）；排针下方加托筋；主板与 IMU 之间加 2 根线束卡柱',
     '"卡得稳"：模块不晃、排针不会从母座里掉出来、线不会被拉扯', '模块安装孔尺寸（厂家资料）', '跌落或振动后 IMU 松动，姿态数据异常', '外壳 v0.1 底壳'],
    ['CR3-06', '电池选定：1S 3.7 V 700 mAh 锂聚合物软包，6 × 20 × 61 mm，两线带保护板；另贴 MF52 10K NTC 接 J2 第 2 脚',
     '产品负责人选型；两线电池没有测温线，充电芯片 TS 脚需要 10 kΩ NTC 才会充电并提供过温保护', 'TI BQ24074 数据手册 TS 功能', '不接 NTC 不充电；只焊 R24 能充电但无温度保护',
     '外壳电池托改为 63 × 21 mm，到螺丝柱 2.7 mm、上方 2 mm 膨胀空间（NFR-037）'],
    ['CR3-07', '主板 PCB 重新布线：先预放 U2 第 6、8 脚到中间散热焊盘的两段短线（GND），再整板自动布线',
     'U2 第 8 脚 GND 原靠铺铜连接，重新布线后被走线挡住；用短线经中间焊盘与第 6 脚相连，不需要过孔、不挡 VSYS 通道', '布线与 DRC 结果', '第 8 脚悬空', '仅 PCB；主板升 v0.4'],
], widths=[1.6, 3.4, 3.4, 3.0, 2.4, 3.2], fs=8)

h1('3. IMU 接线表（J3 ↔ IMU 串口一排）')
table([
    ['主板 J3（PH2.0 4P）', '信号', 'IMU 串口排针', '说明'],
    ['1', 'IMU_5V（电池电压，经开关）', '5V', '模块电源输入'],
    ['2', 'GND', 'GND', ''],
    ['3', 'IMU_TX（ESP32 IO18 接收）', 'TX', '模块发送 → ESP32'],
    ['4', 'IMU_RX（ESP32 IO17 发送）', 'RX', 'ESP32 → 模块（可改配置）'],
], widths=[3.5, 5.0, 3.0, 5.5])
para('ESP32 的串口引脚可以在软件里互换，万一 TX/RX 接反只需改固件，不用改线。')

h1('4. 固件需配合的事项')
for t in [
    'IO11 = IMU 电源使能（高 = 上电）。需要采集或识别时拉高，等待约 5 s 模块启动、数据稳定后再允许学习/执行（FR-009）。',
    'IMU 断电期间，把 IO17 / IO18 设为输入（高阻），避免串口线把电倒灌进模块。',
    '待机策略（多久不用就关 IMU、按键唤醒后先开 IMU）由软件决定；按键 SW1 在 IO4，可把 ESP32 从深睡唤醒。',
]:
    bullet(t)

h1('5. 实施与验证结果')
table([
    ['检查项', '结果'],
    ['原理图 DRC', '0 致命 / 0 错误 / 0 警告'],
    ['PCB 焊盘网络逐脚比对', '主板 243 脚，0 差异（新增 4 个元件 10 个焊盘）'],
    ['PCB DRC', '0 错误（含间距、连通）'],
    ['输出文件', '主板 v0.4：原理图 PDF、网表、BOM、Gerber、贴片坐标、装配与丝印图、3D STEP；v0.3 存入"旧版本_v0.3_主板(IMU开关前)"'],
    ['整机 BOM', '341.79 / 265.94 元/台（100 台 / 1000 台口径）'],
    ['外壳', '换用主板 v0.4 与 IMU 实物模型重新做干涉检查（结果见外壳说明）'],
], widths=[5.0, 12.0])

h1('6. 待样机确认')
for t in ['IMU 用电池电压（3.0–4.4 V）从 5V 脚供电能否正常启动、100 Hz 是否丢帧；建议先用可调电源 3.0 V / 4.2 V 两点各测一次。',
          '开关打开瞬间对 VSYS 的冲击（模块和 C10 10 µF 充电）不应引起 ESP32 复位。',
          '实测待机电流，确认降到 0.3 mA 以下。']:
    bullet(t)

h1('7. 审批')
table([['角色', '姓名', '意见', '签字', '日期'], ['产品负责人', '', '', '', ''], ['硬件负责人', '', '', '', ''], ['结构负责人', '', '', '', '']], widths=[3.4, 2.6, 5.2, 2.4, 2.4])
h1('修订记录')
table([['版本', '日期', '修改内容', '修改人'], ['v1.0', '2026-10-12', '首次记录：IMU 电源开关、IMU 接线与固定、电池选型', '']], widths=[1.6, 2.4, 10.0, 2.4])
os.makedirs(OUT_DIR, exist_ok=True)
doc.save(OUT); print('saved', OUT)
