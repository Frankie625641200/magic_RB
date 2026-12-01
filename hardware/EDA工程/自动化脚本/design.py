# magic_RB schematic spec: parts, placement (sch units 0.01in) and pin->net map.
# 'NC' marks a no-connect pin. Pins not listed are left untouched.
LIB = '0819f05c4eef4c71ace90d822a990e87'

DEV = {
    'ESP32S3':  ('f1c4b28a063f4c649ca8e2a2600c5103', 'ESP32-S3-WROOM-1-N8R8', 'C2913201'),
    'BQ24074':  ('545dcdc0f45c4d469fd830849b0edb06', 'BQ24074RGTR', 'C54313'),
    'TPS63070': ('4e262f00c2f944d3a07b8f91cd807987', 'TPS63070RNMR', 'C109322'),
    'XFL4020':  ('a7dc98f6289742328a47f81ba9c761cc', 'XFL4020-152MEC', 'C3033018'),
    'USBLC6':   ('1e5e214711544da8ba71fb2137ae703f', 'USBLC6-2SC6', 'C2687116'),
    'AO3400A':  ('2b6cc05daeb34c16b9e00706a375fc9f', 'AO3400A', 'C20917'),
    'AO3401A':  ('be56508f80684877b262e15e4d50e175', 'AO3401A', 'C15127'),
    'B5819W':   ('a926913d8d4b4b0cae2a53a172310499', 'B5819W SL', 'C8598'),
    'SMF5V0A':  ('cf6eb41ce32746b9ac7665f10362fbe0', 'SMF5.0A', 'C2980403'),
    'USBC16':   ('74d31c19993b4b9581f3175a7da4b280', 'TYPE-C-31-M-12', 'C165948'),
    'LED_RGB':  ('9a999a79aafa43299f4721e50498689b', '19-237/R6GHBHC-A01/2T', 'C60105'),
    'SW6x6':    ('4c358ff6e32a4de39f4eef4631790b6a', 'TS-1102S-C-C-B', 'C381039'),
    'SW3x6':    ('6c2c2e85180a4ee687ad58f789a91650', 'TS1101S-3x6x4.5', 'C51927176'),
    'PH2':      ('8b3254ac4be443308ea573964f926d8c', 'B2B-PH-K-S', 'C20504437'),
    'PH3':      ('2e395411b8fd488cbaa2adf16a6c497c', 'B3B-PH-K-S(LF)(SN)', 'C131339'),
    'PH4':      ('f898a8990c3745afb9131ee4b75c6ffb', 'B4B-PH-K-S(LF)(SN)', 'C160257'),
    'HDR4':     ('9b540f58c6ad4e26b03d1a299cfb1108', 'PZ254V-11-04P', 'C2691448'),
    'TPAD':     ('f7f48ef6122a4635b7b68eb6bf51c040', 'RCT-0C', 'C22420293'),
    'SH5':      ('01d102243df444baad80fb63a39d0ce9', 'SM05B-SRSS-TB(LF)(SN)', 'C136657'),
    'SH6':      ('74e15eff9acc49bf8ccc39c421fb4a6f', 'SM06B-SRSS-TB(LF)(SN)', 'C160405'),
    'IRLED':    ('77efde0ec02146feb2bfe31923814810', 'IR204C-A', 'C2936547'),
    'IRRX':     ('c76d84d6c49d480d98a9a8f3a893ffa4', 'IRM-H638T/TR2', 'C91447'),
    'TSOP':     ('bdf3af116c8e41b19c851ba76f869c57', 'TSOP75438TR', 'C554017'),
    'TSOPTT':   ('e15829ace76146fe88c962728ca80ddd', 'TSOP75438TT', 'C2974212'),
    'R10R_1206':('8f59f44467964f3188eb53cf34d876dd', '1206W4F100JT5E', 'C17903'),
    'C4u7_0603':('9d6a8d9b94504b8e8615128aa8b87628', 'CL10A475KO8NNNC', 'C19666'),
    'NTC10K':   ('cb6cfd2a1c4a4da698f7ec2e8fe841e8', 'MF52A103J3435', 'C5439713'),
    'MOTOR':    ('f22a7ed08cb64fdf9738c62b38664c1a', 'LCM1027A2445F', 'C2759984'),
    'C10u25_0805': ('8c1f4a9e9d204b148b36ce719c891bd1', 'CL21A106KAYNNNE', 'C15850'),
    'C22u_0805':   ('159c3da60be9490abf4e97599788a0d5', 'CL21A226MAQNNNE', 'C45783'),
    'C10u25_0603': ('1bd93f3f3a6b4a31a4c2a7fb1f4fc99c', 'GRM188R61E106KA73D', 'C344022'),
    'C10u_0603':   ('80646d555bcf4558bdde69f7f0e5dc8d', 'CL10A106KP8NNNC', 'C19702'),
    'C1u_0603':    ('f4744ff7405a46a48e360c2c6fadeca3', 'CL10A105KB8NNNC', 'C15849'),
    'C100n_0402':  ('87bb635d0b2f489a9f60e7cd225beb3c', 'CL05B104KO5NNNC', 'C1525'),
    'R5k1':  ('ef1f93374e0c4079b48a2d1a3cec8f6b', '0402WGF5101TCE', 'C25905'),
    'R10k':  ('c3b9baa5ef2e4070a4c0f9e9cd04fe6e', '0402WGF1002TCE', 'C25744'),
    'R1k':   ('65abbad5fa864933b552e0f016ece0db', '0402WGF1001TCE', 'C11702'),
    'R100k': ('acc294b6661948399f609b41c77ed19f', '0402WGF1003TCE', 'C25741'),
    'R100':  ('372a75f52e5c428bb7d965aa9a4dec67', '0402WGF1000TCE', 'C25076'),
    'R0':    ('b4609725881a44fab1d65d4001f053a7', '0402WGF0000TCE', 'C17168'),
    'R3k6':  ('f446d325c30845749f0c51643e72bf71', '0402WGF3601TCE', 'C25891'),
    'R3k3':  ('3b2a470a6e0346ed9b3b7b6bbdb39df9', '0402WGF3301TCE', 'C25890'),
    'R470k': ('db3c2927cb334afb880db5a5d3593e27', '0402WGF4703TCE', 'C25790'),
    'R150k': ('1fa20e02b8014bfaadc6798896e810d9', '0402WGF1503TCE', 'C25755'),
}

