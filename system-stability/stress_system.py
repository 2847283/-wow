"""纯标准库 Python 解释器稳定性压测（不加载任何项目游戏代码）。

背景（AGENTS.md §13）：本机曾出现 python.exe access violation（0xC0000005）
和"对象随机变成不可能类型"的故障（字符串、deque 或迭代器表现成其他类型），
崩溃行不固定，跨 Anaconda Python 3.12.7 与官方 CPython 3.14.0 出现。

本工具用于在软件侧提供证据：
- 若纯 Python 压测可复现异常 -> 问题归入系统/硬件稳定性分支；
- 若多个版本都压测干净 -> 重点转向排查游戏代码与解释器的交互
  （但短时间通过仍不能证明系统稳定，见 README.md）。

设计要点：
1. 确定性 workload：同一轮的所有 worker 使用相同 seed，执行完全相同的操作
   序列。由于每轮按墙钟时间结束，各 worker 的操作数可能不同，因此工具在每个
   校验点（每 check-every 个操作）记录摘要快照，同轮 worker 在共同快照索引
   处逐点比对；任一快照不一致都意味着静默损坏或非确定性。摘要对 dict/set
   的遍历顺序不敏感（用排序后的 repr 列表），因此跨进程、跨 PYTHONHASHSEED
   仍可比较。
2. 类型槽位 + 影子副本：list/dict/deque/set/bytearray 各若干槽位，每个槽位
   配有影子副本；周期性全量校验 `type(x) is 期望类型` 且内容与影子一致。
3. 陷阱对象：字符串、字节串、元组、小整数身份（CPython 特有小整数缓存）、
   列表迭代器、生成器帧状态。
4. 分配器/GC 压力：随机大小的推导式、大字节块分配释放、循环引用 +
   gc.collect()、迭代器/生成器链路。
5. faulthandler 兜底：启用 faulthandler，并对每轮设置
   dump_traceback_later(seconds+20, exit=True)，进程卡死（损坏导致死锁）时
   自动转储并退出。
6. 线程模式在进程内运行；进程模式为每个 worker 启动独立 python.exe
   （stdio 文件重定向、结果 JSON 原子落盘，与项目"每代一次性 worker"
   同形态），worker 崩溃以退出码形式上报。

失败信号（summary.json 中 verdict=fail，或进程退出码非 0）：
- 退出码 0xC0000005（access violation）或其它异常退出；
- 任一槽位类型/内容校验失败（violations 记录）；
- 同轮 worker digest 不一致；
- faulthandler 兜底转储触发（run.log 中出现 "dump_traceback_later"）；
- worker 抛出任何"不可能"的异常（如 'list' object has no attribute ...）。

用法：
    python stress_system.py --mode threads|processes
        --rounds 2 --seconds 60 --workers 4
        --seed 20260813 --out-dir <目录>

退出码：0=全部通过；3=检测到失败信号；4=环境受限/超时逃逸。
"""

from __future__ import annotations

import argparse
import bisect
import concurrent.futures
import faulthandler
import gc
import hashlib
import itertools
import json
import os
import platform
import random
import subprocess
import sys
import time
from collections import deque
from pathlib import Path

TOOL_VERSION = "1.0.0"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # pragma: no cover
    pass


# ---------------------------------------------------------------------------
# 基础设施
# ---------------------------------------------------------------------------

class SlotViolation(Exception):
    """槽位或陷阱校验失败：expected/actual 描述损坏现象。"""

    def __init__(self, kind: str, idx: int, expected: str, actual: str, note: str):
        super().__init__(f"{kind}[{idx}]: expected {expected}, got {actual} ({note})")
        self.kind = kind
        self.idx = idx
        self.expected = expected
        self.actual = actual
        self.note = note

    def to_dict(self, history):
        return {
            "kind": "slot",
            "slot_kind": self.kind,
            "slot_index": self.idx,
            "expected": self.expected,
            "actual": self.actual,
            "note": self.note,
            "history_tail": list(history),
        }


