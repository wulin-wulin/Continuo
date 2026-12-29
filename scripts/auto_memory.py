"""Per-turn local memory decisions. Never scan transcripts or contact another model."""

import argparse
import contextlib
import ctypes
import datetime as dt
import hashlib
import json
import os
import re
import secrets
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

import desk
import receipts
from stage_seal import seal, unseal

ROOT = Path(__file__).resolve().parents[1]
# Hook text must never interpolate executable paths supplied by the machine or marker.
PYTHON = (
    r".\.continuo\python\python.exe -X utf8 -B"
    if Path(sys.executable).resolve() == ROOT / ".continuo/python/python.exe"
    else "python -X utf8 -B"
)
KEY = re.compile(r"H-[0-9a-f]{20}")
TICKET = re.compile(r"(H-[0-9a-f]{20})\.([0-9a-f]{16})")
MAX_AGE = 24 * 3600
MARK = "【留档】"
FAIL = {"systemMessage": "未确认本轮留档，请检查工作区留档记录。"}
SECRET = {"systemMessage": "检测到可能的敏感信息，本轮不留档。"}
KINDS = ("decision", "preference", "fact", "option")
SCOPES = ("project", "personal")
PRIVATE = re.compile(
    r"【(?:不记|不存|不留档|不记录|隐私|临时对话)】|^(?:不记|不存|不留档|不记录)(?:[，,。！!:：]|$)|"
    r"(?:请勿|不用|不要|别|禁止|无需|不许|不必|不想让你)(?:再|自动|长期|给我|帮我)?"
    r"(?:留档|归档|入库|保存|保留|存档|记录|记住|记下|写入记忆|记到|记入|写进|记在|存进|存到|加入记忆|记(?:了|[，,。！!]|$))|"
    r"(?:不要|别|不用|禁止)(?:把|将).{0,40}(?:存档|归档|保存|保留|留档|写入|记入|记下|记住|记录|放入记忆|存入|存到)|"
    r"(?:本轮|这(?:轮|条|段|次|个对话|部分|些内容))(?:对话|聊天|消息|内容)?[，,]?(?:不记|不存|不留档|不归档|不保留|不入库|保密|跳过记忆)|"
    r"(?:删除|清除|撤销|忘记|忘掉)(?:这条|上次|刚才|我的|这段)?(?:记忆|留档|记录|原话)|"
    r"(?:donot|don['’]?t|never)(?:save|remember|record|retain|archive|store|log|memorize|write(?:this|it)down)|"
    r"offtherecord|keepthisprivate|请保密|这(?:段|次|轮|条)只聊不记",
    re.IGNORECASE,
)
PERSONAL = re.compile(
    r"(?:密码|口令|密钥|私钥|令牌|验证码|助记词|恢复码|身份证号?|银行卡号|手机号|登录凭证|家庭住址|病历)"
    r"(?:\s*(?:是|为|[:=：]))?\s*[A-Za-z0-9\u4e00-\u9fff_./+=-]{3,}|"
    r"(?i:(?:api[-_ ]?key|token|password|passwd|cookie|secret|otp)\s*(?:is\s+|[\"']?\s*[:=：]\s*[\"']?)\S{3,})|"
    r"(?<!\d)1[3-9]\d{9}(?!\d)|(?<!\d)\d{17}[\dxX](?!\d)|"
    r"(?<![\w.+-])[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|\b(?:\d{1,3}\.){3}\d{1,3}\b|"
    r"(?i:[a-z][a-z0-9+.-]{0,24}://[^/\s:@]+:[^/\s@]+@)|"
    r"(?i:[?&](?:token|key|sig|auth|code|secret)=[^&\s]+)"
)
TENTATIVE = re.compile(
    r"随便说|随口|只是(?:一个)?想法|只是讨论|先讨论|仅讨论|只讨论|待讨论|尚未决定|还没(?:定|决定)|先不定|"
    r"暂不(?:决定|采纳|改变)|没有决定|未采纳|不算决定|不要当成决定|还没想好|假设|举个例子|例如我说|"
    r"如果我说|先别定|不要定|只是假设|不一定对"
)
SIGNALS = (
    (
        "方向变更",
        (
            r"正式决定|最终决定|决定改用|就这么定了|就这样定了|这就定了|就按(?:照)?(?:这|你|刚才|之前|方案)|"
            r"就采用|(?:我们|我)(?:现在|最终)?决定(?:以后|从|用|采|放|改|取消|先|暂|不再)|"
            r"(?:正式|确定|最终|今后|后续|以后|从现在起)(?:采用|统一|改为|改用|放弃|取消|停用|不再)|"
            r"纠正一下|之前说错了|更正一下|撤回之前的决定|we(?:'ve|have)?decided|let['’]?sgowith"
        ),
    ),
    (
        "长期偏好",
        (
            r"(?:今后|以后|下次|后续|往后|从现在起|每次|之后都|长期|未来)(?:都|一律|请|默认|优先|统一|直接|只|不要|不用|按|先|帮我|用|让|遵守)|"
            r"(?:我|我们)(?:习惯|偏好|更喜欢|希望以后|希望每次|不太习惯)|不太习惯用|(?:以后|后面|之后)(?:我)?会(?:很)?(?:经常|长期|高频)使用|"
            r"请记住|请记下|帮我记住|fromnowon|ialwaysprefer|pleaseremember"
        ),
    ),
    (
        "使用规范",
        (
            r"(?:更新|修改|调整|制定|明确|遵循|确定|统一).{0,14}(?:使用规范|操作规范|工作流程|命名规则|验收标准|协作规则|默认设置)|"
            r"(?:此项目|本项目|工作区).{0,16}(?:必须使用|必须遵守|默认使用)"
        ),
    ),
    (
        "已验证事实",
        (
            r"(?:检查|测试|审核)结果(?:表明|证实|显示)|实测(?:发现|结果表明|证实)|确认了根因|最终结论是|"
            r"主要原因已经确认|经验证|已复现问题|验收结果表明|已验证的结论"
        ),
    ),
)
NOISE = re.compile(
    r"(?:你好|嗨|在吗|谢谢|晚安|辛苦了|早上好|hi|hello)[呀啊哦嘛么呢了吧！。?？!~～.]*", re.IGNORECASE
)


