#!/usr/bin/env python3
"""Jalankan: python3 selftest.py

Menyalakan dua upstream palsu (Anthropic asli, dan Kimi di balik label Claude),
lalu memastikan penilaian tidak salah arah.
"""

import json
import threading
import base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

import app

RED_PNG = base64.b64encode(app.red_png()).decode()


def make(genuine):
    seen = {}

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def send(self, status, obj, extra=None):
            raw = json.dumps(obj).encode()
            self.send_response(status)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(raw)))
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            ids = ["claude-opus-4-5", "gpt-4o", "deepseek-chat"] if not genuine else ["claude-opus-4-5"]
            self.send(200, {"object": "list", "data": [{"id": i, "object": "model"} for i in ids]})

        def do_POST(self):
            n = int(self.headers.get("content-length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}")
            msgs = body.get("messages") or []
            if not msgs:
                if genuine:
                    return self.send(400, {"type": "error", "error": {"type": "invalid_request_error", "message": "messages"}})
                return self.send(400, {"error": {"message": "messages", "type": "invalid_request_error", "code": "x", "param": "messages"}})

            if not genuine:
                return self.send(200, {
                    "id": "chatcmpl-1", "object": "chat.completion", "model": "kimi-k2-0905",
                    "choices": [{"index": 0, "message": {"role": "assistant", "content": "ok"}, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14},
                }, {"openai-request-id": "req"})

            last = msgs[-1].get("content")
            text = last if isinstance(last, str) else " ".join(
                p.get("text", "") for p in last if isinstance(p, dict)
            )
            out = "Merah" if ("warna dominan" in text.lower() or "dominant colour" in text) else "ok"
            content = []
            stop = "end_turn"
            if body.get("thinking"):
                content.append({"type": "thinking", "thinking": "x", "signature": "A" * 100})
            if body.get("tools"):
                content.append({"type": "tool_use", "id": "toolu_1", "name": "get_weather",
                                "input": {"city": "Jakarta"}})
                stop = "tool_use"
            content.append({"type": "text", "text": out})
            key = json.dumps(body.get("system"), sort_keys=True)
            hits = seen.get(key, 0)
            seen[key] = hits + 1
            usage = {"input_tokens": 10, "output_tokens": 4}
            if "cache_control" in json.dumps(body.get("system")):
                if hits:
                    usage["cache_read_input_tokens"] = 3500
                else:
                    usage["cache_creation_input_tokens"] = 3500
            self.send(200, {"id": "msg_1", "type": "message", "role": "assistant",
                            "model": "claude-opus-4-5-20251101", "content": content,
                            "stop_reason": "end_turn", "usage": usage},
                      {"anthropic-ratelimit-requests-remaining": "9", "request-id": "req_1"})

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, "http://127.0.0.1:%d" % srv.server_address[1]


def matcher():
    """Cek logika sidik tokenizer tanpa jaringan."""
    assert app.FINGERPRINTS and app.TOKEN_SAMPLES
    for fam in app.FINGERPRINTS:
        ref = app._ref_vector(fam)
        if ref is None:
            continue
        obs = [0 if i == 0 else ref[i] for i in range(len(ref))]
        found = app.match_fingerprint(obs)
        if found["verdict"] == "ambiguous":
            assert fam["id"] in [found["top"]["id"], *found["ties"]], (fam["id"], found)
        else:
            assert found["verdict"] == "exact" and found["top"]["id"] == fam["id"], (fam["id"], found)

    # Llama yang mengaku GPT harus gagal cocok di tingkat klaim.
    llama = app._ref_vector(next(f for f in app.FINGERPRINTS if f["id"] == "meta/llama3"))
    found = app.match_fingerprint([0 if i == 0 else llama[i] for i in range(len(llama))])
    gpt = app.claimed_tokenizer_families("gpt-4o")[0]
    assert found["top"]["id"] not in gpt
    assert app.claimed_tokenizer_families("gemma-3-27b")[0] == ["google/gemma3", "google/gemma2"]
    assert app.claimed_tokenizer_families("gemini-2.5-pro")[0] is None
    try:
        app._parse_fingerprints(app.FINGERPRINTS_FILE.read_bytes() + b'\n')
    except ValueError:
        pass
    else:
        raise AssertionError("checksum sidik berubah tetapi data diterima")

    # reasoning_content bukan jawaban; hanya dipakai kalau content kosong.
    data = {"choices": [{"message": {"content": "jawaban", "reasoning_content": "pikiran"}}]}
    assert app.text_of(data, "openai") == "jawaban"
    data = {"choices": [{"message": {"content": "", "reasoning_content": "pikiran"}}]}
    assert app.text_of(data, "openai") == "pikiran"


def main():
    matcher()
    # Selftest tidak boleh bergantung pada baseline hasil ukur pengguna.
    app.BASELINE_FILE = app.HERE / ".selftest-no-baseline.json"
    good_srv, good = make(True)
    bad_srv, bad = make(False)
    try:
        ok = app.run_check({"base_url": good, "api_key": "k", "model": "claude-opus-4-5", "protocol": "anthropic"})
        assert ok["verdict"] == "NO CONTRADICTION", ok["verdict"]
        assert all(p["status"] != "fail" for p in ok["probes"]), [p for p in ok["probes"] if p["status"] == "fail"]
        assert ok["provider"] == "Anthropic" and ok["logo"] == "claude.svg"

        fraud = app.run_check({"base_url": bad, "api_key": "k", "model": "claude-opus-4-5", "protocol": "auto"})
        assert fraud["verdict"] == "LIKELY MISMATCH", fraud["verdict"]
        assert fraud["protocol"] == "anthropic", fraud["protocol"]

        listed = app.list_models({"base_url": bad, "api_key": "k", "protocol": "auto"})
        assert listed["count"] == 3, listed["count"]
        assert [m["provider"] for m in listed["models"]] == ["Anthropic", "DeepSeek", "OpenAI"], listed["models"]

        with ThreadingHTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler) as idle:
            closed = "http://127.0.0.1:%d" % idle.server_port
        with patch("app.time.sleep"):
            dead = app.run_check({"base_url": closed, "api_key": "k", "model": "claude-opus-4-5", "protocol": "auto"})
        assert dead["verdict"] == "INCONCLUSIVE", dead["verdict"]
        assert dead["protocol"] == "anthropic", dead["protocol"]

        for bad_input in ({"base_url": "ftp://x", "api_key": "k", "model": "m"},
                          {"base_url": "https://user:pass@provider.example", "api_key": "k", "model": "m"},
                          {"base_url": "https://provider.example?key=hidden", "api_key": "k", "model": "m"},
                          {"base_url": "http://x", "api_key": "", "model": "m"},
                          {"base_url": "http://x", "api_key": "k", "model": ""}):
            try:
                app.run_check(bad_input)
            except ValueError:
                pass
            else:
                raise AssertionError("input ditolak harus raise ValueError: %r" % bad_input)
    finally:
        good_srv.shutdown()
        bad_srv.shutdown()

    print("selftest: 6 pemeriksaan lolos")


if __name__ == "__main__":
    main()