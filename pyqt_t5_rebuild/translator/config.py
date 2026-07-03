import os
import sys
from pathlib import Path

# 应用配置
APP_TITLE = "本地翻译器"
APP_NAME = "LocalTranslator"
APP_EXECUTABLE_NAME = "LocalTranslator"
APP_WIDTH = 900
APP_HEIGHT = 500
APP_MIN_WIDTH = 800
APP_MIN_HEIGHT = 450

APP_ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
USER_DATA_DIR = Path(
    os.getenv("LOCALAPPDATA", Path.home() / "AppData" / "Local")
) / APP_NAME
LOG_FILE = USER_DATA_DIR / "logs" / "app.log"

# 翻译模型配置
MODEL_NAME = "utrobinmv/t5_translate_en_ru_zh_small_1024"
MODEL_PATH = APP_ROOT / "models"
USER_MODEL_PATH = USER_DATA_DIR / "models"
MODEL_PATHS = (MODEL_PATH, USER_MODEL_PATH)
ALLOW_ONLINE_MODEL_DOWNLOAD = os.getenv("LOCALTRANSLATOR_ALLOW_DOWNLOAD") == "1"
MAX_INPUT_LENGTH = 1200
MAX_MODEL_INPUT_TOKENS = 512
MAX_GENERATED_TOKENS = 256

# 支持的语言
LANGUAGES = {"中文": "zh", "英文": "en", "俄文": "ru"}

# 默认字体
DEFAULT_FONT = "Microsoft YaHei UI"
DEFAULT_FONT_SIZE = 10

# 界面文本
TEXT_READY = "就绪"
TEXT_TRANSLATING = "正在翻译..."
TEXT_TRANSLATION_COMPLETE = "翻译完成"
TEXT_TRANSLATION_FAILED = "翻译失败"
TEXT_PREPARING = "准备翻译..."
TEXT_INPUT_PLACEHOLDER = "请在此输入要翻译的文本..."
TEXT_OUTPUT_PLACEHOLDER = "翻译结果将显示在这里..."
TEXT_WARNING = "警告"
TEXT_EMPTY_INPUT = "请输入要翻译的文本!"
TEXT_PROGRESS = "翻译进度:"
TEXT_TRANSLATE = "翻译"
TEXT_CANCEL = "取消"
TEXT_SWAP_TOOLTIP = "交换源语言和目标语言"
TEXT_CLEAR = "清除"
TEXT_INPUT = "输入"
TEXT_OUTPUT = "翻译结果"
TEXT_SOURCE_LANG = "源语言:"
TEXT_TARGET_LANG = "目标语言:"
TEXT_THEME_TOOLTIP = "切换主题"
TEXT_COPY = "复制"
TEXT_COPY_TOOLTIP = "复制到剪贴板"
TEXT_COPIED = "已复制到剪贴板"
TEXT_INPUT_TOO_LONG = "输入文本过长"
TEXT_INPUT_LENGTH_WARNING = (
    f"输入文本超过{MAX_INPUT_LENGTH}字符，程序会自动分段翻译，耗时会更久。"
)
TEXT_INPUT_LENGTH_INFO = f"当前字符数: {{}} / {MAX_INPUT_LENGTH}"
TEXT_SAME_LANGUAGE = "源语言和目标语言不能相同。"
TEXT_MODEL_MISSING = (
    "未找到本地模型。请先运行 python download_models.py 下载模型，"
    "或安装包含 models 目录的发行版。"
)
TEXT_TRANSLATION_CANCELLED = "已取消翻译"
