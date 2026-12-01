# EDA 工程 magic_RB

- 文件：`magic_RB.eprj2`（嘉立创EDA 专业版 V3.2.181，半离线模式，工程保存在本目录）
- 打开方式：嘉立创EDA → 文件 → 打开 → 工程，选择本目录下的 `magic_RB.eprj2`

## 工程结构

```
magic_RB
├─ MainBoard（板）
│  ├─ MainBoard_SCH：P1_Power / P2_MCU / P3_IMU_IO / P4_IR
│  └─ MainBoard_PCB：62×26 mm，57 器件（J8/Q2/R17/R18/C20 在底面），39 网络
├─ TailBoard（板）
│  ├─ TailBoard_SCH：P1_USB_Charge_In
│  └─ TailBoard_PCB：18×26 mm，5 器件，4 网络
└─ FrontBoard（板，二阶段）
   ├─ FrontBoard_SCH：P1_IR_Front
   └─ FrontBoard_PCB：18×11 mm，9 器件（J9 在底面），8 网络
```

## 当前状态（2026-10-12，v0.3）

| 项 | 状态 |
|---|---|
| 原理图 | 三块板完成，同页器件导线连接，跨页信号网络名；DRC 均 0 错误、0 警告 |
| 原理图网表 | 与设计表逐脚比对一致（主板 + 前端板 218 个上板引脚） |
| PCB | 三块板均已布线 + 双面 GND 铺铜，DRC 均 0 错误；焊盘网络逐脚比对一致 |
| 打样 | 需先通过 G3 布局评审（MW-HW-001 §9） |

## 自动化脚本（`自动化脚本/`）

本工程通过 easyeda-api bridge 由脚本生成，原理图内容可以复现：

| 文件 | 作用 |
|---|---|
| `design.py` | 设计源表：器件库 UUID、原理图坐标、每个引脚的网络 |
| `gen.py` | 由 design.py 生成 EDA 端 JS（放置 / 连线 / 注释 / 属性） |
| `pcbplace.py` | PCB 板框、天线禁布区、器件坐标 |
| `schroute.py` | 原理图重新布局 + 正交导线自动走线（A* 避障，不同网络只允许垂直穿越） |
| `apply.py` | 把 schroute 结果写入 EDA（清除、移动、画线、核对引脚位置） |
| `geo.json` / `route_*.json` | 引脚几何数据与各页走线结果 |
| `cmp.py` | 比对 PCB 焊盘网络与 design.py |
| `drcsum.py` | 汇总 PCB DRC 结果 |
| `mkbom.py` | 生成整机 BOM 和 SBOM |
| `silk.py` | 丝印自动排布：位号避让焊盘/板边/文字，针脚与功能标注、板名 |
| `x.sh` / `run.sh` / `exp.sh` | 调用 bridge 执行 JS、按步骤运行、导出文件到磁盘 |
| `fixnc.js` / `fixattr.js` | 修复 EDA API 设置 NC 引脚时引脚/属性 y 坐标被取反的问题 |

> 注意：`sch_PrimitiveComponent.modify` 的旋转是逆时针，`create` 的旋转是顺时针。
>
> 注意：EDA API `sch_PrimitivePin.modify(..., {noConnected:true})` 会把引脚和器件名称属性的 y 坐标取反。设置 NC 时请同时显式传入 x、y，或事后运行 `fixnc.js`、`fixattr.js`。

## 修改流程

改料号或网络时：先改原理图 → 运行原理图 DRC → 在 PCB 中「从原理图更新」→ 重新导出到 `../03_原理图与PCB输出`、`../04_BOM`，再更新 SBOM。
