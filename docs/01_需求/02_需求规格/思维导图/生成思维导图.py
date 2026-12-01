"""magic_RB 开发需求思维导图：一份树结构 → XMind(.xmind) / Markdown(mermaid) / PNG。"""
import json, os, sys, uuid, zipfile, time
sys.stdout.reconfigure(encoding='utf-8')
OUT = 'E:/magic_RB/01_需求/02_需求规格/思维导图'
NAME = 'magic_RB_APP与固件开发需求_思维导图_v1.0'

# 节点：(标题, [子节点])；叶子可直接写字符串。★ = 阻塞开发的待确认项
T = ('magic_RB 魔法棒\nAPP + 固件开发需求 v1.0', [
    ('1 产品主线（用户怎么用）', [
        ('首次配对', ['APP 扫描 → 用户选设备（不自动连最强）', 'APP 倒计时提示：30 s 内按一下魔法棒确认', 'BLE 加密绑定，之后自动重连']),
        ('学一个手势（≤ 2 分钟）', ['APP 画形状 → 命名', '原遥控器对准星头按一下 → 学到红外码', 'APP 试发，家电有反应再绑定', '下发魔法棒 → 按住键比划 5 次（最少 4）', '魔法棒本地训练 → 再比划 2–3 次验证 → 启用']),
        ('日常使用（不需手机）', ['按住采集键比划 → 松开', '识别成功：发红外 + 短振 + 绿灯', '不认识：不发射 + 红灯闪']),
        ('管理', ['列表 / 改名 / 改绑定（不重录）', '补录 / 删除（魔法棒同步删）', '导出 / 恢复（P3）']),
    ]),
    ('2 APP', [
        ('2.1 连接与设备页', ['蓝牙权限被拒：只看本地信息 FR-002', '扫描 10 s 超时提示 FR-004', '已被他人绑定：需持有人解绑 FR-007',
                         '设备页：固件/硬件版、电量、充电中、IMU 就绪、手势数 FR-008', 'IMU 就绪（约 5 s）前禁用学习 FR-009']),
        ('2.2 手势画板', ['单笔画，记录点序列（起笔/方向/顺序）FR2-002', '归一化：平移 / 缩放 / 重采样 + 预览、可重画 FR2-003',
                       '与已有手势太像 → 提示换形状 FR2-005', '命名 1–20 字、不重名 FR2-006', '预设形状 Z/圆/勾/三角/挥（P2）FR2-004']),
        ('2.3 红外学习', ['引导：原遥控器对准星头 5–10 cm 按一下 FR2-010', '全程提示：等待中 → 成功 / 失败原因，可重学',
                       '试发一次确认家电反应 FR2-012', '一个手势绑一条码；一条码可被多个手势用 FR2-013', '只开放低风险家电（电视/风扇/灯/音响）FR-032']),
        ('2.4 示范与训练引导', ['进度 3/5，实时显示每次是否合格 FR2-024', '失败原因：太短/太长/没静止/不像画的形状/数据异常 FR2-023',
                           '撤销最近一次、补录（P2）FR2-025', '训练进度 → 验证 2–3 次全对才"启用" FR2-034']),
        ('2.5 手势库', ['形状 / 名称 / 绑定命令 / 识别统计 FR2-050', '容量 ≥ 16 个 FR2-053']),
        ('2.6 记录与设置', ['在线时记录每次执行（手势/置信度/是否发射）FR2-044', '数据只存本机、不登录、不上传 FR-090', '权限最小化（不要通讯录/定位外的权限）FR-091', '清除数据 = 魔法棒同步删除 FR-094']),
        ('2.7 平台与技术栈（已定）', ['Flutter 跨平台：Android + iOS 一套代码', '蓝牙 flutter_blue_plus；先在 Android 调试']),
    ]),
    ('3 固件（ESP32-S3）', [
        ('3.1 工作模式', ['IDLE / LEARN / VALIDATE / EXECUTE / SLEEP', 'LEARN、VALIDATE 期间零红外发射 FR2-001', '断线：取消当前采集，不补发 FR-080/081']),
        ('3.2 电源与待机', ['IMU 电源 IO11：开 → 等 5 s；关 → IO17/18 设高阻（CR-003）', '电量 ADC IO1（分压 1/2）；充电 CHG# IO9、PGOOD# IO10',
                        '低电量：禁止发射 + 提示 FR2-045', '无操作 → 关 IMU → 深睡；SW1（IO4）唤醒', '待机电流目标 < 0.3 mA（实测）']),
        ('3.3 IMU 采集', ['UART1 115200（IO17 TX / IO18 RX）', '配置输出 100 Hz（默认 25 Hz）FR-100', '帧头/长度/校验、到达间隔、丢帧统计 FR-101',
                        '静止基线、饱和/掉线检测 FR-048']),
        ('3.4 按键 / 灯 / 振动', ['SW1 按住采集、松开结束 FR2-021', '按键（已评审）：短按唤醒/确认配对；按住采集 0.3–2 s；长按 5 s 配对；长按 15 s 清配对', '采集与基线期间禁振，合格后短振 FR2-026',
                             'RGB 灯效（已定）：就绪绿呼吸 / 学习蓝 / 成功绿闪 / 拒识红闪×2 / 低电红慢闪 / 配对蓝快闪 / 充电黄']),
        ('3.5 手势识别', ['有效时长 0.3–2 s FR2-022', '陀螺积分 → 偏航/俯仰轨迹 → 2D 投影（转手腕画）', '质量检查：完整、无饱和、与画的形状相似 FR2-023',
                       '训练：DTW-KNN + 画图模板 + 数据增强 FR2-031', '每个手势自动拒识阈值；冲突检查 FR2-032/033', 'Flash 保存，断电不丢 FR2-035']),
        ('3.5a 手势容差（像就行）', ['同一手势不可能每次一样，识别以"足够像"为准', '大小 0.5–2 倍、快慢 0.3–2 s、倾斜 ±20°', '圈画成椭圆 / 不闭合、Z 拐角画圆都要认', '闭合形状从哪起笔都算同一个', '顺时针 ≠ 逆时针（可绑不同命令）', '形状检查只拦明显画错的', '验收：TC-G2-GES-001~008，≥ 95%']),
        ('3.6 红外', ['学习：IO16 开接收头 + RMT RX（IO21）记脉宽，通用学到什么发什么 FR2-010', '发射：RMT TX（IO2）38 kHz，另支持 36/40/56 kHz FR2-014',
                    '重复发送次数可配（默认 1）P2 FR2-043', '★ 空调整帧：只原样重发学到的那一帧 Q3']),
        ('3.7 BLE', ['GATT 服务 + 加密绑定 + 实体确认 FR-006', '配置整包接收、校验后原子替换，回执实际版本 FR-061/062', '设备能力 / 电量 / 版本上报 FR-008']),
        ('3.8 烧录与升级', ['调试版外壳：侧面 USB-C 烧录（MW-FW-001）', '外观版需拆壳；建议做 BLE OTA（P2，待定）']),
    ]),
    ('4 通信协议（MW-SW-001 + 二阶段）', [
        ('沿用', ['DEVICE_INFO / BATTERY / MODE_SET', 'ACK + 统一错误码 FR-097', '配置版本号 + 原子替换 + 回执']),
        ('二阶段新增', ['GESTURE_DEF（ID、名称、形状模板）', 'IR_LEARN_START / IR_LEARN_RESULT', 'IR_CODE / IR_TEST_SEND',
                     'GESTURE_BIND（手势 - 红外码）', 'DEMO_RESULT / TRAIN_STATUS / VALIDATE_RESULT', 'EXEC_LOG（在线时上报）', 'GESTURE_DELETE / LIST']),
        ('取消', ['state_id 相关字段（无"状态"概念 D2-03）', 'EXECUTE 事件发网关（保留接口，Q8）']),
    ]),
    ('5 性能与验收指标', ['识别正确率 ≥ 95%（次日、新会话）NFR2-001', '误触发 ≤ 0.5%（陌生动作）NFR2-002', '松键 → 红外发出 ≤ 300 ms（p95）NFR2-003',
                     '红外：正对 ≥ 5 m；±30° ≥ 3 m NFR2-004', '学一个手势 ≤ 2 分钟 NFR2-005', '16 个手势时识别 ≤ 100 ms NFR2-006', '手势容差：按 T-01~07 变化画仍 ≥ 95% N-10',
                     '发射不引起 3.3 V 跌落复位 NFR2-007', 'IMU 100 Hz 实际间隔与丢帧要记录 NFR-010']),
    ('6 安全规则（何时绝不发射）', ['学习 / 验证模式', '低电量', 'IMU 未就绪或数据异常', '拒识（不用最高票硬发）FR-072', '只开放低风险家电；门锁、加热类不开放 FR-032', '断线 / 重连后不补发 FR-081']),
    ('7 本期不做 / 已取消', ['一期"状态"概念（D2-03 取消）', 'APP 端匹配（改魔法棒本地 D2-01）', '网关 / 米家执行路径（保留接口 Q8）',
                        '品牌红外码库 FR2-011', '多笔画手势（如 X）FR2-007', 'Wi-Fi 本地网关 FR-011']),
    ('8 待确认（★ = 开工前要定）', ['★ 清除配对是否改两步确认（防包里压住误清）', '已定：按键规则 MW-REV-006 全部按建议', '已定：APP 用 Flutter；灯效按建议；验收家电 = 电视/空调/风扇/机顶盒等常见遥控', '示范次数：5 次不达标是否补录到 8 次 Q5', '空调整帧范围 Q3', 'BLE OTA 是否本期做']),
    ('9 建议开发顺序', ['M1 固件底座：IMU 100 Hz、按键、灯、振动、电量、BLE 设备信息', 'M2 红外：学习 + 发射 + 距离角度实测',
                     'M3 识别算法：先在 PC 用录制数据离线验证，再移植 ESP32', 'M4 APP 主流程：配对 → 画板 → 学红外 → 示范 → 验证 → 启用',
                     'M5 联调与验收：按测试计划 MW-TP-001 / 用例 TC2-xx']),
])

