from __future__ import annotations

import math
import sqlite3
from pathlib import Path

import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent
DATA_PATH = PROJECT_DIR / "data" / "scr.csv"
DB_PATH = PROJECT_DIR / "stat2030.db"
TABLE_NAME = "grades"
REQUIRED_COLUMNS = ("sid", "name", "dept", "mid", "fin", "absent", "hw")
SCORE_COLUMNS = ("mid", "fin", "absent", "hw")


def score_attendance(absent: int | float) -> int:
    """Convert absence count to the course attendance score."""
    if pd.isna(absent) or absent < 0 or not float(absent).is_integer():
        raise ValueError("결석 횟수(absent)는 0 이상의 정수여야 합니다.")
    if absent <= 1:
        return 10
    if absent <= 3:
        return 8
    if absent <= 5:
        return 6
    return 0


def assign_grades(total: pd.Series, att: pd.Series, hw: pd.Series) -> pd.Series:
    """Assign tie-aware cumulative percentile grades, then apply forced F rules.

    Grade bands are maximum quotas. Tied groups are not split across bands; a
    tie crossing a cutoff falls into the next band. Forced F rules take priority.
    """
    if not (len(total) == len(att) == len(hw)):
        raise ValueError("총점, 출석점수, 과제점수의 행 수가 일치해야 합니다.")
    count = len(total)
    if count == 0:
        return pd.Series(index=total.index, dtype="object", name="grade")

    # Use the last position in a tied group and floor quotas so grade bands
    # never exceed their requested maximum percentages. Ties move down intact.
    boundary_rank = total.rank(method="max", ascending=False)
    grades = pd.Series("F", index=total.index, dtype="object", name="grade")
    grades.loc[boundary_rank <= math.floor(count * 0.95)] = "C"
    grades.loc[boundary_rank <= math.floor(count * 0.70)] = "B"
    grades.loc[boundary_rank <= math.floor(count * 0.30)] = "A"
    grades.loc[(att == 0) | (hw == 0)] = "F"
    return grades


def prepare_grades(frame: pd.DataFrame) -> pd.DataFrame:
    """Validate source rows and calculate attendance, total, rank and grade."""
    missing = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError(f"필수 컬럼이 없습니다: {', '.join(missing)}")
    if frame.empty:
        raise ValueError("성적 데이터가 비어 있습니다.")

    result = frame.loc[:, REQUIRED_COLUMNS].copy()
    for column in ("sid", "name", "dept"):
        result[column] = result[column].astype("string").str.strip()
        if result[column].isna().any() or result[column].eq("").any():
            raise ValueError(f"{column} 컬럼에 비어 있는 값이 있습니다.")
    if result["sid"].duplicated().any():
        duplicates = result.loc[result["sid"].duplicated(keep=False), "sid"].unique()
        raise ValueError(f"중복 학번이 있습니다: {', '.join(map(str, duplicates))}")

    for column in SCORE_COLUMNS:
        result[column] = pd.to_numeric(result[column], errors="coerce")
        if result[column].isna().any() or not result[column].map(math.isfinite).all():
            raise ValueError(f"{column} 컬럼은 빈칸 없이 숫자로 입력해야 합니다.")
    for column, maximum in (("mid", 40), ("fin", 40), ("hw", 10)):
        if not result[column].between(0, maximum).all():
            raise ValueError(f"{column} 점수는 0~{maximum} 범위여야 합니다.")
    if (result["absent"] < 0).any() or not result["absent"].map(lambda value: float(value).is_integer()).all():
        raise ValueError("absent는 0 이상의 정수여야 합니다.")
    result["absent"] = result["absent"].astype("int64")

    result["att"] = result["absent"].map(score_attendance).astype("int64")
    result["total"] = result["mid"] + result["fin"] + result["att"] + result["hw"]
    result["rank"] = result["total"].rank(method="min", ascending=False).astype("int64")
    result["grade"] = assign_grades(result["total"], result["att"], result["hw"])
    return result.sort_values(["total", "sid"], ascending=[False, True], kind="stable").reset_index(drop=True)


def load_source(path: Path = DATA_PATH) -> pd.DataFrame:
    """Load CSV or Excel input while preserving student IDs as text."""
    if not path.exists():
        raise FileNotFoundError(f"입력 파일을 찾을 수 없습니다: {path}")
    suffix = path.suffix.lower()
    if suffix == ".csv":
        try:
            frame = pd.read_csv(path, dtype={"sid": "string"}, encoding="utf-8-sig")
        except UnicodeDecodeError:
            frame = pd.read_csv(path, dtype={"sid": "string"}, encoding="cp949")
        frame.columns = frame.columns.astype(str).str.strip()
        return frame
    if suffix in {".xlsx", ".xlsm", ".xls"}:
        frame = pd.read_excel(path, dtype={"sid": "string"})
        frame.columns = frame.columns.astype(str).str.strip()
        return frame
    raise ValueError("입력 파일은 CSV 또는 Excel(.xlsx, .xlsm, .xls)이어야 합니다.")


def initialize_database(db_path: Path = DB_PATH) -> None:
    """Create the SQLite database and grades table, even before CSV exists."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS grades (
                sid TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                dept TEXT NOT NULL,
                mid REAL NOT NULL,
                fin REAL NOT NULL,
                absent INTEGER NOT NULL,
                hw REAL NOT NULL,
                att INTEGER NOT NULL,
                total REAL NOT NULL,
                rank INTEGER NOT NULL,
                grade TEXT NOT NULL CHECK (grade IN ('A', 'B', 'C', 'F'))
            )"""
        )
        connection.execute("CREATE INDEX IF NOT EXISTS idx_grades_total ON grades(total DESC)")
        connection.commit()


def save_grades(frame: pd.DataFrame, db_path: Path = DB_PATH) -> None:
    """Replace database contents atomically with the complete calculated data."""
    initialize_database(db_path)
    columns = [*REQUIRED_COLUMNS, "att", "total", "rank", "grade"]
    with sqlite3.connect(db_path) as connection:
        connection.execute("BEGIN")
        connection.execute("DELETE FROM grades")
        frame.loc[:, columns].to_sql(TABLE_NAME, connection, if_exists="append", index=False)
        connection.commit()


def read_grades(db_path: Path = DB_PATH) -> pd.DataFrame:
    """Read calculated records from SQLite in rank order."""
    initialize_database(db_path)
    with sqlite3.connect(db_path) as connection:
        return pd.read_sql_query(
            "SELECT sid, name, dept, mid, fin, absent, hw, att, total, rank, grade "
            "FROM grades ORDER BY rank, sid",
            connection,
        )


def synchronize_database(source_path: Path = DATA_PATH, db_path: Path = DB_PATH) -> int:
    """Load, calculate, and persist the source file; return imported row count."""
    calculated = prepare_grades(load_source(source_path))
    save_grades(calculated, db_path)
    return len(calculated)
