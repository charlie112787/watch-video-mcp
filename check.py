"""Check a running server the way Gemini would use it. Needs only Python.

python check.py https://watch.example.com/SECRET                 -> lists the tools
python check.py https://watch.example.com/SECRET POST_LINK       -> also reads one post and saves the pictures Gemini would get
"""
import base64, json, sys, time, urllib.error, urllib.request


def call(url, method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(url, body, {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
                                             "User-Agent": "watch-video-check"})
    with urllib.request.urlopen(req, timeout=180) as r:
        reply = json.load(r)
    if "error" in reply:
        sys.exit(f"FAILED: {reply['error']}")
    return reply["result"]


def main():
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    sys.stdout.reconfigure(encoding="utf-8")
    url = sys.argv[1]
    try:
        tools = [t["name"] for t in call(url, "tools/list", {})["tools"]]
    except urllib.error.HTTPError as e:
        sys.exit(f"FAILED: HTTP {e.code}." + (" The secret part of the address is wrong or missing." if e.code == 404 else ""))
    except urllib.error.URLError as e:
        sys.exit(f"FAILED: cannot reach the server ({e.reason}).")
    print("OK, tools:", ", ".join(tools))
    if len(sys.argv) == 3:
        t = time.time(); result = call(url, "tools/call", {"name": "watch_video", "arguments": {"url": sys.argv[2]}})
        print(f"--- {time.time() - t:.1f} s"); print(result["content"][0]["text"])
        if result.get("isError"):
            sys.exit(1)
        for part in result["content"][1:]:
            name = part["resource"]["uri"].rsplit("/", 1)[-1]
            if name not in ("photo_wall.jpg", "all_items.jpg", "picture.jpg"): continue
            with open(name, "wb") as f:
                f.write(base64.b64decode(part["resource"]["blob"]))
            print("--- saved", name)


main()