PAGES = {
    'P1_Power': 'fce1060276f7df1a',
    'P2_MCU': '744cf43298f450e0',
    'P3_IMU_IO': 'a6ad56d5efd63fdb',
    'TAIL_P1': '86823c88eb453da0',
    'P4_IR': '55bca016ec9900fd',
    'FRONT_P1': '77e1024b87668170',
}

POWER_NETS = {'VBUS', 'VSYS', 'VBAT', '+3V3'}
GND_NETS = {'GND'}

def P(ref, dev, x, y, rot, value, nets, bom=True, pcb=True, note=''):
    return dict(ref=ref, dev=dev, x=x, y=y, rot=rot, value=value, nets=nets, bom=bom, pcb=pcb, note=note)

def cap(ref, dev, x, top, value, y=420):
    # rot 90: pin1 at top, pin2 at bottom
    return P(ref, dev, x, y, 90, value, {'1': top, '2': 'GND'})

def res(ref, dev, x, y, top, bot, value, rot=90):
    return P(ref, dev, x, y, rot, value, {'1': top, '2': bot})

SPEC = {}

# ---------------- MainBoard / P1_Power ----------------
SPEC['P1_Power'] = [
    P('J4', 'PH2', 120, 640, 0, 'VBUS_IN', {'1': 'VBUS', '2': 'GND'}, note='from TailBoard J6'),
    P('U2', 'BQ24074', 400, 620, 0, 'BQ24074RGTR', {
        '1': 'BAT_NTC', '2': 'VBAT', '3': 'VBAT', '4': 'GND', '5': 'VSYS', '6': 'GND',
        '7': 'PGOOD_N', '8': 'GND', '9': 'CHG_N', '10': 'VSYS', '11': 'VSYS', '12': 'ILIM',
        '13': 'VBUS', '14': 'NC', '15': 'NC', '16': 'ISET', '17': 'GND'}),
    P('U3', 'TPS63070', 830, 620, 0, 'TPS63070RNMR', {
        '1': 'VSYS', '2': 'NC', '3': 'VAUX', '4': 'GND', '5': 'FB', '6': 'NC', '7': '+3V3',
        '9': 'SW2', '10': 'GND', '11': 'SW1', '12': 'VSYS', '14': 'VSYS', '15': 'GND'}),
    cap('C1', 'C10u25_0805', 100, 'VBUS', '10uF/25V 0805'),
    cap('C16', 'C100n_0402', 165, 'VBUS', '100nF'),
    res('R3', 'R3k6', 230, 420, 'ISET', 'GND', '3.6k 1%'),
    res('R4', 'R3k3', 295, 420, 'ILIM', 'GND', '3.3k 1%'),
    cap('C6', 'C10u25_0603', 360, 'VSYS', '10uF/25V 0603'),
    cap('C8', 'C10u_0603', 425, 'VBAT', '10uF 0603'),
    cap('C2', 'C10u25_0805', 490, 'VSYS', '10uF/25V 0805'),
    cap('C7', 'C10u25_0603', 555, 'VSYS', '10uF/25V 0603'),
    cap('C17', 'C100n_0402', 620, 'VSYS', '100nF'),
    cap('C14', 'C100n_0402', 685, 'VAUX', '100nF'),
    cap('C3', 'C22u_0805', 750, '+3V3', '22uF 0805'),
    cap('C4', 'C22u_0805', 815, '+3V3', '22uF 0805'),
    cap('C5', 'C22u_0805', 880, '+3V3', '22uF 0805'),
    res('R5', 'R470k', 945, 420, '+3V3', 'FB', '470k 1%'),
    res('R6', 'R150k', 1010, 420, 'FB', 'GND', '150k 1%'),
    P('L1', 'XFL4020', 700, 230, 0, '1.5uH XFL4020', {'1': 'SW1', '2': 'SW2'}),
    P('J2', 'PH3', 140, 230, 0, 'BATTERY', {'1': 'VBAT', '2': 'BAT_NTC', '3': 'GND'}, note='1S 600mAh pack w/ NTC'),
    P('NTC1', 'NTC10K', 270, 230, 0, '10k B3435', {'1': 'BAT_NTC', '2': 'GND'}, pcb=False, note='mounted on battery pack'),
    res('R13', 'R100k', 420, 240, 'VBAT', 'VBAT_ADC', '100k 1%'),
    res('R14', 'R100k', 490, 240, 'VBAT_ADC', 'GND', '100k 1%'),
    cap('C23', 'C100n_0402', 560, 'VBAT_ADC', '100nF', y=240),
    P('R24', 'R10k', 620, 240, 90, '10k DNP', {'1': 'BAT_NTC', '2': 'GND'}, bom=False, note='DNP: fit only if battery pack has no NTC'),
]

