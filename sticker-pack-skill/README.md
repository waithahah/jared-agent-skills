# 微信表情包生成 Skill

这套流程把原创角色做成微信表情专辑，提供生图提示词、投稿尺寸记录和本地批处理脚本。Codex 可从 [SKILL.md](SKILL.md) 开始。也可以独立运行脚本，只需 Python 3.10+ 和 Pillow 10+。

```powershell
python -m pip install 'Pillow>=10'
```

## 快速使用

以下命令在本目录运行。`./inputs/` 代表使用者自备的素材，输出目录须为新目录。动态输入是透明方形 PNG 四格图，静态输入是一张表情对应一张单帧图片。整套输入用 `01_收到.png`、`02_好的.png` 等双位编号命名，便于按文件顺序提交。

```powershell
# 先导出一张动态样张
python scripts/batch_resize.py pack --mode animated --sample --input ./inputs/01_收到.png --output ./out/sample-v1

# 导出整套动态主图、缩略图和含义词清单
python scripts/batch_resize.py pack --mode animated --input ./inputs/sheets --output ./out/animated-v1

# 静态版从单张原图制作，继续选用独立输出目录
python scripts/batch_resize.py pack --mode static --input ./inputs/stills --output ./out/static-v1

# 专辑配套分别输出，避免同名覆盖
python scripts/batch_resize.py resize --input ./inputs/cover.png --output ./out/cover-v1 --width 240 --height 240 --format png --require-alpha --max-bytes 500000
python scripts/batch_resize.py resize --input ./out/cover-v1/cover.png --output ./out/icon-v1 --width 50 --height 50 --format png --require-alpha --max-bytes 100000
python scripts/batch_resize.py resize --input ./inputs/banner.png --output ./out/banner-v1 --width 750 --height 400 --format jpg --fit cover --max-bytes 500000
```

`pack` 输出 `main-240/`、`thumb-120/` 和 `清单.tsv`。整套支持 8～24 张。`--sample` 允许先跑一张。PNG 无法按限制写出时，脚本会报实际字节数。`resize` 的 JPG 输出会逐步降低质量来尝试达标，透明区填白。`contain` 保留完整构图，`cover` 从中心裁切，配套图片导出后再看一遍构图。尺寸依据和检查方式见 [sizes.md](references/sizes.md)。

## 加固定文字或单独调节动作时间

准备一份 JSON，键为输入目录里的准确文件名。下面是单张样张的清单，也可给整套中的部分图片指定配置。

```json
{
  "01_收到.png": {
    "meaning": "收到",
    "caption": "收到",
    "duration_ms": [240, 140, 240, 140]
  }
}
```

运行时附加 `--manifest ./inputs/manifest.json --font <支持所用文字的本地字体文件>`。`meaning` 写入清单，`caption` 固定在主图顶部。没有写 `caption` 时保留源图文字。`duration_ms` 仅用于动态版，按左上、右上、左下、右下的顺序给出四帧毫秒数，可省略以沿用例中的默认节奏。想生成新画面时可用 [prompts.md](references/prompts.md)。

## 已上架的制作案例

《蒜了小宝动起来》使用投稿素材 v1，后台截图显示于 2026-11-18 上架，专辑包含 16 张动态表情。截图显示定价 10 微信豆且接受赞赏。价格和设置为本次案例记录，不能用来推算收入。

制作时先用「加油」试做一张，核对 240 像素下四个动作的区别，再分批做其他含义。批处理将独立文字叠进四帧，导出后逐帧重新解码。首次检查透明区域时出现 `ModuleNotFoundError: No module named 'scipy'`，改用连通区域检查和 Pillow 后完成导出。赞赏致谢图的 PNG 超出本地体积目标，用相同尺寸的高质量 JPG 重新导出。

案例素材占位为 `[你的原创角色参考图]`、`[你的 2×2 动作关键帧图]`、`[你的专辑配套图]`。模板默认记录为 **收入 0、发送量 0、播放量 0**，状态均为 **未采集**。使用真实后台数据时，同时写明来源和统计区间。

本目录的脚本和文档采用 [MIT 许可证](LICENSE)。
