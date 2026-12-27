import json
import threading
from http.client import HTTPConnection
from io import BytesIO
from zipfile import ZipFile

import pytest

from course_kit.studio import web


@pytest.fixture
def lesson():
    return dict(
        voice="Heart",
        draft=dict(
            title="Travel",
            goal="Calculate distance",
            question="How far?",
            answer="12 m",
            alternative="8 m",
            feedback="Multiply speed by time.",
            cues=[dict(text="Travel at two metres per second for six seconds.", pause=0.5)],
        ),
    )


def test_editor_server(tmp_path, lesson):
    with web.ThreadingHTTPServer(("127.0.0.1", 0), web.Handler) as server:
        ws = server.workspace = web.Workspace([], False, tmp_path)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        host = f"127.0.0.1:{server.server_port}"

        def request(path, headers=None):
            connection = HTTPConnection(host, timeout=15)
            try:
                if headers is None:
                    connection.request("GET", path)
                else:
                    connection.request("POST", path, json.dumps(lesson), headers)
                response = connection.getresponse()
                return response.status, response.read()
            finally:
                connection.close()

        try:
            assert ws.token.encode() in request("/")[1]
            assert request("/creator.js")[0] == 200
            assert request("/../launch.py")[0] == 404
            headers = {"Origin": "http://" + host, "X-Studio": ws.token}
            assert request("/generate", headers)[0] == 403
            ws.info["edit"] = True
            assert request("/generate", {})[0] == 403
            assert request("/generate", {**headers, "Origin": "https://example.org"})[0] == 403
            assert request("/generate", {**headers, "Host": "example.org"})[0] == 403
            assert not list(tmp_path.iterdir())
            result = json.loads(request("/generate", headers)[1])
            assert list(result["files"]) == ["site.zip"]
            with ZipFile(BytesIO(request(result["files"]["site.zip"])[1])) as site:
                assert b"Travel" in site.read("index.html")
        finally:
            server.shutdown()
            thread.join()


def test_preview_required_after_script_change(tmp_path, lesson, monkeypatch):
    ws = web.Workspace([], True, tmp_path)
    lesson["video"] = True
    monkeypatch.setattr(web.quick_course, "preview", lambda *a, **kw: b"sample")
    assert ws.action("/preview", lesson)["audio"]
    lesson["draft"]["cues"][0]["text"] = "Changed"
    with pytest.raises(ValueError, match="Preview"):
        ws.action("/generate", lesson)
    assert not list(tmp_path.iterdir())
