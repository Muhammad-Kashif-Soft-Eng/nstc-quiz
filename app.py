"""
NSCT Prep - Operating System Quiz App (v5)

v5 changes (2026-12-08):
  - Students can now generate up to 200 MCQs. Large quizzes are built in
    batches of 10 per AI call (one call cannot return 200 questions), with
    an on-screen progress bar, de-duplication, and a partial-quiz fallback
    if the free API rate limit is hit mid-way.
  - EVERY MCQ now carries a detailed answer description (why the correct
    option is right and why the others are wrong), shown for every question
    in the end-of-quiz review, plus a downloadable answer key.
  - Fully redesigned UI: gradient hero, glass cards, styled buttons,
    score-ring result screen and per-topic progress bars.

v4 fix (2026-12-08):
  - Groq retired llama-3.3-70b-versatile + llama-3.1-8b-instant for
    free/developer users on 2026-08-16 - they now return 404
    model_not_found. Removed them; default is now Groq's official
    replacement, openai/gpt-oss-120b.
------------------------------------------
Stack: Python + Streamlit + Groq API (free models) / OpenAI GPT-4o + Generative AI

v3 changes:
  - Added OpenAI GPT-4o as a model option (requested model: openai/gpt-4o).
    IMPORTANT: GPT-4o is NOT on Groq and is NOT free. Groq does not host
    gpt-4o - it is OpenAI's own paid model. It needs your OWN OpenAI API
    key from https://platform.openai.com (billing required), entered in
    the sidebar / Streamlit secrets as OPENAI_API_KEY.
    The free Groq models (GPT-OSS 120B / 20B) still work
    exactly as before with a free Groq key - one key works for all of them.

v2 changes:
  - Quiz is now generated STRICTLY from the official HEC course outline
    for Operating Systems (NSCT 2027 specification + HEC Areas of
    Competencies list) - the 12 official topics are built into the app
    and shown on screen.
  - New "Past Paper Style (April 2026)" mode: mimics the style, topic
    weightage and question types reported from the April 2026 NSCT
    sitting (the first / past NSCT paper).
    NOTE: HEC has NOT officially released past papers. This mode is
    based on candidate-reported questions and the published pattern -
    it generates NEW questions in that style, it does not copy an
    official paper.

How to run:
    1. pip install -r requirements.txt
    2. Get your OWN free Groq API key (takes 1 minute, no card needed):
         https://console.groq.com  ->  API Keys  ->  Create API Key
    3. Set it in any ONE of these ways:
         - Paste it in the sidebar of the app, OR
         - Streamlit Cloud: App settings -> Secrets -> GROQ_API_KEY = "gsk_..."
         - Local: .streamlit/secrets.toml with GROQ_API_KEY = "gsk_..."
         - Or set environment variable GROQ_API_KEY
    4. streamlit run app.py

Deploy on Streamlit Cloud (from GitHub):
    - Push app.py + requirements.txt to a GitHub repo
    - https://share.streamlit.io -> New app -> select repo -> app.py
    - In Secrets, add your own: GROQ_API_KEY = "gsk_..."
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

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
SUBJECT = "Operating System"

FREE_MODELS = {
    # NOTE: Groq shut down llama-3.3-70b-versatile and llama-3.1-8b-instant
    # for free/developer users on 2026-08-16 (error: model_not_found).
    # Groq's official replacements are the GPT-OSS models below.
    "GPT-OSS 120B (best quality, free)": "openai/gpt-oss-120b",
    "GPT-OSS 20B (free, fastest)": "openai/gpt-oss-20b",
}

# GPT-4o is OpenAI's own model - it is NOT available on Groq and NOT free.
# It needs an OpenAI API key (platform.openai.com, paid / billing required).
OPENAI_MODELS = {
    "GPT-4o (OpenAI, paid)": "gpt-4o",
    "GPT-4o Mini (OpenAI, paid, cheaper)": "gpt-4o-mini",
}

PASS_PERCENT = 50

# ---------------------------------------------------------------------------
# OFFICIAL HEC COURSE OUTLINE - OPERATING SYSTEMS
# Sources:
#  - HEC NSCT 2027 specification (Operating Systems, Section I core course,
#    10% of Section I = 7.5% of Part A)
#  - HEC "Areas of Competencies" list (2026 test: Operating Systems = 5%)
# The 12 topic names below are the official HEC topics. "weight" is the
# relative coverage used to distribute questions in a full-outline quiz
# (based on the published NSCT preparation coverage targets for OS).
# ---------------------------------------------------------------------------
HEC_OS_OUTLINE = [
    {
        "topic": "Introduction to Operating Systems",
        "weight": 10,
        "subtopics": "OS basics, goals and functions of an OS, OS services, system calls and their types, bootstrap program, interrupts vs traps",
    },
    {
        "topic": "Operating System Structures",
        "weight": 12,
        "subtopics": "OS structures: simple, layered, monolithic kernel, microkernel, modules, hybrid systems, virtual machines (introduction)",
    },
    {
        "topic": "Process Management",
        "weight": 15,
        "subtopics": "Process concept, process states and PCB, process scheduling queues, context switch, operations on processes (fork, creation, termination), inter-process communication (shared memory, message passing)",
    },
    {
        "topic": "CPU Scheduling",
        "weight": 15,
        "subtopics": "Scheduling criteria, FCFS, SJF/SRTF, Round Robin, Priority scheduling, multilevel queue and multilevel feedback queue, average waiting/turnaround time numericals, thread and multiple-processor scheduling basics",
    },
    {
        "topic": "Thread Management",
        "weight": 10,
        "subtopics": "Multithreaded programming, benefits of threads, multicore programming, multithreading models (many-to-one, one-to-one, many-to-many), threading issues (fork/exec, signal handling, thread pools, TLS)",
    },
    {
        "topic": "Concurrency and Synchronization",
        "weight": 15,
        "subtopics": "Race conditions, critical-section problem and its 3 requirements, Peterson's solution, synchronization hardware, mutex locks, semaphores (binary/counting), monitors, classic problems (bounded-buffer, readers-writers, dining philosophers)",
    },
    {
        "topic": "Deadlocks",
        "weight": 12,
        "subtopics": "Deadlock characterization, 4 Coffman conditions, resource allocation graphs, deadlock prevention, avoidance (Banker's algorithm, safe/unsafe states), detection and recovery",
    },
    {
        "topic": "Memory Management",
        "weight": 15,
        "subtopics": "Swapping, contiguous memory allocation, fragmentation (internal/external), segmentation, paging, page tables, TLB, effective access time numericals, virtual memory, demand paging, page faults, page replacement (FIFO, OPT, LRU, Clock), Belady's anomaly, thrashing, memory-mapped files",
    },
    {
        "topic": "File System Management",
        "weight": 12,
        "subtopics": "File concepts and access methods, directory structure and implementation, file-system mounting, file sharing and protection, file-system implementation, allocation methods (contiguous, linked, indexed), free-space management",
    },
    {
        "topic": "Secondary Storage Management",
        "weight": 6,
        "subtopics": "Disk structure, disk scheduling (FCFS, SSTF, SCAN, C-SCAN, LOOK, C-LOOK) with seek-time numericals, swap-space management, RAID basics",
    },
    {
        "topic": "Input / Output Systems",
        "weight": 6,
        "subtopics": "I/O hardware, polling vs interrupts, DMA, I/O software layers, spooling, device drivers and interfaces",
    },
    {
        "topic": "Protection and Security",
        "weight": 5,
        "subtopics": "Goals of protection, principle of least privilege, access matrix and access control, OS security problems and defenses, virtual machines and OS security",
    },
]

OS_TOPICS = ["All Topics (Full HEC Outline)"] + [t["topic"] for t in HEC_OS_OUTLINE]

# ---------------------------------------------------------------------------
# PAST PAPER PROFILE - NSCT April 2026 (the first / past sitting)
# HEC has NOT officially released the paper. This profile is built from
# candidate-reported questions and the published 2026 pattern, and is used
# only to STYLE new AI-generated questions - never to copy a real paper.
# ---------------------------------------------------------------------------
PAST_PAPER_PROFILE = {
    "sitting": "April 2026 (first NSCT sitting, held 4-5 April 2026)",
    "test_total": "100 marks, computer-based, conducted by Virtual University for HEC",
    "os_weight": "Operating Systems = 5% of the 2026 test (about 5 questions in a 100-question paper)",
    "os_national_average": "33.8% - the LOWEST scoring area nationally in 2026, so OS questions were tougher / more terminology-tricky than students expected",
    "question_types": [
        "Conceptual - direct concept and terminology checks (the largest share)",
        "Scenario-Based - a short real situation is given, choose the correct concept/algorithm",
        "Numerical / Code-Logic - scheduling averages, page-fault counts, disk seek time, fork() output, semaphore values",
    ],
    "tricky_points": [
        "Very close options that differ by one word (e.g. 'no preemption' vs 'preemption' in Coffman conditions)",
        "NOT / EXCEPT style questions were common",
        "Numericals on Round Robin / SJF average waiting time, FIFO/LRU page faults, and C-SCAN seek time",
        "Terminology traps: process vs thread, paging vs segmentation, internal vs external fragmentation, thrashing",
    ],
    "disclaimer": "HEC has not officially released NSCT past papers. This mode generates NEW questions in the reported style of the April 2026 paper - it is not the actual paper.",
}

QUIZ_MODES = [
    "HEC Outline Quiz",
    "Past Paper Style (April 2026)",
    "Mixed (Outline + Past Paper Style)",
]

# Built-in demo quiz - lets the app (and the result screen) work even
# without a Groq API key. Topics use the official HEC topic names.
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
        "topic": "Introduction to Operating Systems",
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
        "topic": "Deadlocks",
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
        "topic": "Memory Management",
    },
    {
        "question": "Which page replacement algorithm can suffer from Belady's Anomaly?",
        "options": ["LRU", "Optimal (OPT)", "FIFO", "Clock"],
        "answer": 2,
        "explanation": "FIFO can suffer from Belady's Anomaly: increasing the number of frames can increase page faults. LRU and OPT never do.",
        "topic": "Memory Management",
    },
    {
        "question": "A semaphore with an initial value of 1 used to protect a critical section is called a:",
        "options": ["Counting semaphore", "Binary semaphore / mutex", "Spinlock semaphore", "Barrier semaphore"],
        "answer": 1,
        "explanation": "A binary semaphore (value 0 or 1) works like a mutex to allow only one process into the critical section at a time.",
        "topic": "Concurrency and Synchronization",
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
        "topic": "Secondary Storage Management",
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
        "topic": "Process Management",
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
def get_api_key(sidebar_key: str = "", secret_name: str = "GROQ_API_KEY") -> str:
    if sidebar_key.strip():
        return sidebar_key.strip()
    try:
        if secret_name in st.secrets:
            return str(st.secrets[secret_name]).strip()
    except Exception:
        pass
    return os.getenv(secret_name, "").strip()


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


def outline_text(selected_topic: str) -> str:
    """The HEC outline text that is fed to the AI (full or one topic)."""
    lines = []
    for item in HEC_OS_OUTLINE:
        if selected_topic in ("All Topics (Full HEC Outline)", item["topic"]):
            lines.append(f"- {item['topic']} (relative weight {item['weight']}): {item['subtopics']}")
    return "\n".join(lines)


def build_prompt(topic: str, difficulty: str, num_questions: int, mode: str, batch_hint: str = "") -> str:
    outline = outline_text(topic)

    if topic == "All Topics (Full HEC Outline)":
        scope_rule = (
            "Distribute the questions across ALL 12 HEC topics below, roughly in "
            "proportion to their relative weights (heavier topics get more questions). "
            "Do NOT ask anything outside this outline."
        )
    else:
        scope_rule = (
            f"Ask questions ONLY from this HEC topic and its subtopics: {topic}. "
            "Do NOT ask anything outside this outline entry."
        )

    mode_rule = ""
    if mode in ("Past Paper Style (April 2026)", "Mixed (Outline + Past Paper Style)"):
        types = "\n".join(f"  * {t}" for t in PAST_PAPER_PROFILE["question_types"])
        traps = "\n".join(f"  * {t}" for t in PAST_PAPER_PROFILE["tricky_points"])
        share = "ALL" if mode.startswith("Past") else "ABOUT HALF"
        mode_rule = f"""
