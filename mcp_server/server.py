#!/usr/bin/env python3
"""
The experiment agent's MCP server (laptop, stdio). It forwards each tool call to lab mode on the Pi with the token,
saves what comes back into the agent's data folder, and returns file paths and the pose, never image bytes.

    LAB_URL=http://raspberrypi:8095  LAB_TOKEN_FILE=<outside the agent's folder>  AGENT_DATA=<the agent's data/>
    python mcp_server/server.py

Tools: photo(cam), look(base_angle), hover(x, y). This file is never copied into the agent's repo.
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
                          "data/ with its pose. Refused while the arm has to rest.")
    def look(base_angle: float) -> dict:
        return look_tool(base_angle, url, token, data)

    @srv.tool(description="Move the hand to the grab's hover above the table spot (x, y) (table frame, mm), then "
                          "one raw photo from every camera, each saved into data/ with its pose. Refused for spots "
                          "where the arm would come too low, and while the arm has to rest.")
    def hover(x: float, y: float) -> dict:
        return hover_tool(x, y, url, token, data)

    srv.run("stdio")


if __name__ == "__main__":
    main()
