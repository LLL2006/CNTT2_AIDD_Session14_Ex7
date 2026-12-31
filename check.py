"""Bài tổng hợp tại lớp Session 14 (AIDD) - tự kiểm bài làm.

Chạy trong thư mục bài:   python check.py                 (kiểm thư mục starter)
Kiểm thư mục ở chỗ khác:  python check.py duong/dan/starter
Thư mục được kiểm chứa review-sheet.md, agent-cleanup-attempt/fee.js và repo parking-lot (các commit của các bạn).
Cần Python 3.10 trở lên, git và Node 22 trong PATH. Script không sửa repo: nó lấy bản của commit ra một thư mục tạm
rồi chạy test ở đó.
"""
import io
import os
import re
import signal
import subprocess
import sys
import tarfile
import tempfile
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_STARTER = HERE / "starter"

# Hai commit có sẵn của Nam trên main và commit của agent trên nhánh pr-find-tickets (tác giả, ngày giờ cố định nên mã cố định).
NAM_COMMITS = ["a5d7bca39f13bce04ecdd021a79bef37b1b1674b", "16e87de4263399722f6dcaabe08dd5a73500c01d"]
BASE_COMMIT = NAM_COMMITS[-1]
PR_BRANCH = "pr-find-tickets"
PR_COMMIT = "451a1de8c8dc0b41f6b4a60b28fa00f50e1636d2"
PR_FILES = ["src/app.js", "src/lookup.js", "test/lookup.test.js"]
FEE_FILE = "src/fee.js"
CHARACTERIZATION_TEST = "test/fee-characterization.test.js"
LEVELS = ["Critical", "Important", "Minor"]
# Sáu trường hợp đề cho sẵn (loại, giờ vào, giờ ra).
REQUIRED_CASES = [("motorbike", "07:30", "11:30"), ("motorbike", "07:30", "12:10"), ("motorbike", "18:00", "22:00"),
                  ("motorbike", "06:00", "23:00"), ("bicycle", "07:00", "13:00"), ("bicycle", "21:00", "23:30")]
COMPARISON = re.compile(r"\bassert\s*\.\s*(deepStrictEqual|strictEqual|deepEqual|equal|notStrictEqual|notDeepStrictEqual|throws|match)\s*\(")
SKIPPED = re.compile(r"\b(test|it|describe)\s*\.\s*(skip|only|todo)\b|\b(skip|todo|only)\s*:")
FEE_CALL = re.compile(r"calculateFee\(\s*['\"`](\w+)['\"`]\s*,\s*['\"`](\d{1,2}:\d{2})['\"`]\s*,\s*['\"`](\d{1,2}:\d{2})['\"`]\s*\)")


def nfc(text):
    return unicodedata.normalize("NFC", text) if isinstance(text, str) else text


def lower(text):
    return nfc(text or "").lower()


def run(command, cwd, timeout=90, extra_env=None):
    """Chạy lệnh (danh sách), trả về (mã thoát, stdout + stderr). Quá giờ thì dừng cả cây tiến trình."""
    env = dict(os.environ, NO_COLOR="1", FORCE_COLOR="0", PYTHONIOENCODING="utf-8", **(extra_env or {}))
    kwargs = {}
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    try:
        proc = subprocess.Popen(command, cwd=str(cwd), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, **kwargs)
    except (FileNotFoundError, OSError) as error:
        return -2, str(error)
    try:
        output, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
        else:
            os.killpg(proc.pid, signal.SIGKILL)
        proc.communicate()
        return -1, "Hết thời gian chờ."
    return proc.returncode, nfc((output or b"").decode("utf-8", errors="replace").replace("\r", ""))


def git(repo, *args):
    return run(["git", "-c", "core.quotepath=false", *args], repo)


def read_text(path):
    try:
        return nfc(Path(path).read_text(encoding="utf-8-sig")).replace("\r\n", "\n")
    except (FileNotFoundError, IsADirectoryError, UnicodeDecodeError, PermissionError, NotADirectoryError):
        return None


