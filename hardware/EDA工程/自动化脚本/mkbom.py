"""Build consolidated system BOM (xlsx + md) and SBOM (CycloneDX 1.6 + SPDX 2.3) for magic_RB."""
import csv, io, json, uuid, datetime, os, sys
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

ROOT = 'E:/magic_RB'
BOMDIR = f'{ROOT}/02_设计/02_硬件设计/04_BOM'
SBOMDIR = f'{ROOT}/03_开发/03_SBOM'
NOW = datetime.datetime(2026, 10, 12, 0, 40, tzinfo=datetime.timezone(datetime.timedelta(hours=8)))

def read_eda_bom(path, board):
    txt = open(path, 'rb').read().decode('utf-16')
    rows = list(csv.DictReader(io.StringIO(txt), delimiter='\t'))
    for r in rows:
        r['Board'] = board
    return rows

main = read_eda_bom(f'{BOMDIR}/magic_RB_MainBoard_BOM_v0.4.csv', 'MainBoard')
tail = read_eda_bom(f'{BOMDIR}/magic_RB_TailBoard_BOM_v0.3.csv', 'TailBoard')
front = read_eda_bom(f'{BOMDIR}/magic_RB_FrontBoard_BOM_v0.3.csv', 'FrontBoard')
tail = tail + front

# PPT v0.4 P56-P61 budget (CNY, 100 pcs / 1000 pcs unit price) keyed by designator group
BUDGET = {
    'U1': (30.44, 29.14), 'U2': (16.70, 14.23), 'U3': (7.20, 6.59), 'L1': (5.50, 4.50),
    'C1,C2': (0.45, 0.32), 'C3,C4,C5': (0.65, 0.48), 'C6,C7': (0.30, 0.22),
    'C8,C9,C10': (0.30, 0.22), 'C11': (0.30, 0.22), 'C12,C13,C14,C15,C16,C17,C18,C19': (0.035, 0.025),
    'R1,R2': (0.025, 0.018), 'R15,R16': (0.025, 0.018), 'NTC1': (0.50, 0.35), 'J1': (1.60, 1.10),
    'D1': (0.85, 0.65), 'D2': (0.50, 0.35), 'Q1': (0.35, 0.25), 'D3': (0.25, 0.18), 'M1': (4.00, 3.00),
    'LED1': (0.60, 0.40), 'SW1': (0.50, 0.35), 'SW2': (0.35, 0.25), 'SW3': (0.35, 0.25), 'J2': (0.65, 0.45),
    'J3': (1.20, 0.90),
    'D3,D4': (0.25, 0.18), 'J10': (1.60, 1.10),
    # phase-2 IR (not in PPT budget) - rough estimates, NOT quoted
    'Q1,Q2': (0.35, 0.25), 'R17': (0.025, 0.018), 'C20': (0.65, 0.48), 'J8': (0.60, 0.45), 'J9': (0.60, 0.45),
    'LED2,LED3': (0.40, 0.30), 'R19,R20': (0.05, 0.03), 'R21': (0.025, 0.018), 'C21': (0.08, 0.06), 'C22': (0.035, 0.025),
    'U4': (3.50, 2.80),
}
ESTIMATED = {'D3,D4', 'J10', 'Q1,Q2', 'R17', 'C20', 'J8', 'J9', 'LED2,LED3', 'R19,R20', 'R21', 'C21', 'C22', 'U4'}
R_GENERIC = (0.025, 0.018)  # R3-R14 per piece
NOTES = {
    'J2': 'PPT 候选为 2pin；改 3pin(BAT+/NTC/GND) 以接电池包 NTC',
    'J3': 'IMU 4 线: 3V3/GND/IMU_TX/IMU_RX，接模块 IIC 侧 3V3 与串口侧 TX/RX，针序待实物确认',
    'J4': '新增：尾板 VBUS/GND 线束入口（PPT 归入 WIRE1，未列连接器）',
    'J5': '新增：振动马达线束连接器（PPT 未列）',
    'J6': '新增：尾板 VBUS/GND 线束出口（PPT 未列）',
    'C11': 'PPT 预算为 10uF；按 ESP32 EN RC 推荐值改为 1uF',
    'M1': '不上 PCB，固定于尾壳，焊线接 J5',
    'NTC1': '不上 PCB，贴电池包表面；若电池包自带 NTC 则删除',
    'U3': '+3V3 = 0.8 x (1 + 470k/150k) = 3.31 V',
    'U2': 'ICHG = 890/3.6k = 247 mA；IIN = 1610/3.3k = 488 mA',
    'J8': '二阶段新增：红外线束（主板底面），SH1.0 5P',
    'J9': '二阶段新增：红外线束（前端板背面）',
    'LED2,LED3': '二阶段新增：940 nm 红外发射，各串 10 Ω，峰值约 200–280 mA',
    'U4': '二阶段新增：38 kHz 顶视接收头 TSOP75438TT（TT=顶视；TR 为侧视，见 MW-CR-002），仅学习遥控时由 IO16 供电',
    'C12,C13,C14,C16,C17,C19,C23': '100 nF 去耦；C23 为 VBAT_ADC 滤波（MW-CR-002）',
    'Q1,Q2': 'Q1 马达驱动；Q2 二阶段红外驱动',
    'J10': '烧写口 USB-C（背面，板侧边出口，壳体侧壁开孔），与尾板 J1 同型号',
    'R22,R23': '烧写口 USB-C 的 CC 5.1 kΩ 下拉',
    'D3,D4': 'D3 马达续流；D4 烧写口 USB-C 5V 并入充电输入（防倒灌）',
}