def compact(text):
    return "".join(text.split()).casefold()


def opted_out(text):
    return PRIVATE.search(compact(text)) is not None


def unsafe(text):
    body = text.lstrip().removeprefix(MARK).lstrip()
    return (
        desk.sensitive(text)
        or bool(PERSONAL.search(text))
        or body.startswith(
            (
                "<environment_context>",
                "<send_user_message_question_reply>",
                "<system>",
                "<developer>",
                "<permissions instructions>",
                "<collaboration_mode>",
                "<turn_aborted>",
                "<tool_result>",
            )
        )
    )


def signal(prompts, reply):
    """Only suggest evidence. No rule can promote it into an active decision."""
    last = compact(prompts[-1])
    if TENTATIVE.search(last) or any(
        x in last for x in ("示例", "举例", "假如", "演示", "翻译", "测试留档", "\x60" * 3)
    ):
        return None
    clean = re.sub(r'“[^“”]*”|「[^「」]*」|‘[^‘’]*’|"[^"]*"|\x60[^\x60]*\x60', "", last)
    if re.search(r"^(?:如果|要是|假设|能否|是否|是不是|你觉得|请问|我们之前|你还记得)", clean):
        return None
    for label, pattern in SIGNALS:
        if re.search(pattern, clean, re.IGNORECASE):
            if re.search(r"(?:吗|么|[?？])$", clean) and not re.search(
                r"我(?:们)?决定|会经常使用|更新.{0,12}规范", clean
            ):
                continue
            return label
    if (
        re.search(r"项目范围|设计方案|技术选型|交付目标|验收标准|工作流程|实施方案|项目方向", clean)
        and re.search(r"为什么|原因|取舍|权衡|质疑|对比|比较|利弊|放弃|搁置", clean)
        and len(reply) >= 180
    ):
        return "方案讨论"
    return None


def context(text):
    return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": text}}


