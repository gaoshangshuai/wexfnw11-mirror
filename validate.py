#!/usr/bin/env python3
"""Validate registered CatPaw JS endpoints and sync the first alive one locally.

Safety boundary: this script only downloads and hashes untrusted JavaScript.
It never executes it. Optional syntax checking is available only inside
GitHub Actions (node --check parses without running the bundle).
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import http.client
import json
import os
import re
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCES_PATH = ROOT / "sources.json"
STATUS_PATH = ROOT / "status.json"
README_PATH = ROOT / "README.md"
INDEX_PATH = ROOT / "index.js"
INDEX_MD5_PATH = ROOT / "index.js.md5"
MAX_JS_BYTES = 64 * 1024 * 1024
MAX_MD5_BYTES = 64 * 1024
USER_AGENT = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)
JS_MARKERS = [
    "function", "Object.defineProperty", "Object.create", "globalThis",
    "websiteBundle", "module.exports", "exports.", "require(",
    "'use strict'", '"use strict"', "const ", "let ", "var ", "=>",
]
HEX_MD5_RE = re.compile(r"\b[0-9a-fA-F]{32}\b")


def now_cst() -> datetime:
    return datetime.now(timezone(timedelta(hours=8)))


def normalize_url(url: str) -> str:
    parts = urllib.parse.urlsplit(url)
    host = parts.hostname or ""
    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError:
        pass
    netloc = host
    if parts.port:
        netloc += f":{parts.port}"
    if parts.username:
        auth = urllib.parse.quote(parts.username, safe="")
        if parts.password:
            auth += ":" + urllib.parse.quote(parts.password, safe="")
        netloc = f"{auth}@{netloc}"
    return urllib.parse.urlunsplit(
        (parts.scheme, netloc,
         urllib.parse.quote(parts.path, safe="/%:@!$&'()*+,;=-._~"),
         parts.query, parts.fragment)
    )


def fetch_once(url: str, max_bytes: int, keep_body: bool = False) -> dict:
    request = urllib.request.Request(
        normalize_url(url),
        headers={"User-Agent": USER_AGENT, "Accept": "*/*", "Accept-Encoding": "identity"},
    )
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    digest = hashlib.md5()
    size = 0
    sample = bytearray()
    body = bytearray() if keep_body else None
    started = time.monotonic()
    with urllib.request.urlopen(request, timeout=35, context=context) as response:
        status = int(response.status)
        final_url = response.geturl()
        content_type = response.headers.get_content_type()
        while True:
            chunk = response.read(256 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > max_bytes:
                raise ValueError(f"response exceeds {max_bytes} bytes")
            digest.update(chunk)
            if len(sample) < 256 * 1024:
                sample.extend(chunk[: 256 * 1024 - len(sample)])
            if body is not None:
                body.extend(chunk)
    return {
        "http_status": status,
        "final_url": final_url,
        "content_type": content_type,
        "size": size,
        "md5": digest.hexdigest(),
        "sample": bytes(sample),
        "body": bytes(body) if body is not None else None,
        "elapsed_ms": round((time.monotonic() - started) * 1000),
    }


def fetch_with_retry(url: str, max_bytes: int, keep_body: bool = False) -> dict:
    errors = []
    for attempt in range(2):
        try:
            result = fetch_once(url, max_bytes, keep_body=keep_body)
            result["attempts"] = attempt + 1
            result["errors"] = errors
            return result
        except urllib.error.HTTPError as exc:
            errors.append(f"HTTP {exc.code}")
            if attempt == 0:
                time.sleep(2)
                continue
            return {"http_status": int(exc.code), "final_url": exc.geturl(),
                    "content_type": None, "size": 0, "md5": None,
                    "sample": b"", "body": None, "elapsed_ms": None,
                    "attempts": 2, "errors": errors}
        except (urllib.error.URLError, TimeoutError, ConnectionError,
                http.client.HTTPException, ssl.SSLError, ValueError, OSError) as exc:
            errors.append(f"{type(exc).__name__}: {exc}")
            if attempt == 0:
                time.sleep(2)
                continue
            return {"http_status": None, "final_url": None, "content_type": None,
                    "size": 0, "md5": None, "sample": b"", "body": None,
                    "elapsed_ms": None, "attempts": 2, "errors": errors}
    raise AssertionError("unreachable")


def classify_js(fetch: dict) -> tuple[bool, str]:
    sample = fetch.get("sample") or b""
    if int(fetch.get("size") or 0) < 1024:
        return False, "JS 包体积过小"
    head = sample[:4096].lstrip().lower()
    if head.startswith((b"<!doctype html", b"<html", b"<?xml")):
        return False, "返回 HTML/XML，不是 JS"
    if sample.startswith((b"PK\x03\x04", b"\x89PNG", b"\xff\xd8\xff", b"GIF8")):
        return False, "返回压缩包或图片，不是 JS"
    text = sample.decode("utf-8", "ignore")
    stripped = text.lstrip()
    if stripped.startswith("{") or stripped.startswith("["):
        try:
            json.loads(text)
            return False, "返回 JSON 配置，不是 JS 包"
        except Exception:
            pass
    markers = [m for m in JS_MARKERS if m in text]
    if len(markers) < 2:
        return False, "缺少足够 JS 特征"
    return True, "JS 特征校验通过"


def syntax_check(body: bytes | None) -> dict:
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return {"status": "not_run", "detail": "未实跑；本机不执行不可信 JS"}
    if not body:
        return {"status": "not_run", "detail": "无 JS 内容可做语法检查"}
    with tempfile.NamedTemporaryFile(suffix=".js", delete=False) as handle:
        handle.write(body)
        path = handle.name
    try:
        proc = subprocess.run(
            ["node", "--check", path],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, timeout=30, env={"PATH": os.environ.get("PATH", "")}, check=False,
        )
        if proc.returncode == 0:
            return {"status": "syntax_ok", "detail": "Actions 内 node --check 通过（未实跑）"}
        detail = (proc.stderr or proc.stdout).strip().splitlines()
        return {"status": "syntax_error",
                "detail": detail[-1][:300] if detail else "node --check 失败（未实跑）"}
    except Exception as exc:
        return {"status": "not_run", "detail": f"语法检查未完成：{type(exc).__name__}: {exc}"}
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def validate_endpoint(endpoint: dict, keep_body: bool) -> dict:
    md5_fetch = fetch_with_retry(endpoint["fill_url"], MAX_MD5_BYTES)
    js_fetch = fetch_with_retry(endpoint["js_url"], MAX_JS_BYTES, keep_body=keep_body)
    declared = None
    if md5_fetch.get("sample"):
        match = HEX_MD5_RE.search(md5_fetch["sample"].decode("utf-8", "ignore"))
        if match:
            declared = match.group(0).lower()
    js_ok, reason = classify_js(js_fetch)
    http_status = js_fetch.get("http_status")
    if not (http_status and 200 <= http_status < 300) and js_fetch.get("errors"):
        reason = "；".join(js_fetch["errors"])[:200]
    if js_ok and http_status and 200 <= http_status < 300:
        status, status_label, failure_kind = "alive", "地址活 · JS有效（未实跑）", None
    elif http_status in (404, 410):
        status, status_label, failure_kind = "dead", "失效（地址不存在）", "http_not_found"
    elif http_status and 200 <= http_status < 300:
        status, status_label, failure_kind = "invalid", "失效（内容不对）", "invalid_content"
    else:
        status, status_label, failure_kind = "unconfirmed", "未确认（连不上或被拦截）", "unreachable"
    return {
        "label": endpoint["label"],
        "fill_url": endpoint["fill_url"],
        "js_url": endpoint["js_url"],
        "status": status,
        "status_label": status_label,
        "failure_kind": failure_kind,
        "http_status": http_status,
        "size": js_fetch.get("size"),
        "md5": js_fetch.get("md5"),
        "declared_md5": declared,
        "md5_match": bool(declared and js_fetch.get("md5") and declared == js_fetch["md5"]),
        "attempts": js_fetch.get("attempts"),
        "errors": js_fetch.get("errors") or [],
        "validation_detail": reason,
        "runtime": syntax_check(js_fetch.get("body")) if keep_body else {
            "status": "not_run", "detail": "未实跑；本机不执行不可信 JS"},
        "body": js_fetch.get("body") if status == "alive" else None,
    }


def atomic_write(path: Path, content: str | bytes) -> None:
    temp = path.with_suffix(path.suffix + ".tmp")
    if isinstance(content, bytes):
        temp.write_bytes(content)
    else:
        temp.write_text(content, encoding="utf-8")
    temp.replace(path)


def human_size(size: int | None) -> str:
    if not size:
        return "-"
    if size >= 1024 * 1024:
        return f"{size / 1024 / 1024:.2f} MB"
    return f"{size / 1024:.1f} KB"


def render_readme(data: dict, active: dict | None) -> str:
    lines = [
        "# 猫爪 JS 源自维护镜像",
        "",
        "本仓库托管一份自包含的猫爪 JS 整包（`index.js` + `index.js.md5`），并自动验证多个备用端点状态。",
        "把下面订阅地址填入 MiraPlay / 魔力云播 / 猫爪即可；主包失效时可以从下表的可用端点手动替换。",
        "",
        "订阅地址（填这个）：",
        "",
        "```text",
        "https://raw.githubusercontent.com/<你的用户名>/wexfnw11-mirror/main/index.js.md5",
        "```",
        "",
        f"- 最近验证：{data['generated_at']}（北京时间）",
        (f"- 最近验证到的可用端点：`{active['label']}` · {active['fill_url']}（仅作备用参考，不自动替换主包）"
         if active else "- 最近验证到的可用端点：无"),
        "- 验证层级：①地址可达（失败间隔重试一次）②内容是真 JS 并计算 MD5 ③仅在 Actions 内 `node --check` 解析，不实跑不可信 JS。",
        "",
        "## 端点状态",
        "",
        "| 状态 | 端点 | JS 大小 | 实算 MD5 | 声明 MD5 一致 | 说明 |",
        "|---|---|---:|---|---|---|",
    ]
    for ep in data["endpoints"]:
        note = ep["validation_detail"]
        if ep["status"] == "alive" and not ep["md5_match"]:
            note += "；声明 MD5 与实际包不一致，已按实际包写入"
        lines.append("| {status} | {label} | {size} | `{md5}` | {match} | {note} |".format(
            status=ep["status_label"], label=ep["label"], size=human_size(ep.get("size")),
            md5=ep.get("md5") or "-", match="是" if ep["md5_match"] else "否",
            note=note.replace("|", "\\|")))
    lines += [
        "",
        "## 自维护方式",
        "",
        "- 当前为自包含模式（`self_hosted: true`）：Actions 每 12 小时只验证端点并刷新本页，不会覆盖你维护的 `index.js`。",
        "- 在 `sources.json` 里增删端点、或把 `self_hosted` 改为 `false` 并设 `AUTO_SYNC=true` 可启用自动同步。",
        "- 手动改 `index.js` 后，运行 `powershell -ExecutionPolicy Bypass -File .\\scripts\\rehash.ps1` 重算 `index.js.md5` 再提交。",
        "- 验证报告见 `status.json`。只添加你信任的源。",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()

    registry = json.loads(SOURCES_PATH.read_text(encoding="utf-8"))
    keep_body = os.environ.get("GITHUB_ACTIONS") == "true"
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as executor:
        results = list(executor.map(lambda ep: validate_endpoint(ep, keep_body), registry["endpoints"]))

    alive = [ep for ep in results if ep["status"] == "alive"]
    active = alive[0] if alive else None
    old_hash = INDEX_MD5_PATH.read_text(encoding="utf-8").strip().lower() if INDEX_MD5_PATH.exists() else None
    synced = False
    # 自包含模式：根目录 index.js 由自己维护，Actions 只做端点状态报告，不覆盖本地包
    auto_sync = os.environ.get("AUTO_SYNC") == "true" and not registry.get("self_hosted", False)
    if auto_sync and active and active["md5"] and active["md5"] != old_hash:
        atomic_write(INDEX_PATH, active.pop("body") or b"")
        atomic_write(INDEX_MD5_PATH, active["md5"] + "\n")
        synced = True
    for ep in results:
        ep.pop("body", None)

    data = {
        "generated_at": now_cst().strftime("%Y-%m-%d %H:%M:%S"),
        "timezone": "Asia/Shanghai",
        "validation": {"level": "address_and_js_content", "runtime_executed": False,
                       "detail": "地址可达 + JS 内容/MD5 校验；未实跑不可信 JS。"},
        "active_endpoint": active["label"] if active else None,
        "self_hosted": bool(registry.get("self_hosted", False)),
        "synced": synced,
        "endpoints": results,
    }
    atomic_write(STATUS_PATH, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    atomic_write(README_PATH, render_readme(data, active))
    print(json.dumps({"generated_at": data["generated_at"],
                      "active_endpoint": data["active_endpoint"], "synced": synced}, ensure_ascii=False))
    for ep in results:
        print(f"{ep['status_label']}\t{ep['label']}\t{human_size(ep.get('size'))}\t{ep.get('md5') or '-'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