def file_at_commit(repo, commit, path):
    """Nội dung một tệp ở một commit (None nếu không có)."""
    code, output = git(repo, "show", f"{commit}:{path}")
    return output.replace("\r\n", "\n").lstrip("\ufeff") if code == 0 else None


def extract_commit(repo, commit, target):
    """Chép cây tệp của một commit ra thư mục target (không đụng tới repo)."""
    proc = subprocess.run(["git", "archive", "--format=tar", commit], cwd=str(repo), capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.decode("utf-8", "replace"))
    with tarfile.open(fileobj=io.BytesIO(proc.stdout)) as archive:
        try:
            archive.extractall(target, filter="data")
        except TypeError:  # Python cũ chưa có tham số filter
            archive.extractall(target)
    return Path(target)


def count_tests(output):
    def find(key):
        found = re.findall(rf"^# {key} (\d+)", output, flags=re.M)
        return int(found[-1]) if found else None
    return {key: find(key) for key in ("tests", "pass", "fail", "skipped", "todo")}


def run_characterization_test(tree, replacement_fee=None):
    """Chạy test bao quanh trong bản đã lấy ra; replacement_fee: tệp fee.js chép đè lên src/fee.js trước khi chạy."""
    if replacement_fee is not None:
        (Path(tree) / FEE_FILE).write_bytes(Path(replacement_fee).read_bytes())
    code, output = run(["node", "--test", CHARACTERIZATION_TEST], tree, timeout=60)
    return code, count_tests(output), output


class Report:
    def __init__(self, title, closing="Mọi mục đều đạt. Giảng viên còn chấm thêm bằng một bộ kiểm tra không công bố."):
        self.items = []
        self.closing = closing
        print(title)

    def item(self, name, passed, detail=""):
        self.items.append((name, bool(passed)))
        print(f"  {'Đạt     ' if passed else 'Chưa đạt'}  {name}")
        if not passed and detail:
            for line in detail.splitlines():
                print(f"            {line}")
        return bool(passed)

    def group(self, name):
        print(name)

    def finish(self):
        passed = sum(1 for _, ok in self.items if ok)
        print(f"Kết quả: {passed}/{len(self.items)} mục đạt.")
        if passed == len(self.items) and self.closing:
            print(self.closing)
        return 0 if passed == len(self.items) else 1


# ---------- Đọc tệp test ----------

def nested_tests(source):
    """Mọi lời gọi test(...)/it(...) (kể cả lồng trong describe): trả về [(tên, thân test đến lời gọi kế)]."""
    starts = [m for m in re.finditer(r"(?<![\w.])(test|it)\s*(\.\s*\w+\s*)?\(\s*(['\"`])(.*?)\3", source or "", re.S)]
    bodies = []
    for i, match in enumerate(starts):
        end = starts[i + 1].start() if i + 1 < len(starts) else len(source)
        bodies.append((nfc(match.group(4)), source[match.start():end]))
    return bodies


def strip_comments(source):
    code = re.sub(r"/\*.*?\*/", "", source or "", flags=re.S)
    return re.sub(r"(?m)^\s*//.*$|\s//[^'\"`\n]*$", "", code)


def minutes(hhmm):
    hours, mins = hhmm.split(":")
    return int(hours) * 60 + int(mins)


# ---------- review-sheet.md ----------

def split_sections(source):
    sections, name = {}, None
    for line in (source or "").split("\n"):
        match = re.match(r"^##\s+(.+?)\s*$", line)
        if match:
            name = match.group(1).strip()
            sections.setdefault(name, "")
        elif name is not None:
            sections[name] += line + "\n"
    return sections


