# SBOM（软件物料清单）

| 文件 | 格式 | 内容 |
|---|---|---|
| `magic_RB_SBOM_v0.4.cdx.json` | CycloneDX 1.6 JSON | 17 个软件组件（固件 1.0.0、APP 1.0.0 实际用到的框架和库，版本已锁定） + 46 行硬件器件（同料号合并为一行）（主板、尾板、前端板）（type=device，含立创编号），以及依赖关系 |
| `magic_RB_SBOM_v0.4.spdx.json` | SPDX 2.3 JSON | 仅软件/固件部分 |
| `magic_RB_SBOM清单_v0.4.csv` | CSV（Excel 可直接打开） | 软件组件一览：版本、许可证、purl、范围 |

## 重要说明：这是设计阶段的 SBOM

固件和 APP 还没有开始编写，所以：

1. 版本号都是 `TBD` 或 "bundled with ESP-IDF"，**不是锁定版本**。第一次构建固件时，用乐鑫的 `esp-idf-sbom` 工具从构建产物重新生成 SPDX，替换本版。
2. `scope` 的含义：`required` = 首轮会进入产品；`optional` = 候选，取决于评审（如端侧 TFLM 推理）；`excluded` = 只用于离线训练分析或二期，不随产品发布。
3. 需要特别关注的许可/来源：
   - IMU 模块固件（亚博）：闭源二进制，许可证未知，版本需按样品读取（协议 0x01 命令）并登记。
   - ESP32-S3 ROM：芯片掩膜代码，专有。
   - Xiaomi Home 集成（二期）：使用前必须审查其许可条款（PPT P21、P70）。
4. 硬件部分由 EDA 导出的 BOM 自动生成，与 `02_设计/02_硬件设计/04_BOM/magic_RB_整机BOM_v0.4.xlsx` 一致。

## 更新规则

- 软件版本、依赖变化时更新 SBOM 并递增文件版本号（v0.4…），同时更新 `00_项目管理/版本记录.md`。
- 发布前用 `cyclonedx validate` 或 SPDX 在线校验工具检查格式。
