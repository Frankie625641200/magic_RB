"""MW-CR-002: hardware change record with reasons (programming port + design review fixes)."""
import os
from docx import Document
from docx.shared import Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

OUT_DIR = 'E:/magic_RB/01_需求/04_需求变更'
OUT = f'{OUT_DIR}/MW-CR-002_烧写口与设计复查修改记录_v1.0.docx'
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
sp.add_run('烧写口改为 USB-C；设计复查发现的问题及修改（含原因与依据）').font.size = Pt(12)

table([
    ['变更单号', 'MW-CR-002', '版本', 'v1.0'],
    ['项目', 'magic_RB（魔法棒家庭智能控制原型）', '变更类别', '设计更正 / 需求调整'],
    ['提出', '产品负责人（烧写口、复查要求）；设计复查（问题 #1–#4）', '日期', '2026-10-12'],
    ['记录人', '', '状态', '已实施（EDA v0.3），待审批'],
], widths=[2.4, 7.2, 2.0, 5.4], header=False)

h1('1. 变更概述')
para('本记录包含两部分：（1）烧写口按要求由裸焊盘改为 USB-C；（2）对硬件做逐项数据手册复查后发现的 4 个问题及其修改。'
     '每一项都写明：改了什么、为什么改、依据是什么、不改会怎样、影响哪些地方。')

h1('2. 变更清单（含原因）')
table([
    ['编号', '变更内容', '为什么要改', '依据', '不改的后果', '影响'],
    ['CR2-01', '烧写口：背面裸焊盘 TP1–TP4 → 先改 6 针 SH1.0 座 → 最终改为 USB-C（J10，主板背面，开口朝握柄侧壁）',
     '裸焊盘每次烧录要焊线或用探针，不方便；用户要求用 Type-C 接口；ESP32-S3 没有 SWD，不能用 ST-Link 一类烧录器，原生 USB 才是它的烧录口',
     '产品负责人要求（2026-10-12）；ESP32-S3 内置 USB-Serial/JTAG',
     '开发和售后每次烧录都要拆壳焊线',
     '新增 J10（TYPE-C-31-M-12）、CC 下拉 R22/R23；握柄侧壁需开孔；尾部 USB-C 仍只充电（PPT P55）'],
    ['CR2-02', 'UART0（TXD0/RXD0）引出到背面焊盘 TP5/TP6',
     'USB 是唯一烧录通道时，一旦固件把 USB 引脚占用或配置错，就无法再烧录（"变砖"）；串口是芯片固有的备用下载通道',
     'ESP32-S3 下载模式支持 UART0',
     '固件出错时只能更换主板', '新增 2 个测试焊盘，不进 BOM'],
    ['CR2-03', 'D4（B5819W）：烧写口 5V 经二极管并入充电输入 VBUS',
     '插上烧写线就能给板子供电/充电，不必再插尾部充电口；二极管防止尾部 5V 倒灌进电脑',
     'BQ24074 数据手册：VIN-DPM 仅在 EN2 = 低（USB 模式）时生效，本设计 EN2 = 高，二极管 0.4 V 压降不影响充电',
     '烧录时还要另外供电；两路 5V 直接并联会互相倒灌', '新增 D4'],
    ['CR2-04（复查 #1）', 'TPS63070 第 1 脚 PS/SYNC：接 GND → 改接 VSYS（高电平）',
     '原设计以为"接地 = 省电模式"，数据手册正好相反：接地 = 强制 PWM，接高 = 省电（PWM/PFM）模式。魔法棒大部分时间在待机，必须用省电模式',
     'TI SLVSC58B 引脚表："PS/SYNC: Pull to low for forced PWM, pull high for PWM/PFM (power save) mode"',
     '降压芯片在轻载时一直以 2.4 MHz 开关，待机电流多出几 mA，续航明显缩短',
     '原理图 P1；主板 PCB 局部重布'],
    ['CR2-05（复查 #2）', '红外接收头 U4：TSOP75438TR → TSOP75438TT（C2974212）',
     '同一型号后缀不同、安装朝向不同：TT 为顶视（正面朝上收光），TR 为侧视。前端板是板面朝前安装，需要顶视',
     'Vishay 文档 82494："TSOP75...TT - top view taped, TSOP75...TR - side view taped"',
     '接收头朝侧面，对着魔法棒按原遥控器时几乎收不到信号，"学习遥控器"功能失效',
     '前端板 U4 封装更换、重新布线；BOM 料号更新'],
    ['CR2-06（复查 #3）', '新增 R24 10 kΩ（TS → GND），默认不贴（DNP），不进 BOM',
     '充电芯片的 TS 脚必须接 10 kΩ NTC 才会充电；电池正式料号还没定，如果选到的电池不带 NTC，就把 R24 贴上代替',
     'TI SLUS810N："For applications that do not use the TS function, connect a 10-kΩ fixed resistor from TS to VSS"',
     '选到不带 NTC 的电池时整机完全不能充电，只能改板', '新增 R24 焊盘（J2 旁）'],
    ['CR2-07（复查 #4）', '新增 C23 100 nF（VBAT_ADC → GND）', '见第 3 节详细说明',
     'Espressif ESP-IDF ADC 文档建议在 ADC 输入端加 0.1 µF 电容', '电池电压读数偏低、跳动大，电量显示和低电保护不可靠', '新增 C23（R13/R14 旁）'],
    ['CR2-08', '文档更正：输入限流 488 mA → 462 mA',
     '数据手册里 500 mA 以下用的系数是 1525，不是 1610', 'TI SLUS810N：KILIM = 1525 AΩ（200–500 mA 档）',
     '无功能影响，仅数值记录不准', '硬件设计说明、原理图注释'],
    ['CR2-09', '布局调整：为 USB-C 腾位置移动 C2/C6/C8；去掉 U2 底部散热过孔；R22/R23 换位；R24 放到 J2 旁',
     'USB-C 的外壳插脚是通孔，会穿到顶面；U2 底部过孔挡住 USB-C 中间信号脚的出线；BQ24074 在 250 mA 充电时仅约 0.3 W 发热，不需要散热过孔；R24 放在 U2 旁会挡住 VSYS 走线通道',
     '布线与 DRC 结果', '无法布通或间距违规', '仅影响 PCB 布局，电路不变'],
    ['CR2-10', 'BOM 成本统计更正：339.68 → 341.29 元/台（100 台口径）',
     'EDA 导出 BOM 时把 C20 与 C3–C5、SW2 与 SW3 合并成一行，旧的成本脚本按位号查价漏掉了这几行；已改为按料号查价',
     'BOM 复核', '成本被低估约 1.6 元/台', '整机 BOM v0.2'],
], widths=[1.7, 3.0, 4.0, 3.2, 2.6, 2.5], fs=8)