def norm(n):
    return (n, []) if isinstance(n, str) else n

# ---------------- XMind (Zen/2020+ 格式) ----------------
def xnode(n):
    t, ch = norm(n)
    d = {'id': uuid.uuid4().hex, 'title': t}
    if ch: d['children'] = {'attached': [xnode(c) for c in ch]}
    return d
def write_xmind(path):
    root = xnode(T)
    sheet = [{'id': uuid.uuid4().hex, 'class': 'sheet', 'title': '开发需求', 'rootTopic': dict(root, structureClass='org.xmind.ui.map.unbalanced')}]
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('content.json', json.dumps(sheet, ensure_ascii=False))
        z.writestr('metadata.json', json.dumps({'creator': {'name': 'magic_RB', 'version': '1.0'}}))
        z.writestr('manifest.json', json.dumps({'file-entries': {'content.json': {}, 'metadata.json': {}}}))

# ---------------- Markdown (mermaid mindmap + 缩进列表) ----------------
def write_md(path):
    L = ['# magic_RB APP + 固件开发需求 思维导图 v1.0', '', '日期 2026-10-13。详细条目见 `../MW-PRD-003_APP与固件开发需求基线_v1.0.md`。★ = 开工前要确定的事项。', '',
         '可编辑版：同目录 `.xmind`（XMind 打开）；图片版：同目录 `.png`。', '', '```mermaid', 'mindmap']
    def mm(n, d):
        t, ch = norm(n)
        txt = t.replace('\n', ' ').replace('(', '（').replace(')', '）')
        L.append('  ' * (d + 1) + (f'root(({txt}))' if d == 0 else txt))
        for c in ch: mm(c, d + 1)
    mm(T, 0); L += ['```', '', '## 大纲', '']
    def ol(n, d):
        t, ch = norm(n)
        if d > 0: L.append('  ' * (d - 1) + '- ' + t.replace('\n', ' '))
        for c in ch: ol(c, d + 1)
    ol(T, 0)
    open(path, 'w', encoding='utf-8').write('\n'.join(L) + '\n')

