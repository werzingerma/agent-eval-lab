"""Local chat API. No redirects, proxies, downloads or configurable hosts."""

import json
import re
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException

OPTIONS = {"temperature": 0, "seed": 42, "num_ctx": 8192, "num_predict": 1536}


def request(path: str, seconds: float, body: dict | None = None) -> dict:
    if seconds <= 0:
        raise TimeoutError("Zeitbudget für das Modell aufgebraucht")
    conn = HTTPConnection("127.0.0.1", 11434, timeout=seconds)
    try:
        if body is None:
            conn.request("GET", path)
        else:
            conn.request(
                "POST", path, json.dumps(body).encode(), {"Content-Type": "application/json"}
            )
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f"Ollama {path} meldet HTTP {response.status}")
        raw = response.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            raise ValueError("Ollama-Antwort zu groß")
        result = json.loads(raw)
        if not isinstance(result, dict):
            raise TypeError("Ungültige Ollama-Antwort")
        return result
    except (HTTPException, OSError) as exc:
        raise ValueError(f"Ollama auf 127.0.0.1:11434 prüfen ({type(exc).__name__})") from exc
    finally:
        conn.close()


@dataclass(frozen=True)
class Ollama:
    name: str
    digest: str
    seconds: int

    @classmethod
    def connect(cls, name: str, seconds: int):
        if (
            not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._/-]*(:[a-zA-Z0-9._-]+)?", name)
            or "cloud" in name.lower()
        ):
            raise ValueError("Bitte einen lokalen Ollama-Modellnamen angeben")
        if ":" not in name:
            name += ":latest"
        for item in request("/api/tags", 10)["models"]:
            if item["name"] == name:
                digest = item["digest"]
                if (
                    item.get("remote_host")
                    or item.get("remote_model")
                    or not re.fullmatch(r"[0-9a-f]{64}", digest)
                ):
                    raise ValueError("Lokales Modell mit gültiger Prüfsumme benötigt")
                return cls(name, digest, seconds)
        raise ValueError(f"Modell fehlt in Ollama. Zuerst ollama pull {name} ausführen.")

    def chat(self, messages: list[dict], schema: dict | None, timeout: float) -> tuple[dict, dict]:
        result = request(
            "/api/chat",
            timeout,
            {
                "model": self.name,
                "messages": messages,
                **({"format": schema} if schema else {}),
                "stream": False,
                "options": OPTIONS,
            },
        )
        if result.get("done") is not True or result.get("done_reason") == "length":
            raise ValueError("Abgebrochene Modellantwort oder Tokenlimit erreicht")
        raw = result["message"]["content"]
        if schema:
            content = json.loads(raw)
            if not isinstance(content, dict) or set(content) != set(schema["required"]):
                raise ValueError("Unerwartetes Antwortformat des Modells")
        else:
            block = re.search(
                r"```(?:javascript|js|mjs)?[ \t]*\r?\n(.*?)\r?\n```", raw, re.DOTALL | re.IGNORECASE
            )
            content = {"content": block[1] if block else raw}
        usage = {k: result.get(k) for k in ("prompt_eval_count", "eval_count")}
        return content, usage