def advice(ticket):
    # Only fixed instructions and a per-revision ticket go into the hook context.
    return context(
        "仅本轮。请结合上下文自主判断本轮对今后有无新增长期价值。已采纳的方向/纠正、稳定偏好、已验证的关键事实、有实质取舍的项目讨论才保留。"
        f"若值得，在最终回复前于本项目助理工作区根目录运行 {PYTHON} scripts/auto_memory.py keep "
        + ticket
        + " 范围 类型 '简短标题' '依据与适用范围'。范围选 project/personal，类型选 decision/preference/fact/option。"
        "未采纳的想法只用 option，明确更正可加 --replaces 旧编号。不传原话和凭据，Stop 自动配对。"
        "闲聊与临时进度不用操作。隐私、引用示例、否定或重复内容有误收风险时用同脚本 skip 加本轮编号。"
        "只用最新编号，不另行抄录同轮，无须用户提醒。"
        "同时判断是否有旧结论失效、可整合或应保护的记录。清理建议先预览，未获用户明确同意不删除。清理清单与授权问答用 skip 排除。"
    )


def path_for(folder, rid):
    if not KEY.fullmatch(rid) or folder.resolve() != folder:
        raise ValueError("Invalid pending location")
    file = folder / (rid + ".json")
    if file.is_symlink():
        raise ValueError("Invalid file")
    return file


@contextlib.contextmanager
def locked(root):
    """Serialize hook/choice handoffs without leaving a persistent lockfile."""
    if os.name != "nt":
        raise RuntimeError("Windows workstation required")
    api = ctypes.WinDLL("kernel32", use_last_error=True)
    create = api.CreateMutexW
    create.argtypes = (ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p)
    create.restype = ctypes.c_void_p
    api.WaitForSingleObject.argtypes = (ctypes.c_void_p, ctypes.c_uint32)
    api.WaitForSingleObject.restype = ctypes.c_uint32
    api.ReleaseMutex.argtypes = api.CloseHandle.argtypes = (ctypes.c_void_p,)
    name = "Local\\ProjectAssistant_" + hashlib.sha256(str(root).casefold().encode()).hexdigest()[:24]
    mutex = create(None, False, name)
    if not mutex:
        raise OSError("Mutex unavailable")
    try:
        if api.WaitForSingleObject(mutex, 1600) not in (0, 128):
            raise TimeoutError("Memory queue busy")
        try:
            yield
        finally:
            api.ReleaseMutex(mutex)
    finally:
        api.CloseHandle(mutex)


def binding(file):
    # Pending turns are tied to the originating workspace, even for the same OS user.
    return os.path.normcase(str(file.resolve()))


def write_pending(file, data):
    blob = seal(json.dumps(data, ensure_ascii=False), binding(file))
    file.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", encoding="ascii", dir=file.parent, prefix=file.stem + ".", suffix=".part", delete=False
    ) as h:
        temp = Path(h.name)
        h.write(blob)
    try:
        os.replace(temp, file)
    finally:
        temp.unlink(missing_ok=True)


def load_pending(file):
    if not file.is_file():
        return None
    if file.stat().st_size > 2200000:
        raise ValueError("Pending envelope too large")
    data = json.loads(unseal(file.read_text(encoding="utf-8"), binding(file)))
    started = dt.datetime.fromisoformat(data["time"])
    if started.tzinfo is None or not -60 <= time.time() - started.timestamp() < MAX_AGE:
        raise ValueError("Expired selection")
    return data


def prune(folder):
    for file in folder.glob("H-*"):
        if not re.fullmatch(r"H-[a-f0-9]{20}(?:\.json|\.[\w-]+\.part)", file.name):
            continue
        try:
            if not file.is_symlink() and time.time() - file.stat().st_mtime >= MAX_AGE:
                file.unlink(missing_ok=True)
        except OSError:
            pass


def rid_for(thread, turn):
    value = json.dumps([thread, turn], ensure_ascii=False)
    return "H-" + hashlib.sha256(value.encode("utf-8")).hexdigest()[:20]


