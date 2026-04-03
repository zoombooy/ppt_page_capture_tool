# PPT 翻页自动截图工具

一个用于**自动记录会议 / 视频 / 直播中 PPT 翻页内容**的小工具。

当你在电脑上观看线上会议、培训直播、录播课程或产品演示视频，并且画面中正在播放 PPT 时，这个工具会：

1. 定时截取屏幕或指定区域
2. 检测画面是否发生明显变化
3. 判断是否可能是 PPT 翻页
4. 等待画面稳定
5. 自动保存当前页截图

这样你就不需要手动一页一页截图了。

---

## 功能特点

- 自动检测 PPT 翻页
- 翻页后自动截图保存
- 支持整个屏幕监听
- 支持只监听指定区域
- 支持多显示器
- 支持简单去重，避免重复保存同一页
- 支持调试模式，方便调参数
- 适合会议、网课、培训、视频回看等场景

---

## 工作原理

这个工具不依赖 OCR，也不依赖 PowerPoint 软件本身。

它采用的是一种更通用的方式：

- 周期性截图
- 比较当前画面与上一帧的差异
- 当差异达到阈值时，认为页面可能发生切换
- 再继续观察几帧
- 如果画面稳定下来，则认为翻页完成
- 保存当前稳定画面

此外，工具还会用简单的图像哈希进行去重，尽量避免重复保存同一页。

---

## 适用场景

### 适合

- 腾讯会议、飞书会议、Teams、Zoom 等会议场景
- B 站课程、培训录播、教学视频
- 产品宣讲、项目汇报录屏
- 屏幕共享中的 PPT 演示

### 不太适合

- 画面持续剧烈变化的视频
- 演讲者频繁遮挡 PPT 的场景
- PPT 区域很小、文字特别模糊的场景
- 翻页动画特别复杂且持续时间很长的场景

---

## 环境要求

- Python 3.9 及以上
- Windows / macOS / Linux

> 更推荐在 Windows 上优先使用，因为大多数会议和录播场景都更常见。

---

## 安装依赖

```bash
pip install mss pillow numpy opencv-python
```

---

## 文件说明

项目当前包含：

- `ppt_page_capture_tool.py`：主程序
- `captures/`：默认截图输出目录
- `capture_log.jsonl`：截图日志文件，记录每次保存的信息

---

## 快速开始

### 1. 直接运行

```bash
python ppt_page_capture_tool.py
```

默认行为：

- 监听主显示器
- 每 1 秒截图一次
- 检测翻页后自动保存到 `captures/` 目录

### 2. 指定输出目录

```bash
python ppt_page_capture_tool.py --output captures_meeting
```

### 3. 设置更快的检测频率

```bash
python ppt_page_capture_tool.py --interval 0.8
```

说明：

- 数值越小，检测越及时
- 但 CPU 占用会略高

### 4. 指定显示器

```bash
python ppt_page_capture_tool.py --monitor 2
```

### 5. 只监听 PPT 区域

```bash
python ppt_page_capture_tool.py --region 100,120,1280,720
```

格式说明：

```text
left,top,width,height
```

这通常是最推荐的使用方式，因为检测更准确，也不容易被会议头像、聊天框、鼠标移动干扰。

---

## 参数说明

### `--output`

输出目录，默认：

```bash
captures
```

### `--interval`

每隔多少秒截图一次，默认：

```bash
1.0
```

建议：

- `0.5 ~ 1.0`：翻页检测更快
- `1.0 ~ 1.5`：更省资源

### `--min-change`

识别为“页面发生变化”的阈值，默认：

```bash
0.06
```

含义：

- 值越小，越敏感
- 值越大，越保守

### `--stable-threshold`

判断画面是否已经稳定下来的阈值，默认：

```bash
0.015
```

### `--stable-frames`

连续多少帧都稳定，才认为翻页完成，默认：

```bash
2
```

### `--dedupe-hash-distance`

图像哈希去重阈值，默认：

```bash
8
```

### `--min-save-gap`

两次截图保存之间的最短间隔，默认：

```bash
2.0
```

### `--monitor`

指定监听的显示器编号，默认：

```bash
1
```

### `--region`

指定监听区域，格式：

```bash
--region left,top,width,height
```

例如：

```bash
--region 100,120,1280,720
```

### `--debug`

开启调试日志：

```bash
python ppt_page_capture_tool.py --debug
```

启用后会打印：

- 当前帧变化比例
- 是否进入翻页等待状态
- 是否识别为重复页
- 是否触发保存

---

## 输出结果

截图会保存在输出目录中，例如：

```text
captures/
├── page_0001_20260403_153201.png
├── page_0002_20260403_153218.png
├── page_0003_20260403_153245.png
└── capture_log.jsonl
```