def safe_repr(x) -> str:
    try:
        return repr(x)
    except BaseException:
        return f"<unrepresentable {type(x).__name__}>"


def _gen_counter(start: int, step: int):
    i = start
    while True:
        yield i
        i += step


def _mk_key(rng) -> str:
    n = rng.randint(2, 10)
    return "".join(rng.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(n))


def _mk_val(rng):
    r = rng.randrange(4)
    if r == 0:
        return rng.randint(-10**6, 10**6)
    if r == 1:
        return rng.random() * 2000.0 - 1000.0
    if r == 2:
        return _mk_key(rng)
    return rng.choice([True, False, None])


# ---------------------------------------------------------------------------
# 压测状态
# ---------------------------------------------------------------------------

class StressState:
    """槽位与陷阱集合。每个可变槽位都有影子副本，用于内容比对。"""

    def __init__(self, rng: random.Random):
        self.lists = []
        for _ in range(8):
            base = [rng.randint(-10**6, 10**6) for _ in range(rng.randint(8, 64))]
            self.lists.append([base, list(base)])

        # 字符串键字典：遍历顺序跨进程不确定，选择操作使用 sorted(keys)。
        self.dicts_str = []
        for _ in range(4):
            base = {_mk_key(rng): _mk_val(rng) for _ in range(rng.randint(4, 32))}
            self.dicts_str.append([base, dict(base)])

        # 整数键字典：选择操作按影子插入顺序（确定性）。
        self.dicts_int = []
        for _ in range(4):
            base = {rng.randint(0, 10**5): _mk_val(rng) for _ in range(rng.randint(4, 32))}
            self.dicts_int.append([base, dict(base)])

        self.deques = []
        for _ in range(4):
            base = [rng.randint(-10**6, 10**6) for _ in range(rng.randint(4, 32))]
            self.deques.append([deque(base), list(base)])

        # 集合影子用有序列表，选择操作从有序影子取，保证跨进程确定性。
        self.sets = []
        for _ in range(4):
            base = [rng.randint(0, 10**6) for _ in range(rng.randint(4, 32))]
            self.sets.append([set(base), sorted(set(base))])

        self.bytearrays = []
        for _ in range(4):
            base = bytes(rng.getrandbits(8) for _ in range(rng.randint(8, 64)))
            self.bytearrays.append([bytearray(base), bytearray(base)])

        # 陷阱：不可变对象内容不应改变。
        self.str_traps = []
        for _ in range(4):
            s = "trap-" + "x" * rng.randint(50, 120)
            self.str_traps.append([s, s + "", len(s)])

        self.bytes_traps = []
        for _ in range(4):
            b = bytes(rng.getrandbits(8) for _ in range(rng.randint(32, 96)))
            self.bytes_traps.append([b, bytes(b)])

        self.tuple_traps = []
        for _ in range(2):
            t = tuple(rng.randint(0, 10**5) for _ in range(rng.randint(10, 60)))
            self.tuple_traps.append([t, list(t)])

        # 小整数身份陷阱（CPython 特有小整数缓存，-5..256）。
        self.int_traps = []
        for _ in range(6):
            k = rng.randint(0, 150)
            self.int_traps.append([100 + k, k])

        # 迭代器类型陷阱：不消费，只做精确类型检查。
        self.iter_traps = []
        for _ in range(4):
            src = [rng.randint(0, 10**6) for _ in range(32)]
            self.iter_traps.append([iter(src), type(iter([])), src])

        # 生成器陷阱：每次 sweep 前进一步并核对输出，锻炼生成器帧状态。
        self.gen_traps = []
        for _ in range(2):
            start = rng.randint(1, 10)
            step = rng.randint(1, 5)
            self.gen_traps.append([_gen_counter(start, step), type(_gen_counter(1, 1)),
                                   start, step])


# ---------------------------------------------------------------------------
# 操作
# ---------------------------------------------------------------------------