BY_MPN = {'AO3401A': (0.10, 0.06), 'CL05B104KO5NNNC': (0.035, 0.025), 'CL21A226MAQNNNE': (0.65, 0.48), 'CL10A106KP8NNNC': (0.30, 0.22),
          'TS1101S-3x6x4.5': (0.35, 0.25), 'CL21A106KAYNNNE': (0.45, 0.32), 'GRM188R61E106KA73D': (0.30, 0.22)}

def budget_for(r):
    d = r['Designator']
    if r.get('Manufacturer Part') in BY_MPN:
        return BY_MPN[r['Manufacturer Part']]
    if d in BUDGET:
        return BUDGET[d]
    if d.startswith('R') and all(x.startswith('R') for x in d.split(',')):
        return R_GENERIC
    for ref in d.replace(' ', '').split(','):          # EDA 会把同料号合并成一行，逐个位号查
        for k, v in BUDGET.items():
            if ref in k.split(','):
                return v
    return (None, None)

OFFBOARD = [
    # designator, name, qty, mpn/spec, p100, p1000, note
    ('IMU1', '亚博六轴完整 IMU 模块 (24.6x31mm, UART/IIC)', 1, '高精度IMU姿态传感器-六轴版', 124.20, 124.20, '官网零售折算，无批量价；不在 EDA 中建模，仅经 J3 连接'),
    ('BAT1', '1S 3.7V 700mAh 锂聚合物软包 6x20x61mm（两线带保护板）+ MF52 10K NTC 自贴', 1, '602061 规格（待采购）', 22.00, 18.00, 'PH2.0 3P：1 红正极 / 2 NTC / 3 黑负极，线长约 100 mm'),
    ('WIRE1', '电池/IMU/按键/灯/马达/红外线束一套', 1, '待定', 4.00, 2.50, '红外 SH1.0 5P 线束为二阶段新增'),
    ('FIX1', 'M2 螺丝/垫片/绝缘片一套', 1, '待定', 2.50, 1.50, ''),
    ('PCB1', '主板 62x26 + 尾板 18x26 + 前端板 18x11 PCB', 1, '2 层 FR-4 1.6mm（待定）', 6.00, 3.00, '前端板为二阶段新增，PPT 预算未含'),
    ('PCBA1', '贴装/焊接/烧录', 1, '', 16.00, 8.00, ''),
    ('SHELL1', '握柄/内托/棒身/按帽', 1, '', 55.00, 20.00, ''),
    ('ASSY1', '装配与功能测试', 1, '', 18.00, 10.00, ''),
    ('PACK1', '包装/说明书/USB 线', 1, '', 8.00, 5.00, ''),
]

