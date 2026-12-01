// 原因码 → 用户文案（MW-FW-002 §8；A-18 失败原因分类提示）
String reasonText(String? reason) {
  switch (reason) {
    case 'ok': return '这次很好';
    case 'too_short': return '太快了，慢一点（至少 0.3 秒）';
    case 'too_long': return '太久了，2 秒内画完';
    case 'no_still': return '按下后先停一下再画';
    case 'saturated': return '动作太猛了，轻一点';
    case 'frame_gap':
    case 'too_few': return '数据不完整，请再来一次';
    case 'imu_not_ready': return '传感器准备中，请稍等几秒';
    case 'too_small': return '动作太小了，画大一点';
    case 'not_like': return '和画的形状不太像，再试一次';
    case 'reversed': return '方向画反了，按画板上的方向画';
    case 'full': return '示范已够，请点"完成"';
    case 'too_few_demos': return '至少需要 4 次合格示范';
    case 'no_session': return '学习已中断，请重新开始';
    case 'unknown': return '没认出来';
    case 'ambiguous': return '和另一个手势太像，认不准';
    case 'empty': return '还没有学会任何手势';
    case 'sent': return '已发送';
    case 'low_battery': return '电量低，已识别但没有发射，请充电';
    case 'no_ir': return '这个手势还没绑定遥控命令';
    case 'ir_missing':
    case 'ir_error': return '遥控码丢失或发射失败，请重新学习';
    case 'timeout': return '没收到信号：遥控器对准星星，距离 5–10 厘米，再按一次';
    case 'noise': return '信号干扰，请再试一次';
    case 'E_LOW_BATTERY': return '电量低，不能发射';
    case 'E_NO_CODE': return '还没有学到遥控码';
    case 'E_AUTH': return '未认证，请重新连接';
    default: return reason ?? '未知错误';
  }
}

/// 红外学习的 too_short / too_long 与采集同名但含义不同
String irLearnText(String? reason) {
  switch (reason) {
    case 'too_short': return '信号太短，按住遥控器按键久一点';
    case 'too_long': return '信号太长（可能是特殊遥控器），换一个按键试试';
    default: return reasonText(reason);
  }
}