def _list_op(rng, st, history):
    i = rng.randrange(len(st.lists))
    slot, mirror = st.lists[i]
    op = rng.randrange(4)
    if op == 0:
        v = rng.randint(-10**6, 10**6)
        slot.append(v)
        mirror.append(v)
        history.append(f"list[{i}].append")
    elif op == 1 and slot:
        slot.pop()
        mirror.pop()
        history.append(f"list[{i}].pop")
    elif op == 2:
        v = rng.randint(-10**6, 10**6)
        pos = rng.randint(0, len(slot))
        slot.insert(pos, v)
        mirror.insert(pos, v)
        history.append(f"list[{i}].insert")
    else:
        if slot:
            a = rng.randint(0, len(slot))
            b = rng.randint(a, len(slot))
            rep = [rng.randint(-10**6, 10**6) for _ in range(rng.randint(0, 4))]
            slot[a:b] = rep
            mirror[a:b] = list(rep)
            history.append(f"list[{i}].slice")
        else:
            history.append(f"list[{i}].noop")


def _dict_op(rng, st, history):
    if rng.randrange(2) == 0:
        slot, mirror = st.dicts_str[rng.randrange(len(st.dicts_str))]
        idx = "str"
    else:
        slot, mirror = st.dicts_int[rng.randrange(len(st.dicts_int))]
        idx = "int"
    op = rng.randrange(3)
    if op == 0:
        k = _mk_key(rng) if idx == "str" else rng.randint(0, 10**5)
        v = _mk_val(rng)
        slot[k] = v
        mirror[k] = v
        history.append(f"dict[{idx}].set")
    elif op == 1:
        k = _mk_key(rng) if idx == "str" else rng.randint(0, 10**5)
        v = _mk_val(rng)
        slot.setdefault(k, v)
        mirror.setdefault(k, v)
        history.append(f"dict[{idx}].setdefault")
    else:
        if slot:
            if idx == "str":
                k = rng.choice(sorted(slot.keys()))
            else:
                k = rng.choice(list(mirror.keys()))
            del slot[k]
            del mirror[k]
            history.append(f"dict[{idx}].del")
        else:
            history.append(f"dict[{idx}].noop")


def _deque_op(rng, st, history):
    i = rng.randrange(len(st.deques))
    slot, mirror = st.deques[i]
    op = rng.randrange(5)
    if op == 0:
        v = rng.randint(-10**6, 10**6)
        slot.append(v)
        mirror.append(v)
        history.append(f"deque[{i}].append")
    elif op == 1:
        v = rng.randint(-10**6, 10**6)
        slot.appendleft(v)
        mirror.insert(0, v)
        history.append(f"deque[{i}].appendleft")
    elif op == 2 and slot:
        slot.pop()
        mirror.pop()
        history.append(f"deque[{i}].pop")
    elif op == 3 and slot:
        slot.popleft()
        mirror.pop(0)
        history.append(f"deque[{i}].popleft")
    else:
        n = rng.randint(-5, 5)
        slot.rotate(n)
        if mirror:
            # deque.rotate 按长度取模；影子同步时同样取模，避免 |n|>=len 时漂移。
            k = n % len(mirror)
            if k:
                mirror[:] = mirror[-k:] + mirror[:-k]
        history.append(f"deque[{i}].rotate")


def _set_op(rng, st, history):
    i = rng.randrange(len(st.sets))
    slot, mirror = st.sets[i]
    op = rng.randrange(3)
    if op == 0:
        v = rng.randint(0, 10**6)
        if v not in slot:
            slot.add(v)
            bisect.insort(mirror, v)
        history.append(f"set[{i}].add")
    elif op == 1:
        if mirror:
            v = rng.choice(mirror)
            slot.discard(v)
            mirror.remove(v)
            history.append(f"set[{i}].discard")
        else:
            history.append(f"set[{i}].noop")
    else:
        if mirror:
            v = rng.choice(mirror)
            slot.remove(v)
            mirror.remove(v)
            history.append(f"set[{i}].remove")
        else:
            history.append(f"set[{i}].noop")


