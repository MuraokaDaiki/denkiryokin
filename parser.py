from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Iterable
import re

import pandas as pd
import xlrd

from config import FIELD_ALIASES, NUMERIC_COLUMNS
from utils import as_number, normalize_text, parse_year_month


def _sheet_title(frame: pd.DataFrame) -> str:
    values = [normalize_text(value) for value in frame.iloc[:4].to_numpy().ravel()]
    return " ".join(value for value in values if value)


def _is_second_factory(title: str, sheet_name: str) -> bool:
    text = f"{title} {sheet_name}"
    return "第2工場" in text or "第二工場" in text


def _is_revision(sheet_name: str) -> bool:
    return bool(pd.Series([sheet_name]).str.contains(r"\(\d+\)", regex=True).iloc[0])


def _numbers_near_label(frame: pd.DataFrame, row: int, column: int, *, rows: int = 0) -> list[float]:
    candidates: list[float] = []
    for r in range(row, min(row + rows + 1, len(frame))):
        start = column + 1 if r == row else column
        for c in range(start, len(frame.columns)):
            number = as_number(frame.iat[r, c])
            if number is not None:
                candidates.append(number)
    return candidates


def _extract_field(frame: pd.DataFrame, aliases: Iterable[str]) -> float | None:
    for alias in aliases:
        for row in range(len(frame)):
            for col in range(len(frame.columns)):
                text = normalize_text(frame.iat[row, col])
                if alias not in text:
                    continue
                # 金額・使用量のラベルは右隣の値を優先する。
                numbers = _numbers_near_label(frame, row, col)
                if numbers:
                    return numbers[0]
                # 見出しだけのときは次の2行の右側を検索する。
                numbers = _numbers_near_label(frame, row, col, rows=2)
                if numbers:
                    return numbers[0]
    return None


def _extract_contract_power(frame: pd.DataFrame) -> float | None:
    """「契約電力」の説明セルに含まれる `× 1700kW` を読み取る。"""
    for row in range(len(frame)):
        text = " ".join(normalize_text(value) for value in frame.iloc[row].tolist())
        if "契約電力" not in text:
            continue
        match = re.search(r"[×x]\s*([0-9,.]+)\s*kW", text, re.IGNORECASE)
        if match:
            return float(match.group(1).replace(",", ""))
    return None


def parse_sheet(frame: pd.DataFrame, sheet_name: str, source: str) -> dict | None:
    title = _sheet_title(frame)
    period = parse_year_month(title, sheet_name)
    if period is None:
        return None
    record = {
        "年月": period,
        "年月表示": str(period),
        "データ種別": source,
        "シート名": sheet_name,
        "第2工場": _is_second_factory(title, sheet_name),
        "改訂版": _is_revision(sheet_name),
    }
    for field, aliases in FIELD_ALIASES.items():
        record[field] = _extract_contract_power(frame) if field == "契約電力" else _extract_field(frame, aliases)
    return record


def _select_records(records: list[dict]) -> list[dict]:
    """同月の重複は改訂版を優先し、第2工場は合算対象として残す。"""
    grouped: dict[tuple, list[dict]] = defaultdict(list)
    for record in records:
        grouped[(record["年月"], record["データ種別"], record["第2工場"])].append(record)

    selected = []
    for candidates in grouped.values():
        revisions = [record for record in candidates if record["改訂版"]]
        selected.append(revisions[0] if revisions else candidates[0])
    return selected


def load_workbook(path: str | Path, source: str) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    workbook = xlrd.open_workbook(path)
    records = []
    for sheet_name in workbook.sheet_names():
        try:
            sheet = workbook.sheet_by_name(sheet_name)
            # pandas.read_excel をシートごとに呼ぶより大幅に速く、古い .xls も扱える。
            frame = pd.DataFrame([sheet.row_values(row) for row in range(sheet.nrows)])
            record = parse_sheet(frame, sheet_name, source)
            if record:
                records.append(record)
        except Exception:
            continue
    return records


def build_dataset(actual_file: str | Path, forecast_file: str | Path) -> pd.DataFrame:
    records = _select_records(load_workbook(actual_file, "実績") + load_workbook(forecast_file, "見込み"))
    if not records:
        return pd.DataFrame()
    raw = pd.DataFrame(records)
    # 同月・同種別の第1/第2工場を合算する。率（力率）は加算せず使用量加重平均にする。
    rows = []
    for (period, source), group in raw.groupby(["年月", "データ種別"], sort=True):
        row = {"年月": period, "年月表示": str(period), "データ種別": source,
               "工場": "合算" if len(group) > 1 else ("第2工場" if group["第2工場"].iloc[0] else "第1工場"),
               "元シート": " / ".join(group["シート名"])}
        for column in NUMERIC_COLUMNS:
            values = pd.to_numeric(group[column], errors="coerce")
            if column == "力率":
                weights = pd.to_numeric(group["使用量"], errors="coerce")
                row[column] = (values * weights).sum() / weights[values.notna()].sum() if values.notna().any() and weights.notna().any() else values.mean()
            else:
                row[column] = values.sum(min_count=1)
        rows.append(row)
    result = pd.DataFrame(rows).sort_values(["年月", "データ種別"]).reset_index(drop=True)
    result["単価"] = result["料金"] / result["使用量"].replace(0, pd.NA)
    result["年"] = result["年月"].dt.year
    result["月"] = result["年月"].dt.month
    result["年度"] = result["年"].where(result["月"] >= 4, result["年"] - 1).astype("Int64")
    result["前年同月比_料金"] = result.groupby("データ種別")["料金"].pct_change(12)
    result["前年同月比_使用量"] = result.groupby("データ種別")["使用量"].pct_change(12)
    result["前年同月比_単価"] = result.groupby("データ種別")["単価"].pct_change(12)
    result["料金_3か月移動平均"] = result.groupby("データ種別")["料金"].transform(lambda s: s.rolling(3, min_periods=1).mean())
    result["料金_12か月移動平均"] = result.groupby("データ種別")["料金"].transform(lambda s: s.rolling(12, min_periods=1).mean())
    return result
