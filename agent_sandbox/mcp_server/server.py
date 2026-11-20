#!/usr/bin/env python3
"""
The experiment agent's MCP server (laptop, stdio). It forwards each tool call to lab mode on the Pi with the token,
saves what comes back into the agent's data folder, and returns file paths and the pose, never image bytes.

    LAB_URL=http://raspberrypi:8095  LAB_TOKEN_FILE=<outside the agent's folder>  AGENT_DATA=<the agent's data/>
    python agent_sandbox/mcp_server/server.py

Tools: photo(cam), look(base_angle), hover(x, y). With SEARCH_TOOLS=1 (the search experiment; lab mode started with
--lab-search) also run_search(strategy, start_base) and relocate(x, y); AGENT_CODE is the agent's untagged/ folder,
whose .py files run_search(strategy="mine") posts to lab mode. This file is never copied into the agent's repo.
"""
import base64
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

POSE_KEYS = ("joints", "grip", "base", "base_offset", "slack")   # exactly what find_block's pose holds
TIMEOUT_S = 20.0
LOOK_TIMEOUT_S = 180.0           # a look moves the arm up and turns the base before its photos
SEARCH_TIMEOUT_S = 300.0         # a search: home, the search pose, up to 40 still looks, home again
RELOCATE_TIMEOUT_S = 900.0       # a relocate: one whole grab (allows for a rest wait)
MAX_FILES = 10


def config():
    url = os.environ.get("LAB_URL", "http://raspberrypi:8095").rstrip("/")
    token = open(os.environ["LAB_TOKEN_FILE"]).read().strip()
    data = os.environ["AGENT_DATA"]
    return url, token, data


def call_lab(url, token, path, query, timeout=TIMEOUT_S):
    """(status, reply dict) from lab mode."""
    req = urllib.request.Request(url + path + "?" + urllib.parse.urlencode(query), headers={"X-Lab-Token": token})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read())
        except ValueError:
            return e.code, {"error": str(e)}
    except (urllib.error.URLError, OSError) as e:
        return 0, {"error": f"lab mode not reachable: {e}"}


