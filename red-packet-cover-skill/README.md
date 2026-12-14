# 微信红包封面制作 Skill (`red-packet-cover-skill`)

一个融合 **AI 创意封面设计**、**静/动态循环微动效生成与视频转码** 以及 **2026 微信红包封面官方全套工程规范 + 自动化工具链** 的开源 Agent Skill（MIT 许可）。

从一句话灵感或照片参考图出发，一站式完成 **选风格 → 生图防遮挡 → 三合一多场景模拟预览 → 静态/动态全套尺寸导出 → 上线前自动合规校验**。

---

## 安装

在可生图智能体中输入：

```text
帮我安装这个技能：https://github.com/waithahah/jared-agent-skills/tree/main/red-packet-cover-skill
```

> 例如 Antigravity、Codex 或其他支持技能与生图的智能体工具

### 安装本地脚本依赖

需要 Python 3.9+ 和 Pillow 10+。在本目录运行：

```bash
python3 -m pip install -r scripts/requirements.txt
```

> 仅依赖 `Pillow`。如需校验动态 MP4 视频参数，请确保系统已安装 `ffprobe`（随 FFmpeg 提供）。

---

## 核心亮点

- **🎨 36 款精选设计风格 + 防遮挡 AI 提示词配方**
  覆盖「国风传统」「萌趣手作」「现代先锋」「自然治愈」四大类 36 款风格（[style-guide.md](references/style-guide.md)），内置针对微信红包上下遮挡区优化的 3:4 黄金构图模板。
- **🖼️ 独家三合一多场景模拟预览看板（`showcase`）**
  一张看板同步预览三大核心场景，告别“上传后才发现被遮挡”：
  1. **拆红包页效果**（可选 `--safe-zone` 叠加顶部/底部安全区红线）
  2. **聊天窗口红包气泡露出效果**（720×264 横向小图裁切 + 红包图标与文字蒙层）
  3. **红包详情页展开前状态**（精确模拟官方 `-321px` 向上偏移露出效果）
- **📐 完整覆盖 2026 官方 6 大类素材规范**
  支持封面图（957×1278）、封面挂件（1053×1746 透明 PNG）、气泡背景（720×264）、气泡挂件（480×384 透明 PNG）、红包详情页（957×1278）、封面故事（750×1250）的静态与动态（MP4 / PNG 序列帧 ZIP）参数与精确安全区坐标（[specifications.md](references/specifications.md)）。
- **🛠️ 一体化离线 Python 工具链（`redpacket_tool.py`）**
  - **静态智能导出（`export`）**：支持自定义裁剪重心 `--anchor`（避免人物头顶被居中裁剪切掉）、自动在文件上限内寻找最高画质（JPEG 质量搜索 / PNG 透明量化）、支持气泡挂件中部禁区 `--clean-forbidden` 自动清理，且**导出后自动校验**。
  - **角色逐帧/定格动画合成（`animate-frames`）**：将 2–4 张连续角色动作关键帧（真挥手、真眨眼、真蹦跳、烟花绽放）一键合成为 3 秒 24fps 微信合规角色动画 MP4 或 PNG 序列帧 ZIP，可选 `--loops` 节拍循环与 `--effect sparkle` 氛围微光。
  - **动态微动效合成（`animate`）**：一键把静态封面图、透明封面挂件或封面故事合成 **24fps 无缝循环 MP4 或 PNG 序列帧 ZIP**，内置 `sparkle`（星芒流光）、`snow`（柔和飘雪）、`firefly`（暖光萤火升腾）、`sway`（透明挂件轻盈微摆）、`zoom`（电影感呼吸推进）5 种无缝循环特效，支持输出 4 帧关键帧对比条。
  - **外部视频合规转码与打包（`export-video` / `export-sequence`）**：支持把即梦、可灵、Veo 等 AI 图生视频工具生成的原始视频，一键裁切转码为符合微信 H.264 / yuv420p / 码率 / 时长规范的 MP4，或拆帧打包为 `00001.png`… 序列帧 ZIP。
  - **全自动合规质检（`verify`）**：自动检查尺寸、格式、体积、透明通道、气泡挂件 `(0,96)–(480,312)` 禁区像素、序列帧命名与帧数、MP4 编码/帧率/码率/时长。
  - **纯 MIT 轻量开源**：无大体积第三方二进制包，完全离线本地运行，不上传任何图片。