# ---------------- xlsx ----------------
wb = Workbook()
ws = wb.active
ws.title = '整机BOM'
hdr = ['序号', '板/类别', '位号', '数量', '器件/说明', '值', '封装', '制造商料号', '制造商', '立创编号',
       '上 PCB', '100台单价(元)', '1000台单价(元)', '1000台小计(元)', '备注']
ws.append(hdr)
n = 0
tot100 = tot1000 = 0.0
for r in main + tail:
    n += 1
    q = int(r['Quantity'])
    p100, p1000 = budget_for(r)
    pcb = '否' if r['Designator'] in ('M1', 'NTC1') else '是'
    sub = round(q * p1000, 3) if p1000 is not None else None
    if p100 is not None:
        tot100 += q * p100; tot1000 += q * p1000
    note = NOTES.get(r['Designator'], '')
    if r['Designator'] in ESTIMATED:
        note = (note + '；' if note else '') + '单价为估算，未询价'
    ws.append([n, r['Board'], r['Designator'], q, r['Comment'], r['Value'], r['Footprint'], r['Manufacturer Part'],
               r['Manufacturer'], r['Supplier Part'], pcb, p100, p1000, sub, note])
for d, name, q, mpn, p100, p1000, note in OFFBOARD:
    n += 1
    tot100 += q * p100; tot1000 += q * p1000
    ws.append([n, '非PCB/加工', d, q, name, '', '', mpn, '', '', '否', p100, p1000, q * p1000, note])
ws.append([])
ws.append(['', '', '', '', '合计（良率前，元/台）', '', '', '', '', '', '', round(tot100, 2), round(tot1000, 2), '', '一阶段对照 PPT P63：332.57 / 259.04；差额为二阶段红外（估算）'])
ws.append(['', '', '', '', 'TP1-TP6 为裸焊盘、R24 为预留不贴（DNP），均不进 BOM；新增 J4/J5/J6 未在 PPT 预算中（单价为空）'])
bold = Font(bold=True, color='FFFFFF')
for c in ws[1]:
    c.font = bold; c.fill = PatternFill('solid', fgColor='305496'); c.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
widths = [6, 11, 26, 6, 34, 14, 30, 24, 20, 12, 7, 12, 12, 12, 50]
for i, w in enumerate(widths, 1):
    ws.column_dimensions[get_column_letter(i)].width = w
ws.freeze_panes = 'A2'

ws2 = wb.create_sheet('说明')
for line in [
    ['magic_RB 整机 BOM v0.3（含二阶段红外、IMU 电源开关）', ''],
    ['生成日期', '2026-10-11'],
    ['来源', 'EDA 工程 magic_RB (MainBoard_SCH / TailBoard_SCH) 导出 BOM + PPT v0.4 P56-P61 非 PCB 项预算'],
    ['价格口径', 'PPT v0.4 预算价（美元按 7.2 汇率、1.15 落地系数），未询价，不是下单价'],
    ['状态', '三块板原理图与 PCB DRC 均 0 错误，已布线铺铜；打样前需 G3 布局评审'],
    ['版本规则', 'BOM 版本随 EDA 工程版本，改料号/值必须先改原理图再重新导出'],
]:
    ws2.append(line)
ws2.column_dimensions['A'].width = 14; ws2.column_dimensions['B'].width = 100
wb.save(f'{BOMDIR}/magic_RB_整机BOM_v0.3.xlsx')
print('BOM totals', round(tot100, 2), round(tot1000, 2))

# ---------------- SBOM ----------------
def purl_lcsc(r):
    return None

