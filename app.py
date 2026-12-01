from __future__ import annotations

import sqlite3

import pandas as pd
import streamlit as st

from grading_core import (
    DATA_PATH,
    DB_PATH,
    initialize_database,
    load_source,
    prepare_grades,
    read_grades,
    save_grades,
)

st.set_page_config(page_title="STAT2030 성적 조회", page_icon="📊", layout="wide")

st.markdown(
    """
    <style>
      .block-container {max-width: 1120px; padding-top: 2.3rem; padding-bottom: 3rem;}
      [data-testid="stMetric"] {background:#f6f8fb; padding:1rem 1.1rem; border:1px solid #e6eaf0; border-radius:12px;}
      .grade-chip {display:inline-block; padding:.35rem .8rem; border-radius:999px; background:#eef2ff; color:#334db3; font-weight:700;}
      div.stButton > button {min-height:2.7rem;}
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("STAT2030 성적 조회")
st.caption("학생 성적을 확인하고 학습을 응원합니다.")

initialize_database()


def refresh_from_source() -> tuple[bool, str]:
    if not DATA_PATH.exists():
        return False, f"입력 파일이 없습니다: `{DATA_PATH}`"
    try:
        frame = prepare_grades(load_source(DATA_PATH))
        save_grades(frame)
        return True, f"{len(frame)}명의 성적을 불러왔습니다."
    except (ValueError, OSError, sqlite3.Error, pd.errors.ParserError) as exc:
        return False, f"성적 파일을 처리하지 못했습니다: {exc}"


if DATA_PATH.exists() and not st.session_state.get("loaded_once", False):
    ok, message = refresh_from_source()
    st.session_state.loaded_once = True
    if ok:
        st.toast(message, icon="✅")
    else:
        st.error(message)

grades = read_grades()

if st.session_state.get("show_result", False):
    sid = st.session_state.get("result_sid", "")
    name = st.session_state.get("result_name", "")
    row = grades.loc[(grades["sid"].astype(str) == sid) & (grades["name"].astype(str) == name)]

    st.subheader("개별 성적")
    if row.empty:
        st.warning("성적 정보를 찾을 수 없습니다. 학번과 이름을 확인해 주세요.")
    else:
        student = row.iloc[0]
        st.markdown(f"### {student['name']} 학생 — {student['grade']} 등급", unsafe_allow_html=True)
        st.caption(f"학번 {student['sid']}　·　{student['dept']}")

        columns = st.columns(4)
        metrics = [
            ("중간고사", f"{student['mid']:g} / 40"),
            ("기말고사", f"{student['fin']:g} / 40"),
            ("출석", f"{student['att']} / 10"),
            ("과제", f"{student['hw']:g} / 10"),
        ]
        for column, (label, value) in zip(columns, metrics):
            column.metric(label, value)

        total_col, rank_col, attendance_col = st.columns(3)
        total_col.metric("총점", f"{student['total']:g} / 100")
        rank_col.metric("순위", f"{int(student['rank'])} / {len(grades)}")
        attendance_col.metric("결석 횟수", f"{int(student['absent'])}회")

        encouragement = {
            "A": "훌륭한 성과입니다! 꾸준히 쌓아온 노력이 좋은 결과로 이어졌어요. 지금의 호기심과 학습 흐름을 이어가 봅시다.",
            "B": "좋은 성과를 거두었습니다. 이해한 내용을 차근차근 다져가면 다음 단계로 더 성장할 수 있어요.",
            "C": "한 학기 동안 수고 많았습니다. 이번 결과를 바탕으로 한 가지씩 보완해 나가면 분명 더 나아질 거예요.",
            "F": "결과가 아쉽더라도 배움의 가능성이 사라지는 것은 아닙니다. 부족했던 부분을 살펴보고, 작은 목표부터 다시 시작해 봐요. 응원합니다.",
        }
        if student["att"] == 0 or student["hw"] == 0:
            encouragement += " 출석 또는 과제 점수에 따른 F 기준이 적용되었습니다. 관련 문의가 있다면 담당자에게 확인해 주세요."
        st.info(encouragement)

    if st.button("조회 완료", type="primary", use_container_width=True):
        for key in ("show_result", "result_sid", "result_name", "sid_input", "name_input"):
            st.session_state.pop(key, None)
        st.rerun()

else:
    st.subheader("수업 현황")
    if grades.empty:
        st.info(
            "아직 성적 데이터가 없습니다. `data/scr.csv`에 성적 파일을 넣은 뒤 앱을 새로고침해 주세요. "
            "앱 실행 시 SQLite 데이터베이스와 테이블은 자동으로 준비됩니다."
        )
        st.code("sid,name,dept,mid,fin,absent,hw\n20260001,홍길동,컴퓨터공학과,35,37,1,9", language="csv")
    else:
        counts = grades["grade"].value_counts().reindex(["A", "B", "C", "F"], fill_value=0)
        chart_col, histogram_col = st.columns(2)
        with chart_col:
            st.markdown("#### 등급별 학생 수")
            st.bar_chart(counts.rename("학생 수"), color="#4f6bed", height=280)
        with histogram_col:
            st.markdown("#### 총점 분포")
            bins = pd.cut(grades["total"], bins=10, include_lowest=True).value_counts(sort=False)
            bins.index = bins.index.astype(str)
            st.bar_chart(bins.rename("학생 수"), color="#27a889", height=280)
        st.caption(f"등록 학생 {len(grades)}명 · 등급 분포는 출석·과제 F 예외 규정 적용 후 집계됩니다.")

    st.divider()
    st.subheader("내 성적 조회")
    with st.form("lookup_form", clear_on_submit=False):
        left, right = st.columns(2)
        sid = left.text_input("학번", key="sid_input", placeholder="학번을 입력하세요")
        name = right.text_input("이름", key="name_input", placeholder="이름을 입력하세요")
        submitted = st.form_submit_button("성적 조회", type="primary", use_container_width=True)

    if submitted:
        if not sid.strip() or not name.strip():
            st.warning("학번과 이름을 모두 입력해 주세요.")
        elif grades.empty:
            st.warning("조회할 성적 데이터가 아직 없습니다.")
        else:
            matches = grades.loc[
                (grades["sid"].astype(str).str.strip() == sid.strip())
                & (grades["name"].astype(str).str.strip() == name.strip())
            ]
            if matches.empty:
                st.error("입력한 학번과 이름에 해당하는 성적을 찾지 못했습니다.")
            else:
                st.session_state.show_result = True
                st.session_state.result_sid = sid.strip()
                st.session_state.result_name = name.strip()
                st.rerun()

    if DATA_PATH.exists():
        with st.expander("성적 파일 다시 불러오기"):
            st.caption(f"현재 원본: `{DATA_PATH}`")
            if st.button("CSV/Excel 다시 가져오기"):
                ok, message = refresh_from_source()
                if ok:
                    st.success(message)
                    st.rerun()
                else:
                    st.error(message)

st.divider()
st.caption(f"데이터베이스: `{DB_PATH.name}` · 학번과 이름이 모두 일치해야 조회됩니다.")
