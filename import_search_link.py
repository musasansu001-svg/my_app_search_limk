from pathlib import Path
import random
import unicodedata
import pandas as pd
import streamlit as st

GA_ID = "G-KX2BKC79RK"

CSV_PATH = "question.csv"  # リポジトリのCSV名に合わせて設定
BASE_DIR = Path(__file__).resolve().parent


def normalize_answer(text: str) -> str:
    """解答比較用に全角→半角、前後空白を正規化する"""
    if text is None:
        return ""
    return unicodedata.normalize("NFKC", str(text)).strip()


def format_explanation(text: str) -> str:
    """CSV内の改行や \\n を整理し、Markdownで確実に改行させる"""
    if not text:
        return ""
    exp_raw = str(text).replace("\r\n", "\n").replace("\\n", "\n")
    lines = [line.strip() for line in exp_raw.split("\n") if line.strip()]
    return "  \n".join(lines)


def resolve_image_path(rel_or_abs_path: str) -> Path | None:
    """画像パスを解決し、存在すればPathを返す"""
    cleaned = str(rel_or_abs_path or "").strip()
    if not cleaned:
        return None
    p = Path(cleaned)
    if p.is_absolute():
        return p if p.exists() else None
    candidate = BASE_DIR / p
    if candidate.exists():
        return candidate
    cwd_candidate = Path.cwd() / p
    return cwd_candidate if cwd_candidate.exists() else None


def render_image_if_present(path_str: str, caption: str = "", missing_label: str = "画像") -> None:
    """指定された画像パスが存在すれば表示し、見つからなければ警告を出す"""
    cleaned = str(path_str or "").strip()
    if not cleaned:
        return
    resolved = resolve_image_path(cleaned)
    if resolved is not None:
        st.image(str(resolved), caption=caption or None, use_container_width=True)
    else:
        st.warning(f"{missing_label}が見つかりません: {cleaned}")