# ---------------- MainBoard / P2_MCU ----------------
esp = {'1': 'GND', '2': '+3V3', '3': 'EN', '4': 'KEY_CAP', '5': 'LED_R', '6': 'LED_G', '7': 'LED_B',
       '8': 'MOTOR_PWM', '9': 'IR_RX_PWR', '10': 'IMU_RX', '11': 'IMU_TX', '12': 'NC', '13': 'USB_DN',
       '14': 'USB_DP', '17': 'CHG_N', '18': 'PGOOD_N', '27': 'BOOT', '36': 'UART0_RX', '37': 'UART0_TX', '38': 'IR_TX', '39': 'VBAT_ADC',
       '40': 'GND', '41': 'GND', '23': 'IR_RX'}
for n in [15, 16] + [19, 20, 21, 22, 24, 25, 26] + list(range(28, 36)):
    esp[str(n)] = 'NC'
esp['19'] = 'IMU_EN'   # IO11: IMU 电源开关（高 = 上电），MW-CR-003
SPEC['P2_MCU'] = [
    P('U1', 'ESP32S3', 560, 470, 0, 'ESP32-S3-WROOM-1-N8R8', esp),
    cap('C9', 'C10u_0603', 120, '+3V3', '10uF 0603', y=680),
    cap('C12', 'C100n_0402', 185, '+3V3', '100nF', y=680),
    cap('C13', 'C100n_0402', 250, '+3V3', '100nF', y=680),
    res('R7', 'R10k', 120, 470, '+3V3', 'EN', '10k'),
    cap('C11', 'C1u_0603', 185, 'EN', '1uF 0603', y=470),
    P('SW3', 'SW3x6', 270, 300, 0, 'RESET', {'1': 'EN', '2': 'GND'}),
    P('SW2', 'SW3x6', 900, 560, 0, 'BOOT', {'1': 'BOOT', '2': 'GND'}),
    P('TP1', 'TPAD', 1060, 380, 0, 'USB VBUS pad', {'1': 'VBUS_DBG'}, bom=False, note='USB service pad'),
    P('TP2', 'TPAD', 1060, 340, 0, 'USB D- pad', {'1': 'USB_DN_C'}, bom=False, note='USB service pad'),
    P('TP3', 'TPAD', 1060, 300, 0, 'USB D+ pad', {'1': 'USB_DP_C'}, bom=False, note='USB service pad'),
    P('TP4', 'TPAD', 1060, 260, 0, 'USB GND pad', {'1': 'GND'}, bom=False, note='USB service pad'),
    P('D1', 'USBLC6', 860, 300, 0, 'USBLC6-2SC6', {'1': 'USB_DP_C', '6': 'USB_DP_C', '3': 'USB_DN_C', '4': 'USB_DN_C', '5': 'VBUS_DBG', '2': 'GND'}),
    res('R15', 'R0', 700, 260, 'USB_DN', 'USB_DN_C', '0R', rot=0),
    res('R16', 'R0', 700, 225, 'USB_DP', 'USB_DP_C', '0R', rot=0),
    cap('C19', 'C100n_0402', 990, 'VBUS_DBG', '100nF', y=240),
    P('J10', 'USBC16', 980, 640, 0, 'USB-C FLASH', {
        'A1B12': 'GND', 'B1A12': 'GND', 'A4B9': 'VBUS_DBG', 'B4A9': 'VBUS_DBG', 'A5': 'CC1_DBG', 'B5': 'CC2_DBG',
        'A6': 'USB_DP_C', 'B6': 'USB_DP_C', 'A7': 'USB_DN_C', 'B7': 'USB_DN_C', 'A8': 'NC', 'B8': 'NC',
        '1': 'GND', '2': 'GND', '3': 'GND', '4': 'GND'}, note='USB-C on bottom side, side-wall opening'),
    res('R22', 'R5k1', 860, 300, 'CC1_DBG', 'GND', '5.1k 1%'),
    res('R23', 'R5k1', 900, 300, 'CC2_DBG', 'GND', '5.1k 1%'),
    P('TP5', 'TPAD', 800, 600, 0, 'UART0 TX pad', {'1': 'UART0_TX'}, bom=False, note='UART0 rescue pad'),
    P('TP6', 'TPAD', 800, 570, 0, 'UART0 RX pad', {'1': 'UART0_RX'}, bom=False, note='UART0 rescue pad'),
    P('D4', 'B5819W', 900, 330, 0, 'B5819W', {'1': 'VBUS', '2': 'VBUS_DBG'}, note='prog 5V -> charger input OR-ing'),
]