def split_cells(line):
    """Tách một dòng bảng markdown thành các ô; dấu | nằm trong cặp dấu ` không tách."""
    cells, current, inside = [], "", False
    for char in line.strip().strip("|") if line.strip().endswith("|") else line.strip().lstrip("|"):
        if char == "`":
            inside = not inside
        if char == "|" and not inside:
            cells.append(current.strip())
            current = ""
        else:
            current += char
    cells.append(current.strip())
    return cells


def table_rows(content):
    """Các dòng của bảng markdown (bỏ dòng tiêu đề, dòng ---, dòng trống)."""
    rows, header = [], True
    for line in (content or "").split("\n"):
        if not line.strip().startswith("|"):
            continue
        cells = split_cells(line)
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        if header:
            header = False
            continue
        if any(cells):
            rows.append(cells)
    return rows


def backticks(text):
    return [nfc(x) for x in re.findall(r"`([^`\n]+)`", text or "")]


def parse_sheet(source):
    sections = split_sections(source)
    pick = lambda key: next((v for t, v in sections.items() if lower(t).startswith(key)), "")
    verdict = re.findall(r"ready to merge\W*(yes|no|with fixes)\b", lower(pick("kết luận")))
    return {"evidence": table_rows(pick("bằng chứng")), "checklist": table_rows(pick("checklist")),
            "comments": table_rows(pick("góp ý")), "verdict": verdict, "runs": table_rows(pick("lần chạy"))}


def locations(cell):
    """Các (tệp, dòng đầu, dòng cuối) trong ô Vị trí, ví dụ `src/lookup.js:8` hoặc src/lookup.js:9-10."""
    found = []
    for match in re.finditer(r"([\w./\\-]+\.js)\s*:\s*(\d+)(?:\s*[-–]\s*(\d+))?", cell or ""):
        path = match.group(1).replace("\\", "/")
        found.append((path, int(match.group(2)), int(match.group(3) or match.group(2))))
    return found


def pr_file(path):
    return next((f for f in PR_FILES if f == path or f.endswith("/" + path)), None)


def checklist_verdict(cell):
    text = lower(cell)
    found = [k for k in ("có góp ý", "đạt") if k in text]
    return found[0] if len(found) == 1 else None


def first_number(cell):
    match = re.search(r"\d+", cell or "")
    return int(match.group(0)) if match else None


# ---------- Repo ----------

def new_commits(repo):
    _, listing = git(repo, "rev-list", "--reverse", f"{BASE_COMMIT}..main")
    commits = []
    for commit in [d.strip() for d in listing.splitlines() if d.strip()]:
        _, names = git(repo, "diff-tree", "--no-commit-id", "--name-only", "-r", commit)
        commits.append((commit, {d.strip() for d in names.splitlines() if d.strip()}))
    return commits


