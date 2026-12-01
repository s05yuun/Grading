from __future__ import annotations

from grading_core import DATA_PATH, DB_PATH, initialize_database, synchronize_database


def main() -> None:
    initialize_database()
    if DATA_PATH.exists():
        count = synchronize_database()
        print(f"{count}명의 성적을 {DB_PATH}에 저장했습니다.")
    else:
        print(f"DB 및 grades 테이블을 준비했습니다: {DB_PATH}")
        print(f"입력 파일을 추가하면 가져옵니다: {DATA_PATH}")


if __name__ == "__main__":
    main()