# ---------------- MainBoard / P3_IMU_IO ----------------
SPEC['P3_IMU_IO'] = [
    P('J3', 'PH4', 160, 620, 0, 'IMU 6-axis module', {'1': 'IMU_5V', '2': 'GND', '3': 'IMU_TX', '4': 'IMU_RX'}, note='to module serial row 5V/GND/TX/RX'),
    cap('C10', 'C10u_0603', 300, 'IMU_5V', '10uF 0603', y=620),
    cap('C15', 'C100n_0402', 365, 'IMU_5V', '100nF', y=620),
    P('Q3', 'AO3401A', 300, 700, 0, 'AO3401A', {'1': 'IMU_PG', '2': 'VSYS', '3': 'IMU_5V'}, note='IMU power switch, high-side'),
    P('Q4', 'AO3400A', 400, 700, 0, 'AO3400A', {'1': 'IMU_EN', '2': 'GND', '3': 'IMU_PG'}),
    res('R25', 'R100k', 350, 700, 'VSYS', 'IMU_PG', '100k'),
    res('R26', 'R100k', 450, 700, 'IMU_EN', 'GND', '100k'),
    P('SW1', 'SW6x6', 650, 620, 0, 'CAPTURE KEY', {'1': 'KEY_CAP', '4': 'GND', '2': 'NC', '3': 'NC'}),
    cap('C18', 'C100n_0402', 820, 'KEY_CAP', '100nF', y=620),
    P('LED1', 'LED_RGB', 200, 350, 0, 'RGB CA', {'4': '+3V3', '1': 'LED_R_K', '2': 'LED_G_K', '3': 'LED_B_K'}),
    res('R8', 'R1k', 480, 380, 'LED_R', 'LED_R_K', '1k', rot=0),
    res('R9', 'R1k', 480, 330, 'LED_G', 'LED_G_K', '1k', rot=0),
    res('R10', 'R1k', 480, 280, 'LED_B', 'LED_B_K', '1k', rot=0),
    res('R11', 'R100', 680, 330, 'MOTOR_PWM', 'MOT_G', '100R', rot=0),
    res('R12', 'R100k', 760, 265, 'MOT_G', 'GND', '100k'),
    P('Q1', 'AO3400A', 850, 330, 0, 'AO3400A', {'1': 'MOT_G', '2': 'GND', '3': 'MOT_N'}),
    P('D3', 'B5819W', 980, 460, 0, 'B5819W', {'1': '+3V3', '2': 'MOT_N'}),
    P('J5', 'PH2', 1080, 340, 0, 'MOTOR', {'1': '+3V3', '2': 'MOT_N'}),
    P('M1', 'MOTOR', 1000, 220, 0, '3V flat motor', {'2': '+3V3', '1': 'MOT_N'}, pcb=False, note='in tail shell, wired to J5'),
]

