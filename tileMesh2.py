import os
import json
import requests
import re
import numpy as np

API_KEY = "YOUR_KEY"
URI = "/v1/3dtiles/root.json"
ROOT_URL = f"https://tile.googleapis.com{URI}?key={API_KEY}"


tile_counter = 0
tile_counter2 = 0
json_counter = 0

#enter ecef coordinates desired
ecef_x = -2703965
ecef_y = -4261255
ecef_z = 3887040

ecef_points = np.array([ecef_x, ecef_y, ecef_z])

def point_in_obb(point, box):
    """
    point: np.array([x, y, z])
    box: 12-element array [cx, cy, cz, hx1, hx2, hx3, hy1, hy2, hy3, hz1, hz2, hz3]
    returns True if point lies inside oriented bounding box
    """
    c = np.array(box[0:3])
    hx = np.array(box[3:6])
    hy = np.array(box[6:9])
    hz = np.array(box[9:12])
    local = point - c

    # project along each half-axis direction
    px = np.dot(local, hx) / np.linalg.norm(hx)
    py = np.dot(local, hy) / np.linalg.norm(hy)
    pz = np.dot(local, hz) / np.linalg.norm(hz)

    return (
        abs(px) <= np.linalg.norm(hx)
        and abs(py) <= np.linalg.norm(hy)
        and abs(pz) <= np.linalg.norm(hz)
    )


def new_URL(uri: str, session_key: str):
    if extract_session(uri) == None:
        return f"https://tile.googleapis.com{uri}?session={session_key}&key={API_KEY}"
    elif "?" in uri:
        return f"https://tile.googleapis.com{uri}&key={API_KEY}"
    else:
        return f"https://tile.googleapis.com{uri}?key={API_KEY}"

def check_if_glb(uri : str):
    #check if uri is a glb file or json, glb returns 0, json 1, other -1
    if re.search(r"\.glb(\?|$)", uri, re.IGNORECASE):
        return 0
    if re.search(r"\.json(\?|$)", uri, re.IGNORECASE):
        return 1
    else:
        return -1
    
def extract_session(uri: str) -> str | None:
    """
    Extracts the 'session' parameter value from a tiles URI, if present.
    Returns the session string or None.
    """
    match = re.search(r"[?&]session=([A-Za-z0-9\-_]+)", uri)
    return match.group(1) if match else None
    

def crawl_page(session, tileset, session_key):

    global tile_counter2

    global json_counter

    os.makedirs("root_jsons", exist_ok=True)
    filename = f"root_jsons/root_{json_counter}.json"
    json_counter += 1
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(tileset, f, ensure_ascii=True, indent=2)

    root = tileset["root"]

    if "children" not in root:
        uri = root["content"]["uri"]
        resp = session.get(new_URL(uri, session_key), timeout=10)
        resp.raise_for_status()
        os.makedirs("tiles_cache", exist_ok=True)
        filename = f"tiles_cache/tile_{tile_counter2}.glb"
        tile_counter2 += 1

        with open(filename, "wb") as f:
            f.write(resp.content)
        print(f"💾 Saved {filename}")

        return session_key

    
    children = tileset["root"]["children"]


    for child in children:
        box = child["boundingVolume"]["box"]
        if (point_in_obb(ecef_points, box)):
            crawl_child(session, child, session_key)

def crawl_child(session, child, session_key):
    global tile_counter
    for childr in child["children"]:
        if point_in_obb(ecef_points, childr["boundingVolume"]["box"]):
            if "children" in childr:
                for childer in childr["children"]:
                    crawl_child(session, childer, session_key)
            else:
                uri = childr["content"]["uri"]
                if extract_session(uri) != None:
                    session_key = extract_session(uri)
                if check_if_glb(uri) == 0:
                    resp = session.get(new_URL(uri, session_key), timeout=10)
                    resp.raise_for_status()
                    os.makedirs("tiles_cache", exist_ok=True)
                    filename = f"tiles_cache/tile_{tile_counter}.glb"
                    tile_counter += 1

                    with open(filename, "wb") as f:
                        f.write(resp.content)
                    print(f"💾 Saved {filename}")

                else:
                    resp = session.get(new_URL(uri, session_key), timeout=10)
                    resp.raise_for_status()

                    print(session_key)
                    
                    crawl_page(session, resp.json(), session_key)



def main():
    session = requests.Session()
    adapter = requests.adapters.HTTPAdapter(max_retries=3)
    session.mount("https://", adapter)
    session.mount("http://", adapter)

    resp = session.get(ROOT_URL, timeout=10)
    resp.raise_for_status()
    if resp.status_code != 200:
        print("❌ Request failed:", ROOT_URL)
        print("  Status code:", resp.status_code)
        print("  Response:", resp.text[:300])

    tileset = resp.json()

    print(crawl_page(session, tileset, session_key="12"))


if __name__ == "__main__":
    main()