def check_repo(report, repo):
    report.group(f"Repo parking-lot (commit của Nam và nhánh PR còn nguyên; test bao quanh commit riêng trên main)")
    code, top = git(repo, "rev-parse", "--show-toplevel")
    if not report.item("parking-lot là một repo git", code == 0 and Path(top.strip()).resolve() == Path(repo).resolve(),
                       f"Không thấy repo git ở {repo}. Dựng repo bằng: node setup-repo.js"):
        return None
    _, log = git(repo, "log", "--reverse", "--format=%H", "main")
    hashes = [d.strip() for d in log.splitlines() if d.strip()]
    if not report.item("Hai commit đầu của Nam trên main còn nguyên", hashes[:2] == NAM_COMMITS,
                       "git log --oneline --reverse main hiện tại bắt đầu bằng: " + ", ".join(x[:7] for x in hashes[:3])):
        return None
    _, pr = git(repo, "rev-parse", "--verify", "-q", PR_BRANCH)
    merged_code, _ = git(repo, "merge-base", "--is-ancestor", PR_COMMIT, "main")
    report.item(f"Nhánh {PR_BRANCH} còn nguyên (không commit thêm, không xóa) và chưa gộp vào main",
                pr.strip() == PR_COMMIT and merged_code != 0,
                (f"Nhánh {PR_BRANCH} không còn ở commit của agent ({PR_COMMIT[:7]}). " if pr.strip() != PR_COMMIT else "") +
                ("Commit của agent đã nằm trong main (đã gộp PR): có góp ý thì không gộp." if merged_code == 0 else ""))
    added = new_commits(repo)
    report.item(f"Trên main có commit mới chỉ chứa {CHARACTERIZATION_TEST}",
                bool(added) and all(files == {CHARACTERIZATION_TEST} for _, files in added),
                "Chưa có commit mới nào trên main sau commit của Nam." if not added else
                "Commit chứa: " + "; ".join(", ".join(sorted(f)) or "(không tệp nào)" for _, f in added if f != {CHARACTERIZATION_TEST}))
    _, changed = git(repo, "diff", "--name-only", BASE_COMMIT, "main")
    changed = {d.strip() for d in changed.splitlines() if d.strip()}
    _, status = git(repo, "status", "--porcelain", "--untracked-files=all")
    status = [d for d in status.splitlines() if d.strip()]
    others = sorted(changed - {CHARACTERIZATION_TEST})
    report.item("Không đổi tệp nào khác trên main (src/, data/, AGENTS.md, test cũ); không còn thay đổi chưa commit",
                not others and not status,
                ("Tệp khác bị đổi: " + ", ".join(others) + ". ") * bool(others) +
                ("Còn thay đổi chưa commit: " + ", ".join(d[3:] for d in status[:4])) * bool(status))
    return {"new": added}


# ---------- Phần 1: phiếu review ----------

def check_review_sheet(report, work_dir):
    report.group(f"Phần 1. Phiếu review PR {PR_BRANCH} (review-sheet.md)")
    source = read_text(work_dir / "review-sheet.md")
    sheet = parse_sheet(source or "")
    evidence = sheet["evidence"]
    has_diff = any(any(x.split()[:2] == ["git", "diff"] and PR_BRANCH in x for x in backticks(row[0])) for row in evidence if row)
    has_find = any(any(x.startswith("node src/app.js find") for x in backticks(row[0])) and len(row) > 1 and row[1].strip()
                   for row in evidence if row)
    report.item(f"Bằng chứng tự chạy có lệnh đọc diff của PR (git diff ... {PR_BRANCH}) và ít nhất một lần chạy node src/app.js find "
                "kèm kết quả", source is not None and has_diff and has_find,
                "Không mở được review-sheet.md." if source is None else
                (f"Chưa có dòng lệnh git diff có {PR_BRANCH} (lệnh đặt trong dấu `). " * (not has_diff)) +
                ("Chưa có dòng chạy node src/app.js find kèm kết quả." * (not has_find)))
    errors = []
    for number in range(1, 6):
        row = next((x for x in sheet["checklist"] if re.match(rf"^\s*{number}\b", x[0])), None)
        if row is None:
            errors.append(f"thiếu dòng mục {number}")
        elif len(row) < 2 or checklist_verdict(row[1]) is None:
            errors.append(f"mục {number}: cột Kết luận phải là Đạt hoặc Có góp ý")
    report.item("Checklist năm mục đủ 5 dòng, mỗi dòng kết luận Đạt hoặc Có góp ý", not errors, "; ".join(errors))
    comments = sheet["comments"]
    errors = []
    for i, row in enumerate(comments, 1):
        if len(row) < 5:
            errors.append(f"dòng {i}: cần đủ 5 cột (Mức, Vị trí, Sai gì vì sao, Cách sửa, Lệnh làm lộ và kết quả)")
            continue
        if row[0].strip().strip("*").strip() not in LEVELS:
            errors.append(f"dòng {i}: Mức phải là Critical, Important hoặc Minor")
        where = locations(row[1])
        if not where or not any(pr_file(f) for f, _, _ in where):
            errors.append(f"dòng {i}: Vị trí phải có tệp:dòng của một tệp PR đổi (src/app.js, src/lookup.js, test/lookup.test.js)")
        if not backticks(row[4]):
            errors.append(f"dòng {i}: cột Lệnh làm lộ chưa có lệnh trong dấu `")
    report.item("Bảng góp ý có ít nhất một dòng; mỗi dòng có Mức (Critical/Important/Minor), Vị trí tệp:dòng trong PR, "
                "lệnh làm lộ trong dấu `", bool(comments) and not errors,
                "Bảng góp ý chưa có dòng nào." if not comments else "\n".join(errors[:5]))
    report.item("Kết luận ghi đúng một: Ready to merge: Yes / No / With fixes", len(set(sheet["verdict"])) == 1,
                "Chưa thấy dòng 'Ready to merge: ...' trong mục Kết luận." if not sheet["verdict"] else "Ghi nhiều kết luận khác nhau.")
    return sheet


