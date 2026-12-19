"""Shadow comparison of the source excerpt retrieval against Mopple's Hoard (the family's central memory).

``knowledge.backend`` is ``local`` (default: nothing here runs), ``shadow`` (the local excerpts are used unchanged and the same question
is asked to Mopple in a background worker, only to compare) or ``mopple`` (rank the current project sources through central recall).
The comparison log holds ids, counts, a query digest and timings only, never source text, titles or the query itself."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import queue
import re
import threading
import time
from pathlib import Path
from typing import Any, Callable, Optional
from urllib.parse import quote, unquote

log = logging.getLogger("cicero.mopple_shadow")

SETTING = "knowledge.backend"
BACKENDS = ("local", "shadow", "mopple")
APP = "cicero"
LOG_NAME = "mopple-shadow.jsonl"
URI_PREFIX = "hoard://cicero/source/"       # how Mopple's importer names a Cicero source: quote(id, safe="")
APP_PREFIX = "hoard://cicero/"
PROJECT_PREFIX = "cicero:"                  # the importer files every source under the project "cicero:<deck_id>"
QUEUE_SIZE = 16
TIMEOUT_S = 5.0
MAX_LINES = 2000
FETCH_MAX = 50                              # most hits asked of Mopple per comparison


def source_uri(source_id: str) -> str:
    return URI_PREFIX + quote(str(source_id), safe="")


def source_id_of(uri: Any) -> Optional[str]:
    if isinstance(uri, str) and uri.startswith(URI_PREFIX) and len(uri) > len(URI_PREFIX):
        return unquote(uri[len(URI_PREFIX):])
    return None


def effective(backend: str) -> str:
    return backend if backend in BACKENDS else "local"


def query_digest(query: str) -> str:
    return hashlib.sha256(str(query).encode("utf-8")).hexdigest()[:16]


def _default_recall(query: str, limit: int, timeout_s: float, project: str) -> dict:
    from .hoard_link import fam_know
    return fam_know.recall(query, scope={"sphere": "personal", "project": project}, kinds=["document"],
                           limit=limit, source_app=APP, timeout_s=timeout_s)


def _hits(envelope: Any) -> list[dict] | None:
    data = envelope.get("result") if isinstance(envelope, dict) else None
    if isinstance(data, dict) and data.get("ok") is False:
        return None
    hits = data.get("hits") if isinstance(data, dict) else data
    return [h for h in hits if isinstance(h, dict)] if isinstance(hits, list) else None


class Shadow:
    def __init__(self, data_dir: Path, recall: Optional[Callable[[str, int, float, str], dict]] = None, *, queue_size: int = QUEUE_SIZE,
                 timeout_s: float = TIMEOUT_S, max_lines: int = MAX_LINES, clock: Callable[[], float] = time.time):
        self.path = Path(data_dir) / LOG_NAME
        self._recall = recall or _default_recall
        self._timeout_s, self._max_lines, self._clock = timeout_s, max_lines, clock
        self._queue: "queue.Queue[Optional[dict]]" = queue.Queue(maxsize=queue_size)
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self._closed = False
        self._lines: Optional[int] = None
        self._stats = {"reads": 0, "fallbacks": 0, "comparisons": 0, "overlap_sum": 0.0, "errors": 0, "dropped": 0, "last_error": "", "reachable": None}

    # ------------------------------------------------------------------ request side (never blocks, never raises)
    def rank(self, query: str, scope_id: str, sources: list[dict]) -> list[dict]:
        """Prioritize known sources from this project, preserving fresh local evidence and citations."""
        if not query.strip() or not sources or not scope_id:
            return sources
        project = PROJECT_PREFIX + str(scope_id)
        try:
            envelope = self._recall(query, FETCH_MAX, self._timeout_s, project)
            hits = _hits(envelope) if envelope.get("ok") else None
        except Exception:
            hits = None
        positions = {}
        allowed = {str(source["id"]) for source in sources}
        for hit in hits or ():
            scope = hit.get("scope", {})
            if not isinstance(scope, dict) or scope.get("project", project) != project:
                continue
            sid = source_id_of(hit.get("uri"))
            if sid in allowed:
                positions.setdefault(sid, len(positions))
        with self._lock:
            self._stats["reachable"] = hits is not None
            self._stats["reads" if positions else "fallbacks"] += 1
        if not positions:
            return sources
        return sorted(sources, key=lambda source: positions.get(str(source["id"]), len(positions)))

    def submit(self, query: str, scope_id: str, local_ids: list[str], local_ms: float) -> bool:
        try:
            job = {"query": str(query), "scope_id": str(scope_id), "local": [str(i) for i in local_ids], "local_ms": round(local_ms, 1),
                   "k": max(1, len(local_ids)), "ts": self._clock()}
        except Exception:  # noqa: BLE001
            return False
        with self._lock:
            if self._closed:
                return False
            try:
                self._queue.put_nowait(job)
            except queue.Full:
                self._stats["dropped"] += 1
                return False
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(target=self._run, name="cicero-mopple-shadow", daemon=True)
                self._thread.start()
        return True

    def close(self, timeout: float = 2.0) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
            thread = self._thread
            if thread is None or not thread.is_alive():
                return
            while True:
                try:
                    self._queue.get_nowait()
                except queue.Empty:
                    break
                self._queue.task_done()
                self._stats["dropped"] += 1
            self._queue.put_nowait(None)
        thread.join(timeout)

    def drain(self, timeout: float = 5.0) -> bool:
        """Wait until the queued comparisons are done (tests)."""
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if self._queue.unfinished_tasks == 0:
                return True
            time.sleep(0.01)
        return False

    # ------------------------------------------------------------------ worker
    def _run(self) -> None:
        while True:
            job = self._queue.get()
            try:
                if job is None:
                    return
                self._compare(job)
            except Exception as exc:  # noqa: BLE001 - the worker must survive anything
                self._fail(type(exc).__name__)
            finally:
                self._queue.task_done()

    def _compare(self, job: dict) -> None:
        local = job["local"]
        k = job["k"]
        started = time.perf_counter()
        error = ""
        mopple: list[str] = []
        unmapped: list[str] = []
        try:
            envelope = self._recall(job["query"], min(FETCH_MAX, k), self._timeout_s, PROJECT_PREFIX + job["scope_id"])
        except Exception as exc:  # noqa: BLE001
            envelope = {"ok": False, "kind": type(exc).__name__}
        mopple_ms = round((time.perf_counter() - started) * 1000, 1)
        if not isinstance(envelope, dict):
            error = "bad_envelope"
        elif not envelope.get("ok"):
            kind = envelope.get("kind")
            error = kind if isinstance(kind, str) and re.fullmatch(r"[a-zA-Z0-9_]{1,60}", kind) else "error"
        elif (hits := _hits(envelope)) is None:
            error = "bad_response"
        else:
            for hit in hits:
                uri = hit.get("uri")
                if not isinstance(uri, str) or not uri.startswith(APP_PREFIX):
                    continue                                    # another app's document
                source_id = source_id_of(uri)
                if source_id is None:
                    unmapped.append(uri[:200])
                elif source_id not in mopple:
                    mopple.append(source_id)
            mopple = mopple[:k]
        overlap = None
        if not error:
            union = max(len(local), len(mopple))
            overlap = 1.0 if union == 0 else round(len(set(local) & set(mopple)) / union, 4)
        row = {"ts": round(job["ts"], 3), "query_sha": query_digest(job["query"]), "query_terms": len(re.findall(r"\w{4,}", job["query"])),
               "deck_id": job["scope_id"], "local_ids": local, "mopple_ids": mopple, "overlap_at_k": overlap, "k": k,
               "missing_in_mopple": [i for i in local if i not in mopple] if not error else [],
               "missing_in_local": [i for i in mopple if i not in local], "unmapped_mopple_uris": unmapped,
               "local_ms": job["local_ms"], "mopple_ms": mopple_ms, "error": error}
        self._append(row)
        with self._lock:
            self._stats["comparisons"] += 1
            self._stats["reachable"] = not error
            if error:
                self._stats["errors"] += 1
                self._stats["last_error"] = error
            else:
                self._stats["overlap_sum"] += overlap or 0.0
                self._stats["last_error"] = ""

    def _fail(self, message: str) -> None:
        with self._lock:
            self._stats["errors"] += 1
            self._stats["last_error"] = message
        log.warning("shadow comparison failed: %s", message)

    def _append(self, row: dict) -> None:
        line = json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n"
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            if self._lines is None:
                self._lines = self._count() if self.path.exists() else 0
            with open(self.path, "a", encoding="utf-8", newline="\n") as handle:
                handle.write(line)
            self._lines += 1
            if self._lines > self._max_lines + 200:
                self._trim()
        except OSError as exc:
            log.warning("shadow comparison log could not be written: %s", type(exc).__name__)

    def _count(self) -> int:
        with open(self.path, "rb") as handle:
            return sum(1 for _ in handle)

    def _trim(self) -> None:
        with open(self.path, "r", encoding="utf-8", newline="\n") as handle:
            keep = handle.readlines()[-self._max_lines:]
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8", newline="\n") as handle:
            handle.writelines(keep)
        os.replace(tmp, self.path)
        self._lines = len(keep)

    # ------------------------------------------------------------------ status
    def summary(self, backend: str) -> dict[str, Any]:
        with self._lock:
            s = dict(self._stats)
        done = s["comparisons"] - s["errors"]
        out = {"backend": backend, "effective": effective(backend), "comparisons": s["comparisons"],
               "mean_overlap": round(s["overlap_sum"] / done, 4) if done > 0 else None, "errors": s["errors"],
               "last_error": s["last_error"], "mopple_reachable": s["reachable"], "dropped": s["dropped"]}
        if backend == "mopple":
            out.update(reads=s["reads"], fallbacks=s["fallbacks"])
        return out
