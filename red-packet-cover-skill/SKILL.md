---
name: red-packet-cover-skill
description: 全流程微信红包封面制作与交付专家（静动全能）。融合 AI 创意封面设计（36+ 画风配方与构图防遮挡提示）、多场景效果预览（拆红包页/聊天气泡/详情页展开态与安全区叠加）、动态封面/透明挂件/封面故事自动合成与外部视频合规转码打包（MP4 & PNG 序列帧 ZIP），以及 2026 微信官方 6 大类全套规范与自动化合规校验。适用于静态与动态微信红包封面设计、预览、导出及上传前审核自检。 Design, animate, preview, export, and validate static & dynamic WeChat red packet covers end-to-end.
license: MIT
---

# 微信红包封面全流程制作与交付（Red Packet Cover Skill）

本 Skill 将 **AI 创意出图体验** 与 **微信红包封面官方全套工程规范及自动质检** 融为一体，既支持一句话快速创作高颜值静态封面，也支持全套 6 类商业级素材（含挂件、详情页、封面故事及动态素材）的精准导出与上线前校验。

## 语言与交互原则

- 默认使用与用户对话一致的语言（中文或英文），保留用户指定的精确文案、品牌名、祝福语，除非用户明确要求翻译。
- 尊重用户“画面不加字”的要求；对 AI 生成图片中的文字做实际核对，不盲目承诺零错字。
- 每次创作默认聚焦 **1 套主方案（1 张主图）**，避免一次刷屏；仅在用户明确要求多版方案时并行产出。

## 核心工作流（5 步闭环）

### 第 1 步：明确需求与素材范围
1. 确认用户需要的素材类型：
   - **快速单图模式（默认）**：仅制作静态封面图（957×1278 px）。
   - **全套专业模式**：按需覆盖封面图、封面挂件、气泡背景图、气泡挂件、红包详情页、封面故事，或动态 MP4 / PNG 序列帧。
2. 明确视觉主题、配色、画风、参考图（如照片、宠物、IP 形象）及祝福语。
   - 用户未指定风格时，参考 [风格与生图指南](references/style-guide.md) 推荐 2–3 个契合方向，也可完全按用户自定义风格创作。
   - 涉及多类素材或动态规格时，先查阅 [2026 官方规范与坐标](references/specifications.md)。

### 第 2 步：创作封面原图（严守防遮挡与合规红线）
使用当前环境可用的图像生成/编辑工具生成单张 **3:4 竖图**（先确认图像工具实际可用；若当前环境无图像生成能力，如实说明并提供可直接使用的完整提示词，不假称已出图）：
- **安全区留白**：
  - 顶部约 18%–22% 预留给微信头像、昵称与祝福语，避免把人物脸部或重要主体放得过高。
  - 底部约 24%–28% 会被拆红包页底部弧形腰封和金色「开」按钮遮挡，关键主体、人物面部、Logo、祝福语应集中在画布中上部（约 Y 轴 22%–72% 黄金视觉区）。
- **构图兼顾小图**：同时考虑聊天窗口里的横向红包气泡裁切，让主形象在中景区域具备清晰辨识度。
- **严禁绘制微信固有 UI**：绝对不要把「开」按钮、微信头像框、昵称、金额数字或红包底部红弧画进原图。
- **严控画中文字**：除非用户要求，默认不加字；如加字，仅使用平台允许的企业字号、商标名、企业价值观或祝福语，不加联系方式、二维码、店铺/商品广告或诱导关注文案。
- 有参考人物或宠物时，尽量保留其可辨识特征。

### 第 3 步：展示原图并等待用户确认
- 向用户展示生成的原图与本地文件路径。
- 除非用户明确要求“一条龙直接做完”，否则等待用户确认原图满意后，再进入模拟预览与导出阶段。

### 第 4 步：多场景模拟预览与安全区检查
使用本 Skill 自带的统一工具 `<skill-dir>/scripts/redpacket_tool.py`（仅需 Python 3 与 Pillow）对用户确认的原图进行模拟合成，**禁止通过 AI 重新重绘原图来伪造预览效果**：

1. **三合一综合效果看板（推荐）**：一次查看「拆红包页」「聊天红包气泡露出」「详情页展开前」三大核心场景。
   ```bash
   python3 "<skill-dir>/scripts/redpacket_tool.py" showcase "<原图路径>" "<看板输出.png>" --name "微信用户" --greeting "恭喜发财，大吉大利"
   ```
