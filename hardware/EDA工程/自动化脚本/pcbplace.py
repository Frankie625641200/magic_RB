"""Generate JS that draws board outline + places components (mm, local origin bottom-left, y up).
usage: python pcbplace.py main|tail
Coordinates follow MagicWand Design Review v0.4 P77-P82 (candidate positions); extras marked *.
"""
import json, sys
MM = 1 / 0.0254

MAIN = dict(w=62, h=26, parts={
    'Q3': (45.5, 7.5, 0, 2), 'Q4': (45.5, 11.0, 0, 2), 'R25': (48.6, 7.5, 90, 2), 'R26': (48.6, 11.0, 90, 2),   # MW-CR-003 IMU 电源开关（底面）
    # ref: (x, y, rot, layer)   layer 1=top 2=bottom
    # U1 footprint origin is 3 mm off the body centre: x=15.75 puts the 25.5 mm body at 0-25.5 (PPT P77)
    'U1': (15.75, 13, 90, 1),
    # ESP32 decoupling / EN under the module pin row
    'C9': (8.0, 2.0, 90, 1), 'C12': (9.0, 2.0, 90, 1), 'C13': (9.9, 2.0, 90, 1),
    'R7': (10.8, 2.0, 90, 1), 'C11': (11.8, 2.0, 90, 1),
    'R13': (9.0, 24.2, 0, 1), 'R14': (11.0, 24.2, 0, 1),
    'C23': (12.8, 24.2, 0, 1), 'R24': (45.5, 13.4, 0, 1),
    # charger U2
    'U2': (31.5, 9, 0, 1), 'C16': (32.25, 11.9, 0, 1), 'C1': (32.6, 13.6, 0, 1),
    'R3': (30.75, 11.8, 90, 1), 'C8': (28.6, 10.8, 0, 1), 'C6': (34.9, 8.9, 0, 1), 'R4': (34.6, 11.2, 90, 1),
    # buck-boost U3
    'U3': (39.5, 9, 0, 1), 'L1': (39.5, 12.8, 0, 1),
    'C17': (37.0, 9.3, 90, 1), 'C7': (35.85, 11.0, 90, 1), 'C2': (36.5, 6.6, 90, 1),
    'C3': (42.3, 9.5, 90, 1), 'C4': (43.9, 9.5, 90, 1), 'C5': (45.5, 9.5, 90, 1),
    'C14': (39.75, 6.6, 270, 1), 'R5': (41.6, 6.6, 270, 1), 'R6': (42.6, 6.6, 90, 1),
    'J2': (45.5, 15.5, 0, 1),
    # motor driver
    'Q1': (29, 24, 0, 1), 'R11': (31.6, 23.05, 0, 1), 'R12': (31.6, 21.8, 0, 1), 'D3': (35.0, 24.2, 0, 1),
    'J5': (41, 23.8, 0, 1),
    # keys / LED / USB service
    'SW1': (55.5, 19.5, 0, 1), 'C18': (49.6, 21.6, 90, 1), 'SW2': (53.8, 13, 0, 1), 'SW3': (59, 13, 90, 1),
    'LED1': (60, 24, 0, 1), 'R8': (54.0, 24.4, 90, 1), 'R9': (55.6, 24.4, 90, 1), 'R10': (57.2, 24.4, 90, 1),
    'D1': (54, 8.6, 0, 1), 'R15': (52.5, 5.4, 0, 1), 'R16': (55, 5.4, 0, 1), 'C19': (51, 8, 0, 1),
    'TP1': (50, 18, 0, 2), 'TP2': (52.75, 18, 0, 2), 'TP3': (55.5, 18, 0, 2), 'TP4': (58.25, 18, 0, 2),
    # harness connectors
    'J3': (49.5, 2.4, 0, 1), 'C10': (44.6, 2.4, 90, 1), 'C15': (44.6, 4.9, 0, 1), 'J4': (58.5, 2.4, 0, 1),
    # phase 2 IR driver + harness to FrontBoard, bottom side under the module (outside antenna keep-out)
    'J8': (15.0, 7.5, 0, 2), 'Q2': (20.5, 7.5, 0, 2), 'R17': (20.5, 10.5, 0, 2), 'R18': (22.8, 10.5, 90, 2),
    'C20': (17.5, 11.2, 0, 2),
    # programming connector (USB + UART0) and its 5V OR-ing diode, bottom side
    # USB-C flash port on the bottom side, opening flush with the y=0 long edge (side-wall hole in the handle)
    'J10': (30.5, 5.22, 180, 2), 'R22': (33.6, 10.3, 0, 2), 'R23': (27.0, 10.3, 0, 2),
    'TP5': (37.8, 2.0, 0, 2), 'TP6': (40.4, 2.0, 0, 2), 'D4': (40.0, 19.0, 90, 2),
}, keepout=(0, 0, 6.5, 26))

