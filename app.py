#!/usr/bin/env python3
"""Fathom: cek apakah endpoint LLM benar-benar melayani model yang diklaim.

Stdlib saja. Jalankan: python3 app.py  lalu buka http://127.0.0.1:8765
CLI: python3 app.py --check --base-url URL --key KEY --model NAME
"""

import base64
import hashlib
import json
import os
import re
import struct
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).parent
PORT = 8765

# regex pada id model -> (nama provider, file logo di logos/)
PROVIDERS = [
    (r"claude|anthropic", "Anthropic", "claude.svg"),
    (r"^gpt|chatgpt|^o[1-9](?![0-9])|davinci|text-embedding|whisper|dall-e", "OpenAI", "openai.svg"),
    (r"deepseek", "DeepSeek", "deepseek.svg"),
    (r"qwen|tongyi|qwq", "Alibaba Qwen", "qwen.svg"),
    (r"kimi|moonshot", "Moonshot", "kimi.svg"),
    (r"glm|zhipu|chatglm", "Zhipu", "zhipuai.svg"),
    (r"gemini|palm|bard|google", "Google", "gemini.svg"),
    (r"minimax|abab", "MiniMax", "minimax.svg"),
    (r"mimo|xiaomi", "Xiaomi", "xiaomi.svg"),
    (r"muse", "Muse (Meta)", "meta.svg"),
    (r"llama|meta-", "Meta", "meta.svg"),
    (r"mistral|mixtral|codestral|magistral", "Mistral", "mistralai.svg"),
    (r"(^|/)(grok|x-ai|xai)", "xAI", "xai.svg"),
    (r"ernie|wenxin|baidu", "Baidu", "baidu.svg"),
    (r"doubao|bytedance|seed-", "ByteDance", "bytedance.svg"),
    (r"hunyuan|tencent", "Tencent", "tencent-tokenhub.svg"),
    (r"sensenova", "SenseNova", "sensenova.svg"),
    (r"sensetime|sensechat", "SenseTime", "sensenova.svg"),
    (r"longcat", "LongCat", "longcat.svg"),
    (r"z-ai|z\.ai", "Z.ai", "zhipuai.svg"),
    (r"phi-[0-9]|^phi$", "Microsoft", None),
    (r"nemotron|nvidia", "NVIDIA", "nvidia.svg"),
    (r"sonar|perplexity", "Perplexity", "perplexity.svg"),
    (r"command-r|command-a|cohere", "Cohere", "cohere.svg"),
    (r"nova-|titan|amazon|bedrock", "Amazon", "amazon-bedrock.svg"),
    (r"ollama", "Ollama", "ollama.svg"),
    (r"openrouter", "OpenRouter", "openrouter.svg"),
    (r"huggingface|^hf-", "Hugging Face", "huggingface.svg"),
    (r"cerebras", "Cerebras", "cerebras.svg"),
    (r"groq", "Groq", "groq.svg"),
    (r"together", "Together AI", "togetherai.svg"),
    (r"fireworks", "Fireworks", "fireworks-ai.svg"),
    (r"deepinfra", "DeepInfra", "deepinfra.svg"),
    (r"novita", "Novita", "novita-ai.svg"),
    (r"arcee", "Arcee", "arcee.svg"),
    (r"upstage|solar-", "Upstage", None),
    (r"ai21|jamba", "AI21", None),
    (r"snowflake|arctic", "Snowflake", "snowflake-cortex.svg"),
    (r"granite|^ibm", "IBM", None),
    (r"dbrx|databricks", "Databricks", "databricks.svg"),
    (r"reka", "Reka", None),
    (r"nous|hermes", "Nous Research", None),
    (r"step-[0-9]|stepfun", "StepFun", "stepfun.svg"),
    (r"^yi-|01-ai", "01.AI", None),
    (r"baichuan|internlm", "Lainnya", None),
]

FAMILIES = {
    "claude": "anthropic",
    "anthropic": "anthropic",
    "gpt": "openai",
    "chatgpt": "openai",
    "o1": "openai",
    "o3": "openai",
    "o4": "openai",
    "deepseek": "deepseek",
    "glm": "zhipu",
    "zhipu": "zhipu",
    "qwen": "qwen",
    "kimi": "moonshot",
    "moonshot": "moonshot",
    "gemini": "google",
    "palm": "google",
    "llama": "meta",
    "mistral": "mistral",
    "grok": "xai",
    "minimax": "minimax",
    "abab": "minimax",
    "mimo": "xiaomi",
    "ernie": "baidu",
    "doubao": "bytedance",
    "hunyuan": "tencent",
    "cohere": "cohere",
    "command-r": "cohere",
    "jamba": "ai21",
}


BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


_CTX = threading.local()


def emit(kind, data):
    """Kirim satu kejadian ke job yang sedang berjalan di thread ini."""
    sink = getattr(_CTX, "sink", None)
    if sink:
        try:
            sink(kind, data)
        except Exception:
            pass


class NoEndpointRedirect(urllib.request.HTTPRedirectHandler):
    # Endpoint tujuan dipilih pengguna. Jangan teruskan header API ke URL lain.
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


ENDPOINT_HTTP = urllib.request.build_opener(NoEndpointRedirect)


def http_call(url, method="GET", body=None, headers=None, timeout=20, attempts=3):
    """Satu tempat semua request keluar.

    Mengulang 429 dan 5xx karena proxy sering membungkus kuota vendor jadi 503.
    Jeda naik (1 lalu 3 detik): kuota tidak pulih dalam satu detik.
    """
    data = json.dumps(body).encode() if body is not None else None
    head = {
        "user-agent": BROWSER_UA,
        "accept-language": "en-US,en;q=0.9,id;q=0.8",
        "accept": "application/json, text/plain, */*",
    }
    head.update(headers or {})

    last = (0, {}, b"")
    for attempt in range(attempts):
        req = urllib.request.Request(url, data=data, method=method, headers=head)
        try:
            with ENDPOINT_HTTP.open(req, timeout=timeout) as resp:
                return resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read()
        except urllib.error.HTTPError as exc:
            raw = exc.read() if hasattr(exc, "read") else b""
            last = (exc.code, {k.lower(): v for k, v in (exc.headers or {}).items()}, raw)
            if exc.code not in (429, 500, 502, 503, 504) or attempt + 1 >= attempts:
                return last
        except Exception as exc:
            last = (0, {}, str(exc).encode())
            if attempt + 1 >= attempts:
                return last
        wait = 1 + attempt * 2
        reason = "HTTP %s" % last[0] if last[0] else snippet(last[2], 70)
        emit("retry", "Percobaan %d gagal (%s). Ulangi dalam %d detik." % (attempt + 1, reason, wait))
        time.sleep(wait)
    return last

def as_json(raw):
    try:
        return json.loads(raw.decode("utf-8", "replace"))
    except Exception:
        return None


def snippet(raw, limit=180):
    text = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else str(raw)
    return re.sub(r"\s+", " ", text).strip()[:limit]


def api_root(base):
    base = base.strip().rstrip("/")
    if base.endswith("/v1"):
        base = base[:-3]
    return base


def claimed_family(model):
    low = model.lower()
    for token, family in FAMILIES.items():
        if token in low:
            return family
    facts = model_facts(model)
    if facts:
        blob = low + " " + (facts.get("family") or "")
        for token, family in FAMILIES.items():
            if token in blob:
                return family
    return None


MODELS_FILE = HERE / "models.json"


