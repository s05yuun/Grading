# Grading dashboard (STAT2030)

## 1. Project setup (WSL2 Ubuntu)

```bash
cd /home/kilroy/prj/grading
uv init --bare --name grading --python 3.12
uv venv grading --python 3.12
uv add streamlit pandas openpyxl
UV_PROJECT_ENVIRONMENT=grading uv sync --python 3.12
```

SQLite is included in Python's standard library. Do not run `uv add sqlite3`; it is not a separately installable package. `openpyxl` is for Excel input. The project also includes pytest for tests:

```bash
uv add --dev pytest
UV_PROJECT_ENVIRONMENT=grading uv sync --python 3.12
```

If already initialized, skip `uv init` / `uv venv`; run `UV_PROJECT_ENVIRONMENT=grading uv sync --python 3.12` to install dependencies into the `grading/` environment.

## 2. Add the source file

Copy the provided CSV to:

```text
/home/kilroy/prj/grading/data/scr.csv
```

Expected headers (case-sensitive):

```text
sid,name,dept,mid,fin,absent,hw
```

`data/scr.csv` currently contains 20 clearly fictional records with IDs prefixed `TEST`. They are only for demonstrating and testing the dashboard; remove or replace this sample before using real class records.

## 3. 등급 정책

출석점수: 결석 0~1회는 10점, 2~3회는 8점, 4~5회는 6점, 6회 이상은 0점입니다. 총점은 `mid + fin + att + hw`이며, 순위는 공동 순위(동점자는 같은 순위, 다음 순위는 건너뜀)로 계산합니다.

등급 비율은 상위 누적 기준 A 30%, B 70%, C 95%, 나머지 F의 최대 비율로 적용합니다. 동점자는 같은 등급으로 묶어 경계 동점 그룹이 컷오프를 넘으면 다음 등급으로 내려갑니다. 출석 0점 또는 과제 0점의 강제 F는 비율과 관계없이 우선 적용하므로 실제 F 비율은 5%를 넘을 수 있습니다.

## 4. Run tests and initialize the database

```bash
cd /home/kilroy/prj/grading
source grading/bin/activate
uv sync --active --python 3.12 --no-install-project
python -m pytest -q
python init_db.py
```

The `python init_db.py` command creates `stat2030.db` and its `grades` table even if the CSV is not present. When `scr.csv` exists, it validates, calculates, and saves all records. The Streamlit app also imports the source data automatically on its first run; use the in-app reload control after replacing the file.

Run the application using the `grading/` virtual environment configured above. The repo-local `.venv` is not the configured environment for this project.

## 5. Start Streamlit

```bash
cd /home/kilroy/prj/grading
source grading/bin/activate
streamlit run app.py --server.address 0.0.0.0
```

Open <http://localhost:8501> in the Windows browser. If port 8501 is already in use, append `--server.port 8502` and open `http://localhost:8502`.

The dashboard shows grade distribution and a total-score histogram, then looks up an individual only when both ID and name match. “조회 완료” clears the form state and returns to the dashboard. Keep the database and dashboard access private: grades and identifiers are sensitive student records. This is a single-page Streamlit prototype, not an authenticated production records system.
# grading
