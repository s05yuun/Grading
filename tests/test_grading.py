import pandas as pd
from pandas.testing import assert_frame_equal

from grading_core import (
    assign_grades,
    initialize_database,
    load_source,
    prepare_grades,
    read_grades,
    save_grades,
    score_attendance,
)


def sample_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "sid": [f"s{i:02}" for i in range(1, 11)],
            "name": [f"학생{i}" for i in range(1, 11)],
            "dept": ["컴퓨터공학과"] * 10,
            "mid": [38, 36, 34, 32, 30, 28, 26, 24, 22, 20],
            "fin": [38, 36, 34, 32, 30, 28, 26, 24, 22, 20],
            "absent": [0, 1, 2, 3, 4, 5, 6, 0, 0, 0],
            "hw": [10, 10, 10, 10, 10, 10, 10, 0, 10, 10],
        }
    )


def test_attendance_points_follow_absence_thresholds():
    assert [score_attendance(n) for n in range(8)] == [10, 10, 8, 8, 6, 6, 0, 0]


def test_total_rank_and_forced_failures_are_calculated():
    result = prepare_grades(sample_frame()).set_index("sid")
    assert result.loc["s01", "total"] == 96
    assert result.loc["s01", "rank"] == 1
    assert result.loc["s07", "att"] == 0
    assert result.loc["s07", "grade"] == "F"
    assert result.loc["s08", "hw"] == 0
    assert result.loc["s08", "grade"] == "F"


def test_grade_percentages_use_tie_aware_cumulative_cutoffs():
    result = prepare_grades(sample_frame())
    grades = result.set_index("sid")["grade"]
    assert grades.to_dict() == {
        "s01": "A", "s02": "A", "s03": "A", "s04": "B", "s05": "B",
        "s06": "B", "s07": "F", "s08": "F", "s09": "B", "s10": "C",
    }
    assert result["rank"].is_monotonic_increasing


def test_duplicate_scores_share_competition_rank_and_boundary_grade():
    frame = sample_frame().iloc[:5].copy()
    frame.loc[1, ["mid", "fin", "absent", "hw"]] = [38, 38, 0, 10]
    result = prepare_grades(frame)
    tied = result[result["total"] == 96]
    assert len(tied) == 2
    assert set(tied["rank"]) == {1}
    assert set(tied["grade"]) == {"B"}


def test_too_many_forced_failures_are_not_hidden_by_quota():
    frame = sample_frame()
    frame["absent"] = 6
    result = prepare_grades(frame)
    assert (result["grade"] == "F").all()


def test_grade_assigner_handles_small_classes_without_violating_forced_fail():
    result = assign_grades(pd.Series([100, 90, 80, 70, 60]), pd.Series([10, 10, 10, 0, 10]), pd.Series([10, 10, 10, 10, 0]))
    assert result.tolist() == ["A", "B", "B", "F", "F"]


def test_calculated_grades_round_trip_through_sqlite(tmp_path):
    expected = prepare_grades(sample_frame())
    database = tmp_path / "stat2030.db"
    save_grades(expected, database)

    actual = read_grades(database)

    assert actual["sid"].tolist() == expected["sid"].tolist()
    assert_frame_equal(
        actual[["att", "total", "rank", "grade"]],
        expected[["att", "total", "rank", "grade"]].reset_index(drop=True),
        check_dtype=False,
    )


def test_database_is_initialized_even_when_source_file_is_missing(tmp_path):
    database = tmp_path / "stat2030.db"
    initialize_database(database)

    actual = read_grades(database)

    assert actual.empty
    assert database.exists()


def test_csv_loader_preserves_leading_zero_student_ids(tmp_path):
    source = tmp_path / "scr.csv"
    source.write_text(
        "sid,name,dept,mid,fin,absent,hw\n00123,홍길동,컴퓨터공학과,30,35,1,9\n",
        encoding="utf-8",
    )

    result = load_source(source)

    assert result.loc[0, "sid"] == "00123"