# ---------------- MainBoard / P4_IR (phase 2) ----------------
SPEC['P4_IR'] = [
    P('Q2', 'AO3400A', 600, 450, 0, 'AO3400A', {'1': 'IR_G', '2': 'GND', '3': 'IR_K'}),
    res('R17', 'R100', 480, 450, 'IR_TX', 'IR_G', '100R', rot=0),
    res('R18', 'R100k', 540, 380, 'IR_G', 'GND', '100k'),
    cap('C20', 'C22u_0805', 760, 'VSYS', '22uF 0805', y=560),
    P('J8', 'SH5', 900, 470, 0, 'IR harness to FrontBoard', {'1': 'VSYS', '2': 'IR_K', '3': 'GND', '4': 'IR_RX_PWR', '5': 'IR_RX', '6': 'NC', '7': 'NC'}, note='SH1.0 5P, bottom side'),
]

# ---------------- FrontBoard / P1 (phase 2) ----------------
SPEC['FRONT_P1'] = [
    P('J9', 'SH5', 150, 450, 0, 'IR harness to MainBoard', {'1': 'VSYS', '2': 'IR_K', '3': 'GND', '4': 'IR_RX_PWR', '5': 'IR_RX', '6': 'NC', '7': 'NC'}),
    res('R19', 'R10R_1206', 400, 600, 'VSYS', 'IR_A1', '10R 1206'),
    res('R20', 'R10R_1206', 480, 600, 'VSYS', 'IR_A2', '10R 1206'),
    P('LED2', 'IRLED', 400, 480, 90, 'IR 940nm', {'2': 'IR_A1', '1': 'IR_K'}),
    P('LED3', 'IRLED', 480, 480, 90, 'IR 940nm', {'2': 'IR_A2', '1': 'IR_K'}),
    res('R21', 'R100', 400, 300, 'IR_RX_PWR', 'RX_VCC', '100R', rot=0),
    cap('C21', 'C4u7_0603', 500, 'RX_VCC', '4.7uF', y=250),
    cap('C22', 'C100n_0402', 560, 'RX_VCC', '100nF', y=250),
    P('U4', 'TSOPTT', 720, 300, 0, 'TSOP75438TT 38kHz top-view', {'1': 'GND', '2': 'RX_VCC', '3': 'IR_RX', '4': 'GND'}),
]

