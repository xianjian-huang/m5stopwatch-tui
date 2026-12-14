# M5Stack StopWatch TUI — 设置页示例

在 **浏览器-WASM 工作台**里跑的单色终端风格设置页，目标机是 M5Stack StopWatch（C152，ESP32-S3R8，466×466 圆屏）。

![browse](screenshots/browse.png)

- 4 行设置：亮度 / 字体倍率 / 时钟制式 / 触摸校准
- 触摸：点行**左半**减、**右半**加
- 按键：**A** 上移、**B** 下移、**A+B**（150ms 内）进入/退出**调整模式**；调整模式下 A/B 加减当前值，整行反白提示
- 设置写入 `/flash/tui-settings.json`，重启程序后读回
- 串口每步输出一行 `M5_TUI {...}` JSON，便于自动化断言

## 快速开始

1. 打开工作台（例如本地部署页 `http://127.0.0.1:8890/m5stack-esp-emulator/`），设备选 **StopWatch**，启动环境选 **本地 MicroPython 编程**，点「开始运行」。
2. 等串口出现 `M5_UIFLOW_WORKBENCH_READY`。
3. 把 `tui_settings.py` 贴进编辑区，点「运行代码」。
4. 点「平面触屏」展开实际屏幕，即可触摸操作。

> 工作台的 raw-paste 传输有 **30 秒总预算**（约 128 B/片）。11 KB 源码在慢速模拟 UART 上接近上限，失败时再点一次「运行代码」重传。

### 按键怎么按

页面把键盘 `A` / `B` 映射到机身 A/B（`vendor/m5stack-models/src/devices/stopwatch/index.js` 的 `keymap`）。先点一下左侧 **3D 机身**让 3D 画布获得焦点，再按键盘 A/B；按住 A 再按 B（150 ms 内）= A+B。

## 字体：仓库里没有字模

`tui_settings.py` 的 `# >>> FONT BEGIN` 块默认是空的 → 使用**内建显示字体 + 英文标签**（截图就是这一版）。

想要中文点阵界面，需要**自备一份有许可的 8px 像素字体 BDF**，然后：

```sh
python tools/build_font.py --bdf path/to/font-8px.bdf --splice tui_settings.py
```

脚本会把需要的中文字形裁边、按行打包，写进 `FONT` 块（约 2.5 KB），界面自动切成中文 + 2:1 等宽网格。生成表是字体衍生数据，**请遵守原字体许可，不要提交到这里**。

## 串口输出

```
M5_TUI {"kind":"ready","w":468,"h":468,"scheme":"mono","mode":"browse","pixel":false,"glyphs":0,...}
M5_TUI {"kind":"tap","x":356,"y":130,"sx":356,"sy":122,"row":0,"zone":"right"}
M5_TUI {"kind":"set","key":"brightness","value":210}
M5_TUI {"kind":"save","ok":true,"detail":77}
M5_TUI {"kind":"key","btn":"a+b","mode":"adjust","row":1}
```

## 已验证与边界

| 项 | 结果 |
| --- | --- |
| 车道 | 浏览器-WASM 工作台（本地部署的 Release 站点），**不是**真机或原生 QEMU |
| 交互 | 触摸调值、A/B 浏览、A+B 切换调整模式、退出时落盘，均已实测 |
| 持久化 | `/flash/tui-settings.json`；刷新页面会还原 Flash，因此只在本会话内有效 |
| 输入延迟 | 客人侧每次输入约 1–2 秒才反映；连续快点会排队或丢步 |
| 内建字体 | 带抗锯齿（整帧多色）；生成点阵字模后是纯色硬边 |
| 硬件 | RF、功耗、声学、光学、电气一概未验证 |

## 许可

代码（`tui_settings.py`、`tools/build_font.py`）为 MIT，见 [LICENSE](LICENSE)。
**字体数据不随仓库分发**；如自行生成字模，其许可与分发条件由你所用的字体决定。
