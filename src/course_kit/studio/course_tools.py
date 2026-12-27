"""Manage the local course tools for one editing session."""

import secrets
import socket
import subprocess
import time
from http.client import HTTPConnection, HTTPException

from course_kit.studio.launch import APP, studio_command, studio_environment


class CourseTools:
    def __init__(self, courses):
        self.courses = list(courses)
        self.process = None
        self.prefix = secrets.token_hex(16)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        self.origin = f"http://127.0.0.1:{self.port}"

    def open(self):
        if self.process is None or self.process.poll() is not None:
            command = studio_command(self.port, True)
            command[command.index("--server.address") + 1] = "127.0.0.1"
            command.extend(["--server.baseUrlPath", self.prefix])
            self.process = subprocess.Popen(command, cwd=APP.parent, env=studio_environment(self.courses, True))
        for _ in range(120):
            if self.process.poll() is not None:
                break
            connection = HTTPConnection("127.0.0.1", self.port, timeout=1)
            try:
                connection.request("GET", f"/{self.prefix}/_stcore/health")
                if connection.getresponse().status == 200 and self.process.poll() is None:
                    return {"url": f"{self.origin}/{self.prefix}/?embed=true"}
            except (OSError, HTTPException):
                pass
            finally:
                connection.close()
            time.sleep(0.1)
        self.close()
        raise RuntimeError("Course tools could not start. Check the launcher window and retry.")

    def close(self):
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