TAIL = dict(w=18, h=26, parts={
    'J1': (9, 20.6, 180, 1), 'R1': (4, 15, 0, 1), 'R2': (6, 15, 0, 1), 'D2': (12, 15, 0, 1),
    'J6': (9, 5, 0, 1),  # * harness to MainBoard J4
}, keepout=None)

FRONT = dict(w=18, h=11, parts={
    # board faces forward (top side = front); IR LEDs stand up through the window, receiver looks forward
    'LED2': (3.0, 7.0, 0, 1), 'LED3': (15.0, 7.0, 0, 1), 'U4': (9.0, 7.6, 0, 1),
    'R19': (3.0, 2.6, 0, 1), 'R20': (15.0, 2.6, 0, 1),
    'R21': (9.0, 4.6, 0, 1), 'C22': (9.0, 3.2, 0, 1), 'C21': (9.0, 1.6, 0, 1),
    'J9': (9.0, 3.6, 0, 2),   # harness to MainBoard J8, rear side
}, keepout=None)

b = {'main': MAIN, 'tail': TAIL, 'front': FRONT}[sys.argv[1]]
parts = {k: [round(v[0] * MM, 2), round(v[1] * MM, 2), v[2], v[3]] for k, v in b['parts'].items()}
W, H = round(b['w'] * MM, 2), round(b['h'] * MM, 2)
ko = b['keepout']
ko_js = 'null' if not ko else json.dumps([round(v * MM, 2) for v in ko])

print(f"""
const parts = {json.dumps(parts)};
const t0 = Date.now(); const done=[]; const errs=[];
if (!globalThis.__outline_{sys.argv[1]}) {{
  const poly = eda.pcb_MathPolygon.createPolygon([0,0,'L',{W},0,{W},{H},0,{H},0,0]);
  await eda.pcb_PrimitivePolyline.create('', 11, poly, 10, false);
  const ko = {ko_js};
  if (ko) {{
    const kp = eda.pcb_MathPolygon.createPolygon([ko[0],ko[1],'L',ko[2],ko[1],ko[2],ko[3],ko[0],ko[3],ko[0],ko[1]]);
    try {{ await eda.pcb_PrimitiveRegion.create(12, kp, [5,6,7], 'ANTENNA_KEEPOUT', 6, false); }} catch(e) {{ errs.push('keepout: '+e); }}
  }}
  globalThis.__outline_{sys.argv[1]} = 1;
}}
const all = await eda.pcb_PrimitiveComponent.getAll();
for (const c of all) {{
  if (Date.now()-t0 > 24000) return {{done, errs, timeout:true}};
  const p = parts[c.designator]; if (!p) {{ errs.push('no pos '+c.designator); continue; }}
  try {{ await eda.pcb_PrimitiveComponent.modify(c.primitiveId, {{x:p[0], y:p[1], rotation:p[2], layer:p[3]}}); done.push(c.designator); }}
  catch(e) {{ errs.push(c.designator+': '+e); }}
}}
return {{done:done.length, errs}};
""")
