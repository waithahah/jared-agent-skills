# 微信表情包生成 Skill

给一句描述或一张原创角色参考图，让 Agent 生成整套微信表情素材。按照案例规格，整包命令会交付按上传栏位整理的 ZIP、投稿文案、表情含义词清单和检查报告。

## 安装

### Codex

在 Codex 聊天或 CLI 中发送下面这句：

```text
$skill-installer 安装 https://github.com/waithahah/jared-agent-skills/tree/main/sticker-pack-skill
```

安装完成后，在输入框输入 `$` 查找 `sticker-pack-skill`。如果没有显示，重启 Codex 后再查找。也可以按下面的目录表手动安装。 [Codex 官方安装说明](https://learn.chatgpt.com/docs/build-skills#install-curated-skills-for-local-use)

### 手动安装

从 [GitHub 下载 ZIP](https://github.com/waithahah/jared-agent-skills/archive/refs/heads/main.zip) 后解压，把其中的 `sticker-pack-skill/` 整个目录复制到所用客户端的 Skills 目录。安装结果应为 `.../skills/sticker-pack-skill/SKILL.md`，同层保留 `scripts/` 和 `references/`。

| 客户端 | 仅当前项目 | 当前用户所有项目 | 如何调用 |
| --- | --- | --- | --- |
| Codex | 项目根目录下的 `.agents/skills/` | 用户主目录下的 `.agents/skills/` | `$sticker-pack-skill` |
| Claude Code | 项目根目录下的 `.claude/skills/` | 用户主目录下的 `.claude/skills/` | `/sticker-pack-skill` |

其他支持 Agent Skills 的客户端按自己的说明导入整个目录。生图和本地打包分别使用客户端可用的工具。 [Codex 的 Skills 路径](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills) · [Claude Code 的 Skills 路径](https://code.claude.com/docs/en/skills#choose-where-skills-load)

### 只运行本地脚本

如果你用的生成工具没有 Skills 安装入口，解压后直接进入 `sticker-pack-skill/`，用生成工具产出图片，再按下方「一条命令打包」安装 Pillow 并运行脚本。

## 在 Agent 里使用

让支持 Agent Skills 的客户端加载本目录，从 [SKILL.md](SKILL.md) 开始。可直接发送：

> 用 sticker-pack-skill 做一套上班族用的水獭动态表情，按微信表情专辑打包。

也可以附一张原创角色图，只说：

> 用这张图做一套微信表情包。

未指定时默认做 8 张静态表情。Agent 会从图片或描述中整理角色设定和含义词，先做代表样张，再补齐整套。完整自动协作需要客户端能调用生图工具、获取图片文件，并运行 Python。只会生图时，可按 [提示词](references/prompts.md) 生成和下载图片，再用下面的一条命令在本地打包。

## 一条命令打包

需要 Python 3.10+ 和 Pillow 10+。在本目录运行 `python -m pip install "Pillow>=10"` 安装依赖。把生成的图片保存到自己的工作目录，按下例创建 `pack.json`。图片路径须相对于清单所在目录。用新的输出目录运行：

```sh
python scripts/batch_resize.py bundle --manifest ./work/pack.json --output ./out/pack-v1
```

输出 `微信表情投稿素材.zip`、`预览.html` 和可直接查看的 `submission/`。ZIP 内有主图、缩略图、封面、横幅、图标、投稿文案、含义词清单及检查报告。预览用于检查小字和角色在 240 像素下的表现。实际提交时解压，按平台栏位选文件，并核对 [尺寸及提交前检查](references/sizes.md)。

本版已用合成素材验证静态和动态整包，并用一张真实 ImageGen 四格图验证动态样张。其他生图服务可按素材格式接入，尚无逐家实测结果。

## 清单示例

以下都是示例文件名，请用你自己的输出图替换。角色图已经排好字或想做无字表情时，省略 `caption`。没有指定版权归属时，投稿文案会留出由投稿者填写的位置。

```json
{
  "name": "水獭打工记",
  "description": "一只挂着蓝色工牌的小水獭，陪你从早安聊到下班。",
  "mode": "static",
  "stickers": [
    {"meaning": "收到", "caption": "收到", "source": "stills/01.png"},
    {"meaning": "好的", "caption": "好的", "source": "stills/02.png"},
    {"meaning": "在忙", "caption": "在忙", "source": "stills/03.png"},
    {"meaning": "别催", "caption": "别催", "source": "stills/04.png"},
    {"meaning": "加油", "caption": "加油", "source": "stills/05.png"},
    {"meaning": "抱抱", "caption": "抱抱", "source": "stills/06.png"},
    {"meaning": "早安", "caption": "早安", "source": "stills/07.png"},
    {"meaning": "下班啦", "caption": "下班啦", "source": "stills/08.png"}
  ],
  "assets": {
    "cover": {"source": "art/cover.png"},
    "banner": {"source": "art/banner.jpg"}
  }
}
```

- 动态版把 `mode` 改为 `animated`。每项的 `source` 指向一张正方形 2×2 动作图，或用 `"frames": ["01-a.png", "01-b.png", "01-c.png", "01-d.png"]` 代替 `source`，按左上、右上、左下、右下的姿势顺序写入四张同尺寸方形图。可选 `"duration_ms": [240, 140, 240, 140]`，四帧时长为 80 毫秒以上的 10 毫秒整数倍。
- 有真实透明通道的图直接使用。纯色底时，可在该表情或封面条目中添加 `"background": "#FF00FF"`，颜色必须跟实际出图一致。去底只处理边缘连通的指定颜色，完成后查看角色边缘。封面必须保留透明背景，横幅可以是完整场景。
- 如果找不到可用的中文字体，打包时加 `--font <本地中文字体文件>`。可选填 `copyright`、独立 `assets.icon`，或按需填 `assets.appreciation_prompt` 与 `assets.appreciation_thanks`。图标省略时由封面派生。
- `"limits": {"main": 500000, "thumb": 50000}` 可修改字节限制。也可用封面、横幅等条目名作为键。规格以投稿者看到的当前后台为准。

## 先验证一张或只处理现成素材

先跑 `bundle --sample --manifest ./work/pack.json --output ./out/sample-v1` 即可导出清单中的第一个表情并预览。样张模式只需要首张表情，专辑封面和横幅可稍后生成。

原有 `pack` 和 `resize` 命令可独立使用。给 `pack` 加字时，使用 `--manifest`、`--font` 和按文件名索引的清单，例如 `{"01.png":{"meaning":"收到","caption":"收到"}}`。整包的 `pack.json` 只用于 `bundle`。

```sh
python scripts/batch_resize.py pack --mode animated --sample --input ./work/sheet.png --output ./out/sample-v1
python scripts/batch_resize.py pack --mode static --input ./work/stills --output ./out/stills-v1
python scripts/batch_resize.py resize --input ./work/art/banner.jpg --output ./out/banner-v1 --width 750 --height 400 --format jpg --fit cover --max-bytes 500000
```

## 已上架案例

《蒜了小宝动起来》使用原投稿素材 v1，于 2026-11-18 上架。原流程从一张“加油”样张开始，用四个关键帧和固定文字完成 240×240 循环 GIF，再补齐 16 张。早期环境缺少 SciPy，后来改用连通区域检查；赞赏致谢图的 PNG 超出当时的导出目标，换成同尺寸 JPG。该案例记录的是原稿上架，升级版的 ZIP 仍需按实际后台核对后手动提交。

示例素材用 `[你的原创角色参考图]`、`[你的动作图]` 占位。数据示例中的收入、发送量和播放量默认填 0，状态为“未采集”。脚本和文档采用 [MIT 许可证](LICENSE)。
