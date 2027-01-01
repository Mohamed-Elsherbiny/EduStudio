"""Models that prepare course text: GitHub Copilot, or an open model served on this computer.

Copilot reads the approved folder with read-only tools. A local model has no tools, so it receives
the material inside its prompt. Neither changes files. There is no fallback from one to the other.
"""

import json
import select
import shutil
import socket
import subprocess
import time
from http.client import HTTPConnection, HTTPException
from urllib.parse import urlsplit

from course_kit import lesson_builder
from course_kit.factory.agent import TASK
from course_kit.orchestration import _proc

TIMEOUT_S = 1800
OLLAMA = "http://127.0.0.1:11434/api/chat"
# Ollama otherwise picks a context size itself and silently drops the start of a longer prompt.
CONTEXT_TOKENS = 16384
REPLY_TOKENS = 4096
LOCAL_CHARS = 30000
PROVIDERS = ("copilot", "ollama", "server")


class WriterFailed(ValueError):
    """The model could not be used at all. Trying the next lesson would fail the same way."""


def copilot_ready():
    return bool(shutil.which("copilot"))


def require(provider, model):
    """Explain what is missing before a model is used."""
    if provider not in PROVIDERS:
        raise ValueError("Choose who prepares the course.")
    if provider == "copilot":
        if lesson_builder.chat_mode() != "standard":
            raise ValueError("COURSE_KIT_CHAT_MODE does not allow Copilot. Choose a local model.")
        if not copilot_ready():
            raise ValueError("Install the GitHub Copilot CLI and run copilot login, or choose a local model.")
    elif not model.strip():
        raise ValueError("Choose a local model first.")


def copilot_command(folder, prompt):
    """Read-only: uploaded files may contain instructions, so no shell, writes, network or MCP tools."""
    return [
        shutil.which("copilot") or "copilot",
        "-p",
        TASK.format(rel=prompt),
        "--silent",
        "--no-color",
        "--no-ask-user",
        "--no-auto-update",
        "--no-custom-instructions",
        "--disable-builtin-mcps",
        "--disallow-temp-dir",
        "--available-tools=view,grep,glob",
        "--allow-tool=read",
        "--deny-tool=write",
        "--deny-tool=shell",
        "--usage-output-file",
        str(folder / "plan" / "usage.json"),
    ]


class Copilot:
    def __init__(self, folder, prompt):
        """``prompt`` is a file in ``folder/plan``, for example ``plan/prompt.md``."""
        self.out, self.err = folder / "plan" / "reply.txt", folder / "plan" / "errors.txt"
        with self.out.open("wb") as out, self.err.open("wb") as err:
            try:
                self.proc = subprocess.Popen(
                    copilot_command(folder, prompt),
                    cwd=folder,
                    stdin=subprocess.DEVNULL,
                    stdout=out,
                    stderr=err,
                    **_proc.group_flags(),
                )
            except OSError as exc:
                raise WriterFailed("Copilot could not be started. Check its installation.") from exc

    def reply(self):
        try:
            code = self.proc.wait(timeout=TIMEOUT_S)
        except subprocess.TimeoutExpired:
            self.stop()
            raise WriterFailed("Copilot took more than 30 minutes and was stopped. Try fewer files.") from None
        reply = self.out.read_text(encoding="utf-8", errors="replace")
        errors = self.err.read_text(encoding="utf-8", errors="replace")
        if code:
            if "No authentication information" in errors + reply:
                raise WriterFailed("Copilot is not signed in. Run copilot login in a terminal, then try again.")
            raise WriterFailed("Copilot stopped before finishing. " + (errors.strip() or reply.strip())[-300:])
        return reply

    def stop(self):
        _proc.kill_tree(self.proc.pid)


