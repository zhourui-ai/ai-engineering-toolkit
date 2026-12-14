"""Local WeChat conversation review and summary helper.

The server only listens on localhost. It calls the already configured
wechat-cli, keeps transcripts in the browser process, and sends them to an AI
endpoint only after the user checks the explicit consent box in the UI.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


HOST = "127.0.0.1"
PORT = 8765
WECHAT_CLI = os.environ.get("WECHAT_CLI", "wechat-cli")
MAX_TRANSCRIPT_MESSAGES = 2000


def run_wechat_cli(*args: str) -> str:
    completed = subprocess.run(
        [WECHAT_CLI, *args],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if completed.returncode:
        message = completed.stderr.strip() or completed.stdout.strip() or "wechat-cli failed"
        raise RuntimeError(message)
    return completed.stdout


def build_prompt(chat: str, start: str, end: str, transcript: str) -> str:
    period = "至".join(value for value in (start, end) if value) or "全部已选记录"
    return f"""你是一名销售与客户沟通分析助手。请只根据下面的微信聊天记录输出中文结论，不要补充记录中不存在的事实。

会话：{chat}
时间范围：{period}

请按以下结构输出：
1. 客户背景与核心诉求
2. 已讨论的方案与每个方案的要点
3. 已达成的结论或决策
4. 尚未解决的问题、风险与依赖
5. 双方承诺、负责人和时间点
6. 建议的下一步行动（按优先级）
7. 可直接发给内部同事的 3-5 句摘要

聊天记录开始
{transcript}
聊天记录结束
"""


class App(BaseHTTPRequestHandler):
    def log_message(self, _format: str, *_args: object) -> None:
        # Avoid logging request bodies, which may contain chat content or API keys.
        return

    def send_json(self, body: object, status: HTTPStatus = HTTPStatus.OK) -> None:
        encoded = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(encoded)

    def read_json(self) -> dict[str, object]:
        length = int(self.headers.get("Content-Length", "0"))
        if length > 8_000_000:
            raise ValueError("请求内容过大")
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/":
            index = Path(__file__).with_name("index.html").read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(index)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(index)
            return
        if self.path == "/api/sessions":
            try:
                sessions = json.loads(run_wechat_cli("sessions", "--limit", "100", "--format", "json"))
                self.send_json({"sessions": sessions})
            except (RuntimeError, json.JSONDecodeError) as error:
                self.send_json({"error": str(error)}, HTTPStatus.BAD_GATEWAY)
            return
        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:  # noqa: N802
        try:
            body = self.read_json()
            if self.path == "/api/history":
                chat = str(body.get("chat", "")).strip()
                if not chat:
                    raise ValueError("请选择会话")
                limit = min(max(int(body.get("limit", 500)), 1), MAX_TRANSCRIPT_MESSAGES)
                args = ["history", chat, "--limit", str(limit), "--format", "text"]
                for key, flag in (("start", "--start-time"), ("end", "--end-time")):
                    value = str(body.get(key, "")).strip()
                    if value:
                        args.extend((flag, value))
                self.send_json({"chat": chat, "transcript": run_wechat_cli(*args)})
                return

            if self.path == "/api/prompt":
                chat = str(body.get("chat", "")).strip()
                transcript = str(body.get("transcript", "")).strip()
                if not chat or not transcript:
                    raise ValueError("请先读取聊天记录")
                self.send_json({"prompt": build_prompt(chat, str(body.get("start", "")), str(body.get("end", "")), transcript)})
                return

            if self.path == "/api/summarize":
                if body.get("consent") is not True:
                    raise ValueError("请先确认允许将所选聊天内容发送到 AI 服务")
                endpoint = str(body.get("endpoint", "")).strip().rstrip("/")
                api_key = str(body.get("api_key", "")).strip()
                prompt = str(body.get("prompt", "")).strip()
                model = str(body.get("model", "")).strip()
                if not endpoint or not api_key or not model or not prompt:
                    raise ValueError("请填写 API 地址、密钥、模型，并先生成提示词")
                payload = json.dumps({
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.2,
                }).encode("utf-8")
                request = urllib.request.Request(
                    endpoint + "/v1/chat/completions",
                    data=payload,
                    method="POST",
                    headers={"Authorization": "Bearer " + api_key, "Content-Type": "application/json"},
                )
                try:
                    with urllib.request.urlopen(request, timeout=90) as response:
                        data = json.loads(response.read().decode("utf-8"))
                    summary = data["choices"][0]["message"]["content"]
                except (urllib.error.URLError, urllib.error.HTTPError, KeyError, IndexError, json.JSONDecodeError) as error:
                    raise RuntimeError("AI 服务请求失败：%s" % error) from error
                self.send_json({"summary": summary})
                return

            self.send_error(HTTPStatus.NOT_FOUND)
        except (ValueError, RuntimeError) as error:
            self.send_json({"error": str(error)}, HTTPStatus.BAD_REQUEST)


if __name__ == "__main__":
    print("Open http://%s:%d" % (HOST, PORT))
    ThreadingHTTPServer((HOST, PORT), App).serve_forever()
