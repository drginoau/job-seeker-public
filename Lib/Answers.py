"""Look up form answers from Applicant Profile.md and Data/Memory/QA.md."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

ENTRY_RE = re.compile(
    r"^##\s+(.+?)\s*$",
)
FIELD_RE = re.compile(r"^-\s+([^:：]+)[：:]\s*(.*)$")


@dataclass
class Answer:
    question: str
    answer: str
    source: str  # "profile" or "memory"
    score: float

    def as_dict(self) -> dict:
        return {
            "question": self.question,
            "answer": self.answer,
            "source": self.source,
            "score": round(self.score, 3),
        }


def parse_profile(path: Path) -> list[Answer]:
    if not path.is_file():
        return []
    answers: list[Answer] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        match = FIELD_RE.match(raw.strip())
        if not match:
            continue
        question = match.group(1).strip()
        answer = match.group(2).strip()
        if not answer or answer.startswith("（待补") or answer.lower().startswith("(to be"):
            continue
        answers.append(Answer(question=question, answer=answer, source="profile", score=0.0))
    return answers


def parse_qa(path: Path) -> list[Answer]:
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8")
    answers: list[Answer] = []
    current_q = ""
    current_a = ""
    current_field = ""
    def flush() -> None:
        nonlocal current_q, current_a
        if current_q and current_a:
            answers.append(Answer(question=current_q, answer=current_a, source="memory", score=0.0))
        current_q, current_a = "", ""

    for raw in text.splitlines():
        heading = ENTRY_RE.match(raw)
        if heading:
            flush()
            current_q = heading.group(1).strip()
            continue
        field = FIELD_RE.match(raw.strip())
        if field:
            key = field.group(1).strip().lower()
            value = field.group(2).strip()
            if key in {"question", "q"}:
                current_q = value or current_q
            elif key in {"answer", "a"}:
                current_a = value
            current_field = key
            continue
        if current_field in {"answer", "a"} and raw.startswith("  "):
            current_a = (current_a + "\n" + raw.strip()).strip()
    flush()
    return answers


def load_answers(profile_path: Path, qa_path: Path) -> list[Answer]:
    return parse_profile(profile_path) + parse_qa(qa_path)


def normalize_question(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


# Aliases so "When can you start?" matches "何时可以到岗".
ALIASES: list[tuple[re.Pattern[str], tuple[str, ...]]] = [
    (re.compile(r"start|commence|available|到岗|入职|开始工作", re.I), ("何时可以到岗", "start date", "availability")),
    (re.compile(r"relocat|搬迁|搬家|move (?:city|to)", re.I), ("能否搬迁", "relocate")),
    (re.compile(r"commut|通勤", re.I), ("通勤", "commute")),
    (re.compile(r"visa|work rights|工作权限|签证|citizenship|pr\b", re.I), ("签证或工作权限", "visa", "work rights")),
    (re.compile(r"licence|license|驾照|driver", re.I), ("驾照", "driver licence")),
    (re.compile(r"police check|wwcc|background|无犯罪|背景调查|体检|medical", re.I), ("证件与背景调查", "background check")),
    (re.compile(r"salary|expect|薪|薪酬|工资", re.I), ("薪资", "salary")),
    (re.compile(r"notice period|离职通知|notice", re.I), ("通知期", "notice period")),
    (re.compile(r"full name|姓名|legal name", re.I), ("姓名", "name")),
    (re.compile(r"phone|mobile|电话|手机", re.I), ("电话", "phone")),
    (re.compile(r"email|邮箱|e-mail", re.I), ("邮箱", "email")),
    (re.compile(r"address|住址|地址", re.I), ("地址", "address")),
    (re.compile(r"right to work|合法工作", re.I), ("签证或工作权限", "right to work")),
]


def _tokens(text: str) -> set[str]:
    return {token for token in normalize_question(text).split() if len(token) > 1}


def score_match(question: str, candidate: Answer) -> float:
    q_norm = normalize_question(question)
    c_norm = normalize_question(candidate.question)
    if not q_norm or not c_norm:
        return 0.0
    if q_norm == c_norm:
        return 1.0
    if q_norm in c_norm or c_norm in q_norm:
        return 0.92
    q_tokens = _tokens(question)
    c_tokens = _tokens(candidate.question)
    overlap = 0.0
    if q_tokens and c_tokens:
        overlap = len(q_tokens & c_tokens) / len(q_tokens | c_tokens)
    alias_bonus = 0.0
    for pattern, labels in ALIASES:
        if pattern.search(question) and (
            any(label.lower() in c_norm for label in labels) or pattern.search(candidate.question)
        ):
            alias_bonus = 0.85
            break
    return max(overlap, alias_bonus)


def lookup(question: str, answers: Iterable[Answer], threshold: float = 0.45) -> Answer | None:
    best: Answer | None = None
    best_score = threshold
    for item in answers:
        score = score_match(question, item)
        if score > best_score:
            best_score = score
            best = Answer(question=item.question, answer=item.answer, source=item.source, score=score)
    return best


def lookup_many(
    questions: list[str],
    profile_path: Path,
    qa_path: Path,
    threshold: float = 0.45,
) -> dict[str, dict]:
    answers = load_answers(profile_path, qa_path)
    found: dict[str, dict] = {}
    unknown: list[str] = []
    for question in questions:
        hit = lookup(question, answers, threshold=threshold)
        if hit:
            found[question] = hit.as_dict()
        else:
            unknown.append(question)
    return {"answers": found, "unknown": unknown}


def append_qa(path: Path, question: str, answer: str, job_no: str = "") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = path.read_text(encoding="utf-8") if path.is_file() else "# Form answer memory\n\n"
    if not existing.endswith("\n"):
        existing += "\n"
    block = [
        f"## {question.strip()}",
        f"- question: {question.strip()}",
        f"- answer: {answer.strip()}",
        f"- job: {job_no}",
        "",
    ]
    path.write_text(existing + "\n".join(block), encoding="utf-8")