@st.cache_data(ttl=3600)
def load_questions(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.columns = [str(c).strip() for c in df.columns]

    for required_col in ["category", "school", "question", "answer"]:
        if required_col not in df.columns:
            st.error(
                f"CSVに '{required_col}' 列が見つかりません。"
                f"現在の列名: {list(df.columns)}"
            )
            st.stop()

    text_cols = [
        "id",
        "category",
        "sub_category",
        "difficulty",
        "school",
        "year",
        "question",
        "image",
        "answer",
        "explanation",
        "explanation_image",
        "note_url",
    ]
    for col in text_cols:
        if col in df.columns:
            df[col] = df[col].fillna("").astype(str).str.strip()
        else:
            df[col] = ""
    return df


df = load_questions(CSV_PATH)

# 学習履歴・出題回の初期化
if "solved_history" not in st.session_state:
    st.session_state["solved_history"] = {}
if "quiz_round" not in st.session_state:
    st.session_state["quiz_round"] = 0

st.title("📝 中学受験 塾 by むさ")
st.caption("カテゴリ・学校を選んでランダムに出題できます（どちらか一方だけでもOK）")
st.caption("一行問題に挑戦 志望校目指して努力してきた君ならできる！ 合格をつかみとろう！")

st.subheader("出題設定")

col1, col2 = st.columns(2)

# 1. category の選択肢
categories = ["すべて"] + sorted([c for c in df["category"].unique() if c])
with col1:
    selected_category = st.selectbox("カテゴリ（category）", categories)

# 2. school の選択肢
schools = ["すべて"] + sorted([s for s in df["school"].unique() if s])
with col2:
    selected_school = st.selectbox("学校（school）", schools)

# 3. 絞り込み処理
filtered_df = df.copy()
if selected_category != "すべて":
    filtered_df = filtered_df[filtered_df["category"] == selected_category]
if selected_school != "すべて":
    filtered_df = filtered_df[filtered_df["school"] == selected_school]

matched_count = len(filtered_df)
st.write(f"該当する問題：**{matched_count}問**")

if matched_count == 0:
    st.warning("条件に一致する問題がありません。別のカテゴリや学校を選んでください。")
else:
    base_counts = [1, 3, 5, 10, 20]
    count_options = [n for n in base_counts if n <= matched_count]
    if matched_count not in count_options:
        count_options.append(matched_count)
    count_options = sorted(count_options)

    default_index = count_options.index(5) if 5 in count_options else len(count_options) - 1
    desired_count = st.selectbox("出題する問題数", count_options, index=default_index)

    if st.button("🎲 ランダムに出題する", type="primary"):
        st.session_state["quiz_round"] += 1
        sampled_indices = random.sample(list(filtered_df.index), k=desired_count)
        st.session_state["current_questions"] = df.loc[sampled_indices].reset_index(drop=True)
        st.session_state["graded_result"] = None

# 4. 出題表示と「まとめて採点する」
if "current_questions" in st.session_state and not st.session_state["current_questions"].empty:
    q_df = st.session_state["current_questions"]
    current_round = st.session_state["quiz_round"]
    st.divider()
    st.subheader(f"今回の問題：全{len(q_df)}問")

    for idx, row in q_df.iterrows():
        with st.container(border=True):
            st.markdown(f"### 第{idx + 1}問")

            meta_parts = []
            if row.get("category"):
                meta_parts.append(f"カテゴリ：{row['category']}")
            if row.get("sub_category"):
                meta_parts.append(f"単元：{row['sub_category']}")
            if row.get("difficulty"):
                meta_parts.append(f"難易度：{row['difficulty']}")
            if row.get("school"):
                meta_parts.append(f"学校：{row['school']}")
            if row.get("year"):
                meta_parts.append(f"年度：{row['year']}")

            if meta_parts:
                st.caption(" / ".join(meta_parts))

            st.write(row["question"])
            render_image_if_present(
                row.get("image", ""),
                caption=f"第{idx + 1}問の図形",
                missing_label="問題図形",
            )
            st.text_input("解答を入力してください", key=f"ans_{current_round}_{idx}")

    if st.button("📝 まとめて採点する", type="primary"):
        results = []
        correct_count = 0

        for idx, row in q_df.iterrows():
            user_ans = st.session_state.get(f"ans_{current_round}_{idx}", "")
            correct_ans = row.get("answer", "")

            is_correct = normalize_answer(user_ans) == normalize_answer(correct_ans)
            if is_correct:
                correct_count += 1

            q_key = row.get("id") or row.get("question", f"q_{idx}")
            prev = st.session_state["solved_history"].get(q_key, {})
            ever_correct = prev.get("ever_correct", False) or is_correct

            st.session_state["solved_history"][q_key] = {
                "id": row.get("id", ""),
                "category": row.get("category", ""),
                "sub_category": row.get("sub_category", ""),
                "school": row.get("school", ""),
                "question": row.get("question", ""),
                "ever_correct": ever_correct,
                "last_result": "⭕ 正解" if is_correct else "❌ 不正解",
                "attempts": prev.get("attempts", 0) + 1,
            }

            results.append(
                {
                    "index": idx,
                    "is_correct": is_correct,
                    "user_ans": user_ans,
                    "correct_ans": correct_ans,
                    "question": row.get("question", ""),
                    "explanation": row.get("explanation", ""),
                    "explanation_image": row.get("explanation_image", ""),
                    "category": row.get("category", ""),
                    "school": row.get("school", ""),
                    "note_url": row.get("note_url", ""),
                }
            )

        st.session_state["graded_result"] = {
            "total": len(q_df),
            "correct": correct_count,
            "items": results,
        }

# 5. 採点結果と解説の表示
if st.session_state.get("graded_result"):
    res = st.session_state["graded_result"]
    total = res["total"]
    correct = res["correct"]
    rate = (correct / total * 100) if total > 0 else 0.0

    st.divider()
    st.subheader("🏆 採点結果")

    m1, m2 = st.columns(2)
    m1.metric("正解数", f"{correct} / {total} 問")
    m2.metric("正答率", f"{rate:.1f}%")

    st.info("解説を確認して復習しましょう！")
    st.subheader("問題ごとの結果")

    for item in res["items"]:
        mark = "⭕ 正解" if item["is_correct"] else "❌ 不正解"
        label = f"第{item['index'] + 1}問：{mark}"

        with st.expander(label, expanded=not item["is_correct"]):
            st.write(item["question"])
            st.write(f"**あなたの解答：** {item['user_ans'] if item['user_ans'] else '（未入力）'}")
            st.write(f"**正解：** {item['correct_ans']}")
            if item["explanation"]:
                st.markdown("**解説**")
                st.markdown(format_explanation(item["explanation"]))
            render_image_if_present(
                item.get("explanation_image", ""),
                caption="解説図形（補助線など）",
                missing_label="解説図形",
            )

            note_url = str(item.get("note_url", "") or "").strip()
            if note_url:
                target_url = note_url if note_url.startswith(("http://", "https://")) else f"https://{note_url}"
                st.link_button("📖 関連するnote記事・予想問題を見る", target_url)

# 6. 折りたたみ式の「できた問題・学習管理表」
history_dict = st.session_state.get("solved_history", {})
total_questions = len(df)
solved_count = sum(1 for v in history_dict.values() if v.get("ever_correct"))

st.divider()
with st.expander(f"📋 できた問題・学習管理表（できた：{solved_count} / {total_questions} 問）", expanded=False):
    if history_dict:
        rows_for_table = []
        for v in history_dict.values():
            rows_for_table.append(
                {
                    "状態": "✅ できた" if v["ever_correct"] else "📝 要復習",
                    "ID": v["id"],
                    "カテゴリ": v["category"],
                    "単元": v["sub_category"],
                    "学校": v["school"],
                    "前回": v["last_result"],
                    "挑戦回数": v["attempts"],
                    "問題": v["question"][:30] + ("…" if len(v["question"]) > 30 else ""),
                }
            )

        history_df = pd.DataFrame(rows_for_table)
        st.dataframe(history_df, use_container_width=True, hide_index=True)

        if st.button("🔄 学習履歴をリセットする"):
            st.session_state["solved_history"] = {}
            st.rerun()
    else:
        st.caption("まだ採点済みの問題はありません。問題を解いて「まとめて採点する」を押すとここに記録されます。")


# =====================================
# YouTube・noteへのリンク
# =====================================

st.divider()

st.subheader("📚 むさの算数学習コンテンツ")

st.markdown(
    """
    ### 🎥 YouTube  
    学校別の予想問題の解説動画を投稿してます
    [中学受験 塾 by むさ](https://www.youtube.com/channel/UCLRSIwS6mGemdKWtP71rI5Q) 

    ### 📖 note 
    学校別の予想問題、解答用紙、解答、解説を記載してます
    [むさの中学受験算数教材](https://note.com/musasansu_001)
    """
)