def _bytearray_op(rng, st, history):
    i = rng.randrange(len(st.bytearrays))
    slot, mirror = st.bytearrays[i]
    op = rng.randrange(4)
    if op == 0:
        b = rng.getrandbits(8)
        slot.append(b)
        mirror.append(b)
        history.append(f"bytearray[{i}].append")
    elif op == 1:
        chunk = bytes(rng.getrandbits(8) for _ in range(rng.randint(1, 8)))
        slot.extend(chunk)
        mirror.extend(chunk)
        history.append(f"bytearray[{i}].extend")
    elif op == 2 and slot:
        a = rng.randint(0, len(slot))
        b = rng.randint(a, len(slot))
        del slot[a:b]
        del mirror[a:b]
        history.append(f"bytearray[{i}].delslice")
    else:
        slot.reverse()
        mirror.reverse()
        history.append(f"bytearray[{i}].reverse")


def _string_churn(rng, h):
    n = rng.randint(2, 200)
    parts = ["".join(rng.choice("abcdefghij") for _ in range(rng.randint(1, 8)))
             for _ in range(n)]
    s = "-".join(parts)
    total = len(s) + s.count("a") + len(s.upper())
    h.update(repr(total).encode("utf-8"))


def _comprehension_churn(rng, h):
    n = rng.randint(0, 512)
    a = sum(i * i for i in range(n))
    d = {i: i + 1 for i in range(n // 2)}
    b = sum(d.values()) if d else 0
    h.update(repr((a, b, n)).encode("utf-8"))


def _cycle_churn(rng, st, h):
    cyc = []
    cyc.append(cyc)
    st.ring.append(cyc)
    if len(st.ring) > 16:
        st.ring.pop(0)
    if rng.randrange(64) == 0:
        gc.collect()
    h.update(repr(len(st.ring)).encode("utf-8"))


def _bigblock_churn(rng, h):
    size = rng.randint(1, 4) << 20
    b = bytearray(size)
    for i in range(0, size, 4097):
        b[i] = i & 0xFF
    checksum = sum(b[::8191])
    h.update(repr((size, checksum)).encode("utf-8"))
    del b


def _iterator_churn(rng, st, h):
    i = rng.randrange(len(st.lists))
    acc = 0
    for x in iter(st.lists[i][0]):
        acc ^= x
    h.update(repr(acc).encode("utf-8"))


def _itertools_churn(rng, st, h):
    i = rng.randrange(len(st.deques))
    n = rng.randint(100, 500)
    acc = 0
    for x in itertools.islice(itertools.cycle(st.deques[i][0]), n):
        acc ^= x
    h.update(repr(acc).encode("utf-8"))


def _apply_op(rng, st, h, history):
    r = rng.randrange(100)
    if r < 15:
        _list_op(rng, st, history)
    elif r < 30:
        _dict_op(rng, st, history)
    elif r < 40:
        _deque_op(rng, st, history)
    elif r < 50:
        _set_op(rng, st, history)
    elif r < 60:
        _bytearray_op(rng, st, history)
    elif r < 68:
        _string_churn(rng, h)
    elif r < 78:
        _comprehension_churn(rng, h)
    elif r < 86:
        _cycle_churn(rng, st, h)
    elif r < 92:
        _bigblock_churn(rng, h)
    elif r < 97:
        _iterator_churn(rng, st, h)
    else:
        _itertools_churn(rng, st, h)


# ---------------------------------------------------------------------------
# 校验（sweep）
# ---------------------------------------------------------------------------

def _sweep(st, h, ops, history):
    def fail(kind, idx, expected, actual, note=""):
        raise SlotViolation(kind, idx, expected, actual, note)

    for i, (slot, mirror) in enumerate(st.lists):
        if type(slot) is not list:
            fail("list", i, "type is list", f"type is {type(slot).__name__}",
                 safe_repr(slot)[:80])
        if slot != mirror:
            fail("list", i, "content matches shadow", "content mismatch")
        if len(slot) != len(mirror):
            fail("list", i, "len matches shadow", f"len {len(slot)} != {len(mirror)}")

    for i, (slot, mirror) in enumerate(st.dicts_str):
        if type(slot) is not dict:
            fail("dict_str", i, "type is dict", f"type is {type(slot).__name__}")
        if slot != mirror:
            fail("dict_str", i, "content matches shadow", "content mismatch")

    for i, (slot, mirror) in enumerate(st.dicts_int):
        if type(slot) is not dict:
            fail("dict_int", i, "type is dict", f"type is {type(slot).__name__}")
        if slot != mirror:
            fail("dict_int", i, "content matches shadow", "content mismatch")

    for i, (slot, mirror) in enumerate(st.deques):
        if type(slot) is not deque:
            fail("deque", i, "type is deque", f"type is {type(slot).__name__}")
        if list(slot) != mirror:
            fail("deque", i, "content matches shadow", "content mismatch")

    for i, (slot, mirror) in enumerate(st.sets):
        if type(slot) is not set:
            fail("set", i, "type is set", f"type is {type(slot).__name__}")
        if slot != set(mirror) or len(slot) != len(mirror):
            fail("set", i, "content matches shadow", "content mismatch")

    for i, (slot, mirror) in enumerate(st.bytearrays):
        if type(slot) is not bytearray:
            fail("bytearray", i, "type is bytearray", f"type is {type(slot).__name__}")
        if bytes(slot) != bytes(mirror):
            fail("bytearray", i, "content matches shadow", "content mismatch")

    for i, (s, shadow, n) in enumerate(st.str_traps):
        if type(s) is not str:
            fail("str_trap", i, "type is str", f"type is {type(s).__name__}")
        if s != shadow or len(s) != n:
            fail("str_trap", i, "content unchanged", "content changed")

    for i, (b, shadow) in enumerate(st.bytes_traps):
        if type(b) is not bytes:
            fail("bytes_trap", i, "type is bytes", f"type is {type(b).__name__}")
        if b != shadow:
            fail("bytes_trap", i, "content unchanged", "content changed")

    for i, (t, shadow) in enumerate(st.tuple_traps):
        if type(t) is not tuple:
            fail("tuple_trap", i, "type is tuple", f"type is {type(t).__name__}")
        if list(t) != shadow:
            fail("tuple_trap", i, "content unchanged", "content changed")

    for i, (a, k) in enumerate(st.int_traps):
        if type(a) is not int:
            fail("int_trap", i, "type is int", f"type is {type(a).__name__}")
        b = 100 + k
        if a is not b:
            fail("int_trap", i, "small-int identity holds",
                 f"identity broken id(a)={id(a)} id(b)={id(b)}")

    for i, (it, expected_type, _src) in enumerate(st.iter_traps):
        if type(it) is not expected_type:
            fail("iter_trap", i, f"type is {expected_type.__name__}",
                 f"type is {type(it).__name__}")

    for i, (gen, expected_type, expected, step) in enumerate(st.gen_traps):
        if type(gen) is not expected_type:
            fail("gen_trap", i, f"type is {expected_type.__name__}",
                 f"type is {type(gen).__name__}")
        v = next(gen)  # 无限生成器，不应 StopIteration
        if type(v) is not int:
            fail("gen_trap", i, "yield type is int", f"yield type is {type(v).__name__}")
        if v != expected:
            fail("gen_trap", i, f"next value {expected}", f"next value {v}")
        st.gen_traps[i][2] = expected + step

    # 顺序无关摘要：repr 排序后跨进程/跨哈希种子仍一致。
    h.update(f"ops={ops}".encode("utf-8"))
    for i, (slot, _mirror) in enumerate(st.lists):
        h.update(repr((len(slot), slot[:8], slot[-8:])).encode("utf-8"))
    for i, (slot, _mirror) in enumerate(st.dicts_str):
        h.update(repr((len(slot),
                       sorted((repr(k), repr(v)) for k, v in slot.items())[:16]))
                 .encode("utf-8"))
    for i, (slot, _mirror) in enumerate(st.dicts_int):
        h.update(repr((len(slot),
                       sorted((repr(k), repr(v)) for k, v in slot.items())[:16]))
                 .encode("utf-8"))
    for i, (slot, _mirror) in enumerate(st.deques):
        h.update(repr((len(slot), list(slot)[:8], list(slot)[-8:])).encode("utf-8"))
    for i, (slot, _mirror) in enumerate(st.sets):
        h.update(repr((len(slot), sorted(repr(x) for x in slot)[:16])).encode("utf-8"))
    for i, (slot, _mirror) in enumerate(st.bytearrays):
        h.update(repr((len(slot), bytes(slot[:8]), bytes(slot[-8:])))
                 .encode("utf-8"))
    for _i, (_gen, _t, expected, _step) in enumerate(st.gen_traps):
        h.update(repr(expected).encode("utf-8"))


# ---------------------------------------------------------------------------
# worker
# ---------------------------------------------------------------------------

def _run_worker_core(wid, seed, seconds, check_every):
    rng = random.Random(seed)
    st = StressState(rng)
    st.ring = []
    h = hashlib.blake2b(digest_size=16)
    history = deque(maxlen=64)
    ops = 0
    violations = []
    sweep_digests = []
    deadline = time.monotonic() + seconds
    try:
        while time.monotonic() < deadline:
            _apply_op(rng, st, h, history)
            ops += 1
            if ops % check_every == 0:
                _sweep(st, h, ops, history)
                sweep_digests.append(h.hexdigest())
    except SlotViolation as v:
        violations.append(v.to_dict(history))
    except BaseException as e:  # noqa: BLE001 - "不可能"异常本身即损坏信号
        violations.append({
            "kind": "exception",
            "type": type(e).__name__,
            "message": safe_repr(e),
            "history_tail": list(history),
        })
    return {
        "worker": wid,
        "ok": len(violations) == 0,
        "digest": h.hexdigest(),
        "ops_done": ops,
        "sweep_digests": sweep_digests,
        "violations": violations,
    }


def run_worker(payload):
    """线程模式入口；自带看门狗开关（线程模式由主进程统一设置）。"""
    wid = payload["worker"]
    seconds = payload["seconds"]
    watchdog = payload.get("watchdog", False)
    if watchdog:
        faulthandler.enable()
        faulthandler.dump_traceback_later(seconds + 20, exit=True)
    try:
        return _run_worker_core(wid, payload["seed"], seconds,
                                payload["check_every"])
    finally:
        if watchdog:
            faulthandler.cancel_dump_traceback_later()


def _run_worker_child(wid, seed, seconds, check_every, out_path):
    """独立子进程入口（--worker-child）：一个 worker 一个 python.exe。

    与项目"每代一次性 worker"相同的进程形态：独立解释器、文件重定向、
    结果 JSON 原子落盘；自带看门狗兜底卡死。
    """
    faulthandler.enable()
    faulthandler.dump_traceback_later(seconds + 20, exit=True)
    try:
        result = _run_worker_core(wid, seed, seconds, check_every)
    finally:
        faulthandler.cancel_dump_traceback_later()
    out = Path(out_path)
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    os.replace(tmp, out)
    print(f"[child worker={wid}] ok={result['ok']} ops={result['ops_done']} "
          f"digest={result['digest']}", flush=True)
    return result


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------

def _build_parser():
    p = argparse.ArgumentParser(
        description="纯标准库 Python 解释器稳定性压测（详见 README.md）")
    p.add_argument("--mode", choices=["threads", "processes"], default="threads")
    p.add_argument("--rounds", type=int, default=2)
    p.add_argument("--seconds", type=int, default=60)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--check-every", type=int, default=250,
                   help="每执行多少操作做一次全量校验")
    p.add_argument("--seed", type=int, default=20260813,
                   help="基准 seed；第 r 轮使用 seed + r*1009")
    p.add_argument("--out-dir", default=None,
                   help="结果目录；默认 <脚本目录>/results/manual")
    p.add_argument("--worker-child", action="store_true",
                   help="内部参数：以单个 child worker 进程运行（不直接使用）")
    p.add_argument("--worker-id", type=int, default=None,
                   help="内部参数：child worker 编号")
    p.add_argument("--out", default=None,
                   help="内部参数：child worker 结果 JSON 路径")
    return p


def main(argv=None):
    faulthandler.enable()
    args = _build_parser().parse_args(argv)
    if args.worker_child:
        result = _run_worker_child(args.worker_id, args.seed, args.seconds,
                                   args.check_every, args.out)
        return 0 if result["ok"] else 3
    out_dir = Path(args.out_dir) if args.out_dir else (
        Path(__file__).resolve().parent / "results" / "manual")
    out_dir = out_dir.resolve()  # 子进程使用绝对路径，避免 cwd 差异
    out_dir.mkdir(parents=True, exist_ok=True)

    meta = {
        "tool_version": TOOL_VERSION,
        "python": sys.version,
        "executable": sys.executable,
        "platform": platform.platform(),
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "params": {
            "mode": args.mode, "rounds": args.rounds, "seconds": args.seconds,
            "workers": args.workers, "check_every": args.check_every,
            "seed": args.seed,
        },
    }
    print(f"[stress] tool={TOOL_VERSION} mode={args.mode} rounds={args.rounds} "
          f"seconds={args.seconds} workers={args.workers} seed={args.seed}",
          flush=True)
    print(f"[stress] python={sys.version} exe={sys.executable}", flush=True)

    rounds_out = []
    all_ok = True
    for r in range(args.rounds):
        seed = args.seed + r * 1009
        payload = {
            "seed": seed, "seconds": args.seconds,
            "check_every": args.check_every, "watchdog": args.mode == "processes",
        }
        print(f"[stress] round {r + 1}/{args.rounds} seed={seed} ...", flush=True)
        t0 = time.monotonic()
        workers = []
        round_note = None
        try:
            if args.mode == "threads":
                faulthandler.dump_traceback_later(args.seconds + 20, exit=True)
                try:
                    with concurrent.futures.ThreadPoolExecutor(
                            max_workers=args.workers) as ex:
                        futs = [ex.submit(run_worker,
                                          {**payload, "worker": w, "watchdog": False})
                                for w in range(args.workers)]
                        for f in concurrent.futures.as_completed(
                                futs, timeout=args.seconds + 40):
                            try:
                                workers.append(f.result())
                            except BaseException as e:  # noqa: BLE001
                                workers.append({
                                    "worker": "?", "ok": False, "digest": "",
                                    "ops_done": 0,
                                    "violations": [{
                                        "kind": "thread-raise",
                                        "type": type(e).__name__,
                                        "message": safe_repr(e),
                                    }],
                                })
                finally:
                    faulthandler.cancel_dump_traceback_later()
            else:
                # 与项目"每代一次性 worker"同形态：每个 worker 一个独立
                # python.exe。stdio 用文件重定向（不用管道，避免受限环境
                # 下捕获输出触发的 EPERM），结果以 JSON 原子落盘。
                script = str(Path(__file__).resolve())
                cwd = str(Path(__file__).resolve().parent)
                spawn_deadline = time.monotonic() + args.seconds + 40
                procs = []
                for w in range(args.workers):
                    res_file = out_dir / f"round-{r:02d}-worker-{w}.json"
                    log_file = out_dir / f"round-{r:02d}-worker-{w}.log"
                    log_f = open(log_file, "wb")
                    try:
                        proc = subprocess.Popen(
                            [sys.executable, script, "--worker-child",
                             "--worker-id", str(w), "--seed", str(seed),
                             "--seconds", str(args.seconds),
                             "--check-every", str(args.check_every),
                             "--out", str(res_file)],
                            stdout=log_f, stderr=subprocess.STDOUT, cwd=cwd)
                    except BaseException as e:  # noqa: BLE001
                        workers.append({
                            "worker": w, "ok": False, "digest": "",
                            "ops_done": 0,
                            "violations": [{
                                "kind": "spawn-error",
                                "type": type(e).__name__,
                                "message": safe_repr(e),
                            }],
                        })
                        procs.append((w, None, res_file))
                    else:
                        procs.append((w, proc, res_file))
                    finally:
                        log_f.close()

                for w, proc, res_file in procs:
                    if proc is None:
                        continue
                    remain = spawn_deadline - time.monotonic()
                    code = None
                    if remain <= 0:
                        proc.kill()
                    try:
                        code = proc.wait(timeout=max(remain, 1.0))
                    except subprocess.TimeoutExpired:
                        try:
                            proc.kill()
                        except BaseException:  # noqa: BLE001
                            pass
                        try:
                            proc.wait(timeout=30)
                        except BaseException:  # noqa: BLE001
                            pass
                    if res_file.is_file():
                        try:
                            rec = json.loads(res_file.read_text(encoding="utf-8"))
                        except BaseException as e:  # noqa: BLE001
                            rec = {
                                "worker": w, "ok": False, "digest": "",
                                "ops_done": 0,
                                "violations": [{
                                    "kind": "result-read-error",
                                    "type": type(e).__name__,
                                    "message": safe_repr(e),
                                }],
                            }
                    else:
                        rec = {
                            "worker": w, "ok": False, "digest": "",
                            "ops_done": 0,
                            "violations": [{
                                "kind": "child-no-result",
                                "exit_code": code,
                                "exit_code_hex":
                                    (f"0x{code & 0xFFFFFFFF:08X}"
                                     if code is not None else None),
                            }],
                        }
                    rec["exit_code"] = code
                    rec["exit_code_hex"] = (
                        f"0x{code & 0xFFFFFFFF:08X}" if code is not None else None)
                    workers.append(rec)
        except concurrent.futures.TimeoutError:
            round_note = "worker timeout (hang or watchdog escaped)"
            all_ok = False
        except BaseException as e:  # noqa: BLE001
            round_note = f"executor failure: {type(e).__name__}: {safe_repr(e)}"
            all_ok = False

        all_ok_workers = len(workers) == args.workers and all(
            w["ok"] for w in workers)
        digests_match = False
        if all_ok_workers and all(w.get("sweep_digests") for w in workers):
            common = min(len(w["sweep_digests"]) for w in workers)
            if common >= 2:
                ref = workers[0]["sweep_digests"][:common]
                digests_match = all(
                    w["sweep_digests"][:common] == ref for w in workers[1:])
        round_ok = round_note is None and digests_match and all_ok_workers
        if not round_ok:
            all_ok = False

        rounds_out.append({
            "index": r,
            "seed": seed,
            "ok": round_ok,
            "note": round_note,
            "digests_match": digests_match,
            "wall_seconds": round(time.monotonic() - t0, 2),
            "workers": workers,
        })
        print(f"[stress] round {r + 1}/{args.rounds} "
              f"ok={round_ok} digests_match={digests_match} "
              f"workers={len(workers)}/{args.workers} "
              f"{round(time.monotonic() - t0, 1)}s", flush=True)
        for w in workers:
            if not w["ok"]:
                print(f"[stress]   worker={w['worker']} ops={w['ops_done']} "
                      f"violations={json.dumps(w['violations'], ensure_ascii=False)}",
                      flush=True)

    summary = {
        **meta,
        "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "rounds": rounds_out,
        "verdict": "pass" if all_ok else "fail",
    }
    summary_path = out_dir / "summary.json"
    tmp = summary_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    os.replace(tmp, summary_path)
    print(f"[stress] verdict={summary['verdict']} summary={summary_path}",
          flush=True)
    return 0 if all_ok else 3


if __name__ == "__main__":
    sys.exit(main())
