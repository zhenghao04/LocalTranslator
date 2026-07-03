# LocalTranslator（本地翻译器）

<div align="center">
  <img src="ui/logo_with_txt.png" width="500" alt="LocalTranslator">
  <h4>
    <a href="README.md">中文</a>
    <span> | </span>
    <a href="README_EN.md">English</a>
  </h4>
</div>

LocalTranslator 是一个基于 PyQt6 和本地 T5 模型的桌面翻译工具，支持中文、英文、俄文之间互译。程序优先使用本地模型，不会在用户不知情的情况下静默联网下载。

## 功能特点

- 本地 AI 翻译：基于 `utrobinmv/t5_translate_en_ru_zh_small_1024`
- 离线优先：模型放在 `models/` 后即可离线运行
- 模型缓存：第一次翻译加载模型，后续翻译复用模型，减少等待
- 长文本分段：超过模型输入限制时自动拆分翻译
- 桌面体验：支持明暗主题、复制结果、交换语言、取消任务
- 发布友好：提供 PyInstaller 打包脚本和 NSIS 安装脚本

<img src="ui/demo.gif" width="500" alt="LocalTranslator demo">

## 快速开始

### 从源码运行

```bash
git clone https://github.com/zstar1003/LocalTranslator.git
cd LocalTranslator
uv sync
python download_models.py
python main.py
```

`download_models.py` 会把模型下载到项目根目录的 `models/`。模型体积较大，首次下载需要网络；下载完成后程序可离线运行。

### 允许程序自动下载模型

默认情况下，程序找不到本地模型时会给出明确提示并停止翻译。如果你希望开发调试时允许程序自动下载模型，可以设置环境变量：

```bash
set LOCALTRANSLATOR_ALLOW_DOWNLOAD=1
python main.py
```

自动下载的模型会保存到用户数据目录。

## 使用方法

1. 选择源语言和目标语言
2. 输入或粘贴文本
3. 点击“翻译”
4. 可在翻译中点击“取消”
5. 使用复制按钮复制结果

源语言和目标语言不能相同。长文本会自动分段翻译，耗时会比短文本更久。

## 构建可执行文件

构建离线发行版前，请先下载模型：

```bash
python download_models.py
package_all.bat
```

输出文件位于：

```text
dist/LocalTranslator/LocalTranslator.exe
```

## 创建安装程序

安装 NSIS 并将 `makensis` 加入 PATH 后运行：

```bash
create_installer.bat
```

输出安装包：

```text
LocalTranslator_Setup.exe
```

## 项目结构

```text
LocalTranslator/
├── main.py
├── download_models.py
├── package_all.bat
├── create_installer.bat
├── build.spec
├── installer.nsi
├── translator/
│   ├── config.py
│   ├── logging_config.py
│   ├── translation_service.py
│   ├── translation_thread.py
│   ├── translator_app.py
│   ├── text_formatter.py
│   └── themes.py
├── tests/
│   └── test_translation_service.py
├── ui/
└── models/
```

## 日志

打包后程序默认无控制台。运行日志会写入：

```text
%LOCALAPPDATA%/LocalTranslator/logs/app.log
```

## 开发检查

```bash
uv sync --extra dev
uv run pytest
uv run black .
uv run isort .
```

## 许可证

本项目使用 AGPL-3.0-only 许可证。