hw = []
for r in main + tail:
    hw.append({
        'type': 'device',
        'bom-ref': f"hw-{r['Board']}-{r['Designator'].split(',')[0]}",
        'name': r['Manufacturer Part'],
        'supplier': {'name': r['Manufacturer'] or 'unknown'},
        'description': f"{r['Board']} {r['Designator']} x{r['Quantity']} {r['Value']}",
        'properties': [
            {'name': 'magic_rb:designator', 'value': r['Designator']},
            {'name': 'magic_rb:quantity', 'value': r['Quantity']},
            {'name': 'magic_rb:footprint', 'value': r['Footprint']},
            {'name': 'magic_rb:lcsc', 'value': r['Supplier Part']},
            {'name': 'magic_rb:board', 'value': r['Board']},
        ],
    })
hw.append({'type': 'device', 'bom-ref': 'hw-IMU1', 'name': 'Yahboom 6-axis IMU module (高精度IMU姿态传感器-六轴版)',
           'supplier': {'name': 'Yahboom (亚博智能)'}, 'description': 'Complete IMU module, onboard 32-bit 72MHz MCU, UART 115200 / IIC 0x23',
           'properties': [{'name': 'magic_rb:designator', 'value': 'IMU1'}]})

# Software / firmware components planned for the prototype (from PPT v0.4 P6, P13, P22, P27-28, P48)
SW = [
    # bom-ref, type, name, version, supplier, license, purl, scope/status, note
    ('fw-magic-rb', 'firmware', 'magic_RB wand firmware', '1.0.0', 'magic_RB project', None, None, 'required',
     'ESP32-S3 Arduino firmware: IMU UART 100 Hz, key state machine, LED/vibration, power/deep sleep, BLE GATT + app-level pairing, RMT IR learn/send, on-device DTW gesture recognition, LittleFS gesture/IR library (03_开发/01_固件/magic_rb_fw)'),
    ('sw-arduino-esp32', 'framework', 'Arduino core for ESP32 (arduino-esp32)', '3.3.10', 'Espressif Systems', 'LGPL-2.1-or-later', 'pkg:github/espressif/arduino-esp32@3.3.10', 'required', 'Arduino framework; libraries used: BLE, Preferences, LittleFS, RMT HAL'),
    ('sw-esp-idf', 'framework', 'ESP-IDF (bundled in arduino-esp32 libs)', '5.5.4', 'Espressif Systems', 'Apache-2.0', 'pkg:github/espressif/esp-idf@v5.5.4', 'required', 'SoC SDK incl. bootloader, drivers (esp32s3-libs 3.3.10)'),
    ('sw-freertos', 'library', 'FreeRTOS (ESP-IDF port)', 'bundled with ESP-IDF 5.5.4', 'Amazon / Espressif', 'MIT', 'pkg:github/espressif/esp-idf@v5.5.4#components/freertos', 'required', ''),
    ('sw-nimble', 'library', 'Apache NimBLE (ESP-IDF component)', 'bundled with ESP-IDF 5.5.4', 'Apache Software Foundation / Espressif', 'Apache-2.0', 'pkg:github/espressif/esp-nimble', 'required', 'BLE stack used by Arduino BLE library (CONFIG_BT_NIMBLE_ENABLED=y)'),
    ('sw-littlefs', 'library', 'LittleFS (esp_littlefs)', 'bundled with arduino-esp32 3.3.10', 'littlefs-project / joltwallet', 'BSD-3-Clause', 'pkg:github/joltwallet/esp_littlefs', 'required', 'Gesture and IR code storage'),
    ('sw-mbedtls', 'library', 'Mbed TLS (ESP-IDF component)', 'bundled with ESP-IDF 5.5.4', 'Trusted Firmware / Espressif', 'Apache-2.0', 'pkg:github/espressif/mbedtls', 'required', 'BLE LE Secure Connections crypto'),
    ('sw-esp-rom', 'firmware', 'ESP32-S3 ROM bootloader & ROM code', 'silicon rev TBD', 'Espressif Systems', None, None, 'required', 'Mask ROM in ESP32-S3R8; proprietary'),
    ('fw-imu-module', 'firmware', 'Yahboom IMU module firmware', 'read via cmd 0x80 (G1)', 'Yahboom (亚博智能)', None, None, 'required', 'Closed binary on module MCU; version to be recorded per sample'),
    ('app-magic-rb', 'application', 'magic_RB mobile APP', '1.0.0', 'magic_RB project', None, None, 'required', 'Flutter APP: pairing, gesture drawing, IR learning, demo/train/validate, gesture library (03_开发/02_APP/magic_rb_app)'),
    ('sw-flutter', 'framework', 'Flutter SDK', '3.47.7', 'Google', 'BSD-3-Clause', 'pkg:github/flutter/flutter@3.47.7', 'required', 'Dart 3.13.5'),
    ('sw-flutter-blue-plus', 'library', 'flutter_blue_plus', '1.36.8', 'chipweinberger', 'BSD-3-Clause', 'pkg:pub/flutter_blue_plus@1.36.8', 'required', 'BLE client'),
    ('sw-shared-preferences', 'library', 'shared_preferences', '2.5.6', 'Flutter team', 'BSD-3-Clause', 'pkg:pub/shared_preferences@2.5.6', 'required', 'Local storage (token, gesture shapes, logs)'),
    ('sw-permission-handler', 'library', 'permission_handler', '11.4.0', 'Baseflow', 'MIT', 'pkg:pub/permission_handler@11.4.0', 'required', 'Android 12+ Bluetooth permissions'),
    ('tool-numpy', 'library', 'NumPy', 'dev only', 'NumPy developers', 'BSD-3-Clause', 'pkg:pypi/numpy', 'excluded', 'gesture_lab.py offline algorithm verification; not shipped'),
    ('tool-pyserial', 'library', 'pySerial', '3.5', 'pySerial developers', 'BSD-3-Clause', 'pkg:pypi/pyserial@3.5', 'excluded', 'record_gestures.py data capture; not shipped'),
    ('ph2-home-assistant', 'application', 'Home Assistant', 'TBD', 'Open Home Foundation', 'Apache-2.0', 'pkg:github/home-assistant/core', 'excluded', 'Gateway path kept as interface only (Q8); not in this phase'),
]
sw = []
for ref, typ, name, ver, sup, lic, purl, scope, note in SW:
    c = {'type': typ, 'bom-ref': ref, 'name': name, 'version': ver, 'supplier': {'name': sup}, 'scope': scope,
         'description': note}
    if lic:
        c['licenses'] = [{'license': {'id': lic}}]
    if purl:
        c['purl'] = purl
    sw.append(c)

