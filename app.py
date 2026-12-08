"""
NSCT Prep - Operating System Quiz App
-------------------------------------
Stack: Python + Streamlit + Groq API (free models) + Generative AI

How to run:
    1. pip install -r requirements.txt
    2. Get a FREE Groq API key from https://console.groq.com/keys
    3. Set it in any ONE of these ways:
         - Paste it in the sidebar of the app, OR
         - Create .streamlit/secrets.toml with:  GROQ_API_KEY = "your_key"
         - Or set environment variable GROQ_API_KEY
    4. streamlit run app.py

Deploy on Streamlit Cloud (from GitHub):
    - Push app.py + requirements.txt to a GitHub repo
    - Go to https://share.streamlit.io -> New app -> select repo -> app.py
    - In Advanced settings / Secrets, add:  GROQ_API_KEY = "your_key"
"""

import json
import os
import random
import re

import streamlit as st

try:
    from groq import Groq
except ImportError:
    Groq = None

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
SUBJECT = "Operating System"

FREE_MODELS = {
    "Llama 3.3 70B (best quality, free)": "llama-3.3-70b-versatile",
    "Llama 3.1 8B Instant (fastest, free)": "llama-3.1-8b-instant",
    "GPT-OSS 120B (free)": "openai/gpt-oss-120b",
    "GPT-OSS 20B (free, fast)": "openai/gpt-oss-20b",
}

OS_TOPICS = [
    "All Topics (Mixed)",
    "Processes and Threads",
    "CPU Scheduling",
    "Deadlock",
    "Synchronization and Semaphores",
    "Memory Management",
    "Virtual Memory and Paging",
    "File Systems",
    "Disk Scheduling",
    "Protection and Security",
]

PASS_PERCENT = 50

