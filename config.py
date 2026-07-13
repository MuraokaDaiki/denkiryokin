from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_INPUT_DIR = Path.home() / "Documents" / "電気料金"
DEFAULT_ACTUAL_FILE = DEFAULT_INPUT_DIR / "電力 金額計算書(実績).xls"
DEFAULT_FORECAST_FILE = DEFAULT_INPUT_DIR / "2,電力 金額計算書（見込み）.xls"

# 表記揺れをここへ追加すれば、新しい帳票にも対応できます。
FIELD_ALIASES = {
    "料金": ["当月発生電力料金"],
    "使用量": ["総使用量", "使用量"],
    "契約電力": ["契約電力"],
    "力率": ["月間力率", "力率"],
    "基本料金": ["＜基本料金＞"],
    "電力量料金": ["＜電力量料金＞", "電力量料金"],
    "燃料費調整額": ["燃料費調整単価 × 使用量", "燃料費調整額"],
    "再エネ賦課金": ["再生エネルギー単価 × 使用量", "再生エネルギー単価 × 使用料", "再生エネ単価 × 使用量"],
    "消費税": ["消費税"],
    "朝使用量": ["朝使用量"],
    "昼使用量": ["昼使用量"],
    "晩使用量": ["晩使用量"],
    "夜使用量": ["夜使用量"],
}

NUMERIC_COLUMNS = list(FIELD_ALIASES)