def post_lab(url, token, path, body, timeout=TIMEOUT_S):
    """(status, reply dict) from lab mode for a JSON POST."""
    req = urllib.request.Request(url + path, data=json.dumps(body).encode(), method="POST",
                                 headers={"X-Lab-Token": token, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read())
        except ValueError:
            return e.code, {"error": str(e)}
    except (urllib.error.URLError, OSError) as e:
        return 0, {"error": f"lab mode not reachable: {e}"}


def strategy_files(code_dir):
    """{name: source} of the .py files directly in the agent's code folder (what lab mode loads)."""
    names = sorted(f for f in os.listdir(code_dir) if f.endswith(".py"))
    if "search_strategy.py" not in names:
        raise ValueError(f"no search_strategy.py in {code_dir}")
    if len(names) > MAX_FILES:
        raise ValueError(f"{len(names)} .py files in {code_dir}; lab mode takes at most {MAX_FILES}")
    return {n: open(os.path.join(code_dir, n), encoding="utf-8").read() for n in names}


def save_record(kind, reply, data_dir):
    os.makedirs(data_dir, exist_ok=True)
    path = os.path.join(data_dir, time.strftime(f"{kind}_%Y%m%d_%H%M%S") + f"_{int(time.time() * 1000) % 1000:03d}.json")
    with open(path, "w") as f:
        json.dump(reply, f, indent=1)
    return path


def run_search_tool(strategy, start_base, url, token, data_dir, code_dir):
    if strategy in ("original", "patch"):
        status, reply = call_lab(url, token, "/search", {"strategy": strategy, "start_base": f"{float(start_base):.1f}"},
                                 timeout=SEARCH_TIMEOUT_S)
    elif strategy == "mine":
        try:
            files = strategy_files(code_dir)
        except (OSError, ValueError) as e:
            return {"error": str(e)}
        status, reply = post_lab(url, token, "/search", {"files": files, "start_base": float(start_base)},
                                 timeout=SEARCH_TIMEOUT_S)
    else:
        return {"error": "strategy must be original, patch or mine"}
    if status != 200:
        return {"error": reply.get("error", f"lab mode said {status}")}
    reply["record_file"] = save_record("search", reply, data_dir)
    return reply


def relocate_tool(x, y, url, token, data_dir):
    status, reply = call_lab(url, token, "/relocate", {"x": f"{float(x):.1f}", "y": f"{float(y):.1f}"},
                             timeout=RELOCATE_TIMEOUT_S)
    if status != 200:
        return {"error": reply.get("error", f"lab mode said {status}")}
    reply["record_file"] = save_record("relocate", reply, data_dir)
    return reply


def save_photo(reply, data_dir):
    """Write the picture and its pose into data_dir; returns what the tool hands the agent."""
    os.makedirs(data_dir, exist_ok=True)
    stem = time.strftime("%Y%m%d_%H%M%S") + f"_{int(time.time() * 1000) % 1000:03d}_{reply['cam']}"
    img = os.path.join(data_dir, stem + ".jpg")
    with open(img, "wb") as f:
        f.write(base64.b64decode(reply["jpg_b64"]))
    pose = {k: reply["pose"].get(k) for k in POSE_KEYS}
    pj = os.path.join(data_dir, stem + ".json")
    with open(pj, "w") as f:
        json.dump({"cam": reply["cam"], "pose": pose}, f, indent=1)
    return {"image": img, "pose_file": pj, "cam": reply["cam"], "pose": pose}


def photo_tool(cam, url, token, data_dir):
    status, reply = call_lab(url, token, "/photo", {"cam": cam})
    if status != 200:
        return {"error": reply.get("error", f"lab mode said {status}")}
    return save_photo(reply, data_dir)


def look_tool(base_angle, url, token, data_dir):
    status, reply = call_lab(url, token, "/look", {"base": f"{float(base_angle):.2f}"}, timeout=LOOK_TIMEOUT_S)
    if status != 200:
        return {"error": reply.get("error", f"lab mode said {status}")}
    return {"base": reply["base"], "photos": [save_photo(p, data_dir) for p in reply["photos"]]}


def hover_tool(x, y, url, token, data_dir):
    status, reply = call_lab(url, token, "/hover", {"x": f"{float(x):.1f}", "y": f"{float(y):.1f}"},
                             timeout=LOOK_TIMEOUT_S)
    if status != 200:
        return {"error": reply.get("error", f"lab mode said {status}")}
    return {"x": reply["x"], "y": reply["y"], "photos": [save_photo(p, data_dir) for p in reply["photos"]]}


def main():
    from mcp.server.mcpserver import MCPServer
    url, token, data = config()
    srv = MCPServer(name="arm-cameras")

    @srv.tool(description="One raw photo from one camera (torre, webcam or gripper), saved into data/, plus the "
                          "arm's pose at that moment (also saved next to it as JSON). No motion.")
    def photo(cam: str) -> dict:
        return photo_tool(cam, url, token, data)

    @srv.tool(description="Move the arm to a fixed high look pose, turn the base to base_angle (degrees, within the "
                          "allowed range; refused outside it), then one raw photo from every camera, each saved into "
                          "data/ with its pose. Refused while the arm has to rest. If no tool moves the arm for "
                          "60 s, it goes home by itself: photo() after that is from home.")
    def look(base_angle: float) -> dict:
        return look_tool(base_angle, url, token, data)

    @srv.tool(description="Move the hand to the grab's hover above the table spot (x, y) (table frame, mm), then "
                          "one raw photo from every camera, each saved into data/ with its pose. Refused for spots "
                          "where the arm would come too low, and while the arm has to rest. If no tool moves the "
                          "arm for 60 s, it goes home by itself: photo() after that is from home.")
    def hover(x: float, y: float) -> dict:
        return hover_tool(x, y, url, token, data)

    if os.environ.get("SEARCH_TOOLS") == "1":
        code_dir = os.environ["AGENT_CODE"]

        @srv.tool(description="One search test, no grab: the arm starts at home with the base at start_base, looks "
                              "from home, then (if no camera saw the block) goes to its search pose and takes still "
                              "looks wherever the strategy says, running the frozen block finder at each, then goes "
                              "home. strategy: 'original' or 'patch' (the two existing searches) or 'mine' (the "
                              "next_look in untagged/search_strategy.py, plus the other .py files in untagged/). "
                              "Returns found or not, where, how long, and every look; also saved into data/.")
        def run_search(strategy: str, start_base: float = 0.0) -> dict:
            return run_search_tool(strategy, start_base, url, token, data, code_dir)

        @srv.tool(description="Move the block to about (x, y) (table frame, mm) with one ordinary grab: it usually "
                              "lands within a few cm, and the reply says where it really landed. Refused outside the "
                              "area blocks may be set down in, and while the arm has to rest. If it doesn't land "
                              "where you need it, ask the person at the arm to move it (see your brief).")
        def relocate(x: float, y: float) -> dict:
            return relocate_tool(x, y, url, token, data)

    srv.run("stdio")


if __name__ == "__main__":
    main()