def capture_slot(root, base, data):
    """A desktop turn can contain several completed question/answer pairs.

    Keep the original turn key for the first pair and for pending hook tickets.
    Only split after Stop. Derive any later slots from the exact user messages,
    independent of retry times, model summaries and transient selection nonces.
    This runs under the workspace capture lock.
    """
    if not (root / "memory" / "desk.sqlite3").is_file():
        return base, None
    with desk.connect() as db:
        rid = base
        for attempt in range(2):
            row = db.execute("SELECT body,sha FROM records WHERE id=?", (rid,)).fetchone()
            if row is None:
                return rid, None
            if row["body"] is None:
                return rid, "该编号已撤回，未重新保存。"
            if desk.digest(row["body"]) != row["sha"]:
                raise ValueError("Existing record damaged")
            old = json.loads(row["body"])
            if (old["thread"], old["turn"]) != (data["thread"], data["turn"]):
                raise ValueError("Existing record has another source")
            if [m["text"] for m in old["messages"] if m["role"] == "user"] == data["prompts"]:
                return rid, "同一组输入已有记录，未重复写入。"
            if attempt == 0:
                rid = "H-" + desk.digest(desk.canonical([base, data["prompts"]]))[:20]
    raise ValueError("Capture identity collision")


def paused(root):
    return (root / "memory" / "auto.paused").exists()


def timestamp():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def block(file):
    # No blocked text survives. A later steer cannot re-enable the turn.
    file.unlink(missing_ok=True)
    write_pending(file, {"time": timestamp(), "blocked": True})


def submit(event, root, file):
    text = event.get("prompt")
    if not isinstance(text, str) or not text.strip():
        return {}
    if len(text) > 120000:
        block(file)
        return context("本轮输入超过暂存长度限制，不留档。")
    if opted_out(text):
        block(file)
        return context("本轮禁止留档，不写长期记忆或摘录对话。")
    marked = text.startswith(MARK)
    if marked and not text[len(MARK) :].strip():
        if file.exists():
            block(file)
        return {"systemMessage": "标记后没有正文，本轮不留档。"}
    if unsafe(text) or any(desk.sensitive(event[k]) for k in ("session_id", "turn_id")):
        block(file)
        return {**context("本轮不写入原话或长期记忆。"), **SECRET}
    old = load_pending(file)
    if old and old.get("blocked"):
        return context("本轮已排除留档。")
    is_paused = paused(root)
    if not old and not marked and is_paused:
        return context("用户暂停了自动记忆。本轮不要自主写长期记忆。")
    submitted = None if is_paused else receipts.stamp(root, "submit")
    if not old and not marked and NOISE.fullmatch(compact(text)):
        return {}
    if old and (old["thread"], old["turn"]) != (event["session_id"], event["turn_id"]):
        raise ValueError("Mismatched submission")
    data = old or {
        "time": timestamp(),
        "thread": event["session_id"],
        "turn": event["turn_id"],
        "prompts": [],
        "hook_binding": submitted,
    }
    if data["prompts"] and data["prompts"][-1] == text:
        return {} if data["marked"] else advice(file.stem + "." + data["nonce"])
    data["prompts"].append(text)
    if len(data["prompts"]) > 39 or sum(map(len, data["prompts"])) > 140000:
        block(file)
        return FAIL
    data["marked"] = bool(data.get("marked") or marked)
    data.pop("choice", None)
    data["nonce"] = secrets.token_hex(8)
    write_pending(file, data)
    if data["marked"]:
        return {}
    return advice(file.stem + "." + data["nonce"])


def record_fields(data, reply):
    stamp = data["time"][:10]
    if data["marked"]:
        return {
            "scope": "inbox",
            "kind": "quote",
            "title": f"主动留档 {stamp}",
            "summary": "用户主动标记，待整理。",
            "capture": "marked",
        }
    if data.get("choice"):
        picked = data["choice"].copy()
        last = compact(data["prompts"][-1])
        if (picked["kind"] in ("decision", "preference") or "replaces" in picked) and TENTATIVE.search(
            last
        ):
            # A proposal cannot retire an accepted decision.
            return {
                "scope": "inbox",
                "kind": "quote",
                "title": f"自动候选 · 待核实讨论 {stamp}",
                "summary": "本轮有保留意见，未改变现行决定。",
                "capture": "signal",
            }
        return dict(**picked, capture="assistant")
    label = signal(data["prompts"], reply)
    if label:
        return {
            "scope": "inbox",
            "kind": "quote",
            "title": f"自动候选 · {label} {stamp}",
            "summary": "可能值得保留。结合上下文整理前，不作当前决定。",
            "capture": "signal",
        }
    return None


