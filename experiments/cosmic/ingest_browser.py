"""Turn a saved built-in-browser javascript_tool result (the harness spills big results to a file) into text."""
import json
import sys


def browser_text(path: str) -> str:
    raw = json.load(open(path))
    s = raw[0]["text"] if isinstance(raw, list) else raw
    end = s.rfind('"')
    return json.loads(s[: end + 1]) if s.startswith('"') else s


if __name__ == "__main__":
    print(browser_text(sys.argv[1])[:500])