# ---------- Phần 2: test bao quanh ----------

def check_characterization_test(report, repo, work_dir, sheet, tmp):
    report.group("Phần 2. Test bao quanh calculateFee (test/fee-characterization.test.js), xanh trên code gốc, đỏ trên bản dọn thử")
    source = file_at_commit(repo, "main", CHARACTERIZATION_TEST)
    exists = source is not None
    source = source or ""
    code_only = strip_comments(source)
    report.item("Có test/fee-characterization.test.js dùng node:test, node:assert, lấy calculateFee từ require('../src/fee') và gọi calculateFee",
                exists and "node:test" in code_only and "node:assert" in code_only
                and re.search(r"require\(\s*['\"]\.\./src/fee(\.js)?['\"]\s*\)", code_only) is not None and FEE_CALL.search(code_only) is not None,
                "Chưa commit test/fee-characterization.test.js lên main." if not exists else
                "Thiếu một trong: node:test, node:assert, require('../src/fee'), lời gọi calculateFee('motorbike', 'HH:MM', 'HH:MM').")
    tests = nested_tests(code_only)
    no_comparison = [name for name, body in tests if not COMPARISON.search(body)]
    report.item("Có ít nhất 7 test; test nào cũng so kết quả bằng assert (strictEqual, deepStrictEqual...); không test nào bị bỏ qua",
                len(tests) >= 7 and not no_comparison and not SKIPPED.search(code_only),
                f"Số test đọc được: {len(tests)}." + (" Test chưa có assert so sánh: " + "; ".join(no_comparison[:3]) if no_comparison else "")
                + (" Có skip/only/todo." if SKIPPED.search(code_only) else ""))
    called = {(t, a, b) for t, a, b in FEE_CALL.findall(code_only)}
    missing = [f"{t} {a} {b}" for t, a, b in REQUIRED_CASES if (t, a, b) not in called]
    odd = [(name, body) for name, body in tests if "chỗ lạ" in lower(name)]
    overnight = any(minutes(b) < minutes(a) for _, body in odd for _, a, b in FEE_CALL.findall(body))
    report.item("Có test cho đủ 6 trường hợp của đề và một test tên có chữ \"chỗ lạ\" gọi calculateFee với giờ ra sớm hơn giờ vào",
                exists and not missing and overnight,
                ("Chưa có lời gọi calculateFee cho: " + "; ".join(missing) + ". ") * bool(missing) +
                ("Chưa có test tên chứa \"chỗ lạ\"." if not odd else "Test \"chỗ lạ\" chưa gọi calculateFee với giờ ra sớm hơn giờ vào." if not overnight else ""))
    outside = [name for name, hit in (("fs", re.search(r"require\(\s*['\"](node:)?fs['\"]", code_only) is not None),
                                      ("data/", "data/" in code_only or "data\\" in code_only),
                                      ("src/ khác src/fee", re.search(r"require\(\s*['\"]\.\./src/(?!fee(\.js)?['\"])", code_only) is not None),
                                      ("child_process", "child_process" in code_only)) if hit]
    report.item("Kết quả mong đợi viết tay: test không đọc data/, không dùng fs, child_process hay tệp src/ khác",
                exists and not outside, "Chưa commit test." if not exists else "Test có dùng: " + ", ".join(outside))
    if not exists:
        for name in ("Xanh hết trên code gốc (src/fee.js chưa sửa): node --test test/fee-characterization.test.js, # fail 0",
                     "Đỏ trên bản dọn thử của agent (agent-cleanup-attempt/fee.js): ít nhất một test trượt"):
            report.item(name, False, "Chưa commit test.")
    else:
        tree = extract_commit(repo, "main", Path(tmp, "original"))
        code, counts, output = run_characterization_test(tree)
        report.item("Xanh hết trên code gốc (src/fee.js chưa sửa): node --test test/fee-characterization.test.js, # fail 0",
                    code == 0 and counts["fail"] == 0 and (counts["tests"] or 0) >= 1 and counts["pass"] == counts["tests"],
                    f"tests {counts['tests']}, pass {counts['pass']}, fail {counts['fail']}: test bao quanh phải ghi hành vi đang có, "
                    "chép kết quả từ lần chạy thật. Test trượt: " + "; ".join(re.findall(r"^not ok \d+ - (.+)$", output, flags=re.M))[:300])
        cleanup_tree = extract_commit(repo, "main", Path(tmp, "cleanup"))
        code, counts, _ = run_characterization_test(cleanup_tree, work_dir / "agent-cleanup-attempt" / "fee.js")
        report.item("Đỏ trên bản dọn thử của agent (agent-cleanup-attempt/fee.js): ít nhất một test trượt",
                    (counts["fail"] or 0) >= 1 and (counts["tests"] or 0) >= 1,
                    f"tests {counts['tests']}, pass {counts['pass']}, fail {counts['fail']}: bản dọn thử đổi hành vi mà test không bắt được.")
    runs = sheet["runs"]
    row_for = lambda words: next((r for r in runs if any(w in lower(r[0]) for w in words)), None)
    original, cleanup = row_for(["gốc"]), row_for(["dọn thử", "bản dọn"])
    complete = lambda r: r is not None and len(r) >= 5 and backticks(r[1]) and all(first_number(x) is not None for x in r[2:5])
    report.item("Phiếu mục Lần chạy test bao quanh có hai dòng (trên code gốc, trên bản dọn thử), mỗi dòng có lệnh trong dấu ` "
                "và ba số tests, pass, fail", complete(original) and complete(cleanup),
                ("Dòng trên code gốc chưa đủ lệnh và ba số. " if not complete(original) else "") +
                ("Dòng trên bản dọn thử chưa đủ lệnh và ba số." if not complete(cleanup) else ""))


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    from shutil import which
    if not which("git") or not which("node"):
        print("Không thấy git hoặc node trong PATH. Cài rồi chạy lại.")
        return 2
    work_dir = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT_STARTER
    repo = work_dir / "parking-lot"
    if not repo.is_dir():
        print(f"Không thấy thư mục {repo}. Dựng repo bằng: node setup-repo.js (chạy trong thư mục starter).")
        return 2
    if not (work_dir / "agent-cleanup-attempt" / "fee.js").is_file():
        print(f"Không thấy {work_dir / 'agent-cleanup-attempt' / 'fee.js'} (bản dọn thử phát kèm đề).")
        return 2
    report = Report(f"Bài tổng hợp tại lớp Session 14 - kiểm {work_dir}")
    with tempfile.TemporaryDirectory(prefix="aidd_s14_check_") as tmp:
        repo_state = check_repo(report, repo)
        if repo_state is None:
            return report.finish()
        sheet = check_review_sheet(report, work_dir)
        check_characterization_test(report, repo, work_dir, sheet, tmp)
    return report.finish()


if __name__ == "__main__":
    sys.exit(main())
