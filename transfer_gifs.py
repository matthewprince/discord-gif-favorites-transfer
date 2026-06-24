#!/usr/bin/env python3
import argparse
import base64
import getpass
import json
import os
import sys
import time
import urllib.error
import urllib.request

try:
    import blackboxprotobuf as bb
except ImportError:
    sys.exit("pip install -r requirements.txt")

API = "https://discord.com/api/v9"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")


def api(method, path, token, body=None):
    data = json.dumps(body).encode() if body is not None else None
    h = {"Authorization": token, "User-Agent": UA, "Accept": "application/json"}
    if body is not None:
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(API + path, method=method, data=data, headers=h)
    for _ in range(6):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                raw = r.read().decode()
                return r.status, (json.loads(raw) if raw.strip() else None)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                wait = 3.0
                try:
                    wait = float(json.loads(e.read().decode()).get("retry_after", wait))
                except Exception:
                    pass
                print(f"  rate limited, waiting {wait + 1:.1f}s")
                time.sleep(wait + 1)
                continue
            if e.code == 401:
                sys.exit(f"401, bad/expired token on {path}")
            sys.exit(f"HTTP {e.code} on {path}: {e.read().decode()[:200]}")
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            print(f"  {e}, retrying")
            time.sleep(2)
    sys.exit(f"gave up on {path}")


def proto2(token):
    return api("GET", "/users/@me/settings-proto/2", token)[1]["settings"]


def fav_field(msg):
    for fn, v in msg.items():
        if isinstance(v, dict) and isinstance(v.get("1"), list) and v["1"]:
            first = v["1"][0]
            k = first.get("1") if isinstance(first, dict) else None
            try:
                s = k.decode() if isinstance(k, bytes) else str(k)
            except Exception:
                s = ""
            if s.startswith("http"):
                return fn
    return "2"


def n_favs(fav):
    if isinstance(fav, dict) and isinstance(fav.get("1"), list):
        return len(fav["1"])
    return 0


def get_token(label, cli, env):
    if cli:
        return cli.strip()
    if os.environ.get(env):
        return os.environ[env].strip()
    return getpass.getpass(f"{label} token (hidden): ").strip()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source-token")
    p.add_argument("--dest-token")
    p.add_argument("--write", action="store_true")
    p.add_argument("--replace", action="store_true")
    p.add_argument("--backup", default="dest_settings_backup.json")
    a = p.parse_args()

    src = get_token("source", a.source_token, "DISCORD_SOURCE_TOKEN")
    dst = get_token("dest", a.dest_token, "DISCORD_DEST_TOKEN")
    if not src or not dst:
        sys.exit("need both tokens")

    print("reading source...")
    smsg, std = bb.decode_message(base64.b64decode(proto2(src)))
    field = fav_field(smsg)
    sfav = smsg.get(field)
    if not sfav:
        sys.exit("source account has no favorited gifs")
    sentries = sfav.get("1", [])
    print(f"  {len(sentries)} favorites on source (field {field})")

    print("reading + backing up dest...")
    db64 = proto2(dst)
    json.dump({"settings": db64}, open(a.backup, "w", encoding="utf-8"), indent=2)
    print(f"  backup -> {a.backup}")
    dmsg, dtd = bb.decode_message(base64.b64decode(db64))
    dfav = dmsg.get(field)
    print(f"  {n_favs(dfav)} favorites on dest before")

    if a.replace or not isinstance(dfav, dict):
        entries = list(sentries)
    else:
        keys = {e.get("1") for e in sentries}
        entries = list(sentries) + [e for e in dfav.get("1", []) if e.get("1") not in keys]

    merged = dict(sfav)
    merged["1"] = entries
    dmsg[field] = merged
    dtd[field] = std[field]

    blob = bb.encode_message(dmsg, dtd)
    chk, _ = bb.decode_message(blob)
    print(f"  {n_favs(chk.get(field))} after merge, {len(blob)} bytes")

    if not a.write:
        print("\ndry run. add --write to apply.")
        return

    status, _ = api("PATCH", "/users/@me/settings-proto/2", dst,
                    {"settings": base64.b64encode(blob).decode()})
    after, _ = bb.decode_message(base64.b64decode(proto2(dst)))
    print(f"\nPATCH {status}")
    print(f"dest now has {n_favs(after.get(field))} favorites (server-confirmed)")
    print("open the gif picker on the dest account, restart the client if they don't show.")


if __name__ == "__main__":
    main()