### 文件命名规则

```text
page_页码_时间戳.png
```

例如：

```text
page_0003_20260403_153245.png
```

---

## 日志文件说明

每次保存截图后，工具还会写入一条日志到：

```text
capture_log.jsonl
```

每一行是一个 JSON 对象，例如：

```json
{"page_index": 3, "file": "page_0003_20260403_153245.png", "saved_at": "2026-04-03T15:32:45", "change_ratio": 0.011245, "region": [100,120,1280,720], "monitor_index": 1}
```

可以用于后续：

- 统计翻页时间
- 生成索引
- 做自动整理

---

## 推荐使用方式

最推荐的方式是：

1. 打开会议或视频
2. 找到 PPT 显示区域
3. 用 `--region` 只监听 PPT 区域
4. 先用 `--debug` 观察参数是否合适
5. 确认效果后正式运行

例如：

```bash
python ppt_page_capture_tool.py --region 180,120,1360,768 --interval 0.8 --debug
```

确认效果正常后：

```bash
python ppt_page_capture_tool.py --region 180,120,1360,768 --interval 0.8 --output meeting_20260403
```

---

## 常见问题

### 1. 为什么没有截图？

可能原因：

- 变化阈值太高
- PPT 区域太小
- 监听的是整屏，会议头像、弹窗、鼠标干扰判断
- 当前显示器编号不对

解决建议：

- 加 `--debug`
- 把 `--min-change` 调小，例如 `0.04`
- 使用 `--region` 只监听 PPT 区域

### 2. 为什么会重复截图？

可能原因：

- 翻页动画较长
- 页面变化比较频繁
- 去重阈值过宽松

解决建议：

```bash
python ppt_page_capture_tool.py --stable-frames 3 --min-save-gap 3 --dedupe-hash-distance 6
```

### 3. 为什么截图太晚？

可能原因：

- `--interval` 太大
- `--stable-frames` 太高

解决建议：

- 把 `--interval` 调小，例如 `0.5`
- 把 `--stable-frames` 调成 `2`

### 4. 为什么误判很多？

可能原因：

- 监听了整个会议窗口
- 讲话人的摄像头、聊天消息、鼠标移动都在变

解决建议：

- 尽量只监听 PPT 区域
- 适当提高 `--min-change`
- 适当提高 `--stable-threshold`

---

## 调参建议

### 场景 1：普通会议 PPT

```bash
python ppt_page_capture_tool.py --region 180,120,1360,768 --interval 0.8
```

### 场景 2：翻页快、想更灵敏

```bash
python ppt_page_capture_tool.py --region 180,120,1360,768 --interval 0.5 --min-change 0.04
```

### 场景 3：误判比较多

```bash
python ppt_page_capture_tool.py --region 180,120,1360,768 --min-change 0.08 --stable-frames 3 --min-save-gap 3
```

### 场景 4：先调试

```bash
python ppt_page_capture_tool.py --region 180,120,1360,768 --debug
```

---

## 局限性说明

当前版本属于基于画面变化的第一版，优点是简单、稳定、依赖少；缺点是它不知道“这是不是 PPT”，只是根据画面变化推断。

所以它会受到以下因素影响：

- 摄像头画面变化
- 鼠标移动
- 视频弹幕或聊天弹窗
- 翻页动画
- 演讲者切换窗口

因此，**区域截取**是提升准确率的关键。

---

## 后续可扩展方向

后续可以继续升级成更强版本，例如：

- 鼠标框选 PPT 区域
- 自动检测 PPT 主区域
- OCR 识别页码 / 标题辅助判断
- 自动生成 PDF
- 自动按时间整理会议纪要
- 自动导入 Obsidian
- 自动生成 Markdown 索引
- 热键开始 / 暂停监听
- 系统托盘运行

---

## 开发说明

主程序核心逻辑分为几部分：

- `capture_screen()`：截图
- `preprocess_for_compare()`：缩放 + 灰度 + 模糊预处理
- `calc_change_ratio()`：计算画面变化比例
- `save_frame()`：保存截图
- `is_duplicate_page()`：去重判断
- `run()`：主循环

整体流程如下：

```text
截图 -> 预处理 -> 计算变化 -> 判断是否翻页 -> 等待稳定 -> 去重 -> 保存
```

---

## 许可证

当前脚本适合作为个人工具或内部辅助工具使用。

如果后续准备扩展成正式项目，建议再补充：

- LICENSE
- requirements.txt
- release 打包脚本
- GUI 版本

---

## 一句话总结

这是一个专门用来**自动记录会议 / 视频中 PPT 翻页内容**的轻量级工具，适合在线上演示、培训或会议中自动保存每一页 PPT。