def finish(event, root, file):
    if not file.is_file():
        return {}
    rid = file.stem
    attempted = False
    submitted = None
    try:
        data = load_pending(file)
        if not data or data.get("blocked") or (paused(root) and not data["marked"]):
            return {}
        if (data["thread"], data["turn"]) != (event["session_id"], event["turn_id"]):
            return FAIL
        submitted = data.get("hook_binding") if not paused(root) else None
        attempted = bool(submitted and (data.get("choice") or data["marked"]))
        reply = event.get("last_assistant_message")
        prompts = data["prompts"]
        if not isinstance(reply, str) or not reply.strip():
            return FAIL if data.get("choice") or data["marked"] else {}
        if len(reply) > 200000:
            return FAIL
        if any(opted_out(p) for p in prompts):
            attempted = False
            return {}
        selected = record_fields(data, reply)
        if not selected:
            if not unsafe(reply):
                try:
                    desk.maintain_if_due()
                except (ValueError, sqlite3.Error, OSError):
                    return {"systemMessage": "日常记忆复核未完成，请检查工作台。"}
            return {}
        if any(unsafe(text) for text in (*prompts, reply)):
            attempted = False
            return SECRET
        messages = [{"role": "user", "text": p} for p in prompts]
        messages.append({"role": "assistant", "text": reply})
        rid, reason = capture_slot(root, file.stem, data)
        if reason:
            attempted = False
            return {"systemMessage": reason + " " + rid}
        record = dict(
            id=rid,
            thread=data["thread"],
            turn=data["turn"],
            time=data["time"],
            messages=messages,
            **selected,
        )
        try:
            saved = desk.save_record(record)
        except ValueError:
            # An intervening correction must not get silently superseded.
            if "replaces" not in selected:
                raise
            record.pop("replaces", None)
            record.update(
                kind="quote",
                scope="inbox",
                capture="signal",
                title="自动候选 · 更正待核对 " + data["time"][:10],
                summary="旧编号已变化或无法核验。请查相关记录后整理，未自动取代。",
            )
            saved = desk.save_record(record)
        if saved != rid:
            return FAIL
        attempted = False
        if submitted and record["capture"] in ("assistant", "marked"):
            receipts.stamp(root, "capture", submitted=submitted, record=record)
        caption = {"marked": "已留档", "assistant": "已自动记忆", "signal": "已自动留档，待整理"}
        return {"systemMessage": caption[record["capture"]] + " " + saved}
    except desk.ExportError:
        attempted = False
        if submitted and record["capture"] in ("assistant", "marked"):
            receipts.stamp(root, "capture", submitted=submitted, record=record)
        return {"systemMessage": "已入库 " + rid + "，阅读副本未完成。请检查 verify 并按需 rebuild。"}
    finally:
        if attempted:
            receipts.stamp(root, "failure", submitted=submitted)
        file.unlink(missing_ok=True)


def run_event(event, root):
    folder = root / "memory" / "pending"
    if folder.resolve() != folder:
        return FAIL
    with locked(root):
        prune(folder)
        thread, turn = event.get("session_id"), event.get("turn_id")
        if not all(isinstance(key, str) and desk.KEY.fullmatch(key) for key in (thread, turn)):
            return FAIL if str(event.get("prompt", "")).startswith(MARK) else {}
        file = path_for(folder, rid_for(thread, turn))
        name = event["hook_event_name"]
        if name == "Interrupt":
            file.unlink(missing_ok=True)
            return {}
        if name == "UserPromptSubmit":
            try:
                return submit(event, root, file)
            except Exception:
                # A failed steer must never leave the old selection eligible.
                file.unlink(missing_ok=True)
                raise
        if name == "Stop":
            reply = event.get("last_assistant_message")
            if isinstance(reply, str) and reply.strip() and not paused(root):
                receipts.stamp(root, "stop")
            return finish(event, root, file)
        return {}