# Built-in demo quiz - lets the app (and the result screen) work even
# without a Groq API key.
DEMO_QUESTIONS = [
    {
        "question": "Which of the following is NOT a function of an operating system?",
        "options": [
            "Memory management",
            "Process scheduling",
            "Compiling a C program into machine code",
            "File management",
        ],
        "answer": 2,
        "explanation": "Compiling is the job of a compiler, not the OS. The OS manages memory, processes and files.",
        "topic": "Introduction",
    },
    {
        "question": "In Round Robin scheduling, what happens when a process's time quantum expires?",
        "options": [
            "The process is terminated",
            "The process is moved to the end of the ready queue",
            "The process is blocked forever",
            "The process gets the highest priority",
        ],
        "answer": 1,
        "explanation": "Round Robin preempts the running process after its time quantum and places it at the end of the ready queue.",
        "topic": "CPU Scheduling",
    },
    {
        "question": "Which condition is NOT necessary for a deadlock to occur?",
        "options": [
            "Mutual exclusion",
            "Hold and wait",
            "Preemption",
            "Circular wait",
        ],
        "answer": 2,
        "explanation": "Deadlock needs: mutual exclusion, hold and wait, NO preemption, and circular wait. Preemption actually prevents deadlock.",
        "topic": "Deadlock",
    },
    {
        "question": "What is 'thrashing' in virtual memory systems?",
        "options": [
            "A virus that corrupts the page table",
            "When the system spends more time paging than executing processes",
            "When the CPU overheats due to overclocking",
            "When two processes share the same page frame",
        ],
        "answer": 1,
        "explanation": "Thrashing happens when processes do not have enough frames, causing constant page faults so the CPU mostly waits for paging instead of doing useful work.",
        "topic": "Virtual Memory and Paging",
    },
    {
        "question": "Which page replacement algorithm can suffer from Belady's Anomaly?",
        "options": ["LRU", "Optimal (OPT)", "FIFO", "Clock"],
        "answer": 2,
        "explanation": "FIFO can suffer from Belady's Anomaly: increasing the number of frames can increase page faults. LRU and OPT never do.",
        "topic": "Virtual Memory and Paging",
    },
    {
        "question": "A semaphore with an initial value of 1 used to protect a critical section is called a:",
        "options": ["Counting semaphore", "Binary semaphore / mutex", "Spinlock semaphore", "Barrier semaphore"],
        "answer": 1,
        "explanation": "A binary semaphore (value 0 or 1) works like a mutex to allow only one process into the critical section at a time.",
        "topic": "Synchronization and Semaphores",
    },
    {
        "question": "In a paged memory system, the logical address is divided into:",
        "options": [
            "Segment number and offset",
            "Page number and page offset",
            "Frame number and offset",
            "Base and limit",
        ],
        "answer": 1,
        "explanation": "A logical address = page number (index into the page table) + page offset (position inside the page).",
        "topic": "Memory Management",
    },
    {
        "question": "Which disk scheduling algorithm moves the head in one direction serving all requests, then jumps back to the start?",
        "options": ["SSTF", "SCAN", "C-SCAN", "FCFS"],
        "answer": 2,
        "explanation": "C-SCAN (Circular SCAN) serves requests in one direction only, then returns to the beginning, giving more uniform wait times than SCAN.",
        "topic": "Disk Scheduling",
    },
    {
        "question": "What does the fork() system call do in Unix/Linux?",
        "options": [
            "Deletes a process",
            "Creates a new process that is a copy of the parent",
            "Splits a thread into two threads",
            "Opens a file for reading",
        ],
        "answer": 1,
        "explanation": "fork() creates a child process that is an almost identical copy of the parent; it returns 0 in the child and the child's PID in the parent.",
        "topic": "Processes and Threads",
    },
    {
        "question": "Internal fragmentation occurs in which memory allocation scheme?",
        "options": [
            "Contiguous allocation with variable partitions",
            "Paging",
            "Segmentation only",
            "Swapping",
        ],
        "answer": 1,
        "explanation": "In paging, a process may not use the full last page, wasting space inside an allocated frame - that is internal fragmentation.",
        "topic": "Memory Management",
    },
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def get_api_key(sidebar_key: str = "") -> str:
    if sidebar_key.strip():
        return sidebar_key.strip()
    try:
        if "GROQ_API_KEY" in st.secrets:
            return str(st.secrets["GROQ_API_KEY"]).strip()
    except Exception:
        pass
    return os.getenv("GROQ_API_KEY", "").strip()


def extract_json(text: str):
    """Pull the first JSON object/array out of an LLM response."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?", "", text).strip()
    text = re.sub(r"```$", "", text).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    start = min([i for i in (text.find("{"), text.find("[")) if i != -1], default=-1)
    end = max(text.rfind("}"), text.rfind("]"))
    if start != -1 and end > start:
        return json.loads(text[start : end + 1])
    raise ValueError("Could not parse JSON from the AI response.")


def validate_questions(data, num_questions: int):
    if isinstance(data, dict):
        data = data.get("questions", [])
    if not isinstance(data, list):
        raise ValueError("AI did not return a list of questions.")

    cleaned = []
    for item in data:
        if not isinstance(item, dict):
            continue
        options = item.get("options", [])
        answer = item.get("answer", item.get("correct_index", -1))
        if isinstance(answer, str) and answer.strip().isdigit():
            answer = int(answer.strip())
        if (
            item.get("question")
            and isinstance(options, list)
            and len(options) == 4
            and isinstance(answer, int)
            and 0 <= answer <= 3
        ):
            cleaned.append(
                {
                    "question": str(item["question"]).strip(),
                    "options": [str(o).strip() for o in options],
                    "answer": answer,
                    "explanation": str(item.get("explanation", "")).strip(),
                    "topic": str(item.get("topic", SUBJECT)).strip(),
                }
            )
    if len(cleaned) < 3:
        raise ValueError("AI returned too few valid questions. Please try again.")
    return cleaned[:num_questions]


def generate_questions(api_key: str, model_id: str, topic: str, difficulty: str, num_questions: int):
    if Groq is None:
        raise RuntimeError("The 'groq' package is not installed. Run: pip install -r requirements.txt")

    client = Groq(api_key=api_key)

    topic_instruction = (
        "Cover all major Operating System topics in a balanced way."
        if topic == "All Topics (Mixed)"
        else f"Focus all questions on this topic: {topic}."
    )

    prompt = f"""You are an expert examiner for the National Skill Competency Test (NSCT) Pakistan.
Create a quiz on the subject "{SUBJECT}" for final-year BS Computing/IT students.

Rules:
- Exactly {num_questions} multiple-choice questions.
- Difficulty: {difficulty}.
- {topic_instruction}
- Questions must test concepts and problem-solving (including numericals where suitable, e.g. scheduling averages, page faults), NOT just definitions.
- Each question has exactly 4 options and exactly ONE correct option.
- Add a short 1-2 line explanation for the correct answer.
- Respond with ONLY valid JSON, no markdown, no extra text, in exactly this format:

{{"questions": [
  {{"question": "...", "options": ["...", "...", "...", "..."], "answer": 0, "explanation": "...", "topic": "..."}}
]}}

"answer" is the 0-based index (0, 1, 2 or 3) of the correct option.
Vary the position of the correct option across questions."""

    response = client.chat.completions.create(
        model=model_id,
        messages=[
            {"role": "system", "content": "You generate high-quality exam MCQs and reply with valid JSON only."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.7,
        max_tokens=4096,
    )
    content = response.choices[0].message.content or ""
    return validate_questions(extract_json(content), num_questions)


def reset_quiz():
    for key in ("questions", "submitted", "score"):
        st.session_state.pop(key, None)
    for key in list(st.session_state.keys()):
        if key.startswith("q_"):
            del st.session_state[key]


def grade_message(percent: float) -> str:
    if percent >= 80:
        return "Excellent! You look well prepared for the NSCT Operating System section."
    if percent >= 65:
        return "Good work. A little more revision and you will be in the top range."
    if percent >= PASS_PERCENT:
        return "You passed. Focus on the topics you got wrong below and try again."
    return "Below the pass mark this time. Review the explanations below, revise those topics, and retake the quiz."


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------
st.set_page_config(page_title="NSCT Prep - Operating System Quiz", page_icon="💻", layout="centered")

st.title("💻 NSCT Prep - Operating System Quiz")
st.caption("National Skill Competency Test (NSCT) practice • Subject 1: Operating System • Questions generated live by Generative AI (Groq)")

with st.sidebar:
    st.header("⚙️ Settings")
    sidebar_key = st.text_input(
        "Groq API Key",
        type="password",
        help="Free key from https://console.groq.com/keys - or set GROQ_API_KEY in Streamlit Secrets.",
        placeholder="gsk_...",
    )
    model_label = st.selectbox("AI Model (free on Groq)", list(FREE_MODELS.keys()))
    model_id = FREE_MODELS[model_label]

    st.divider()
    topic = st.selectbox("Topic", OS_TOPICS)
    difficulty = st.selectbox("Difficulty", ["Mixed", "Easy", "Medium", "Hard"])
    num_questions = st.slider("Number of questions", min_value=5, max_value=20, value=10, step=5)

    api_key = get_api_key(sidebar_key)
    if api_key:
        st.success("Groq API key found ✅")
    else:
        st.warning("No API key yet. Add one above, or use the Demo Quiz below.")

# --- Start screen -----------------------------------------------------------
if "questions" not in st.session_state:
    st.subheader("Start a new quiz")
    st.write(
        f"The AI will generate **{num_questions} fresh MCQs** on **{SUBJECT}** "
        f"({topic}, {difficulty} difficulty). Answer all of them and submit to see your result, "
        "your score per topic, and an explanation for every question."
    )

    col1, col2 = st.columns(2)
    with col1:
        if st.button("🤖 Generate Quiz with AI", type="primary", use_container_width=True):
            if not api_key:
                st.error("Please add your free Groq API key in the sidebar first (https://console.groq.com/keys).")
            else:
                with st.spinner("AI is generating your quiz..."):
                    try:
                        questions = generate_questions(api_key, model_id, topic, difficulty, num_questions)
                        random.shuffle(questions)
                        st.session_state.questions = questions
                        st.session_state.submitted = False
                        st.rerun()
                    except Exception as e:
                        st.error(f"Could not generate the quiz: {e}")
    with col2:
        if st.button("📝 Try Demo Quiz (no key needed)", use_container_width=True):
            questions = DEMO_QUESTIONS[:num_questions] if num_questions <= len(DEMO_QUESTIONS) else DEMO_QUESTIONS
            st.session_state.questions = list(questions)
            st.session_state.submitted = False
            st.rerun()

# --- Quiz screen ------------------------------------------------------------
else:
    questions = st.session_state.questions
    submitted = st.session_state.get("submitted", False)

    if not submitted:
        st.subheader(f"Quiz - {SUBJECT} ({len(questions)} questions)")
        st.progress(0, text="Answer all questions, then submit at the bottom.")

        with st.form("quiz_form"):
            for i, q in enumerate(questions):
                st.markdown(f"**Q{i + 1}. {q['question']}**")
                st.caption(f"Topic: {q['topic']}")
                st.radio(
                    "Choose one:",
                    options=list(range(4)),
                    format_func=lambda idx, opts=q["options"]: opts[idx],
                    index=None,
                    key=f"q_{i}",
                    label_visibility="collapsed",
                )
                st.divider()

            if st.form_submit_button("✅ Submit Quiz", type="primary", use_container_width=True):
                unanswered = [i + 1 for i in range(len(questions)) if st.session_state.get(f"q_{i}") is None]
                if unanswered:
                    st.warning(f"Please answer all questions first. Unanswered: {', '.join(map(str, unanswered))}")
                else:
                    score = sum(
                        1 for i, q in enumerate(questions) if st.session_state.get(f"q_{i}") == q["answer"]
                    )
                    st.session_state.score = score
                    st.session_state.submitted = True
                    st.rerun()

        if st.button("🔄 Cancel and start over"):
            reset_quiz()
            st.rerun()

    # --- Result screen ------------------------------------------------------
    else:
        score = st.session_state.get("score", 0)
        total = len(questions)
        percent = (score / total * 100) if total else 0

        st.subheader("📊 Your Result")
        c1, c2, c3 = st.columns(3)
        c1.metric("Score", f"{score} / {total}")
        c2.metric("Percentage", f"{percent:.0f}%")
        c3.metric("Status", "PASS ✅" if percent >= PASS_PERCENT else "FAIL ❌")
        st.progress(percent / 100, text=f"{percent:.0f}%  (pass mark: {PASS_PERCENT}%)")

        if percent >= PASS_PERCENT:
            st.success(grade_message(percent))
            st.balloons()
        else:
            st.error(grade_message(percent))

        # Topic-wise breakdown
        topic_stats = {}
        for i, q in enumerate(questions):
            t = q["topic"]
            topic_stats.setdefault(t, [0, 0])
            topic_stats[t][1] += 1
            if st.session_state.get(f"q_{i}") == q["answer"]:
                topic_stats[t][0] += 1
        if len(topic_stats) > 1:
            st.markdown("**Topic-wise performance:**")
            for t, (correct, asked) in sorted(topic_stats.items()):
                st.write(f"- {t}: {correct}/{asked} correct")

        st.divider()
        st.subheader("🔍 Review - correct answers and explanations")
        for i, q in enumerate(questions):
            user_ans = st.session_state.get(f"q_{i}")
            is_correct = user_ans == q["answer"]
            icon = "✅" if is_correct else "❌"
            with st.expander(f"{icon} Q{i + 1}. {q['question']}"):
                st.write(f"**Your answer:** {q['options'][user_ans] if user_ans is not None else 'Not answered'}")
                st.write(f"**Correct answer:** {q['options'][q['answer']]}")
                if q["explanation"]:
                    st.info(f"💡 {q['explanation']}")

        col1, col2 = st.columns(2)
        with col1:
            if st.button("🔁 Retake same quiz", use_container_width=True):
                for key in list(st.session_state.keys()):
                    if key.startswith("q_"):
                        del st.session_state[key]
                st.session_state.submitted = False
                st.session_state.pop("score", None)
                st.rerun()
        with col2:
            if st.button("🤖 New quiz", type="primary", use_container_width=True):
                reset_quiz()
                st.rerun()

st.divider()
st.caption("Built with Python + Streamlit + Groq (free Llama / GPT-OSS models) for NSCT preparation. More subjects can be added next.")
