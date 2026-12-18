#!/usr/bin/env python3
"""CodeGlow 内容同步脚本（Content Sync V3.0）。

读取 sync/articles.json 清单，把 docs/ 下的 Markdown 文章逐篇 POST 给网站的内容同步接口。
只用 Python 标准库，Python 3.9+ 即可（GitHub Actions 的 Runner 自带）。

用法（GitHub Actions 会注入环境变量；本地联调自己 export）：
    CONTENT_SYNC_URL=http://127.0.0.1:8080/api/internal/content-sync/articles \\
    CONTENT_SYNC_TOKEN=xxx python3 scripts/sync_articles.py

退出码：0 = 清单里全部文章同步成功；1 = 有任意一篇失败（GitHub Actions 会把任务标红）。

失败策略（与教学版"遇到失败就停"略有不同）：
  - 清单/文件本身有问题（路径不对、重复 key 等）→ 一篇都不发，直接失败；
  - 某一篇被接口拒绝（400 / 409 / 500 等）→ 记下失败，继续同步后面的文章，结束时任务标红；
  - 401 / 403 是全局问题（Token 不对、功能没开）→ 立即中止。
每次都是全量扫描，服务端靠内容哈希判断要不要写库，所以重跑没有副作用。
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

MANIFEST = "sync/articles.json"
REQUIRED_FIELDS = ("sourceKey", "sourcePath", "categoryName")
# 与后端 DTO 的校验注解一致：脚本先拦一道，报错比一句 400 直观
SOURCE_KEY_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,127}$")
MARKDOWN_MAX_CHARS = 500_000
HTTP_TIMEOUT_SECONDS = 60
SUCCESS_STATUSES = ("CREATED", "UPDATED", "SKIPPED")
FATAL_HTTP_STATUSES = (401, 403)
# 安全红线：Token 只走 HTTPS。唯一例外是本机联调（开发机上的后端没有证书）
LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1")


class SyncError(Exception):
    """同步失败。message 是一句话原因，直接给人看。"""

    def __init__(self, message, http_status=None):
        super().__init__(message)
        self.http_status = http_status


class NoRedirect(HTTPRedirectHandler):
    """不跟随重定向：Token 只发给配置里的那一台服务器，不能被 302 带到别处。"""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def report_error(message):
    if os.environ.get("GITHUB_ACTIONS") == "true":
        print(f"::error::{message}")  # Actions 运行页里单独标红一条
    print(f"ERROR: {message}", file=sys.stderr)


def fail(message):
    report_error(message)
    sys.exit(1)


def load_config():
    """读环境变量并校验 URL：必须是 https://，本机联调地址例外。"""
    api_url = os.environ.get("CONTENT_SYNC_URL", "").strip()
    token = os.environ.get("CONTENT_SYNC_TOKEN", "").strip()
    if not api_url or not token:
        fail("环境变量 CONTENT_SYNC_URL 或 CONTENT_SYNC_TOKEN 没有配置")

    parts = urlsplit(api_url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        fail(f"CONTENT_SYNC_URL 格式不对：{api_url}")
    if parts.scheme == "http" and parts.hostname not in LOCAL_HOSTS:
        fail("CONTENT_SYNC_URL 必须是 https://（只有本机联调的 127.0.0.1 / localhost 允许 http://）")
    return api_url, token


def load_manifest(root):
    path = root / MANIFEST
    if not path.is_file():
        fail(f"找不到同步清单 {MANIFEST}")
    try:
        articles = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        fail(f"{MANIFEST} 读取失败：{e}")
    if not isinstance(articles, list):
        fail(f"{MANIFEST} 的顶层必须是数组 [ ... ]")
    return articles


def get_commit_sha(root):
    try:
        sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    except (OSError, subprocess.CalledProcessError) as e:
        fail(f"读取 Git 提交版本失败：{e}")
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        fail(f"Git 提交版本格式不对：{sha}")
    return sha


def build_payload(root, article, position, commit_sha, seen_keys):
    """校验清单的一条并读出 Markdown，组装成接口请求体。有问题抛 SyncError。"""
    if not isinstance(article, dict):
        raise SyncError(f"清单第 {position} 项不是对象")
    for field in REQUIRED_FIELDS:
        value = article.get(field)
        if not isinstance(value, str) or not value.strip():
            raise SyncError(f"清单第 {position} 项缺少字段 {field}（旧版的 categoryKey 已改名为 categoryName）")

    source_key = article["sourceKey"].strip()
    source_path = article["sourcePath"].strip()
    category_name = article["categoryName"].strip()

    if not SOURCE_KEY_RE.fullmatch(source_key):
        raise SyncError(
            f"{source_key or '?'}：sourceKey 只能由小写字母、数字、连字符组成，"
            "以字母或数字开头，最长 128 位"
        )
    if source_key in seen_keys:
        raise SyncError(f"{source_key}：清单里出现了重复的 sourceKey")
    seen_keys.add(source_key)

    # resolve() 会顺着符号链接算出真实路径，所以 "../../" 和软链接都逃不出 docs/
    docs_dir = (root / "docs").resolve()
    file_path = (root / source_path).resolve()
    if not file_path.is_relative_to(docs_dir):
        raise SyncError(f"{source_key}：sourcePath 必须在 docs/ 目录内（当前：{source_path}）")
    if file_path.suffix.lower() != ".md":
        raise SyncError(f"{source_key}：sourcePath 必须指向 .md 文件（当前：{source_path}）")
    if not file_path.is_file():
        raise SyncError(f"{source_key}：文件不存在 {source_path}")

    # read_text 默认把 CRLF / CR 换成 \n：不同系统提交的同一篇文章，发给后端的内容才一致
    try:
        markdown = file_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise SyncError(f"{source_key}：文件读取失败 {source_path}（{e}）") from None
    if not markdown.strip():
        raise SyncError(f"{source_key}：文件内容为空 {source_path}")
    if len(markdown) > MARKDOWN_MAX_CHARS:
        raise SyncError(f"{source_key}：正文超过 {MARKDOWN_MAX_CHARS} 字符上限")

    return source_key, {
        "sourceKey": source_key,
        "sourcePath": source_path,
        "sourceCommitSha": commit_sha,
        "categoryName": category_name,
        "markdown": markdown,
    }


def describe_http_error(error):
    """把接口的错误响应压成一句话：优先取 Result 信封里的 message。"""
    raw = error.read().decode("utf-8", errors="replace").strip()
    try:
        message = json.loads(raw).get("message")
        if isinstance(message, str) and message:
            return f"HTTP {error.code}：{message}"
    except json.JSONDecodeError:
        pass
    snippet = " ".join(raw[:200].split())  # Nginx 的错误页是 HTML，压成一行
    return f"HTTP {error.code}：{snippet}" if snippet else f"HTTP {error.code}"


def sync_article(opener, api_url, token, payload):
    """POST 一篇文章，返回 (status, postId)。失败抛 SyncError。"""
    request = Request(
        api_url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with opener.open(request, timeout=HTTP_TIMEOUT_SECONDS) as response:
            body = response.read().decode("utf-8")
    except HTTPError as e:
        raise SyncError(describe_http_error(e), http_status=e.code) from None
    except OSError as e:  # URLError / 连接失败 / 超时都是 OSError 的子类
        raise SyncError(f"网络错误：{getattr(e, 'reason', e)}") from None

    try:
        result = json.loads(body)
    except json.JSONDecodeError:
        raise SyncError(f"接口返回的不是合法 JSON：{body[:200]}") from None
    data = result.get("data") if isinstance(result, dict) else None
    status = data.get("status") if isinstance(data, dict) else None
    if status not in SUCCESS_STATUSES:
        raise SyncError(f"接口返回里没有合法的 data.status：{str(result)[:200]}")
    return status, data.get("postId")


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            # encoding：Windows 的 GBK 控制台打印中文会炸
            # line_buffering：stdout 接了管道（Actions 日志）时默认攒到最后才吐，会让 ERROR 行跑到进度行前面
            stream.reconfigure(encoding="utf-8", line_buffering=True)

    api_url, token = load_config()
    root = Path(__file__).resolve().parent.parent
    articles = load_manifest(root)
    commit_sha = get_commit_sha(root)

    print(f"接口：{api_url}")
    print(f"提交：{commit_sha}")
    print(f"清单文章数：{len(articles)}")
    if not articles:
        print("清单为空，没有需要同步的文章")
        return

    # 第一阶段：先把所有文章读出来校验一遍——清单本身有问题时一篇都不发
    seen_keys = set()
    payloads = []
    for position, article in enumerate(articles, start=1):
        try:
            payloads.append(build_payload(root, article, position, commit_sha, seen_keys))
        except SyncError as e:
            fail(str(e))

    # 第二阶段：逐篇发送。单篇失败不拖累后面的文章，结束时统一判红
    opener = build_opener(NoRedirect())
    counts = dict.fromkeys(SUCCESS_STATUSES, 0)
    failures = []
    for source_key, payload in payloads:
        try:
            status, post_id = sync_article(opener, api_url, token, payload)
        except SyncError as e:
            failures.append(source_key)
            report_error(f"{source_key}：{e}")
            if e.http_status in FATAL_HTTP_STATUSES:
                fail("认证/授权失败，已中止后续文章的同步")
            continue
        counts[status] += 1
        print(f"{source_key}: {status} (postId={post_id})")

    if failures:
        fail(f"同步失败 {len(failures)} 篇：{', '.join(failures)}")
    print(
        "全部同步成功："
        + " / ".join(f"{status} {counts[status]}" for status in SUCCESS_STATUSES)
    )


if __name__ == "__main__":
    main()