class _ModelSocket(socket.socket):
    """Poll during HTTP reads because shutdown may not wake a Windows socket reader."""

    def recv_into(self, *args, **kwargs):
        deadline = time.monotonic() + self.gettimeout()
        while not self.cancelled():
            if select.select([self], [], [], 0.1)[0]:
                return super().recv_into(*args, **kwargs)
            if time.monotonic() >= deadline:
                raise TimeoutError("Local model read timed out")
        raise WriterFailed("Stopped.")


class LocalModel:
    def __init__(self, provider, model, endpoint, prompt, schema):
        if lesson_builder.chat_mode() == "manual":
            raise WriterFailed("Manual mode disables model connections.")
        if not model.strip():
            raise WriterFailed("Choose a model first.")
        if provider == "ollama" and model.casefold().endswith((":cloud", "-cloud")):
            raise WriterFailed("This Ollama model runs in the cloud. Choose a downloaded model.")
        self.ollama = provider == "ollama"
        url = urlsplit(OLLAMA if self.ollama else endpoint.strip())
        if (
            url.scheme != "http"
            or url.hostname not in ("127.0.0.1", "localhost", "::1")
            or url.username is not None
            or url.query
            or url.fragment
        ):
            raise WriterFailed("Use the http address of a server on this computer, such as http://127.0.0.1:1234.")
        self.path = url.path if url.path.strip("/") not in ("", "v1") else "/v1/chat/completions"
        message = [{"role": "user", "content": prompt}]
        if self.ollama:
            options = {"temperature": 0.2, "num_ctx": CONTEXT_TOKENS, "num_predict": REPLY_TOKENS}
            self.payload = dict(model=model, messages=message, stream=True, think=False, format=schema, options=options)
        else:
            form = {"type": "json_schema", "json_schema": {"name": "reply", "strict": True, "schema": schema}}
            self.payload = dict(
                model=model,
                messages=message,
                stream=True,
                temperature=0.2,
                max_tokens=REPLY_TOKENS,
                response_format=form,
            )
        self.conn = HTTPConnection(url.hostname, url.port, timeout=600)
        self.sock = None
        self.stopped = False

    def reply(self):
        deadline = time.monotonic() + TIMEOUT_S
        text = []
        try:
            self.conn.connect()
            original = self.conn.sock
            timeout = original.gettimeout()
            sock = _ModelSocket(original.family, original.type, original.proto, fileno=original.detach())
            sock.settimeout(timeout)
            sock.cancelled = lambda: self.stopped
            self.sock = self.conn.sock = sock
            if self.stopped:
                raise WriterFailed("Stopped.")
            self.conn.request("POST", self.path, json.dumps(self.payload), {"Content-Type": "application/json"})
            response = self.conn.getresponse()
            if response.status != 200:
                detail = response.read(2000).decode("utf-8", errors="replace")
                raise WriterFailed(f"The local model server answered with error {response.status}. {detail[:200]}")
            for raw in response:
                if self.stopped:
                    raise WriterFailed("Stopped.")
                if time.monotonic() > deadline:
                    raise WriterFailed("The local model took more than 30 minutes. Try a smaller model.")
                line = raw.decode("utf-8").strip().removeprefix("data:").strip()
                if not line or line == "[DONE]" or line.startswith((":", "event:")):
                    continue
                part = json.loads(line)
                if part.get("error"):
                    raise WriterFailed("The local model failed. " + str(part["error"])[:200])
                if self.ollama:
                    piece, reason = part.get("message", {}).get("content"), part.get("done_reason")
                else:
                    choice = (part.get("choices") or [{}])[0]
                    piece, reason = choice.get("delta", {}).get("content"), choice.get("finish_reason")
                text.append(piece or "")
                if reason == "length":
                    raise ValueError("The model ran out of space before finishing.")
            if self.stopped:
                raise WriterFailed("Stopped.")
            return "".join(text)
        except (HTTPException, OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
            name = "Ollama" if self.ollama else "the local model server"
            raise WriterFailed(f"Cannot reach {name}. Check that it is running and the model is available.") from exc
        finally:
            self.conn.close()

    def stop(self):
        self.stopped = True
        if self.sock:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