---

## 在 Agent 里使用

安装完成后，直接在对话中描述想法或附参考图：

> 用 `red-packet-cover-skill` 帮我为我的橘猫设计一张新年红包封面，参考 10 号蜡笔招财猫风格，先给我看原图。

> 把我这张 `cover_raw.png` 生成一张带安全区红线的三合一预览看板，确认没遮挡后再帮我导出 957×1278 的上传图片并做合规校验。

> 帮我检查这个气泡挂件 `bubble_pendant.png` 是否符合微信官方规范，如果中部禁区有越界像素帮我自动清理。

---

## CLI 工具独立用法

也可以直接运行 [scripts/redpacket_tool.py](scripts/redpacket_tool.py)：

```bash
# 1. 生成三合一综合预览看板（拆红包页 + 聊天气泡 + 详情页展开前，带安全区红线）
python3 scripts/redpacket_tool.py showcase raw_art.png showcase.png \
  --name "微信用户" --greeting "恭喜发财，大吉大利" --safe-zone

# 2. 生成单张拆红包页预览
python3 scripts/redpacket_tool.py preview raw_art.png preview.png --safe-zone

# 3. 按指定裁剪重心导出 957×1278 合规封面图（<=500KB，并自动执行合规校验）
python3 scripts/redpacket_tool.py export cover raw_art.png upload_cover.jpg --anchor top

# 4. 导出气泡挂件并自动清理中部不可编辑区 (0,96)-(480,312)
python3 scripts/redpacket_tool.py export bubble-pendant raw_pendant.png bubble_pendant.png --clean-forbidden

# 5. 一键生成动态封面 MP4、透明挂件序列帧 ZIP 与动态封面故事 MP4
python3 scripts/redpacket_tool.py animate cover-video raw_art.png cover_dynamic.mp4 --effect sparkle --duration 3.0 --contact-sheet keyframes.png
python3 scripts/redpacket_tool.py animate cover-pendant-sequence pendant.png pendant_dynamic.zip --effect sway --duration 2.5
python3 scripts/redpacket_tool.py animate story-video story_raw.png story_dynamic.mp4 --effect firefly --duration 4.0

# 6. 将外部 AI 图生视频一键转码/拆帧为合规素材
python3 scripts/redpacket_tool.py export-video cover-video ai_video.mp4 upload_cover.mp4 --start 0 --duration 3.0
python3 scripts/redpacket_tool.py export-sequence cover-sequence ai_video.mp4 upload_frames.zip --duration 2.5

# 7. 独立校验静态图、PNG 序列帧 ZIP 或 MP4 视频
python3 scripts/redpacket_tool.py verify cover upload_cover.jpg
python3 scripts/redpacket_tool.py verify cover-pendant pendant.png
python3 scripts/redpacket_tool.py verify cover-sequence frames.zip
python3 scripts/redpacket_tool.py verify cover-video dynamic_cover.mp4
```

---

## 目录结构

```text
red-packet-cover-skill/
├── SKILL.md                        # Agent Skill 核心工作流与指令
├── README.md                       # 使用说明文档
├── LICENSE                         # MIT License
├── references/
│   ├── style-guide.md              # 36 款风格目录与防遮挡 AI 提示词配方
│   ├── specifications.md           # 2026 微信官方 6 类素材参数、动态规范与精确坐标
│   └── review-checklist.md         # 上传前合规与审核自检清单
├── scripts/
│   ├── requirements.txt            # Python 依赖（Pillow）
│   └── redpacket_tool.py           # 一体化工具：export / preview / showcase / verify
└── tests/
    └── test_redpacket_tool.py      # 完整单元测试
```

---

## 运行测试

```bash
python3 -m unittest discover -s tests -v
```

---

## 声明

- 本项目的模拟预览图仅供本地构图参考，**不可直接作为上传素材**；最终上传规范、审核标准与展示效果以[微信红包封面开放平台](https://cover.weixin.qq.com/)为准。
- 脚本和文档采用 [MIT 许可证](LICENSE)。