h1('3. 为什么要加滤波电容 C23（详细说明）')
para('电池电压通过 R13、R14 两个 100 kΩ 电阻分压后送到 ESP32 的 ADC 引脚（IO1）。问题出在三个方面：')
bullet('信号源内阻太高：两个 100 kΩ 分压后，从 ADC 引脚看进去的等效内阻约 50 kΩ。ESP32 的 ADC 采样时，内部有一个采样电容需要在很短时间里充电；'
       '50 kΩ 的内阻来不及给它充满，读数会系统性偏低，而且采样越频繁偏差越大。')
bullet('板上噪声大：同一块板上有 2.4 MHz 开关的升降压芯片、红外发射时 200–300 mA 的脉冲电流、振动马达，这些都会耦合到高阻抗的分压点上，使读数来回跳。')
bullet('电池电压本身变化很慢（几分钟级），不需要快速响应。')
para('加一颗 100 nF 电容到地，相当于在 ADC 引脚前放一个"小水库"：采样时由电容直接给内部采样电容补电，读数不再偏低；'
     '同时与 50 kΩ 构成约 5 ms 的低通滤波，把开关噪声和脉冲干扰滤掉。5 ms 对电池电压监测完全够快。代价只是一颗 0402 电容（约 0.03 元）。')
para('不加的后果：电量百分比显示不准、跳变；低电量保护可能误触发（提前关机）或漏触发（电池过放）。')

h1('4. 实施与验证结果（EDA v0.3）')
table([
    ['检查项', '结果'],
    ['原理图 DRC（主板 4 页、尾板、前端板）', '0 错误 / 0 警告'],
    ['原理图网表 vs 设计表逐脚比对', '246 个上板引脚，0 差异（U3 第 1 脚已为 VSYS）'],
    ['PCB 焊盘网络逐脚比对', '主板 233 脚、尾板 24 脚、前端板 25 脚，0 差异'],
    ['PCB DRC（三块板）', '均 0 错误'],
    ['输出文件', 'v0.3 原理图 PDF、网表、Gerber、贴片坐标、装配与丝印图、3D STEP 已重新导出'],
    ['整机 BOM', '341.29 / 265.60 元/台（100 台 / 1000 台口径，含估算单价）'],
], widths=[6.0, 11.0])

h1('5. 仍需样机或结构确认的事项')
for t in [
    'IMU 模块用 3.3 V 从 3V3 脚反向供电，能否正常启动、是否倒灌（G1 实测）。',
    '烧写口 USB-C 距壳体外表面约 3 mm，标准线可能插不到底，侧壁开孔处需局部减薄或做沉台。',
    '主板背面有器件：内托需要避让开槽，贴片需双面工艺。',
    '三块板都没有螺丝孔，固定方式（卡槽 / 卡扣 / 点胶）由结构设计确定。',
    '红外线束经过天线一端，需沿远离天线的一侧走线，并做装壳后的无线测试。',
    '自动布线的电源回路需人工复核；红外发射距离、发射时电源跌落需实测。',
    '立创商城库存与交期未核对（如 3×6 轻触开关）。',
    'RGB 灯蓝色在 3.3 V 下可能偏暗，样机确认。',
]:
    bullet(t)

h1('6. 相关文档')
table([
    ['文档', '位置'],
    ['硬件设计说明 MW-HW-001 v0.3', '02_设计/02_硬件设计/01_设计说明/'],
    ['烧写指南 MW-FW-001', '03_开发/01_固件/'],
    ['结构包络与布局坐标 MW-ME-001 v0.3', '02_设计/03_结构设计/'],
    ['二阶段需求变更 MW-CR-001 v1.1', '01_需求/04_需求变更/'],
    ['数据手册：TI SLUS810N（BQ24074）、TI SLVSC58B（TPS63070）、Vishay 82494（TSOP752/754）', '各厂官网'],
], widths=[9.0, 8.0])

h1('7. 审批')
table([
    ['角色', '姓名', '意见', '签字', '日期'],
    ['产品负责人', '', '', '', ''],
    ['硬件负责人', '', '', '', ''],
    ['结构负责人', '', '', '', ''],
], widths=[3.4, 2.6, 5.2, 2.4, 2.4])

h1('修订记录')
table([
    ['版本', '日期', '修改内容', '修改人'],
    ['v1.0', '2026-10-12', '首次记录：烧写口改 USB-C；复查问题 #1–#4 修改；文档与 BOM 更正', ''],
], widths=[1.6, 2.4, 10.0, 2.4])

os.makedirs(OUT_DIR, exist_ok=True)
doc.save(OUT); print('saved', OUT)
