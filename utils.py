import math
import re
from typing import Any

import pandas as pd


ERA_START_YEAR = {"明治": 1867, "大正": 1911, "昭和": 1925, "平成": 1988, "令和": 2018}


def normalize_text(value: Any) -> str:
    """セル検索用に空白・全半角の差をならす。"""
    if pd.isna(value):
        return ""
    return str(value).replace("　", " ").replace("\n", " ").strip()


def as_number(value: Any) -> float | None:
    if isinstance(value, bool) or pd.isna(value):
        return None
    if isinstance(value, (int, float)):
        return float(value) if math.isfinite(float(value)) else None
    text = normalize_text(value).replace(",", "")
    # 数式の説明文（例: "1500円 × 1700kW"）を金額として誤認しない。
    match = re.fullmatch(r"[-+]?\d+(?:\.\d+)?", text)
    return float(match.group()) if match else None


def parse_year_month(*texts: Any) -> pd.Period | None:
    """和暦／西暦の表題、またはシート名から対象年月を取得する。"""
    joined = " ".join(normalize_text(text) for text in texts)
    western = re.search(r"(20\d{2})\s*[./年]\s*(1[0-2]|0?[1-9])", joined)
    if western:
        return pd.Period(f"{western.group(1)}-{int(western.group(2)):02d}", freq="M")
    era = re.search(r"(明治|大正|昭和|平成|令和)\s*(元|\d+)年?\s*(1[0-2]|0?[1-9])月", joined)
    if era:
        era_name, year_text, month = era.groups()
        era_year = 1 if year_text == "元" else int(year_text)
        return pd.Period(f"{ERA_START_YEAR[era_name] + era_year}-{int(month):02d}", freq="M")
    # 平成28.2、28.2、2023.04 といったシート名にも対応。
    short = re.search(r"(?<!\d)(\d{1,2})\s*[./]\s*(1[0-2]|0?[1-9])(?!\d)", joined)
    if short:
        year, month = map(int, short.groups())
        return pd.Period(f"{1988 + year}-{month:02d}", freq="M") if year <= 60 else None
    return None