PAST PAPER STYLE - {share} of the questions must imitate the style reported
from the NSCT paper held in {PAST_PAPER_PROFILE['sitting']}:
  * Test profile: {PAST_PAPER_PROFILE['test_total']}; {PAST_PAPER_PROFILE['os_weight']}.
  * Question types used in that paper:
{types}
  * Known tricky points from that paper - reproduce this difficulty style:
{traps}
  * Generate NEW original questions in that style. Do NOT claim they are
    actual past-paper questions."""

    return f"""You are an expert examiner for the National Skill Competency Test (NSCT) Pakistan, conducted by HEC.
Create a quiz on the subject "{SUBJECT}" for final-year BS Computing/IT students, STRICTLY from the official HEC course outline below.

OFFICIAL HEC COURSE OUTLINE - OPERATING SYSTEMS:
{outline}

Rules:
- Exactly {num_questions} multiple-choice questions.
- Difficulty: {difficulty}.
- {scope_rule}
- Questions must test concepts and problem-solving (including numericals where the outline allows, e.g. scheduling averages, page faults, disk seek time), NOT just definitions.
- Each question has exactly 4 options and exactly ONE correct option.
- EVERY question MUST include a detailed "explanation" (the answer description): 3-5 sentences that (1) state the correct concept clearly, (2) explain WHY the correct option is right - with the working/formula for numericals, and (3) briefly say why the other options are wrong. Never leave "explanation" empty.
- No repeated or near-duplicate questions. {batch_hint}
- Set "topic" to the exact HEC topic name (from the outline above) the question belongs to.
{mode_rule}
- Respond with ONLY valid JSON, no markdown, no extra text, in exactly this format:

{{"questions": [
  {{"question": "...", "options": ["...", "...", "...", "..."], "answer": 0, "explanation": "...", "topic": "..."}}
]}}

"answer" is the 0-based index (0, 1, 2 or 3) of the correct option.
Vary the position of the correct option across questions."""


def generate_questions(api_key: str, model_id: str, topic: str, difficulty: str, num_questions: int, mode: str, provider: str = "Groq (free)"):
    messages = [
        {
            "role": "system",
            "content": "You generate high-quality exam MCQs strictly from a given syllabus outline and reply with valid JSON only.",
        },
        {"role": "user", "content": build_prompt(topic, difficulty, num_questions, mode)},
    ]
    if provider.startswith("OpenAI"):
        if OpenAI is None:
            raise RuntimeError("The 'openai' package is not installed. Run: pip install -r requirements.txt")
        client = OpenAI(api_key=api_key)
        response = client.chat.completions.create(
            model=model_id,
            messages=messages,
            temperature=0.7,
            max_tokens=4096,
            response_format={"type": "json_object"},
        )
    else:
        if Groq is None:
            raise RuntimeError("The 'groq' package is not installed. Run: pip install -r requirements.txt")
        client = Groq(api_key=api_key)
        response = client.chat.completions.create(
            model=model_id,
            messages=messages,
            temperature=0.7,
            max_tokens=4096,
        )
    content = response.choices[0].message.content or ""
    return validate_questions(extract_json(content), num_questions)


BATCH_SIZE = 10


def generate_questions_batched(api_key, model_id, topic, difficulty, total, mode, provider, progress=None):
    """Generate up to `total` MCQs in batches of BATCH_SIZE.

    One AI call cannot reliably return 200 questions, so large quizzes are
    built batch by batch, de-duplicated, with one retry per batch. If the
    API stops mid-way (e.g. free-tier rate limit) and at least 10 questions
    were collected, those are returned with a warning instead of failing.
    Returns (questions, warning_or_None).
    """
    collected, seen, warning = [], set(), None
    batches = (total + BATCH_SIZE - 1) // BATCH_SIZE
    for b in range(batches):
        want = min(BATCH_SIZE, total - len(collected))
        if want <= 0:
            break
        hint = (
            f"This is batch {b + 1} of {batches} of a larger quiz (random variation code {random.randint(1000, 9999)}). "
            "Use fresh angles, examples and numerical values not typical of other batches."
        )
        batch = None
        for attempt in (1, 2):
            try:
                batch = _generate_one_batch(api_key, model_id, topic, difficulty, want, mode, provider, hint)
                break
            except Exception as e:
                if attempt == 2:
                    warning = f"Stopped after {len(collected)} questions: {e}"
        if batch is None:
            break
        for q in batch:
            key = re.sub(r"\s+", " ", q["question"].strip().lower())
            if key not in seen:
                seen.add(key)
                collected.append(q)
        if progress is not None:
            progress(min(len(collected) / total, 1.0), f"Generated {len(collected)} / {total} MCQs...")
        if warning:
            break
    if len(collected) < 3:
        raise RuntimeError(warning or "AI returned too few questions. Please try again.")
    if len(collected) < total and not warning:
        warning = f"AI returned {len(collected)} unique questions out of {total} requested (duplicates were removed)."
    return collected, warning


def _generate_one_batch(api_key, model_id, topic, difficulty, num_questions, mode, provider, batch_hint):
    """Single AI call for one batch (same as generate_questions, with a batch hint)."""
    messages = [
        {
            "role": "system",
            "content": "You generate high-quality exam MCQs strictly from a given syllabus outline and reply with valid JSON only.",
        },
        {"role": "user", "content": build_prompt(topic, difficulty, num_questions, mode, batch_hint)},
    ]
    if provider.startswith("OpenAI"):
        if OpenAI is None:
            raise RuntimeError("The 'openai' package is not installed. Run: pip install -r requirements.txt")
        client = OpenAI(api_key=api_key)
        response = client.chat.completions.create(
            model=model_id, messages=messages, temperature=0.8, max_tokens=4096,
            response_format={"type": "json_object"},
        )
    else:
        if Groq is None:
            raise RuntimeError("The 'groq' package is not installed. Run: pip install -r requirements.txt")
        client = Groq(api_key=api_key)
        response = client.chat.completions.create(
            model=model_id, messages=messages, temperature=0.8, max_tokens=4096,
        )
    content = response.choices[0].message.content or ""
    return validate_questions(extract_json(content), num_questions)


def reset_quiz():
    for key in ("questions", "submitted", "score", "gen_warning"):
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
st.set_page_config(page_title="NSCT Prep - Operating System Quiz", page_icon="💻", layout="wide")

# --- Beautiful UI theme ------------------------------------------------------
st.markdown(
    """
    <style>
      .stApp { background: linear-gradient(180deg,#eef2ff 0%,#f8fafc 45%,#ecfeff 100%); }
      [data-testid="stSidebar"] { background: linear-gradient(180deg,#eef2ff 0%,#fdf4ff 60%,#ecfeff 100%);
          border-right: 1px solid #e2e8f0; }
      [data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 { color: #312e81 !important; }
      [data-testid="stSidebar"] label, [data-testid="stSidebar"] label * { color: #1e293b !important; font-weight: 600; }
      [data-testid="stSidebar"] p, [data-testid="stSidebar"] small { color: #475569 !important; }
      /* Controls keep WHITE boxes with DARK text so values stay readable */
      [data-testid="stSidebar"] [data-baseweb="select"] > div {
          background: #ffffff !important; border: 1.5px solid #c7d2fe !important; border-radius: 12px !important; }
      [data-testid="stSidebar"] [data-baseweb="select"] * { color: #1e293b !important; }
      [data-testid="stSidebar"] [data-baseweb="select"] svg { fill: #4f46e5 !important; }
      [data-testid="stSidebar"] input {
          background: #ffffff !important; color: #1e293b !important;
          border: 1.5px solid #c7d2fe !important; border-radius: 12px !important; }
      [data-testid="stSidebar"] input::placeholder { color: #94a3b8 !important; }
      [data-testid="stSidebar"] button[title="Show password"], [data-testid="stSidebar"] button[title="Hide password"] { color: #4f46e5 !important; }
      [data-testid="stSidebar"] [data-testid="stWidgetLabel"] p { color: #312e81 !important; }
      .hero { background: linear-gradient(120deg,#4f46e5 0%,#7c3aed 45%,#db2777 90%);
              border-radius: 22px; padding: 30px 34px; color: white; margin-bottom: 18px;
              box-shadow: 0 18px 40px rgba(79,70,229,.35); }
      .hero h1 { color: white; font-size: 2.3rem; margin: 0 0 6px 0; font-weight: 800; letter-spacing: -.5px; }
      .hero p { color: #e0e7ff; font-size: 1.02rem; margin: 0; }
      .badge { display: inline-block; background: rgba(255,255,255,.18); border: 1px solid rgba(255,255,255,.35);
               color: white; padding: 4px 12px; border-radius: 999px; font-size: .8rem; margin: 10px 6px 0 0; font-weight: 600; }
      .card { background: white; border-radius: 18px; padding: 20px 22px; margin: 10px 0;
              box-shadow: 0 8px 24px rgba(15,23,42,.08); border: 1px solid #e2e8f0; }
      .qnum { display:inline-block; background: linear-gradient(120deg,#4f46e5,#db2777); color:white;
              font-weight:700; padding:2px 12px; border-radius:999px; font-size:.82rem; margin-bottom:6px; }
      .topic-chip { display:inline-block; background:#eef2ff; color:#4338ca; padding:2px 10px;
                    border-radius:999px; font-size:.78rem; font-weight:600; margin-left:6px; }
      div.stButton > button, div.stFormSubmitButton > button {
          border-radius: 999px !important; font-weight: 700 !important; border: none !important;
          padding: .65rem 1.2rem !important; transition: transform .15s ease, box-shadow .15s ease; }
      div.stButton > button[kind="primary"], div.stFormSubmitButton > button[kind="primary"] {
          background: linear-gradient(120deg,#4f46e5,#db2777) !important; color: white !important;
          box-shadow: 0 10px 22px rgba(219,39,119,.35); }
      div.stButton > button:hover, div.stFormSubmitButton > button:hover { transform: translateY(-2px); }
      [data-testid="stExpander"] { background: white; border-radius: 14px !important; border: 1px solid #e2e8f0 !important;
          box-shadow: 0 4px 14px rgba(15,23,42,.05); margin-bottom: 8px; }
      [data-testid="stMetric"] { background: white; border-radius: 16px; padding: 14px; border: 1px solid #e2e8f0;
          box-shadow: 0 6px 18px rgba(15,23,42,.06); }
      .score-ring { width: 168px; height: 168px; border-radius: 50%; margin: 6px auto;
          display: flex; align-items: center; justify-content: center; }
      .score-inner { width: 128px; height: 128px; border-radius: 50%; background: white;
          display: flex; flex-direction: column; align-items: center; justify-content: center; }
      .score-inner .pct { font-size: 2rem; font-weight: 800; color: #1e293b; line-height: 1; }
      .score-inner .lbl { font-size: .78rem; color: #64748b; font-weight: 600; }
      div[data-testid="stRadio"] { background: white; border: 1px solid #e2e8f0; border-radius: 14px;
          padding: 10px 14px; box-shadow: 0 4px 12px rgba(15,23,42,.04); }
      .stProgress > div > div > div { background: linear-gradient(90deg,#4f46e5,#db2777); }
      h2, h3 { color: #1e1b4b; }
    </style>
    <div class="hero">
      <h1>💻 NSCT Prep — Operating System Quiz</h1>
      <p>National Skill Competency Test practice, generated live by AI — strictly from the official HEC course outline, in April 2026 past-paper style.</p>
      <span class="badge">📚 12 HEC Topics</span>
      <span class="badge">🎯 Up to 200 MCQs</span>
      <span class="badge">📖 Detailed answer description for every MCQ</span>
      <span class="badge">✅ 50% pass mark</span>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.expander("📚 Official HEC Course Outline - Operating Systems (this quiz follows this)"):
    st.write(
        "Operating Systems is a Section I core course in the HEC NSCT 2027 specification "
        "(10% of Section I = 7.5% of Part A; it was 5% in the 2026 test). "
        "The AI is only allowed to ask from these 12 topics:"
    )
    for i, item in enumerate(HEC_OS_OUTLINE, start=1):
        st.markdown(f"**{i}. {item['topic']}** — {item['subtopics']}")

with st.expander("🗂️ Past Paper Profile - NSCT April 2026"):
    st.write(f"**Sitting:** {PAST_PAPER_PROFILE['sitting']}")
    st.write(f"**Test:** {PAST_PAPER_PROFILE['test_total']}")
    st.write(f"**OS weightage:** {PAST_PAPER_PROFILE['os_weight']}")
    st.write(f"**How students scored:** OS national average was {PAST_PAPER_PROFILE['os_national_average']}")
    st.write("**Question types reported:**")
    for t in PAST_PAPER_PROFILE["question_types"]:
        st.write(f"- {t}")
    st.warning(PAST_PAPER_PROFILE["disclaimer"])

with st.sidebar:
    st.header("⚙️ Settings")
    provider = st.selectbox("Provider", ["Groq (free)", "OpenAI - GPT-4o (paid)"])
    if provider.startswith("OpenAI"):
        st.warning("GPT-4o is OpenAI's paid model - it is NOT on Groq and NOT free. It needs your own OpenAI key with billing.")
        sidebar_key = st.text_input(
            "Your OpenAI API Key",
            type="password",
            help="Get your OWN key at https://platform.openai.com -> API Keys. Billing / paid credit required for GPT-4o.",
            placeholder="sk-...",
        )
        st.caption("OpenAI key: platform.openai.com → sign up → add billing → API Keys → Create → paste here.")
        model_label = st.selectbox("AI Model (OpenAI)", list(OPENAI_MODELS.keys()))
        model_id = OPENAI_MODELS[model_label]
        secret_name = "OPENAI_API_KEY"
    else:
        sidebar_key = st.text_input(
            "Your Groq API Key",
            type="password",
            help="Get your OWN free key at https://console.groq.com (API Keys -> Create API Key). No card needed.",
            placeholder="gsk_...",
        )
        st.caption("Free key: console.groq.com → sign up → API Keys → Create API Key → paste here.")
        model_label = st.selectbox("AI Model (free on Groq)", list(FREE_MODELS.keys()))
        model_id = FREE_MODELS[model_label]
        secret_name = "GROQ_API_KEY"

    st.divider()
    mode = st.selectbox("Quiz Mode", QUIZ_MODES)
    topic = st.selectbox("HEC Topic", OS_TOPICS)
    difficulty = st.selectbox("Difficulty", ["Mixed", "Easy", "Medium", "Hard"])
    num_questions = st.slider("Number of questions", min_value=5, max_value=200, value=10, step=5)
    st.caption("Large quizzes (50-200) are generated in batches of 10 and take a few minutes. On the free Groq plan, a 200-question quiz can hit the daily token limit — if that happens you still get the questions generated so far.")

    api_key = get_api_key(sidebar_key, secret_name)
    if api_key:
        st.success(f"{'OpenAI' if provider.startswith('OpenAI') else 'Groq'} API key found ✅")
    else:
        st.warning("No API key yet. Add your key above, or use the Demo Quiz below.")

# --- Start screen -----------------------------------------------------------
if "questions" not in st.session_state:
    st.markdown(
        f"""<div class="card">
        <h3 style="margin-top:0">🚀 Start a new quiz</h3>
        <p>Mode: <b>{mode}</b> • Topic: <b>{topic}</b> • Difficulty: <b>{difficulty}</b></p>
        <p>The AI will generate <b>{num_questions} fresh MCQs</b> strictly from the HEC outline.
        Answer all of them and submit to see your result, topic-wise breakdown, and a
        <b>detailed answer description for every single MCQ</b> at the end.</p>
        </div>""",
        unsafe_allow_html=True,
    )
    if mode != "HEC Outline Quiz":
        st.info(PAST_PAPER_PROFILE["disclaimer"])

    col1, col2 = st.columns(2)
    with col1:
        if st.button("🤖 Generate Quiz with AI", type="primary", use_container_width=True):
            if not api_key:
                if provider.startswith("OpenAI"):
                    st.error("Please add your own OpenAI API key in the sidebar first (platform.openai.com → API Keys). A Groq key will NOT work for GPT-4o.")
                else:
                    st.error("Please add your own free Groq API key in the sidebar first (console.groq.com → API Keys).")
            else:
                bar = st.progress(0, text="AI is generating your quiz from the HEC outline...")
                try:
                    questions, warn = generate_questions_batched(
                        api_key, model_id, topic, difficulty, num_questions, mode, provider,
                        progress=lambda f, t: bar.progress(f, text=t),
                    )
                    random.shuffle(questions)
                    st.session_state.questions = questions
                    st.session_state.submitted = False
                    if warn:
                        st.session_state.gen_warning = warn
                    st.rerun()
                except Exception as e:
                    bar.empty()
                    st.error(f"Could not generate the quiz: {e}")
    with col2:
        if st.button("📝 Try Demo Quiz (no key needed, 10 Qs)", use_container_width=True):
            questions = DEMO_QUESTIONS[:num_questions] if num_questions <= len(DEMO_QUESTIONS) else DEMO_QUESTIONS
            st.session_state.questions = list(questions)
            st.session_state.submitted = False
            st.rerun()

# --- Quiz screen ------------------------------------------------------------
else:
    questions = st.session_state.questions
    submitted = st.session_state.get("submitted", False)

    if st.session_state.get("gen_warning"):
        st.warning(st.session_state.pop("gen_warning"))

    if not submitted:
        st.subheader(f"📝 Quiz - {SUBJECT} ({len(questions)} questions)")
        st.progress(0, text="Answer all questions, then submit at the bottom to unlock the detailed answer descriptions.")

        with st.form("quiz_form"):
            for i, q in enumerate(questions):
                st.markdown(
                    f'<span class="qnum">Q{i + 1} / {len(questions)}</span><span class="topic-chip">{q["topic"]}</span>',
                    unsafe_allow_html=True,
                )
                st.markdown(f"**{q['question']}**")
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

        passed = percent >= PASS_PERCENT
        ring_color = "#16a34a" if passed else "#dc2626"
        st.markdown(
            f"""<div class="card" style="text-align:center">
            <h2 style="margin:0">📊 Your Result</h2>
            <div class="score-ring" style="background: conic-gradient({ring_color} {percent:.0f}%, #e2e8f0 0)">
              <div class="score-inner"><div class="pct">{percent:.0f}%</div><div class="lbl">YOUR SCORE</div></div>
            </div>
            <h3 style="margin:4px 0">{'🎉 PASS' if passed else '❌ FAIL'} — {score} / {total} correct</h3>
            <p style="color:#64748b;margin:0">Pass mark: {PASS_PERCENT}%</p>
            </div>""",
            unsafe_allow_html=True,
        )
        if passed:
            st.success(grade_message(percent))
            st.balloons()
        else:
            st.error(grade_message(percent))

        # Topic-wise breakdown (by official HEC topic)
        topic_stats = {}
        for i, q in enumerate(questions):
            t = q["topic"]
            topic_stats.setdefault(t, [0, 0])
            topic_stats[t][1] += 1
            if st.session_state.get(f"q_{i}") == q["answer"]:
                topic_stats[t][0] += 1
        if len(topic_stats) > 1:
            st.markdown("### 🎯 Topic-wise performance (HEC outline topics)")
            for t, (correct, asked) in sorted(topic_stats.items()):
                st.progress(correct / asked if asked else 0, text=f"{t}: {correct}/{asked} correct")

        st.divider()
        st.subheader("🔍 Review — every MCQ with its detailed answer description")
        st.caption("Open any question: your answer, the correct answer, and a detailed description of WHY it is correct (and why the others are wrong).")
        answer_key_lines = [f"# NSCT OS Quiz — Answer Key ({score}/{total}, {percent:.0f}%)", ""]
        for i, q in enumerate(questions):
            user_ans = st.session_state.get(f"q_{i}")
            is_correct = user_ans == q["answer"]
            icon = "✅" if is_correct else "❌"
            description = q["explanation"] or "The correct option is the one that matches the HEC outline concept tested in this question; the other options contradict that concept."
            with st.expander(f"{icon} Q{i + 1}. {q['question']}"):
                st.write(f"**Your answer:** {q['options'][user_ans] if user_ans is not None else 'Not answered'}")
                st.write(f"**✅ Correct answer:** {q['options'][q['answer']]}")
                st.info(f"📖 **Detailed description:** {description}")
            answer_key_lines += [
                f"## Q{i + 1}. {q['question']}",
                f"- Topic: {q['topic']}",
                f"- Correct answer: {q['options'][q['answer']]}",
                f"- Your answer: {q['options'][user_ans] if user_ans is not None else 'Not answered'} ({'correct' if is_correct else 'wrong'})",
                f"- Description: {description}",
                "",
            ]
        st.download_button(
            "⬇️ Download full answer key with descriptions (.md)",
            data="\n".join(answer_key_lines),
            file_name="nsct-os-answer-key.md",
            mime="text/markdown",
            use_container_width=True,
        )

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
st.caption(
    "Built with Python + Streamlit + Groq (free GPT-OSS models) or OpenAI GPT-4o (paid) for NSCT preparation. "
    "Outline source: HEC NSCT specification. Past-paper mode is based on candidate-reported style - "
    "HEC has not officially released past papers. More subjects can be added next."
)