# ---------------- PNG（左右展开的树） ----------------
def write_png(path):
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    plt.rcParams['font.sans-serif'] = ['Microsoft YaHei']; plt.rcParams['axes.unicode_minus'] = False
    PAL = ['#4C6EF5', '#12B886', '#F76707', '#7950F2', '#E64980', '#D6336C', '#868E96', '#F59F00', '#1098AD']
    root_t, branches = norm(T)
    right, left = branches[:4], branches[4:]
    LH = 0.62                                      # 叶子行高
    def leaves(n):
        t, ch = norm(n); return 1 if not ch else sum(leaves(c) for c in ch)
    COLX = [0, 4.2, 9.6, 15.2]                     # 各层到根的水平距离
    items = []                                     # (x, y, text, depth, color, parent_xy)
    def place(n, depth, y0, side, color, parent):
        t, ch = norm(n); h = leaves(n) * LH
        y = y0 - h / 2
        x = side * COLX[min(depth, 3)]
        items.append((x, y, t, depth, color, parent, side))
        cy = y0
        for c in ch:
            ch_h = leaves(c) * LH
            place(c, depth + 1, cy, side, color, (x, y)); cy -= ch_h
    def side_layout(bs, side, ci):
        total = sum(leaves(b) for b in bs) * LH + 0.6 * (len(bs) - 1)
        y = total / 2
        for i, b in enumerate(bs):
            place(b, 1, y, side, PAL[(ci + i) % len(PAL)], (0, 0)); y -= leaves(b) * LH + 0.6
        return total
    hr = side_layout(right, 1, 0); hl = side_layout(left, -1, 4)
    H = max(hr, hl) + 2
    fig = plt.figure(figsize=(30, H * 0.42 + 1)); ax = fig.add_axes([0, 0, 1, 1]); ax.axis('off')
    ax.set_xlim(-COLX[3] - 7.5, COLX[3] + 7.5); ax.set_ylim(-H / 2, H / 2)
    for x, y, t, d, col, (px, py), side in items:
        sx = px + side * (1.1 if d == 1 else 0.05 + len(norm_title_cache.get((px, py), '')) * 0)
        ax.plot([px + side * (1.3 if d == 1 else 0.0), x - side * 0.05], [py, y], color=col, lw=2.2 if d == 1 else 1.1, alpha=0.8, solid_capstyle='round')
    for x, y, t, d, col, _, side in items:
        ha = 'left' if side > 0 else 'right'
        if d == 1:
            ax.text(x, y, t, ha=ha, va='center', fontsize=12.5, weight='bold', color='white', bbox=dict(boxstyle='round,pad=0.35', fc=col, ec=col))
        elif d == 2:
            ax.text(x, y, t, ha=ha, va='center', fontsize=10.5, weight='bold', color=col, bbox=dict(boxstyle='round,pad=0.25', fc='white', ec=col, lw=1.2))
        else:
            c = '#C92A2A' if t.startswith('★') else '#212529'
            ax.text(x, y, t, ha=ha, va='center', fontsize=9.2, color=c)
    ax.text(0, 0, root_t, ha='center', va='center', fontsize=17, weight='bold', color='white', bbox=dict(boxstyle='round,pad=0.6', fc='#1F3B73', ec='#1F3B73'))
    ax.text(COLX[3] + 7.3, -H / 2 + 0.4, '★ = 开工前要确定　|　条目编号见 MW-PRD-003', ha='right', fontsize=10, color='#868E96')
    fig.savefig(path, dpi=110, facecolor='white')
norm_title_cache = {}

os.makedirs(OUT, exist_ok=True)
write_xmind(f'{OUT}/{NAME}.xmind'); write_md(f'{OUT}/{NAME}.md'); write_png(f'{OUT}/{NAME}.png')
print('ok', os.listdir(OUT))