deps = [
    {'ref': 'magic-rb-wand', 'dependsOn': ['fw-magic-rb', 'hw-MainBoard-U1', 'hw-IMU1', 'fw-imu-module', 'app-magic-rb']},
    {'ref': 'fw-magic-rb', 'dependsOn': ['sw-arduino-esp32', 'sw-esp-idf', 'sw-freertos', 'sw-nimble', 'sw-littlefs', 'sw-mbedtls']},
    {'ref': 'app-magic-rb', 'dependsOn': ['sw-flutter', 'sw-flutter-blue-plus', 'sw-shared-preferences', 'sw-permission-handler']},
    {'ref': 'sw-arduino-esp32', 'dependsOn': ['sw-esp-idf']},
    {'ref': 'sw-esp-idf', 'dependsOn': ['sw-esp-rom']},
]
cdx = {
    'bomFormat': 'CycloneDX', 'specVersion': '1.6',
    'serialNumber': 'urn:uuid:' + str(uuid.uuid5(uuid.NAMESPACE_URL, 'magic_RB/sbom/v0.4')),
    'version': 1,
    'metadata': {
        'timestamp': NOW.isoformat(),
        'lifecycles': [{'phase': 'design'}],
        'tools': {'components': [{'type': 'application', 'name': 'EasyEDA Pro', 'version': '3.2.181'}, {'type': 'application', 'name': 'arduino-cli', 'version': '1.5.1'}]},
        'component': {'type': 'device', 'bom-ref': 'magic-rb-wand', 'name': 'magic_RB (MagicWand home-control prototype)',
                      'version': '0.2', 'description': 'MainBoard 62x26 + TailBoard 18x26 + FrontBoard 18x11 (IR), ESP32-S3 + 6-axis IMU module'},
        'properties': [
            {'name': 'magic_rb:status', 'value': 'firmware 1.0.0 and APP 1.0.0 written; software versions pinned from arduino-esp32 3.3.10 / pubspec.lock'},
            {'name': 'magic_rb:source', 'value': 'MagicWand_Design_Review_v04_PCB_Delivered.pptx + EDA BOM export 2026-10-11'},
        ],
    },
    'components': sw + hw,
    'dependencies': deps,
}
os.makedirs(SBOMDIR, exist_ok=True)
json.dump(cdx, open(f'{SBOMDIR}/magic_RB_SBOM_v0.4.cdx.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=2)

# SPDX 2.3 (software part only)
pk = []
rels = [{'spdxElementId': 'SPDXRef-DOCUMENT', 'relationshipType': 'DESCRIBES', 'relatedSpdxElement': 'SPDXRef-fw-magic-rb'}]
for ref, typ, name, ver, sup, lic, purl, scope, note in SW:
    p = {'SPDXID': 'SPDXRef-' + ref, 'name': name, 'versionInfo': ver, 'supplier': f'Organization: {sup}',
         'downloadLocation': 'NOASSERTION', 'filesAnalyzed': False,
         'licenseConcluded': lic or 'NOASSERTION', 'licenseDeclared': lic or 'NOASSERTION',
         'copyrightText': 'NOASSERTION', 'comment': f'scope={scope}; {note}',
         'primaryPackagePurpose': {'firmware': 'FIRMWARE', 'application': 'APPLICATION', 'framework': 'FRAMEWORK'}.get(typ, 'LIBRARY')}
    if purl:
        p['externalRefs'] = [{'referenceCategory': 'PACKAGE-MANAGER', 'referenceType': 'purl', 'referenceLocator': purl}]
    pk.append(p)
for d in ['sw-arduino-esp32', 'sw-esp-idf', 'sw-freertos', 'sw-nimble', 'sw-littlefs', 'sw-mbedtls']:
    rels.append({'spdxElementId': 'SPDXRef-fw-magic-rb', 'relationshipType': 'DEPENDS_ON', 'relatedSpdxElement': 'SPDXRef-' + d})
spdx = {
    'spdxVersion': 'SPDX-2.3', 'dataLicense': 'CC0-1.0', 'SPDXID': 'SPDXRef-DOCUMENT',
    'name': 'magic_RB-software-v0.4',
    'documentNamespace': 'https://magic-rb.local/spdx/' + str(uuid.uuid5(uuid.NAMESPACE_URL, 'magic_RB/spdx/v0.4')),
    'creationInfo': {'created': NOW.astimezone(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'creators': ['Organization: magic_RB project', 'Tool: manual-design-phase']},
    'packages': pk, 'relationships': rels,
}
json.dump(spdx, open(f'{SBOMDIR}/magic_RB_SBOM_v0.4.spdx.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=2)

# human-readable SBOM table
with open(f'{SBOMDIR}/magic_RB_SBOM清单_v0.4.csv', 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.writer(f)
    w.writerow(['bom-ref', '类型', '名称', '版本', '供应方', '许可证', 'purl', '范围(required/optional/excluded)', '说明'])
    for row in SW:
        w.writerow([row[0], row[1], row[2], row[3], row[4], row[5] or '待确认', row[6] or '', row[7], row[8]])
print('SBOM components:', len(sw), 'software,', len(hw), 'hardware')
