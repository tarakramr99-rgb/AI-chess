"""Talk to a model and get back JSON that fits a schema. Standard library only."""
import copy
import json
import re
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request

TIMEOUT = 180


class ProviderError(Exception):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):  # a redirect could carry your key to another address
        return None


_open = urllib.request.build_opener(_NoRedirect).open


def check(schema, v, where="reply"):
    """Raise ValueError unless v fits the schema (the small part of JSON Schema this game uses)."""
    t = schema.get("type")
    ok = {"object": isinstance(v, dict), "array": isinstance(v, list), "string": isinstance(v, str), "boolean": isinstance(v, bool),
          "integer": isinstance(v, int) and not isinstance(v, bool), "number": isinstance(v, (int, float)) and not isinstance(v, bool)}
    if t and not ok[t]:
        raise ValueError("%s must be of type %s" % (where, t))
    if "enum" in schema and v not in schema["enum"]:
        raise ValueError("%s must be one of %s" % (where, schema["enum"]))
    if t == "object":
        for k in schema.get("required", []):
            if k not in v:
                raise ValueError("%s is missing %s" % (where, k))
        for k, s in schema["properties"].items():
            if k in v:
                check(s, v[k], k)
    if t == "array":
        for x in v:
            check(schema["items"], x, where + " item")


def strict(schema):
    """The form that both Anthropic and OpenAI accept: closed objects, no number or length limits."""
    s = {k: copy.deepcopy(v) for k, v in schema.items() if k not in ("minimum", "maximum", "maxItems")}
    if s.get("type") == "object":
        s["properties"] = {k: strict(v) for k, v in s["properties"].items()}
        s["required"], s["additionalProperties"] = list(s["properties"]), False
    if s.get("type") == "array":
        s["items"] = strict(s["items"])
    return s


def find_json(text):
    """Small models wrap JSON in other text. Take the last complete object."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    try:
        return json.loads(text)
    except ValueError:
        pass
    dec, i, best = json.JSONDecoder(), text.find("{"), None
    while i >= 0:
        try:
            best, end = dec.raw_decode(text, i)
            i = text.find("{", end)
        except ValueError:
            i = text.find("{", i + 1)
    if not isinstance(best, dict):
        raise ValueError("the reply was not JSON")
    return best


def post(url, body, headers, name):
    req = urllib.request.Request(url, json.dumps(body).encode(), dict(headers, **{"Content-Type": "application/json", "User-Agent": "ai-chess"}))
    try:
        with _open(req, timeout=TIMEOUT) as r:
            return json.loads(r.read(20_000_000))
    except urllib.error.HTTPError as e:
        msg = e.read(3000).decode("utf-8", "replace")
        try:
            j = json.loads(msg)
            err = j.get("error", j)
            msg = err.get("message", msg) if isinstance(err, dict) else str(err)
        except (ValueError, AttributeError):
            pass
        why = {401: "The key was refused. ", 403: "Access was refused. ", 404: "The model or address was not found. ",
               429: "Too many requests, or no credit left. "}.get(e.code, "")
        x = ProviderError("%s: %s%s (HTTP %d)" % (name, why, msg[:300], e.code))
        x.code = e.code
        raise x
    except (urllib.error.URLError, OSError) as e:
        raise ProviderError("%s cannot be reached: %s" % (name, getattr(e, "reason", e)))
    except ValueError:
        raise ProviderError("%s sent an unreadable reply." % name)


def claude_code(c, model, system, prompt, schema):
    if not shutil.which("claude"):
        raise ProviderError("Claude Code is not installed. See Setup.")
    cmd = ["claude", "-p", "--model", model, "--safe-mode", "--tools", "", "--json-schema", json.dumps(schema), "--output-format", "json",
           "--no-session-persistence", "--max-budget-usd", "0.6", "--system-prompt", system]
    with tempfile.TemporaryDirectory() as t:
        try:
            p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, cwd=t, timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            raise ProviderError("Claude Code took longer than 3 minutes.")
    try:
        r = json.loads(p.stdout)
    except ValueError:
        raise ProviderError("Claude Code gave no usable reply: " + (p.stderr or p.stdout)[-300:])
    if r.get("is_error") or not isinstance(r.get("structured_output"), dict):
        raise ProviderError("Claude Code: " + str(r.get("result") or r.get("subtype"))[:300])
    return r["structured_output"], float(r.get("total_cost_usd") or 0)


def anthropic(c, model, system, prompt, schema):
    if not c["key"]:
        raise ProviderError("The Anthropic API key is missing. Add it in Setup.")
    r = post(c["url"] + "/messages", {
        "model": model, "max_tokens": 16000, "system": system, "messages": [{"role": "user", "content": prompt}],
        "output_config": {"format": {"type": "json_schema", "schema": strict(schema)}}},
        {"x-api-key": c["key"], "anthropic-version": "2026-10-21"}, "Anthropic")
    if r.get("stop_reason") in ("refusal", "max_tokens"):
        raise ProviderError("Anthropic: the reply stopped early (%s)." % r["stop_reason"])
    return find_json("".join(b.get("text", "") for b in r.get("content", []) if b.get("type") == "text")), 0


def openai(c, model, system, prompt, schema):
    if not c["url"]:
        raise ProviderError("The address of the service is missing. Add it in Setup.")
    if not c["key"] and c["id"] == "openai":
        raise ProviderError("The OpenAI API key is missing. Add it in Setup.")
    head = {"Authorization": "Bearer " + c["key"]} if c["key"] else {}
    body = {"model": model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "response_format": {"type": "json_schema", "json_schema": {"name": "move", "strict": True, "schema": strict(schema)}}}
    try:
        r = post(c["url"] + "/chat/completions", body, head, c["name"])
    except ProviderError as e:
        if getattr(e, "code", 0) not in (400, 422):
            raise
        # The service or model has no schema support: ask in words instead.
        del body["response_format"]
        body["messages"][0]["content"] += "\nReply with ONE JSON object only, no other text, that fits this JSON schema:\n" + json.dumps(strict(schema))
        r = post(c["url"] + "/chat/completions", body, head, c["name"])
    try:
        return find_json(r["choices"][0]["message"]["content"] or ""), 0
    except (KeyError, IndexError, TypeError):
        raise ProviderError("%s sent an unexpected reply." % c["name"])


CALL = {"claude-code": claude_code, "anthropic": anthropic, "openai": openai}


def ask(c, model, system, prompt, schema):
    """One valid answer and its list-price cost (0 if unknown). Tries once more if the answer does not fit."""
    cost, more = 0, ""
    for _ in range(2):
        try:
            v, usd = CALL[c["kind"]](c, model, system, prompt + more, schema)
            cost += usd
            check(schema, v)
            return v, cost
        except ValueError as e:
            more = "\n\nYour previous reply was not usable: %s. Reply again and follow the format exactly." % e
            why = str(e)
    raise ProviderError("%s did not follow the answer format: %s" % (model, why))
