#!/usr/bin/env python3
"""A stand-in for llm-server that speaks the same OpenAI-compatible API, for trying out the app.

It calls every tool it is offered, then answers with the sentence from the results that shares the most
words with the question. Replies are repeatable, so it shows how the app behaves and says nothing about
how well a real model answers. ``POST /behaviour`` makes it slow or unavailable.
"""

import json
import math
import re
import sys
import time
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

NOT_FOUND = "The provided data is not sufficient to answer this question."
STOPWORDS = set(
    "a an and are as at be by did do does for from had has have how in is it its of on or s that the this "
    "to was were what when where which who why will with you your".split()
)
behaviour = {"mode": "normal", "seconds": 0.0}


def words(text: str) -> list[str]:
    return [w for w in re.findall(r"\w+", text.lower()) if w not in STOPWORDS]


def embed(text: str, size: int = 256) -> list[float]:
    vector = [0.0] * size
    for word in words(text):
        vector[zlib.crc32(word.encode()) % size] += 1.0
    length = math.sqrt(sum(v * v for v in vector)) or 1.0
    return [v / length for v in vector]


def as_text(content: object) -> str:
    if isinstance(content, list):
        return " ".join(part.get("text", "") for part in content if isinstance(part, dict))
    return content if isinstance(content, str) else ""


def strings_in(value: object) -> list[str]:
    if isinstance(value, str):
        try:
            return strings_in(json.loads(value))
        except ValueError:
            return [value]
    if isinstance(value, list):
        return [s for item in value for s in strings_in(item)]
    if isinstance(value, dict):
        return [s for item in value.values() for s in strings_in(item)]
    return [str(value)]


def argument_for(schema: dict, question: str) -> object:
    return {"integer": 1, "number": 1, "boolean": True, "array": [], "object": {}}.get(schema.get("type"), question)


def best_sentence(question: str, passages: list[str]) -> str:
    wanted = set(words(question))
    sentences = [s.strip() for p in passages for s in re.split(r"(?<=[.!?])\s+", p.replace("\n", " ")) if s.strip()]
    best = max(sentences, key=lambda s: len(wanted & set(words(s))), default="")
    return best if len(wanted & set(words(best))) >= 2 else ""


def reply_to(request: dict) -> dict:
    messages = request.get("messages", [])
    last_user = max((i for i, m in enumerate(messages) if m["role"] == "user"), default=-1)
    question = as_text(messages[last_user].get("content")) if last_user >= 0 else ""
    results = [as_text(m.get("content")) for m in messages[last_user + 1:] if m["role"] == "tool"]
    tools = [t["function"] for t in request.get("tools") or []]

    if tools and not results:
        calls = []
        for number, tool in enumerate(tools):
            schema = tool.get("parameters") or {}
            properties = schema.get("properties", {})
            arguments = {n: argument_for(properties.get(n, {}), question) for n in schema.get("required", [])}
            calls.append({"id": f"call_{number}", "type": "function",
                          "function": {"name": tool["name"], "arguments": json.dumps(arguments)}})
        return {"role": "assistant", "content": None, "tool_calls": calls}
    if results:
        sentence = best_sentence(question, [s for r in results for s in strings_in(r)])
        return {"role": "assistant", "content": f'According to the document: "{sentence}"' if sentence else NOT_FOUND}
    return {"role": "assistant", "content": "Summary: " + " ".join(question.split())[-600:]}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def respond(self, status: int, body: dict) -> None:
        payload = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def stream(self, completion: dict) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Connection", "close")
        self.end_headers()
        choice = completion["choices"][0]
        message = dict(choice["message"])
        if calls := message.get("tool_calls"):
            message["tool_calls"] = [{"index": i, **call} for i, call in enumerate(calls)]
        pieces = re.findall(r"\S+\s*", message["content"]) if message["content"] else [None]
        for number, piece in enumerate(pieces):
            delta = {**message, "content": piece} if number == 0 else {"content": piece}
            self.send_chunk(completion, delta, None)
        self.send_chunk(completion, {}, choice["finish_reason"])
        self.wfile.write(b"data: [DONE]\n\n")
        self.close_connection = True

    def send_chunk(self, completion: dict, delta: dict, finish: str | None) -> None:
        chunk = {**completion, "object": "chat.completion.chunk",
                 "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
        chunk.pop("usage")
        self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
        self.wfile.flush()

    def do_GET(self) -> None:
        self.respond(200, {"status": "ok"}) if self.path == "/health" else self.respond(404, {"error": "not found"})

    def do_POST(self) -> None:
        request = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        if self.path == "/behaviour":
            behaviour.update(mode=request["mode"], seconds=float(request.get("seconds", 0)))
            return self.respond(200, behaviour)
        if behaviour["mode"] == "down":
            return self.respond(503, {"error": {"message": "model unavailable", "type": "server_error"}})

        if self.path == "/v1/embeddings":
            inputs = request["input"] if isinstance(request["input"], list) else [request["input"]]
            data = [{"object": "embedding", "index": i, "embedding": embed(t)} for i, t in enumerate(inputs)]
            return self.respond(200, {"object": "list", "data": data, "model": "stub",
                                      "usage": {"prompt_tokens": 1, "total_tokens": 1}})
        if self.path == "/v1/chat/completions":
            if behaviour["mode"] == "slow":
                time.sleep(behaviour["seconds"])
            message = reply_to(request)
            completion = {
                "id": "chatcmpl-stub", "object": "chat.completion", "created": int(time.time()), "model": "stub",
                "choices": [{"index": 0, "message": message,
                             "finish_reason": "tool_calls" if message.get("tool_calls") else "stop"}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            }
            return self.stream(completion) if request.get("stream") else self.respond(200, completion)
        self.respond(404, {"error": {"message": f"unknown path {self.path}", "type": "invalid_request_error"}})


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Handler).serve_forever()