def choose(args, folder):
    matched = TICKET.fullmatch(args.ticket)
    if not matched or not Path.cwd().resolve().is_relative_to(ROOT):
        raise ValueError("不在助理工作区或编号格式有误")
    rid, revision = matched.groups()
    file = path_for(folder, rid)
    data = load_pending(file)
    if (
        not data
        or data.get("blocked")
        or data["marked"]
        or paused(ROOT)
        or data["nonce"] != revision
        or rid_for(data["thread"], data["turn"]) != rid
        or os.environ.get("CODEX_THREAD_ID") != data["thread"]
    ):
        raise ValueError("编号已失效或会话不匹配")
    if args.command == "skip":
        block(file)
        print("本轮已排除")
        return
    title = desk.short(args.title, 64)
    summary = desk.short(args.summary, 240)
    if unsafe(title) or unsafe(summary):
        raise ValueError("可能包含隐私信息")
    data["choice"] = {"scope": args.scope, "kind": args.kind, "title": title, "summary": summary}
    if args.replaces:
        if args.kind == "option":
            raise ValueError("备选不能取代已定事项")
        data["choice"]["replaces"] = desk.ident(args.replaces)
    write_pending(file, data)
    print("已选本轮，等待最终回复后核验", rid)


def report(root):
    if os.name != "nt":
        state = "当前平台仅支持手动整理"
    elif not (root / ".codex" / "hooks.json").is_file():
        state = "未配置项目 Hooks"
    else:
        state = "项目 Hooks 文件存在，是否启用请在客户端核实"
    print("自动记忆", "已暂停" if paused(root) else "未暂停", "·", state)
    if not (root / "memory" / "desk.sqlite3").exists():
        return
    with desk.connect() as db:
        rows = db.execute("""SELECT json_extract(body,'$.capture') mode, count(*) n
                           FROM records WHERE body IS NOT NULL GROUP BY mode""").fetchall()
        pending = db.execute("""SELECT count(*) FROM records WHERE body IS NOT NULL AND retired_by IS NULL
                    AND json_extract(body,'$.kind')='quote' AND json_extract(body,'$.capture')='signal'""").fetchone()[
            0
        ]
        counts = {r["mode"]: r["n"] for r in rows}
        print(
            "助理判断",
            counts.get("assistant", 0),
            "· 线索兜底",
            counts.get("signal", 0),
            "· 主动标记",
            counts.get("marked", 0),
            "· 其他存量",
            counts.get(None, 0),
        )
        print("尚待核实的自动候选", pending)


def main():
    cli = argparse.ArgumentParser(description="本机助理自动记忆。只保存所选的本轮用户原话与最终回复。")
    cmds = cli.add_subparsers(dest="command", required=True)
    for k in ("status", "pause", "resume"):
        cmds.add_parser(k)
    keep = cmds.add_parser("keep")
    keep.add_argument("ticket")
    keep.add_argument("scope", choices=SCOPES)
    keep.add_argument("kind", choices=KINDS)
    keep.add_argument("title")
    keep.add_argument("summary")
    keep.add_argument("--replaces")
    cmds.add_parser("skip").add_argument("ticket")
    a = cli.parse_args()
    if a.command == "status":
        report(ROOT)
        return
    if os.name != "nt":
        sys.exit("自动记忆需 Windows 当前用户数据保护服务。可通过 desk.py 手动整理。")
    folder = ROOT / "memory" / "pending"
    if folder.resolve() != folder:
        raise ValueError("暂存目录异常")
    with locked(ROOT):
        flag = ROOT / "memory" / "auto.paused"
        if a.command == "pause":
            flag.parent.mkdir(parents=True, exist_ok=True)
            flag.touch()
            for p in folder.glob("H-*.json"):
                if KEY.fullmatch(p.stem) and not p.is_symlink():
                    try:
                        current = load_pending(p) or {}
                    except Exception:  # noqa: BLE001 - revoke every unreadable pending choice
                        current = {}
                    if not current.get("marked"):
                        block(p)
            print("已暂停自动留档，仍可主动标记")
        elif a.command == "resume":
            flag.unlink(missing_ok=True)
            print("已恢复自动留档")
        else:
            choose(a, folder)


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001 - never echo pending user content in tracebacks
        sys.exit("自动记忆未更改。请检查本轮最新编号、所属会话、范围、隐私与暂停状态。")