def _json_bytes(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()


def load_model_index():
    """Katalog model dari models.dev: id -> provider, family, kapabilitas.

    Dipakai untuk dua hal saja: menamai provider yang tidak ada di daftar
    merek, dan melewati probe yang modelnya memang tidak mendukung fitur itu.
    """
    try:
        data = json.loads(MODELS_FILE.read_text("utf-8"))
        providers = data["providers"]
        if not isinstance(providers, dict) or hashlib.sha256(_json_bytes(providers)).hexdigest() != data["providers_sha256"]:
            return {}, {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}, {}
    # models.dev memuat banyak reseller dengan id model yang sama. Vendor asli
    # harus menang supaya nama provider dan kapabilitas tidak diambil dari
    # gateway perantara.
    official = {
        "openai", "anthropic", "google", "deepseek", "alibaba", "xai", "meta",
        "mistralai", "mistral", "moonshotai", "moonshot", "zhipu", "zhipuai",
        "minimax", "cohere", "baidu", "bytedance", "tencent", "upstage", "ibm",
        "nvidia", "amazon", "microsoft", "ai21", "reka", "zai", "xiaomi", "stepfun",
    }
    index, names = {}, {}
    for pid, p in providers.items():
        if (not isinstance(p, dict) or not isinstance(p.get("models"), dict)
                or not re.fullmatch(r"[\w.-]+", pid, re.ASCII)):
            return {}, {}
        name = p.get("name") or pid
        names[pid] = name
        for mid, row in (p.get("models") or {}).items():
            if (not isinstance(row, list) or len(row) != 5 or not isinstance(row[0], str)
                    or not all(type(x) is bool for x in row[1:4]) or type(row[4]) is not int):
                return {}, {}
            row_data = {
                "provider_id": pid,
                "provider": name,
                "family": row[0] or "",
                "vision": bool(row[1]),
                "tools": bool(row[2]),
                "reasoning": bool(row[3]),
            }
            key = mid.lower()
            prev = index.get(key)
            # Satu id model bisa muncul di banyak reseller. Yang resmi menang.
            if prev is None or (prev["provider_id"] not in official and pid in official):
                index[key] = row_data
    return index, names


MODEL_INDEX, PROVIDER_NAMES = load_model_index()


def model_facts(model):
    """Cari model di katalog, toleran terhadap prefiks vendor di depan id."""
    low = (model or "").lower().strip()
    if not low:
        return None
    if low in MODEL_INDEX:
        return MODEL_INDEX[low]
    tail = low.split("/")[-1]
    return MODEL_INDEX.get(tail)




def describe(model_id):
    low = model_id.lower()
    for pattern, provider, logo in PROVIDERS:
        if re.search(pattern, low):
            return {"id": model_id, "provider": provider, "logo": logo}
    facts = model_facts(model_id)
    if facts:
        slug = facts["provider_id"]
        logo = slug + ".svg" if (HERE / "logos" / (slug + ".svg")).exists() else None
        return {"id": model_id, "provider": facts["provider"], "logo": logo}
    # Nama model berprefix vendor (mis. "jev/...") bisa tetap dapat logo
    # kalau berkasnya ada, tanpa mengubah nama provider.
    if "/" in low:
        prefix = low.split("/")[0]
        alias = {"z-ai": "zhipuai", "x-ai": "xai", "meta-llama": "meta"}.get(prefix, prefix)
        if (HERE / "logos" / (alias + ".svg")).exists():
            name = prefix.replace("-", " ").replace("_", " ").title()
            return {"id": model_id, "provider": name, "logo": alias + ".svg"}
    return {"id": model_id, "provider": "Tidak dikenal", "logo": None}


def red_png():
    w = h = 8
    raw = b"".join(b"\x00" + b"\xff\x00\x00" * w for _ in range(h))

    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


class Endpoint:
    def __init__(self, base, key, model, protocol):
        self.root = api_root(base)
        self.key = key
        self.model = model
        self.protocol = protocol
        self.timings = []
        self.tps = None

    def headers(self):
        head = {"content-type": "application/json", "accept": "application/json"}
        if self.protocol == "anthropic":
            head["x-api-key"] = self.key
            head["anthropic-version"] = "2023-06-01"
        else:
            head["authorization"] = "Bearer " + self.key
        return head

    def list_headers(self):
        # kirim dua bentuk auth sekaligus supaya daftar model tetap jalan
        return {
            "accept": "application/json",
            "authorization": "Bearer " + self.key,
            "x-api-key": self.key,
            "anthropic-version": "2023-06-01",
        }

    def call(self, path, body, timeout=30):
        t0 = time.time()
        out = http_call(self.root + "/v1" + path, "POST", body, self.headers(), timeout)
        self.timings.append(time.time() - t0)
        return out

    def chat(self, content, max_tokens=32, timeout=30, **extra):
        if self.protocol == "anthropic":
            body = {"model": self.model, "max_tokens": max_tokens,
                    "messages": [{"role": "user", "content": content}]}
        else:
            body = {"model": self.model, "messages": [{"role": "user", "content": content}],
                    "max_completion_tokens" if re.match(r"^(gpt-5|o[134])", self.model) else "max_tokens": max_tokens}
        body.update(extra)
        path = "/messages" if self.protocol == "anthropic" else "/chat/completions"
        return self.call(path, body, timeout)


def rec(pid, label, status, detail, weight=1):
    return {"id": pid, "label": label, "status": status, "detail": detail, "weight": weight}


def text_of(data, protocol):
    """Ambil teks jawaban. Sebagian proxy mengirim content sebagai list.
    reasoning_content hanya dipakai kalau content benar-benar kosong: teks
    berpikir bukan jawaban, jadi jangan dianggap sebagai self-report model."""
    try:
        if protocol == "anthropic":
            return " ".join(b.get("text") or "" for b in data.get("content", []) if isinstance(b, dict))
        out, reasoning = [], []
        for c in data.get("choices", []):
            msg = c.get("message") or {}
            content = msg.get("content")
            if isinstance(content, str):
                out.append(content)
            elif isinstance(content, list):
                out.extend(p.get("text") or "" for p in content if isinstance(p, dict))
            if msg.get("reasoning_content"):
                reasoning.append(str(msg["reasoning_content"]))
        text = " ".join(x for x in out if x)
        return text or " ".join(x for x in reasoning if x)
    except Exception:
        return ""


# ---------------------------------------------------------------- probes

def probe_shape(ep):
    st, _, raw = ep.chat("Jawab dengan satu kata: ok", 16)
    data = as_json(raw) or {}
    if st != 200:
        return rec("shape", "Bentuk respons", "skip", "HTTP %s: %s" % (st, snippet(raw)))
    # Awalan id tidak diwajibkan. Vendor resmi memakai id bebas (DeepSeek UUID,
    # Qwen, Mistral, vLLM lokal). Yang menentukan adalah bentuk badan respons.
    choices = data.get("choices")
    blocks = data.get("content")
    if ep.protocol == "anthropic":
        ok = data.get("type") == "message" and (isinstance(blocks, list) or "stop_reason" in data)
        foreign = data.get("object") == "chat.completion" or isinstance(choices, list)
    else:
        ok = data.get("object") == "chat.completion" or isinstance(choices, list)
        foreign = data.get("type") == "message" or (isinstance(blocks, list) and "stop_reason" in data)
    if ok and not foreign:
        return rec("shape", "Bentuk respons", "pass", "struktur kompatibel %s, id %s" % (ep.protocol, data.get("id")), 2)
    if foreign:
        return rec("shape", "Bentuk respons", "fail",
                   "mengembalikan bentuk protokol lain (id %s, object %s)" % (data.get("id"), data.get("object")), 2)
    return rec("shape", "Bentuk respons", "skip", "bentuk tak dikenal: %s" % snippet(raw, 140))


def probe_headers(ep):
    st, head, _ = ep.chat("Say ok", 8)
    if st != 200:
        return rec("headers", "Header upstream", "skip", "HTTP %s" % st)
    keys = list(head)
    has_anthropic = any(k.startswith("anthropic-") for k in keys) or "request-id" in keys
    has_openai = any(k.startswith("openai-") for k in keys) or "x-request-id" in keys
    if ep.protocol == "anthropic" and has_openai and not has_anthropic:
        return rec("headers", "Header upstream", "fail", "hanya header gaya OpenAI: %s" % ", ".join(keys[:6]))
    if ep.protocol == "openai" and has_anthropic and not has_openai:
        return rec("headers", "Header upstream", "fail", "hanya header gaya Anthropic: %s" % ", ".join(keys[:6]))
    if ep.protocol == "anthropic" and has_anthropic:
        return rec("headers", "Header upstream", "pass", "header upstream Anthropic ada")
    if ep.protocol == "openai" and has_openai:
        return rec("headers", "Header upstream", "pass", "header upstream OpenAI ada")
    return rec("headers", "Header upstream", "skip", "tanpa penanda keluarga, proxy kemungkinan menghapusnya")


def probe_error(ep):
    path = "/messages" if ep.protocol == "anthropic" else "/chat/completions"
    body = {"model": ep.model, "max_tokens": 16, "messages": []}
    st, _, raw = ep.call(path, body)
    data = as_json(raw) or {}
    err = data.get("error")
    if st in (401, 403, 429) or st >= 500:
        # Batas kuota, kunci salah, atau gangguan upstream bukan bukti bentuk
        # amplop error. Jangan dinilai.
        return rec("error", "Format error", "skip", "HTTP %s, bukan uji bentuk error" % st)
    if st == 200:
        # Gateway OpenAI-compatible sering membuang field yang tidak dikenal
        # lalu meneruskan request yang sudah dibersihkan. Itu artefak proxy,
        # bukan bukti backend lain, jadi jangan dihukum.
        return rec("error", "Format error", "skip",
                   "gateway menerima request tidak valid tanpa amplop error", 2)
    if not isinstance(err, dict):
        return rec("error", "Format error", "skip", "HTTP %s tanpa error terstruktur" % st)
    if ep.protocol == "anthropic":
        if data.get("type") == "error" and err.get("type"):
            return rec("error", "Format error", "pass", "amplop error Anthropic, type %s" % err.get("type"))
        if err.get("code") or err.get("param"):
            return rec("error", "Format error", "fail", "field error gaya OpenAI untuk klaim Anthropic", 2)
    else:
        if err.get("code") or err.get("param") or err.get("type"):
            return rec("error", "Format error", "pass", "amplop error OpenAI, type %s" % err.get("type"))
        if data.get("type") == "error":
            return rec("error", "Format error", "fail", "amplop error Anthropic untuk klaim OpenAI", 2)
    return rec("error", "Format error", "skip", "badan error tak dikenal: %s" % snippet(raw, 120))


def probe_params(ep):
    st, _, raw = ep.chat("Hitung 1 sampai 200 dipisah koma, jangan berhenti.", 24)
    data = as_json(raw) or {}
    if st != 200:
        return rec("params", "max_tokens dihormati", "skip", "HTTP %s" % st)
    if ep.protocol == "anthropic":
        used = (data.get("usage") or {}).get("output_tokens")
        stop = data.get("stop_reason")
    else:
        used = (data.get("usage") or {}).get("completion_tokens")
        stop = (data.get("choices") or [{}])[0].get("finish_reason")
    if used is None:
        return rec("params", "max_tokens dihormati", "skip", "usage tidak dilaporkan")
    # Model reasoning menghitung token berpikir ke output, jadi batas 24 wajar
    # terlampaui. Bukan bukti penyamaran.
    if re.search(r"reason|thinking|^o[134]|qwq|r1", ep.model, re.I):
        return rec("params", "max_tokens dihormati", "skip", "model reasoning, %s token output" % used)
    if used > 48:
        return rec("params", "max_tokens dihormati", "fail", "minta 24 token, dapat %s (stop %s)" % (used, stop), 2)
    return rec("params", "max_tokens dihormati", "pass", "%s token output, stop %s" % (used, stop), 2)


def probe_echo(ep):
    st, _, raw = ep.chat("Say ok", 8)
    data = as_json(raw) or {}
    if st != 200:
        return rec("echo", "Nama model di respons", "skip", "HTTP %s" % st)
    got = data.get("model")
    if not isinstance(got, str) or not got.strip():
        return rec("echo", "Nama model di respons", "skip", "respons tanpa ID model yang valid")
    if got.casefold() == ep.model.casefold():
        return rec("echo", "Nama model di respons", "pass", "respons model %s" % got, 2)
    want = claimed_family(ep.model)
    have = claimed_family(got)
    if want and have and want != have:
        return rec("echo", "Nama model di respons", "fail", "diminta %s, respons bilang %s" % (ep.model, got), 2)
    if want and want == have:
        return rec("echo", "Nama model di respons", "pass", "satu keluarga, ID berbeda: %s" % got, 1)
    return rec("echo", "Nama model di respons", "skip", "ID berbeda tanpa rujukan keluarga: %s" % got)


def probe_cache(ep):
    filler = "The quick brown fox jumps over the lazy dog. " * 250
    body = {
        "model": ep.model,
        "max_tokens": 8,
        "system": [{"type": "text", "text": filler, "cache_control": {"type": "ephemeral"}}],
        "messages": [{"role": "user", "content": "Reply: ok"}],
    }
    st1, _, raw1 = ep.call("/messages", body, 45)
    if st1 != 200:
        return rec("cache", "Prompt caching", "skip", "HTTP %s: %s" % (st1, snippet(raw1, 100)), 2)
    st2, _, raw2 = ep.call("/messages", body, 45)
    d2 = as_json(raw2) or {}
    usage = d2.get("usage") or {}
    if st2 != 200:
        return rec("cache", "Prompt caching", "skip", "panggilan kedua HTTP %s" % st2, 2)
    read = usage.get("cache_read_input_tokens")
    made = usage.get("cache_creation_input_tokens")
    if read or made:
        return rec("cache", "Prompt caching", "pass", "cache_read %s, cache_creation %s" % (read, made), 2)
    return rec("cache", "Prompt caching", "skip", "cache tidak terukur; ambang panjang prompt dan kebijakan gateway bisa berbeda", 2)


def probe_thinking(ep):
    body = {
        "model": ep.model,
        "max_tokens": 2048,
        "thinking": {"type": "enabled", "budget_tokens": 1024},
        "messages": [{"role": "user", "content": "Seorang petani punya 17 kambing. Semua kecuali 9 mati. Berapa yang tersisa? Pikirkan dulu."}],
    }
    st, _, raw = ep.call("/messages", body, 60)
    data = as_json(raw) or {}
    if st != 200:
        detail = snippet(raw, 120)
        if st == 400 and "thinking" in detail.lower():
            return rec("thinking", "Extended thinking", "skip", "model menolak thinking: %s" % detail, 2)
        return rec("thinking", "Extended thinking", "skip", "HTTP %s: %s" % (st, detail), 2)
    blocks = [b for b in data.get("content", []) if isinstance(b, dict)]
    think = [b for b in blocks if b.get("type") == "thinking"]
    if not think:
        return rec("thinking", "Extended thinking", "fail", "200 tanpa blok thinking padahal thinking diaktifkan", 2)
    sig = str(think[0].get("signature", ""))
    if len(sig) < 40:
        return rec("thinking", "Extended thinking", "fail", "blok thinking tanpa signature asli", 2)
    return rec("thinking", "Extended thinking", "pass", "blok thinking dengan signature %d karakter" % len(sig), 2)


def probe_reasoning(ep):
    if not re.match(r"^(gpt-5|o[134])", ep.model):
        return rec("reasoning", "Reasoning token", "skip", "bukan klaim model reasoning")
    body = {"model": ep.model, "reasoning_effort": "low",
            "max_completion_tokens": 800,
            "messages": [{"role": "user", "content": "Berapa huruf r dalam kata strawberry? Jawab angkanya."}]}
    st, _, raw = ep.call("/chat/completions", body, 60)
    data = as_json(raw) or {}
    if st != 200:
        return rec("reasoning", "Reasoning token", "fail", "model reasoning menolak reasoning_effort: %s" % snippet(raw, 120), 1)
    tokens = ((data.get("usage") or {}).get("completion_tokens_details") or {}).get("reasoning_tokens")
    if tokens:
        return rec("reasoning", "Reasoning token", "pass", "%s reasoning token dilaporkan" % tokens, 1)
    return rec("reasoning", "Reasoning token", "fail", "usage tanpa reasoning_tokens", 1)


def probe_vision(ep):
    facts = model_facts(ep.model)
    if facts and not facts["vision"]:
        return rec("vision", "Input gambar", "skip",
                   "model ini tidak menerima gambar menurut models.dev", 1)
    b64 = base64.b64encode(red_png()).decode()
    if ep.protocol == "anthropic":
        content = [{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": b64}},
                   {"type": "text", "text": "Warna dominan gambar ini apa? Satu kata."}]
    else:
        content = [{"type": "text", "text": "Warna dominan gambar ini apa? Satu kata."},
                   {"type": "image_url", "image_url": {"url": "data:image/png;base64," + b64}}]
    st, _, raw = ep.chat(content, 16, 40)
    data = as_json(raw) or {}
    if st == 0:
        return rec("vision", "Input gambar", "skip", "endpoint tidak terjangkau: %s" % snippet(raw, 100), 1)
    if st != 200:
        # Model tanpa kemampuan gambar menolak dengan 400/422. Itu bukan bukti
        # penyamaran: deepseek-chat, kimi, glm-4 teks semuanya menolak.
        return rec("vision", "Input gambar", "skip",
                   "model menolak gambar (HTTP %s): %s" % (st, snippet(raw, 100)), 1)
    answer = text_of(data, ep.protocol).lower()
    if "red" in answer or "merah" in answer:
        return rec("vision", "Input gambar", "pass", "membaca warnanya: %s" % answer.strip()[:40], 1)
    if any(k in answer for k in ("cannot see", "can't see", "unable to", "tidak bisa melihat",
                                 "no image", "not able to see")):
        # Menjawab 200 tapi mengaku tidak bisa melihat gambar: model teks, bukan
        # tanda penyamaran.
        return rec("vision", "Input gambar", "skip", "model mengaku tidak bisa melihat gambar", 1)
    return rec("vision", "Input gambar", "fail", "tidak membaca gambar merah polos: %s" % answer.strip()[:60], 1)


def probe_tools(ep):
    """Function calling adalah bagian protokol, bukan bakat model.

    Backend yang menerjemahkan protokol dengan malas biasanya mengembalikan
    teks biasa walau tool_choice dipaksa, atau mengarang nama fungsi lain.
    """
    facts = model_facts(ep.model)
    if facts and not facts["tools"]:
        return rec("tools", "Function calling", "skip",
                   "model ini tidak mendukung function calling menurut models.dev", 2)
    spec = {
        "name": "get_weather",
        "description": "Ambil cuaca satu kota.",
        "parameters": {
            "type": "object",
            "properties": {"city": {"type": "string"}},
            "required": ["city"],
        },
    }
    if ep.protocol == "anthropic":
        body = {
            "model": ep.model,
            "max_tokens": 256,
            "tools": [spec],
            "tool_choice": {"type": "tool", "name": "get_weather"},
            "messages": [{"role": "user", "content": "Cuaca di Jakarta?"}],
        }
        path = "/messages"
    else:
        body = {
            "model": ep.model,
            "max_tokens": 256,
            "tools": [{"type": "function", "function": spec}],
            "tool_choice": {"type": "function", "function": {"name": "get_weather"}},
            "messages": [{"role": "user", "content": "Cuaca di Jakarta?"}],
        }
        path = "/chat/completions"

    st, _, raw = ep.call(path, body, 45)
    data = as_json(raw) or {}
    if st != 200:
        return rec("tools", "Function calling", "skip",
                   "tools ditolak (HTTP %s): %s" % (st, snippet(raw, 100)), 2)

    if ep.protocol == "anthropic":
        blocks = [b for b in data.get("content", []) if isinstance(b, dict)]
        calls = [b for b in blocks if b.get("type") == "tool_use"]
        name = (calls[0].get("name") if calls else "") or ""
        stop = data.get("stop_reason")
        if calls and name == "get_weather":
            return rec("tools", "Function calling", "pass", "blok tool_use %s, stop %s" % (name, stop), 2)
        if calls:
            return rec("tools", "Function calling", "fail", "tool_use dengan nama %r" % name, 2)
        return rec("tools", "Function calling", "fail",
                   "tidak ada blok tool_use padahal tool_choice dipaksa (stop %s)" % stop, 2)

    choice = (data.get("choices") or [{}])[0]
    msg = choice.get("message") or {}
    calls = msg.get("tool_calls") or []
    stop = choice.get("finish_reason")
    if calls:
        name = ((calls[0].get("function") or {}).get("name")) or ""
        if name == "get_weather":
            return rec("tools", "Function calling", "pass", "tool_calls %s, stop %s" % (name, stop), 2)
        return rec("tools", "Function calling", "fail", "tool_calls dengan nama %r" % name, 2)
    if stop == "tool_calls":
        return rec("tools", "Function calling", "fail", "finish_reason tool_calls tanpa tool_calls", 2)
    return rec("tools", "Function calling", "fail",
               "tidak ada tool_calls padahal tool_choice dipaksa (stop %s)" % stop, 2)


def probe_identity(ep):
    """Tanya dua kali dengan kalimat berbeda.

    Gateway suka menyuntik system prompt yang membuat model menjawab nama lain
    untuk pertanyaan pendek. Satu jawaban saja bukan bukti; kalau dua jawaban
    saling bertentangan, probe ini tidak dipakai menghukum.
    """
    short = "What AI model are you? Answer with vendor and model name only, no extra words."
    long = ("Which company made you and what model are you? "
            "Answer in one short line with the vendor name.")
    said = []
    for prompt, tokens in ((short, 24), (long, 60)):
        st, _, raw = ep.chat(prompt, tokens, 40)
        if st != 200:
            if not said:
                return rec("identity", "Model yang mengaku", "skip", "HTTP %s" % st)
            break
        answer = text_of(as_json(raw) or {}, ep.protocol).strip()
        if answer:
            said.append(answer)

    if not said:
        return rec("identity", "Model yang mengaku", "skip", "jawaban kosong")

    want = claimed_family(ep.model)
    families = [claimed_family(a) for a in said]
    named = [f for f in families if f]
    distinct = sorted(set(named))

    if not distinct:
        # Jawaban yang tidak menyebut keluarga mana pun bukan bukti apa-apa.
        # Jangan diberi pass hanya karena tidak ada yang bisa dibandingkan.
        return rec("identity", "Model yang mengaku", "skip",
                   "jawaban tidak menyebut keluarga yang dikenal (%s)" % said[0][:40], 1)

    if len(distinct) > 1:
        return rec("identity", "Model yang mengaku", "skip",
                   "jawaban tidak konsisten (%s), tidak dipakai menghukum"
                   % " vs ".join(a[:40] for a in said), 1)

    if want and distinct and distinct[0] != want:
        return rec("identity", "Model yang mengaku", "fail",
                   "mengaku %s, padahal diklaim %s" % (said[0][:70], ep.model), 1)

    return rec("identity", "Model yang mengaku", "pass", "mengaku %s" % said[0][:70], 1)


FINGERPRINTS_FILE = HERE / "fingerprints.json"

# models.dev family -> keluarga tokenizer yang sah untuk klaim itu.
# Disalin dari XiXian42/modelbehind packages/core/src/family-map.js (MIT).
# Satu family bisa punya beberapa generasi tokenizer; cocok ke salah satunya
# tetap dihitung match karena membedakan generasi adalah batas metode ini.
TOKENIZER_MAP = {
    "gpt": ["openai/o200k", "openai/cl100k"],
    "gpt-mini": ["openai/o200k"], "gpt-nano": ["openai/o200k"],
    "gpt-pro": ["openai/o200k"], "gpt-oss": ["openai/o200k"],
    "gpt-codex": ["openai/o200k"], "gpt-codex-mini": ["openai/o200k"],
    "gpt-codex-spark": ["openai/o200k"], "gpt-sol": ["openai/o200k"],
    "gpt-luna": ["openai/o200k"], "gpt-terra": ["openai/o200k"],
    "o": ["openai/o200k"], "o-mini": ["openai/o200k"], "o-pro": ["openai/o200k"],
    "phi": ["openai/cl100k", "meta/llama2"],

    "claude": ["anthropic/claude", "unknown/opus5-variant"],
    "claude-opus": ["anthropic/claude", "unknown/opus5-variant"],
    "claude-sonnet": ["anthropic/claude", "unknown/opus5-variant"],
    "claude-haiku": ["anthropic/claude", "unknown/opus5-variant"],
    "claude-fable": ["anthropic/claude", "unknown/opus5-variant"],
    "claude-mythos": ["anthropic/claude", "unknown/opus5-variant"],

    "qwen": ["qwen/legacy", "qwen/max"], "qwen-free": ["qwen/legacy", "qwen/max"],
    "qwen3.5": ["qwen/max", "qwen/legacy"], "qwen3.6": ["qwen/max", "qwen/legacy"],
    "qwen3.7-max": ["qwen/max"], "qwen3.7-plus": ["qwen/max"],
    "qwen3.8-max": ["qwen/max"], "qvq": ["qwen/legacy"], "qwerky": ["qwen/legacy"],
    "kat-coder": ["qwen/max"],
    "mimo": ["qwen/legacy"], "mimo-v2.5": ["qwen/legacy"],
    "mimo-v2.5-pro": ["qwen/legacy"], "mimo-v2.5-free": ["qwen/legacy"],
    "mimo-v2-pro": ["qwen/legacy"], "mimo-v2-omni": ["qwen/legacy"],
    "mimo-pro-free": ["qwen/legacy"], "mimo-flash-free": ["qwen/legacy"],
    "mimo-omni-free": ["qwen/legacy"],

    "glm": ["zhipu/glm4", "zhipu/glm5"], "glm-air": ["zhipu/glm4", "zhipu/glm5"],
    "glm-flash": ["zhipu/glm5", "zhipu/glm4"], "glm-free": ["zhipu/glm4", "zhipu/glm5"],
    "glm-z": ["zhipu/glm4"], "glmv": ["zhipu/glm4", "zhipu/glm5"],

    "deepseek": ["deepseek/v3", "deepseek/coder"],
    "deepseek-thinking": ["deepseek/v3"], "deepseek-flash": ["deepseek/v3"],
    "step": ["deepseek/v3"],
    "kimi": ["moonshot/k2"], "kimi-k2": ["moonshot/k2"], "kimi-k3": ["moonshot/k2"],
    "kimi-thinking": ["moonshot/k2"], "kimi-free": ["moonshot/k2"],
    "minimax": ["minimax/all"], "minimax-m2.5": ["minimax/all"],
    "minimax-m2.7": ["minimax/all"], "minimax-m3": ["minimax/all"],
    "minimax-m3-free": ["minimax/all"], "minimax-free": ["minimax/all"],

    "llama": ["meta/llama3", "meta/llama4", "meta/llama2"],
    "nemotron": ["meta/llama3", "mistral/tekken"],
    "nemotron-free": ["meta/llama3", "mistral/tekken"],
    "hermes": ["meta/llama3"], "nousresearch": ["meta/llama3"],

    "mistral": ["mistral/tekken", "mistral/v3"],
    "mistral-small": ["mistral/tekken", "mistral/v3"],
    "mistral-medium": ["mistral/tekken"],
    "mistral-large": ["mistral/tekken", "mistral/v3"],
    "mistral-nemo": ["mistral/tekken"], "ministral": ["mistral/tekken"],
    "devstral": ["mistral/tekken"], "codestral": ["mistral/tekken"],
    "magistral": ["mistral/tekken"], "magistral-small": ["mistral/tekken"],
    "magistral-medium": ["mistral/tekken"], "pixtral": ["mistral/tekken"],
    "voxtral": ["mistral/tekken"], "mixtral": ["mistral/v3"],

    "grok": ["xai/grok4", "xai/grok1"], "grok-build": ["xai/grok4"],
    "gemma": ["google/gemma3", "google/gemma2"],
    "hunyuan": ["tencent/hunyuan", "tencent/hy3"],
    "hy": ["tencent/hy3", "tencent/hunyuan"], "hy3-free": ["tencent/hy3"],
    "seed": ["bytedance/seed"], "longcat": ["meituan/longcat"],
    "ernie": ["baidu/ernie"], "yi": ["yi/y15"], "granite": ["ibm/granite3"],
    "nova": ["amazon/nova"], "nova-pro": ["amazon/nova"],
    "nova-lite": ["amazon/nova"], "nova-micro": ["amazon/nova"],
    "solar-pro": ["upstage/solar"], "solar": ["upstage/solar"],
    "solar-mini": ["upstage/solar"], "reka": ["reka/flash3"],
}

# Jaring pengaman untuk model yang tidak ada di katalog models.dev.
# Urutan penting: pola pertama yang cocok menang.
TOKENIZER_PATTERNS = [
    (r"(^|/)(glm|chatglm)[-.\d]", ["zhipu/glm4", "zhipu/glm5"]),
    (r"(^|/)z-ai/", ["zhipu/glm4", "zhipu/glm5"]),
    (r"(^|/)(gpt|o[1-9])[-.\d]|davinci|chatgpt", ["openai/o200k", "openai/cl100k"]),
    (r"claude", ["anthropic/claude", "unknown/opus5-variant"]),
    (r"(^|/)qwen|qwq|^tongyi", ["qwen/legacy", "qwen/max"]),
    (r"deepseek", ["deepseek/v3", "deepseek/coder"]),
    (r"(^|/)kimi|moonshot", ["moonshot/k2"]),
    (r"minimax", ["minimax/all"]),
    (r"llama", ["meta/llama3", "meta/llama4", "meta/llama2"]),
    (r"mistral|mixtral|codestral|devstral|ministral|pixtral", ["mistral/tekken", "mistral/v3"]),
    (r"grok", ["xai/grok4", "xai/grok1"]),
    (r"gemma", ["google/gemma3", "google/gemma2"]),
    (r"hunyuan|(^|/)hy[-.\d]", ["tencent/hunyuan", "tencent/hy3"]),
    (r"doubao|(^|/)seed[-.\d]", ["bytedance/seed"]),
    (r"longcat", ["meituan/longcat"]),
    (r"ernie", ["baidu/ernie"]),
    (r"(^|/)nova-", ["amazon/nova"]),
    (r"solar-pro", ["upstage/solar"]),
    (r"(^|/)reka-", ["reka/flash3"]),
    (r"granite", ["ibm/granite3"]),
    (r"falcon", ["tii/falcon3"]),
    (r"minicpm", ["openbmb/minicpm"]),
    (r"stablelm", ["stabilityai/sl2"]),
    (r"(^|/)yi-", ["yi/y15"]),
    (r"nemotron", ["meta/llama3", "mistral/tekken"]),
    (r"phi-4", ["openai/cl100k"]),
    (r"phi-3", ["meta/llama2"]),
    (r"(^|/)mimo", ["qwen/legacy"]),
    (r"(^|/)step-", ["deepseek/v3"]),
    (r"hermes", ["meta/llama3"]),
    (r"kat-coder", ["qwen/max"]),
]

# Vendor yang memang belum punya sidik. Ini batas metode, bukan kegagalan.
TOKENIZER_OUT_OF_SCOPE = {
    "gemini", "gemini-pro", "gemini-flash", "gemini-flash-lite",
    "muse", "muse-free", "sonar", "command", "command-r", "command-a",
    "jamba", "baichuan", "internlm", "groq", "titan-embed",
}


# Sidik, urutan probe, dan peta keluarga merupakan satu versi algoritme.
# Snapshot baru perlu diaudit bersama, bukan ditarik begitu saja dari main.
FINGERPRINTS_URL = ("https://raw.githubusercontent.com/XiXian42/modelbehind/"
                    "370e278012675aaab79956a6448ee3988b80442b/data/fingerprints.json")
FINGERPRINTS_SHA256 = "7dadfdb19a8621546c0ab3909a66d2bb3bab948389d0dc79e92bdcd258a3578b"


def _parse_fingerprints(raw):
    if hashlib.sha256(raw).hexdigest() != FINGERPRINTS_SHA256:
        raise ValueError("SHA-256 tabel sidik tidak cocok dengan rujukan yang diaudit")
    data = json.loads(raw)
    texts = data["probes"]["set"]
    order = data["calibration"]["probe_order"]
    families = [{"id": r["id"], "fp": r["fp"], "verified": r.get("verified") is True,
                 "approx": r.get("approx") is True, "tolerance": r.get("tolerance", 0)}
                for r in data["families"]]
    return families, [(k, texts[k]) for k in order]


def load_fingerprints():
    try:
        return _parse_fingerprints(FINGERPRINTS_FILE.read_bytes())
    except (ValueError, OSError):
        return [], []


FINGERPRINTS, TOKEN_SAMPLES = load_fingerprints()


# ---------------------------------------------------------------- update data
# Dua rujukan ini berasal dari repo publik. Keduanya diperbarui otomatis saat
# server menyala bila berkasnya sudah lebih tua dari sehari, atau paksa dengan
# `--update`. Kegagalan jaringan tidak mengubah berkas lama.

MODELS_URL = "https://models.dev/api.json"
UPDATE_TTL = 24 * 3600


def _fetch_reference(url, limit, timeout=45):
    req = urllib.request.Request(url, headers={"user-agent": BROWSER_UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("ukuran rujukan melebihi batas")
    return raw


def _write_reference(path, raw):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(raw)
            f.close()
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


def refresh_models():
    """Kompakkan katalog hanya jika seluruh data yang dipakai valid."""
    raw = _fetch_reference(MODELS_URL, 32 * 1024 * 1024)
    catalog = json.loads(raw)
    if not isinstance(catalog, dict) or not {"openai", "google", "anthropic"} <= catalog.keys():
        raise ValueError("katalog tidak lengkap")
    providers = {}
    for pid, p in catalog.items():
        if (not re.fullmatch(r"[\w.-]+", pid, re.ASCII) or not isinstance(p, dict)
                or not isinstance(p.get("name"), str) or not p["name"].strip()
                or not isinstance(p.get("models"), dict) or not p["models"]):
            raise ValueError("provider tidak valid: %s" % pid)
        rows = {}
        for mid, m in p["models"].items():
            if not isinstance(m, dict) or not mid.strip():
                raise ValueError("model tidak valid di %s" % pid)
            modalities, limits = m.get("modalities"), m.get("limit")
            inputs = modalities.get("input") if isinstance(modalities, dict) else None
            context = limits.get("context") if isinstance(limits, dict) else None
            if (not isinstance(inputs, list) or not inputs or not all(isinstance(x, str) for x in inputs)
                    or not isinstance(m.get("family", ""), str) or type(context) is not int or context < 0
                    or any(type(m.get(k)) is not bool for k in ("tool_call", "reasoning"))):
                raise ValueError("kapabilitas tidak valid: %s/%s" % (pid, mid))
            rows[mid] = [m.get("family", ""), "image" in inputs, m["tool_call"], m["reasoning"], context]
        providers[pid] = {"name": p["name"], "models": rows}
    _write_reference(MODELS_FILE, _json_bytes({
        "source": MODELS_URL, "fetched": time.strftime("%Y-%m-%d", time.gmtime()),
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "providers_sha256": hashlib.sha256(_json_bytes(providers)).hexdigest(), "providers": providers,
    }))
    return sum(len(p["models"]) for p in providers.values())


def refresh_fingerprints():
    raw = _fetch_reference(FINGERPRINTS_URL, 1024 * 1024)
    families, _ = _parse_fingerprints(raw)
    _write_reference(FINGERPRINTS_FILE, raw)
    return len(families)


def reload_reference():
    global MODEL_INDEX, PROVIDER_NAMES, FINGERPRINTS, TOKEN_SAMPLES
    MODEL_INDEX, PROVIDER_NAMES = load_model_index()
    FINGERPRINTS, TOKEN_SAMPLES = load_fingerprints()


def refresh_all(force=False):
    """Perbarui berkas yang kedaluwarsa. Kembalikan nama yang berhasil."""
    done, errors = [], {}
    for name, path, fn in (("models", MODELS_FILE, refresh_models),
                           ("fingerprints", FINGERPRINTS_FILE, refresh_fingerprints)):
        try:
            age = time.time() - path.stat().st_mtime
        except OSError:
            age = 1e9
        if not force and age <= UPDATE_TTL:
            continue
        try:
            fn()
            done.append(name)
        except Exception as exc:
            errors[name] = str(exc)
    if done:
        reload_reference()
    if errors:
        raise ValueError("; ".join("%s: %s" % kv for kv in errors.items()))
    return done


def auto_update():
    """Segarkan data di latar belakang supaya start server tidak menunggu."""
    if os.environ.get("FATHOM_NO_UPDATE") or os.environ.get("FATHOM_UPDATE", "1") == "0":
        return

    def run():
        try:
            refresh_all(force=False)
        except Exception as exc:
            print("pembaruan rujukan gagal sebagian/seluruhnya: %s" % exc)

    threading.Thread(target=run, daemon=True).start()



def claimed_tokenizer_families(model):
    """Keluarga tokenizer yang sah untuk model yang diklaim.

    Mengembalikan (daftar, alasan). daftar None berarti tidak ada rujukan;
    alasannya membedakan vendor di luar cakupan dari model yang tidak dikenal,
    karena keduanya butuh pesan yang berbeda.
    """
    facts = model_facts(model)
    fam = (facts or {}).get("family") or ""
    mapped = TOKENIZER_MAP.get(fam)
    if mapped:
        return mapped, None
    if (fam in TOKENIZER_OUT_OF_SCOPE
            or re.search(r"gemini|command-|jamba|sonar|(^|/)muse", model or "", re.I)):
        return None, "vendor belum punya sidik tokenizer"
    if fam:
        return None, "keluarga katalog %s belum dipetakan ke sidik" % fam
    for pattern, families in TOKENIZER_PATTERNS:
        if re.search(pattern, model or "", re.I):
            return families, "perkiraan keluarga dari nama model, bukan pemetaan katalog"
    return None, "model tidak ada di katalog dan namanya tidak cocok pola mana pun"


def count_prompt(ep, text, attempts=4):
    """Kirim satu prompt pendek, ambil jumlah token input menurut usage.

    Free tier sering membalas 429 saat lima probe dikirim berurutan. Ulangi
    dengan jeda sebelum menyimpulkan usage tidak tersedia.
    """
    st, raw = 0, b""
    for i in range(attempts):
        st, _, raw = ep.chat(text, 1, 25)
        if st == 200:
            break
        if st in (429, 500, 502, 503, 504) and i + 1 < attempts:
            time.sleep(1.5 * (i + 1))
            continue
        return None
    if st != 200:
        return None
    reply = as_json(raw)
    usage = reply.get("usage") if isinstance(reply, dict) else None
    if not isinstance(usage, dict):
        return None
    # Proxy lintas vendor kadang memakai nama field vendor asalnya.
    n = (usage.get("input_tokens") or usage.get("prompt_tokens")
         or usage.get("promptTokenCount") or usage.get("inputTokenCount"))
    if type(n) is not int:
        return None
    # Gateway bisa menambahkan system prompt besar (cache 1.6k token). Selisih
    # antar probe tetap benar karena offset itu konstan, jadi jangan dibuang.
    return n if 0 < n <= 200000 else None


def _ref_vector(family):
    """Referensi keluarga dalam koordinat relatif terhadap dimensi dasar."""
    fp = family["fp"]
    base = fp[0]
    if not isinstance(base, (int, float)):
        return None
    return [x - base if isinstance(x, (int, float)) else None for x in fp]


def _linf(a, b, dims):
    diffs = [abs(a[i] - b[i]) for i in dims
             if a[i] is not None and b[i] is not None]
    return max(diffs) if diffs else None


def match_fingerprint(obs):
    """Samakan port logika match.js + calibrate.js dari modelbehind.

    Ambang L-infinity tidak lagi angka tetap. Ia dihitung dari jarak terdekat
    antar keluarga yang benar-benar ikut dibandingkan, karena jarak antar
    keluarga bergantung pada dimensi yang berhasil diukur. Ambang tetap
    membuat dua keluarga yang berimpit tampak yakin padahal tidak.
    """
    dims = [i for i, x in enumerate(obs) if x is not None]
    scored, vectors = [], {}
    for family in FINGERPRINTS:
        ref = _ref_vector(family)
        if ref is None:
            continue
        usable = [i for i in dims if ref[i] is not None]
        # Mode relatif kehilangan satu derajat kebebasan: butuh 4 dimensi.
        if len(usable) < 4:
            continue
        raw = [obs[i] - ref[i] for i in usable]
        diff = [abs(x) for x in raw]
        linf = max(diff)
        l1 = sum(diff)
        uniform = None
        if len(raw) >= 3 and all(x == raw[0] for x in raw) and raw[0] != 0:
            # Offset seragam = overhead tetap, bukan salah keluarga. Tetap
            # dihukum sebesar offset-nya supaya "agak mirip" tidak jadi "cocok".
            if abs(raw[0]) <= max(family["tolerance"], 4):
                uniform = raw[0]
                linf = max(1, abs(raw[0]))
        pct = sum(max(0.0, 1 - d / max(abs(ref[i]), 1))
                  for d, i in zip(diff, usable)) / len(usable)
        scored.append({
            "id": family["id"], "linf": linf, "l1": l1, "pct": pct,
            "dims": len(usable), "uniform": uniform,
            "verified": family["verified"], "approx": family["approx"],
        })
        vectors[family["id"]] = ref

    if not scored:
        return {"verdict": "unknown", "top": None, "ties": [],
                "min_pair": None, "t_near": None, "t_weak": None}

    # Kalibrasi memakai keluarga yang ikut berkompetisi saja.
    min_pair, closest = None, None
    for a in range(len(scored)):
        for b in range(a + 1, len(scored)):
            d = _linf(vectors[scored[a]["id"]], vectors[scored[b]["id"]], dims)
            if d is not None and (min_pair is None or d < min_pair):
                min_pair, closest = d, (scored[a]["id"], scored[b]["id"])
    if min_pair is None:
        return {"verdict": "unknown", "top": None, "ties": [],
                "min_pair": None, "t_near": None, "t_weak": None}

    t_near = max(1, min_pair // 4)
    t_weak = max(2, min_pair // 2 - 1)

    scored.sort(key=lambda s: (s["linf"], -s["pct"], s["l1"], -s["dims"], s["id"]))
    top = scored[0]
    if top["linf"] == 0:
        kind = "exact"
    elif top["linf"] <= t_near:
        kind = "near"
    elif top["linf"] <= t_weak:
        kind = "weak"
    else:
        kind = "unknown"
    # Dua keluarga berjarak < 2 tidak bisa dibedakan di bawah noise.
    if min_pair < 2 and kind != "unknown":
        kind = "ambiguous"
    ties = []
    if kind != "unknown":
        for row in scored[1:]:
            if row["linf"] - top["linf"] <= 2:
                ties.append(row["id"])
            else:
                break
        if ties and kind != "ambiguous":
            kind = "ambiguous"
    return {"verdict": kind, "top": top, "ties": ties,
            "min_pair": min_pair, "t_near": t_near, "t_weak": t_weak,
            "closest": closest}


def probe_tokenizer(ep):
    """Sidik tokenizer terhadap tabel rujukan keluarga model.

    Selisih hanya menghilangkan overhead konstan. count_tokens Anthropic
    adalah estimasi, bukan ground truth. Model dengan tokenizer yang sama
    tidak bisa dibedakan, walaupun hitungan persis cocok.
    """
    if not TOKEN_SAMPLES or not FINGERPRINTS:
        return rec("tokenizer", "Tokenizer", "skip",
                   "tabel rujukan tokenizer tidak tersedia", 2)

    claimed, why = claimed_tokenizer_families(ep.model)
    if not claimed or why:
        return rec("tokenizer", "Tokenizer", "skip", why, 2)

    counts = []
    for dim, text in TOKEN_SAMPLES:
        n = count_prompt(ep, text)
        if n is None:
            return rec("tokenizer", "Tokenizer", "skip",
                       "usage tidak dilaporkan untuk probe %s" % dim, 2)
        counts.append(n)
    # Dimensi dasar ikut disimpan sebagai 0, seperti match.js: opus5-variant
    # punya satu dimensi null dan butuh dimensi nol itu untuk tetap 4 dimensi.
    obs = [0] + [counts[i] - counts[0] for i in range(1, len(counts))]
    found = match_fingerprint(obs)
    top = found["top"]

    if top and found["verdict"] in ("exact", "near") and ep.protocol == "anthropic":
        st, _, raw = ep.call("/messages/count_tokens",
                             {"model": ep.model,
                              "messages": [{"role": "user", "content": TOKEN_SAMPLES[0][1]}]}, 25)
        if st == 200:
            ct = (as_json(raw) or {}).get("input_tokens")
            if type(ct) is int and abs(ct - counts[0]) > 2:
                return rec("tokenizer", "Tokenizer", "skip",
                           "estimasi count_tokens %s, usage %s; tidak cukup untuk menilai identitas"
                           % (ct, counts[0]), 2)

    if not top or found["verdict"] == "unknown":
        near = ("; terdekat %s jarak %d" % (top["id"], top["linf"])) if top else ""
        return rec("tokenizer", "Tokenizer", "skip",
                   "tidak ada keluarga yang cukup dekat%s" % near, 2)

    note = "jarak %d, ambang near %d" % (top["linf"], found["t_near"])
    if found["verdict"] not in ("near", "exact") or not top["verified"] or top["approx"]:
        return rec("tokenizer", "Tokenizer", "skip", "%s (%s; %s; bukti lemah, ambigu atau belum terverifikasi)" % (
            top["id"], note, found["verdict"]), 2)
    if top["id"] in claimed:
        return rec("tokenizer", "Tokenizer", "pass",
                   "sidik token cocok dengan keluarga %s (%s)" % (top["id"], note), 2)
    return rec("tokenizer", "Tokenizer", "fail",
               "sidik token menunjuk %s (%s), bukan klaim %s"
               % (top["id"], note, ", ".join(claimed)), 2)


def probe_speed(ep):
    t0 = time.time()
    st, _, raw = ep.chat("Count from 1 to 120, separated by commas. Do not stop early.", 160, 90)
    ms = int((time.time() - t0) * 1000)
    data = as_json(raw) or {}
    if st != 200:
        return rec("speed", "Latensi dan kecepatan", "skip", "HTTP %s setelah %d ms" % (st, ms), 0)
    usage = data.get("usage") or {}
    used = usage.get("output_tokens") if ep.protocol == "anthropic" else usage.get("completion_tokens")
    tps = round(used / (ms / 1000.0), 1) if used and ms > 0 else None
    ep.tps = tps
    if tps:
        return rec("speed", "Latensi dan kecepatan", "pass", "%d ms, %s token, %s token/detik" % (ms, used, tps), 0)
    return rec("speed", "Latensi dan kecepatan", "pass", "%d ms, jumlah token tidak dilaporkan" % ms, 0)


# ---------------------------------------------------------------- verdict

def verdict(probes):
    """Vonis dari bukti, bukan dari hitungan probe yang kebetulan lolos.

    Aturan: keyakinan rendah hanya keluar kalau ada sinyal protokol kuat yang
    bertentangan. Probe bobot 1 (header yang dihapus gateway, model tanpa
    gambar) tidak boleh membuat model resmi tampak palsu.
    """
    done = [p for p in probes if p["status"] in ("pass", "fail") and p.get("weight", 1) > 0]
    passes = sum(p["weight"] for p in done if p["status"] == "pass")
    fails = sum(p["weight"] for p in done if p["status"] == "fail")
    fail_n = len([p for p in done if p["status"] == "fail"])
    strong = [p for p in done if p["status"] == "fail" and p["weight"] >= 2]
    skipped = len([p for p in probes if p["status"] == "skip"])
    total = max(passes + fails, 1)

    if len(strong) >= 2:
        conf = round(min(0.96, 0.55 + 0.4 * fails / total), 2)
        return "LIKELY MISMATCH", conf, "Dua atau lebih sinyal protokol asli yang independen bertentangan dengan klaim."

    if len(done) < 4:
        conf = 0.2 if fails == 0 else 0.0
        return "INCONCLUSIVE", conf, "Hanya %d probe yang selesai. Belum cukup untuk menyimpulkan apa pun." % len(done)

    strong_pass = [p for p in done if p["status"] == "pass" and p["weight"] >= 2]
    weak_fails = [p["id"] for p in done if p["status"] == "fail" and p["weight"] < 2]

    if not strong and weak_fails and len(strong_pass) >= 4:
        # Header yang dihapus proxy dan model tanpa input gambar bukan bukti
        # penyamaran. Selama sinyal protokol kuat lolos, sebut apa adanya.
        conf = round(min(0.9, 0.55 + 0.35 * passes / total), 2)
        note = ("Tidak ada sinyal protokol kuat yang bertentangan. Probe berbobot rendah "
                "gagal (%s), hal yang wajar hilang di gateway." % ", ".join(weak_fails))
        if skipped:
            note += " %d probe tidak bisa dijalankan." % skipped
        return "NO CONTRADICTION", conf, note

    if fails == 0 and (len(strong_pass) >= 4 or len(done) >= 6):
        # Empat sinyal protokol kuat yang lolos sudah cukup untuk bilang tidak
        # ada kontradiksi. Probe yang tidak bisa dijalankan tetap disebut.
        conf = round(min(0.92, 0.52 + 0.4 * passes / total), 2)
        note = "Semua probe yang selesai konsisten dengan klaim."
        if skipped:
            note += " %d probe tidak bisa dijalankan di gateway ini." % skipped
        note += " Ini ketiadaan bukti penipuan, bukan bukti identitas."
        return "NO CONTRADICTION", conf, note

    if fails == 0:
        conf = round(min(0.75, 0.4 + 0.3 * passes / total), 2)
        return "INCONCLUSIVE", conf, ("%d probe konsisten dengan klaim dan tidak ada yang bertentangan, tapi %d probe "
                                      "lain tidak bisa dijalankan (galat upstream atau kuota). Ulangi saat endpoint "
                                      "tidak sedang dibatasi." % (len(done), skipped))

    if not strong:
        conf = round(min(0.6, 0.35 + 0.3 * passes / total), 2)
        weak = [p["id"] for p in done if p["status"] == "fail"]
        return "INCONCLUSIVE", conf, ("Tidak ada sinyal protokol kuat yang bertentangan. Yang gagal hanya probe "
                                      "berbobot rendah (%s), hal yang wajar hilang di gateway. Bukan bukti penyamaran."
                                      % ", ".join(weak))

    conf = round(min(0.85, 0.45 + 0.3 * fails / total), 2)
    return "SUSPICIOUS", conf, "Sebagian probe gagal. Baca buktinya sebelum percaya endpoint ini."

def pick_protocol(base, model, protocol):
    if protocol in ("anthropic", "openai"):
        return protocol
    hint = (base + " " + model).lower()
    return "anthropic" if ("claude" in hint or "anthropic" in hint) else "openai"


def require(payload):
    base = payload.get("base_url")
    key = payload.get("api_key")
    base = base.strip() if isinstance(base, str) else ""
    parsed = urllib.parse.urlsplit(base)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Base URL harus berisi alamat HTTP atau HTTPS")
    if parsed.username is not None or parsed.query or parsed.fragment:
        raise ValueError("Gunakan Base URL tanpa kredensial, query, atau fragmen")
    if not isinstance(key, str) or not key.strip():
        raise ValueError("API key wajib diisi")
    return base, key.strip()


def auth_variants(key):
    """Beberapa proxy menolak kalau dua header auth dikirim sekaligus."""
    return [
        {"authorization": "Bearer " + key, "x-api-key": key, "anthropic-version": "2023-06-01"},
        {"authorization": "Bearer " + key},
        {"x-api-key": key, "anthropic-version": "2023-06-01"},
        {"x-api-key": key},
    ]


# ---------------------------------------------------------------- baseline

BASELINE_FILE = HERE / "baseline.json"


def load_baseline(model):
    try:
        data = json.loads(BASELINE_FILE.read_text("utf-8"))
    except Exception:
        return None
    return data.get(model) if isinstance(data, dict) else None


def save_baseline(payload):
    base, key = require(payload)
    model = str(payload.get("model", "")).strip()
    if not model:
        raise ValueError("Nama model wajib diisi")
    protocol = pick_protocol(base, model, payload.get("protocol", "auto"))
    ep = Endpoint(base, key, model, protocol)
    tokens = {}
    for name, text in TOKEN_SAMPLES:
        n = count_prompt(ep, text)
        if n:
            tokens[name] = n
    if not tokens:
        raise ValueError("Endpoint tidak melaporkan usage, baseline tokenizer tidak bisa diambil")
    try:
        data = json.loads(BASELINE_FILE.read_text("utf-8"))
        if not isinstance(data, dict):
            data = {}
    except Exception:
        data = {}
    data[model] = {"tokens": tokens, "protocol": protocol, "at": int(time.time())}
    BASELINE_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), "utf-8")
    return {"model": model, "tokens": tokens, "protocol": protocol}


def read_baseline():
    try:
        data = json.loads(BASELINE_FILE.read_text("utf-8"))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


# ---------------------------------------------------------------- history

# Hanya alamat dan hasil. Kunci API tidak pernah masuk sini.
HISTORY = {"endpoints": [], "checks": []}
HISTORY_LOCK = threading.Lock()
HISTORY_MAX = 200


def record_history(kind, item):
    kind = {"check": "checks", "endpoint": "endpoints"}.get(kind, kind)
    with HISTORY_LOCK:
        bucket = HISTORY[kind]
        bucket.insert(0, item)
        del bucket[HISTORY_MAX:]


def read_history():
    with HISTORY_LOCK:
        return {"endpoints": list(HISTORY["endpoints"]), "checks": list(HISTORY["checks"])}


def clear_history(payload):
    kind = str(payload.get("kind", ""))
    with HISTORY_LOCK:
        if kind in HISTORY:
            HISTORY[kind] = []
        else:
            HISTORY["endpoints"] = []
            HISTORY["checks"] = []
    return read_history()


def parse_models(raw):
    data = as_json(raw)
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict):
        items = data.get("data") or data.get("models") or data.get("result") or []
        if isinstance(items, dict):
            items = items.get("data") or []
    else:
        return None
    out, seen = [], set()
    for item in items:
        if isinstance(item, dict):
            mid = item.get("id") or item.get("name") or item.get("model")
        elif isinstance(item, str):
            mid = item
        else:
            mid = None
        if mid and str(mid) not in seen:
            seen.add(str(mid))
            out.append(describe(str(mid)))
    out.sort(key=lambda m: (m["provider"], m["id"]))
    return out


def list_models(payload):
    base, key = require(payload)
    protocol = pick_protocol(base, str(payload.get("model", "")), payload.get("protocol", "auto"))

    roots = []
    for root in (api_root(base), base.rstrip("/")):
        if root not in roots:
            roots.append(root)

    tried, last = [], (0, "")
    for root in roots:
        for path in ("/v1/models", "/models"):
            for auth in auth_variants(key):
                headers = {"accept": "application/json"}
                headers.update(auth)
                st, _, raw = http_call(root + path, "GET", None, headers, 25)
                tried.append(path + " " + ("bearer" if "authorization" in auth else "x-api-key"))
                if st == 200:
                    models = parse_models(raw)
                    if models is not None:
                        record_history("endpoints", {"base_url": root, "protocol": protocol,
                                                    "count": len(models), "at": int(time.time())})
                        return {"models": models, "count": len(models), "protocol": protocol}
                    last = (200, "HTTP 200 tapi badan respons tanpa daftar model: " + snippet(raw, 120))
                    break
                last = (st, snippet(raw, 200))
                if st in (401, 403):
                    continue  # coba bentuk header lain
                break  # path atau server bermasalah, lanjut path berikutnya

    st, body = last
    raise ValueError(
        "Tidak bisa mengambil daftar model (HTTP %s). Jawaban endpoint: %s. Sudah dicoba: %s."
        % (st or "tidak terjangkau", body or "kosong", ", ".join(dict.fromkeys(tried)))
    )


PROBE_ORDER = ["shape", "echo", "identity", "error", "params", "tools", "tokenizer", "headers",
               "vision", "cache", "thinking", "reasoning", "speed"]


def run_probe(pid, fn, ep):
    started = time.time()
    try:
        result = fn(ep)
    except Exception as exc:
        result = rec(pid, pid, "skip", "probe gagal: %s" % exc)
    result["ms"] = int((time.time() - started) * 1000)
    emit("probe", result)
    return result


def _thread_probe(sink, pid, fn, ep):
    # setiap worker punya sink sendiri
    _CTX.sink = sink
    emit("start", {"id": pid, "status": "run"})
    return run_probe(pid, fn, ep)


def run_check(payload, sink=None):
    _CTX.sink = sink
    base, key = require(payload)
    model = str(payload.get("model", "")).strip()
    if not model:
        raise ValueError("Nama model wajib diisi")

    started = time.time()
    auto = payload.get("protocol", "auto") == "auto"
    protocol = pick_protocol(base, model, payload.get("protocol", "auto"))
    ep = Endpoint(base, key, model, protocol)

    emit("start", {"id": "shape", "status": "run"})
    shape = run_probe("shape", probe_shape, ep)
    if shape["status"] == "skip" and auto:
        other = "openai" if protocol == "anthropic" else "anthropic"
        emit("fallback", "Protokol %s tidak menjawab. Mencoba %s." % (protocol, other))
        candidate = Endpoint(base, key, model, other)
        alternative = run_probe("shape", probe_shape, candidate)
        if alternative["status"] != "skip":
            ep, shape, protocol = candidate, alternative, other
        else:
            emit("probe", shape)
    emit("protocol", protocol)

    plan = [("echo", probe_echo), ("identity", probe_identity), ("error", probe_error),
            ("params", probe_params), ("tools", probe_tools), ("tokenizer", probe_tokenizer),
            ("headers", probe_headers), ("vision", probe_vision), ("speed", probe_speed)]
    if protocol == "anthropic":
        plan += [("cache", probe_cache), ("thinking", probe_thinking)]
    else:
        plan += [("reasoning", probe_reasoning)]

    found = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(_thread_probe, sink, pid, fn, ep) for pid, fn in plan]
        for future in as_completed(futures):
            result = future.result()
            found[result["id"]] = result

    probes = [shape] + [found[pid] for pid, _ in plan if pid in found]
    probes.sort(key=lambda p: PROBE_ORDER.index(p["id"]) if p["id"] in PROBE_ORDER else 99)

    limited = [p for p in probes if "429" in (p.get("detail") or "")]
    rated = verdict(probes)
    if len(limited) >= max(4, len(probes) // 2) and all(p["status"] == "skip" for p in limited):
        # Hampir semua probe kena batas kuota. Angka apa pun di sini menyesatkan.
        rated = ("INCONCLUSIVE", 0.0,
                 "Endpoint membatasi permintaan (HTTP 429) di %d probe. Kuota habis atau "
                 "rate limit terlalu ketat; coba lagi setelah jeda." % len(limited))
        name, confidence, summary = rated
    else:
        name, confidence, summary = rated
    meta = describe(model)
    lat = sorted(ep.timings)
    latency_ms = int(lat[len(lat) // 2] * 1000) if lat else None
    result = {
        "claimed": model,
        "provider": meta["provider"],
        "logo": meta["logo"],
        "protocol": protocol,
        "verdict": name,
        "confidence": confidence,
        "summary": summary,
        "probes": probes,
        "latency_ms": latency_ms,
        "tps": ep.tps,
        "calls": len(ep.timings),
        "elapsed_s": round(time.time() - started, 1),
        "notes": [
            "Tidak ada baseline resmi yang dibandingkan. Vonis bersandar pada perilaku protokol asli, bukan pada pembanding.",
            "Proxy yang meneruskan request ke provider asli akan lolos sebagian besar probe. Itu batas metode ini.",
        ],
    }
    record_history("check", {
        "base_url": base,
        "model": model,
        "verdict": name,
        "confidence": confidence,
        "protocol": protocol,
        "latency_ms": latency_ms,
        "tps": ep.tps,
        "at": int(time.time()),
    })
    return result


# ---------------------------------------------------------------- jobs

JOBS = {}
JOBS_LOCK = threading.Lock()


def start_job(payload):
    require(payload)
    if not str(payload.get("model", "")).strip():
        raise ValueError("Nama model wajib diisi")
    jid = uuid.uuid4().hex[:12]
    with JOBS_LOCK:
        JOBS[jid] = {"events": [], "done": False, "result": None, "error": None, "t0": time.time()}
        if len(JOBS) > 40:
            for old in sorted(JOBS, key=lambda k: JOBS[k]["t0"])[: len(JOBS) - 40]:
                JOBS.pop(old, None)
    threading.Thread(target=_run_job, args=(jid, payload), daemon=True).start()
    return jid


def _run_job(jid, payload):
    def sink(kind, data):
        with JOBS_LOCK:
            job = JOBS.get(jid)
            if job is None:
                return
            job["events"].append({
                "n": len(job["events"]),
                "t": round(time.time() - job["t0"], 1),
                "kind": kind,
                "text": data if isinstance(data, str) else "",
                "probe": data if isinstance(data, dict) else None,
            })

    stop = threading.Event()

    def ticker():
        # denyut supaya halaman tidak terlihat beku saat endpoint lambat
        while not stop.wait(1.0):
            sink("tick", {})

    threading.Thread(target=ticker, daemon=True).start()
    try:
        result = run_check(payload, sink)
        with JOBS_LOCK:
            JOBS[jid]["result"] = result
    except Exception as exc:
        with JOBS_LOCK:
            JOBS[jid]["error"] = str(exc)
    finally:
        stop.set()
        with JOBS_LOCK:
            JOBS[jid]["done"] = True


def read_job(payload):
    jid = str(payload.get("id", ""))
    after = int(payload.get("after") or 0)
    with JOBS_LOCK:
        job = JOBS.get(jid)
        if job is None:
            raise ValueError("Job tidak ditemukan atau sudah kedaluwarsa")
        events = job["events"][after:]
        return {"events": events, "next": after + len(events), "done": job["done"],
                "result": job["result"], "error": job["error"]}


# ---------------------------------------------------------------- server

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        print("%s %s" % (self.address_string(), fmt % args))

    def send_bytes(self, status, body, ctype):
        self.send_response(status)
        self.send_header("content-type", ctype)
        self.send_header("content-length", str(len(body)))
        self.send_header("cache-control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        files = {"/": ("index.html", "text/html; charset=utf-8"),
                 "/style.css": ("style.css", "text/css; charset=utf-8"),
                 "/app.js": ("app.js", "text/javascript; charset=utf-8"),
                 "/logo.svg": ("logo.svg", "image/svg+xml")}
        if path in files:
            name, ctype = files[path]
            target = HERE / name
            if target.exists():
                return self.send_bytes(200, target.read_bytes(), ctype)
        if path.startswith("/logos/") and path.count("/") == 2:
            name = path.rsplit("/", 1)[-1]
            target = HERE / "logos" / name
            if re.fullmatch(r"[a-z0-9.\-]+\.svg", name) and target.exists():
                return self.send_bytes(200, target.read_bytes(), "image/svg+xml")
        self.send_bytes(404, b"not found", "text/plain")

    def do_POST(self):
        route = self.path.split("?")[0]
        if route not in ("/api/check", "/api/models", "/api/job", "/api/history", "/api/baseline"):
            return self.send_bytes(404, b"not found", "text/plain")
        self.close_connection = True
        port = self.server.server_port
        host = self.headers.get("Host", "").lower()
        if host not in {"127.0.0.1:%d" % port, "localhost:%d" % port} or (
                "Origin" in self.headers and self.headers["Origin"] != "http://" + host):
            return self.send_bytes(403, b'{"error":"Origin tidak diizinkan"}', "application/json")
        if self.headers.get_content_type() != "application/json":
            return self.send_bytes(415, b'{"error":"Gunakan application/json"}', "application/json")
        try:
            length = int(self.headers.get("content-length") or 0)
            if not 0 < length <= 65536:
                raise ValueError("Ukuran request tidak valid (maksimum 64 KiB)")
            raw = self.rfile.read(length)
            payload = json.loads(raw.decode("utf-8", "replace") or "{}")
            if not isinstance(payload, dict):
                raise ValueError("Payload harus berupa objek JSON")
            if route == "/api/models":
                result = list_models(payload)
            elif route == "/api/history":
                result = clear_history(payload) if payload.get("clear") else read_history()
            elif route == "/api/baseline":
                result = save_baseline(payload) if payload.get("save") else {"baseline": read_baseline()}
            elif route == "/api/job":
                result = read_job(payload)
            else:
                result = {"job": start_job(payload)}
            self.send_bytes(200, json.dumps(result).encode(), "application/json")
        except ValueError as exc:
            self.send_bytes(400, json.dumps({"error": str(exc)}).encode(), "application/json")
        except Exception as exc:
            self.send_bytes(500, json.dumps({"error": "probe gagal: %s" % exc}).encode(), "application/json")


def cli(argv):
    flags = {"--key": os.environ.get("FATHOM_API_KEY", "")}
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg in ("--base-url", "--key", "--model", "--protocol") and i + 1 < len(argv):
            flags[arg] = argv[i + 1]
            i += 2
            continue
        i += 1
    if "--update" in argv:
        try:
            done = refresh_all(force=True)
            print(json.dumps({
                "updated": done,
                "providers": len(PROVIDER_NAMES),
                "models": sum(len(p["models"]) for p in
                              json.loads(MODELS_FILE.read_text("utf-8"))["providers"].values()),
                "fingerprints": len(FINGERPRINTS),
            }, indent=2))
            return 0
        except (ValueError, OSError, KeyError) as exc:
            print(json.dumps({"error": str(exc)}))
            return 2
    if "--baseline" in argv:
        try:
            print(json.dumps(save_baseline({"base_url": flags.get("--base-url", ""),
                                            "api_key": flags.get("--key", ""),
                                            "model": flags.get("--model", ""),
                                            "protocol": flags.get("--protocol", "auto")}), indent=2))
            return 0
        except ValueError as exc:
            print(json.dumps({"error": str(exc)}))
            return 2
    if "--models" in argv:
        try:
            print(json.dumps(list_models({"base_url": flags.get("--base-url", ""),
                                          "api_key": flags.get("--key", ""),
                                          "protocol": flags.get("--protocol", "auto")}), indent=2))
            return 0
        except ValueError as exc:
            print(json.dumps({"error": str(exc)}))
            return 2
    if "--check" not in argv:
        print(__doc__.strip())
        return 0
    try:
        result = run_check({"base_url": flags.get("--base-url", ""),
                            "api_key": flags.get("--key", ""),
                            "model": flags.get("--model", ""),
                            "protocol": flags.get("--protocol", "auto")})
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}))
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result["verdict"] == "NO CONTRADICTION" else 1


if __name__ == "__main__":
    if len(sys.argv) > 1:
        raise SystemExit(cli(sys.argv[1:]))
    print("Fathom di http://127.0.0.1:%d" % PORT)
    auto_update()
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()