# ---------------- TailBoard / P1 ----------------
SPEC['TAIL_P1'] = [
    P('J1', 'USBC16', 450, 450, 0, 'USB-C (charge only)', {
        'A1B12': 'GND', 'B1A12': 'GND', 'A4B9': 'VBUS', 'B4A9': 'VBUS', 'A5': 'CC1', 'B5': 'CC2',
        'B8': 'NC', 'A8': 'NC', 'B7': 'NC', 'A6': 'NC', 'A7': 'NC', 'B6': 'NC',
        '1': 'GND', '2': 'GND', '3': 'GND', '4': 'GND'}),
    res('R1', 'R5k1', 200, 300, 'CC1', 'GND', '5.1k 1%'),
    res('R2', 'R5k1', 270, 300, 'CC2', 'GND', '5.1k 1%'),
    P('D2', 'SMF5V0A', 650, 300, 90, 'SMF5.0A', {'1': 'VBUS', '2': 'GND'}),
    P('J6', 'PH2', 800, 450, 0, 'VBUS_OUT', {'1': 'VBUS', '2': 'GND'}, note='to MainBoard J4'),
]

NOTES = {
    'P4_IR': [
        (60, 790, 'P4 IR (phase 2): IO2 RMT 38kHz -> R17 -> Q2 AO3400A low-side -> IR_K -> J8 -> FrontBoard IR LEDs (10R each from VSYS, ~200-280mA peak)'),
        (60, 770, 'IO16 powers the 38kHz receiver only while learning a remote (IR_RX_PWR); IO21 RMT RX <- IR_RX. C20 22uF buffers IR pulse current on VSYS'),
        (60, 750, 'J8 SH1.0 5P on bottom side: 1 VSYS / 2 IR_K / 3 GND / 4 IR_RX_PWR / 5 IR_RX (1:1 harness to FrontBoard J9)'),
    ],
    'FRONT_P1': [
        (60, 790, 'FrontBoard (phase 2): 2x IR204C-A 940nm, 10R 1206 each from VSYS; TSOP75438TT 38kHz top-view receiver, RC filter 100R + 4.7uF + 100nF'),
        (60, 770, 'Mounted at handle front / wand tip (Q6 pending); J9 SH1.0 5P 1:1 to MainBoard J8'),
    ],
    'P1_Power': [
        (60, 790, 'P1 POWER: USB VBUS(from TailBoard) -> BQ24074 charger/power-path -> VSYS -> TPS63070 buck-boost -> +3V3'),
        (60, 770, 'ICHG = 890/R3 = 890/3.6k = 247mA (PPT 250mA);  IIN_MAX = 1610/R4 = 1610/3.3k = 488mA;  EN2=1,EN1=0 -> ILIM mode'),
        (60, 750, 'TMR/ITERM floating = default timer & 10% term;  +3V3 = 0.8V x (1 + 470k/150k) = 3.31V;  VBAT_ADC = VBAT/2 -> ESP IO1'),
        (60, 730, 'TPS63070 PS/SYNC=GND (power-save), VSEL=GND, FB2 n.c., EN=VSYS; pads 8/13 (Vout/Vin dup) check in PCB'),
    ],
    'P2_MCU': [
        (60, 790, 'P2 MCU: ESP32-S3-WROOM-1-N8R8, BLE first round. IMU UART1: IO17=TX->IMU RX, IO18=RX<-IMU TX, 115200'),
        (60, 770, 'PROG J10 (SH1.0 6P): 5V/D-/D+/GND/TX0/RX0; TP1-TP4 same USB for fixtures; USBLC6 -> 0R -> IO19/IO20; prog 5V -> D4 -> VBUS'),
        (60, 750, 'IO4 KEY_CAP, IO5/6/7 LED R/G/B (active low), IO15 MOTOR_PWM, IO1 VBAT_ADC, IO9 CHG_N, IO10 PGOOD_N (internal pull-up)'),
    ],
    'P3_IMU_IO': [
        (60, 790, 'P3 IO: 6-axis IMU module via 4-wire harness (3V3/GND/TX/RX) - module pin order must be checked on sample (G1)'),
        (60, 770, 'SW1 mechanical capture key (no fingerprint). Motor M1 in tail shell, low-side AO3400A, vibration disabled while sampling'),
    ],
    'TAIL_P1': [
        (60, 790, 'TailBoard 18x26mm: USB-C charge-only port. CC 5.1k pull-down (sink), SMF5.0A VBUS TVS. VBUS/GND to MainBoard J4 via J6'),
    ],
}