2. **单张拆红包页预览（可选叠加安全区红线）**：
   ```bash
   python3 "<skill-dir>/scripts/redpacket_tool.py" preview "<原图路径>" "<预览输出.png>" --name "微信用户" --greeting "恭喜发财，大吉大利" --safe-zone
   ```
- 说明：模拟预览为本地近似示意，用于快速检验遮挡与构图，不能作为上传素材；实际呈现与裁切以[微信红包封面开放平台](https://cover.weixin.qq.com/)为准。
- 若发现主体被遮挡或构图不佳，支持通过调整 `--anchor`（如 `--anchor top` 或 `--anchor 0.5,0.35`）微调裁剪重心，或回到第 2 步修改原图并重新预览。

### 第 5 步：规范导出、自动质检与审核自查
用户确认效果后，执行导出与自动校验（`export` 命令内置导出后自动校验，不会覆盖原图）：

```bash
# 导出封面图（957×1278 JPEG，≤500KB，默认支持 --anchor 调整裁剪重心）
python3 "<skill-dir>/scripts/redpacket_tool.py" export cover "<原图路径>" "<上传封面.jpg>" --anchor center

# 导出其他静态素材（按需）
python3 "<skill-dir>/scripts/redpacket_tool.py" export detail "<详情原图>" "<红包详情页.jpg>"
python3 "<skill-dir>/scripts/redpacket_tool.py" export story "<故事原图>" "<封面故事.jpg>"
python3 "<skill-dir>/scripts/redpacket_tool.py" export cover-pendant "<透明挂件.png>" "<封面挂件.png>"
python3 "<skill-dir>/scripts/redpacket_tool.py" export bubble-pendant "<气泡挂件.png>" "<气泡挂件_合规.png>"
```

对任意已有图片、PNG 序列帧 ZIP 或 MP4 视频执行独立合规校验：
```bash
python3 "<skill-dir>/scripts/redpacket_tool.py" verify cover "<封面图.jpg>"
python3 "<skill-dir>/scripts/redpacket_tool.py" verify cover-pendant "<封面挂件.png>"
python3 "<skill-dir>/scripts/redpacket_tool.py" verify bubble-pendant "<气泡挂件.png>"
python3 "<skill-dir>/scripts/redpacket_tool.py" verify detail "<详情页.jpg>"
python3 "<skill-dir>/scripts/redpacket_tool.py" verify story "<封面故事.jpg>"
python3 "<skill-dir>/scripts/redpacket_tool.py" verify cover-sequence "<序列帧.zip>"
python3 "<skill-dir>/scripts/redpacket_tool.py" verify cover-video "<动态封面.mp4>"
python3 "<skill-dir>/scripts/redpacket_tool.py" verify story-video "<封面故事.mp4>"
```

- ### 动态素材制作与打包（可选进阶）

支持两条动态制作路线，且导出后均自动运行合规校验：

1. **路线 A：AI 多关键帧逐帧/定格角色动画（推荐让角色真正动起来！）**
   - 以已确认的封面原图作为第 1 帧，通过图像编辑工具锁死机位与背景、生成 2–4 个连续角色动作关键帧（如挥手招财、蹦跳大笑、眨眼 Wink、摇绿芽），再用 `animate-frames` 合成丝滑定格动画 MP4 或序列帧 ZIP：
   ```bash
   python3 "<skill-dir>/scripts/redpacket_tool.py" animate-frames cover-video "<帧1>" "<帧2>" "<帧3>" "<帧4>" -o "<角色动画封面.mp4>" --duration 3.0 --loops 1 --crossfade 0 --transition bounce --effect sparkle --contact-sheet "<动作关键帧.png>"
   ```
   > `--transition bounce`（默认）使用 24fps 弹性挤压拉伸 + 蓄力回弹 + 轻摇摆动量串联动作帧，彻底告别像素拖丝与残影；也可按需切换 `crossfade` / `flow` / `cut`。
2. **路线 B：纯本地单图无缝循环微动效（零额外生图，支持 `sparkle` / `snow` / `firefly` / `sway` / `zoom`）**
   ```bash
   # 静态封面 → 3 秒 24fps 无缝循环动态封面 MP4（960×1280，H.264，yuv420p）
   python3 "<skill-dir>/scripts/redpacket_tool.py" animate cover-video "<原图>" "<动态封面.mp4>" --effect sparkle --duration 3.0 --contact-sheet "<关键帧预览.png>"

   # 透明封面挂件 → 2.5 秒 24fps 透明 PNG 序列帧 ZIP（1053×1746，60 帧，≤20MB）
   python3 "<skill-dir>/scripts/redpacket_tool.py" animate cover-pendant-sequence "<透明挂件.png>" "<动态挂件.zip>" --effect sway --duration 2.5

   # 封面故事 → 4 秒动态封面故事 MP4（750×1250，≤1600kbit/s，≤10MB）
   python3 "<skill-dir>/scripts/redpacket_tool.py" animate story-video "<封面故事原图>" "<动态封面故事.mp4>" --effect firefly --duration 4.0
   ```
2. **路线 B：外部 AI 图生视频（即梦 / 可灵 / Veo 等）→ 本地一键合规转码或拆帧打包**
   - 若用户需要大幅度角色动画（招手、敲鼓、放飞孔明灯等），可先基于静态原图生成 3–5 秒视频，再用以下命令转成微信合规格式：
   ```bash
   # 外部视频 → 合规动态封面/封面故事 MP4
   python3 "<skill-dir>/scripts/redpacket_tool.py" export-video cover-video "<原始视频.mp4>" "<合规动态封面.mp4>" --start 0 --duration 3.0
   python3 "<skill-dir>/scripts/redpacket_tool.py" export-video story-video "<原始视频.mp4>" "<合规封面故事.mp4>" --start 0 --duration 8.0

   # 外部视频或单帧图片目录 → 24-72 帧 00001.png.. 序列帧 ZIP
   python3 "<skill-dir>/scripts/redpacket_tool.py" export-sequence cover-sequence "<原始视频或帧目录>" "<封面序列帧.zip>" --duration 2.5
   ```

**交付清单**：
  - 交付原图、合规上传文件、模拟预览看板的完整本地路径、像素尺寸与文件字节大小。
  - 若制作了**封面故事**，顺手提供 2–3 条 **≤40 字**、无广告/无诱导关注/无联系方式的合规故事描述文案，方便用户直接填入平台。
  - 对照 [审核与上传前自检清单](references/review-checklist.md) 提醒用户需要准备的权利证明（肖像/商标/版权）及平台注意事项。
  - 默认不代为上传、不操作账号、不承诺审核 100% 通过。

---

## 六类素材参数速查

| 素材类型 | `export/verify` 类型标识 | 上传 / 创作区尺寸 | 静态要求 | 动态要求 | 核心禁区 / 偏移 |
| --- | --- | ---: | --- | --- | --- |
| 封面图 | `cover` | 957×1278 px | PNG/JPG/JPEG，≤500KB | MP4 (≤20MB) 或 PNG 序列帧 ZIP (≤50MB) | 底部弧形遮挡区不放关键内容 |
| 封面挂件 | `cover-pendant` | 1053×1746 px | 透明 PNG，≤300KB | PNG 序列帧 ZIP (≤20MB) | 腰封遮挡区 `(144,1326)–(909,1626)` |
| 气泡背景图 | （随封面） | PSD 创作区 720×264 px | 平台默认取封面图裁切 | 随封面素材 | 小尺寸需保持主形象清晰 |
| 气泡挂件 | `bubble-pendant` | 480×384 px | 透明 PNG，≤300KB | 仅静态 | 中部 `(0,96)–(480,312)` 严禁有任何像素 |
| 红包详情页 | `detail` | 957×1278 px | PNG/JPG/JPEG，≤500KB | MP4 (≤20MB) 或 PNG 序列帧 ZIP (≤50MB) | 展开前向上偏移 321px；底部腰封遮挡 |
| 封面故事 | `story` | 750×1250 px | PNG/JPG/JPEG，≤300KB；故事描述 ≤40 字 | 仅 MP4 (≤10MB，≤15s，≤1600kbit/s) | 展开前向上偏移 260px |

## 本地依赖与环境说明

- 静态导出、多场景预览与图片/序列帧校验：仅需 **Python 3.9+** 与 **Pillow**（`pip install -r <skill-dir>/scripts/requirements.txt`）。
- 动态 MP4 合成、外部视频转码与视频参数校验：需要系统已安装 `ffmpeg` 与 `ffprobe`。
- 预览渲染中文文本时，脚本会自动搜索 Windows / macOS / Linux 常见中文字体；如未找到，可通过 `--font /path/to/font.ttf` 手动指定。
- 所有本地脚本均离线运行，不上传任何用户图片或数据。
