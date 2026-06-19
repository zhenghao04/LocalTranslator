# Quick Translator

一个轻量 Windows 弹窗翻译小程序。运行后按 `Alt+、` 呼出窗口，程序会自动判断输入内容是中文还是英文，并翻译到另一种语言。

## 使用方式

1. 双击 `run_translator.bat` 启动。
2. 按 `Alt+、` 呼出翻译窗口。
3. 如果你在其他软件里选中了文字，再按快捷键，程序会尝试自动读取选中文字并翻译。
4. 直接在输入框里打字也可以，停顿约 0.6 秒后自动翻译。

## 本地词库

- 双击 `update_dictionary.bat`：下载并构建本地 SQLite 词库。
- 英译中词库来源：ECDICT（MIT License，https://github.com/skywind3000/ECDICT）。
- 中译英词库来源：CC-CEDICT（CC BY-SA 4.0，https://www.mdbg.net/chinese/dictionary?page=cedict）。
- 翻译时会先查本地词库，结果区会显示“词库依据”；随后再显示“在线翻译”。
- 词库适合校验单词、短语、术语；完整句子的语序和上下文仍由在线翻译处理。

## 离线整句翻译

- 双击 `install_offline_translation.bat`：安装 Argos Translate 和中英双向离线模型。
- Argos 中英模型质量不稳定，目前作为实验性能力保留，默认不参与翻译。
- 如需重新启用，可在 `quick_translator.py` 顶部把 `ENABLE_OFFLINE_TRANSLATION` 改成 `True`。
- 重复翻译会写入 `data/translation_cache.sqlite3`，目前只复用 Google 在线翻译缓存。

翻译优先级：本地词库即时显示 -> Google 在线翻译缓存 -> Google 在线翻译。MyMemory 质量波动较大，默认不再兜底。

## 开机自启动

- 双击 `enable_startup.bat`：开启当前用户登录后自动启动。
- 双击 `disable_startup.bat`：关闭开机自启动。
- 自启动时程序会静默驻留后台，不弹命令行窗口；需要翻译时按 `Alt+、` 呼出。

## 快捷键

- `Alt+、`：呼出翻译窗口
- `Ctrl+Enter`：立即翻译
- `Esc`：隐藏窗口
- `Ctrl+L`：清空

不同键盘或中文输入法里，`、` 可能对应 `\` 键，也可能对应 `/` 键；程序会同时兼容这两种常见按法。

## 说明

- 程序使用 Python 标准库实现，不需要安装第三方包。
- 默认使用 Google Translate 公共 endpoint，需要联网；MyMemory 兜底默认关闭。
- 默认全局启动快捷键是 `Alt+、`，可以在 `quick_translator.py` 顶部修改 `HOTKEY_LABEL` 和热键常量。
- 关闭窗口只会隐藏到后台；点击窗口右上角的“退出”按钮才会真正退出程序。
- 开机自启动通过 Windows 当前用户的“启动”文件夹实现，不需要管理员权限。
- 本地词库文件生成在 `data/translator_dictionary.sqlite3`，该目录是本机生成数据，不纳入 Git。
- 离线翻译依赖安装在项目内的 `.venv-argos` 虚拟环境，不污染主 Python 环境。
