"""Operator-run, networked smoke test for an authorized Movie Studio staging deployment.

Creates a uniquely titled synthetic film for test account A, two demo assets and a render.
It deliberately retains only these test fixtures for inspection; never deletes shared data.
No external model calls. Tokens and publishable key are read from process environment only.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import subprocess
import tempfile
import time
import uuid
from pathlib import Path
from urllib.parse import urlparse

import httpx


class CheckFailed(RuntimeError):
    pass


def require(ok, message):
    if not ok:
        raise CheckFailed(message)


def origin(value, name):
    u = urlparse(value.rstrip("/"))
    permitted = u.scheme == "https" or (u.scheme == "http" and u.hostname in {"127.0.0.1", "localhost", "::1"})
    require(permitted and u.hostname and not u.username and not u.password
            and not u.query and not u.fragment and u.path in ("", "/"),
            f"{name} must be an HTTPS origin (loopback HTTP is also accepted).")
    return value.rstrip("/")


def looks_publishable(value):
    if value.startswith("sb_publishable_"):
        return True
    # Legacy anon JWT: inspect only its advertised role, never trust this as authentication.
    try:
        segment=value.split(".")[1]
        payload=json.loads(base64.urlsafe_b64decode(segment+"="*(-len(segment)%4)))
        return payload.get("role")=="anon"
    except Exception:
        return False


def settings(env):
    require(env.get("SEMAR_STAGING_HTTP_TEST") == "1",
            "Set SEMAR_STAGING_HTTP_TEST=1 only after approving creation of synthetic staging fixtures.")
    required = ("SEMAR_STAGING_API_URL", "SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY",
                "SEMAR_STAGING_TOKEN_A", "SEMAR_STAGING_TOKEN_B")
    require(all(env.get(x) for x in required), "Missing required staging settings (see deployment guide).")
    require(looks_publishable(env["SUPABASE_PUBLISHABLE_KEY"]),
            "Use a publishable or legacy anon key; never use a service-role key in the smoke client.")
    require(env["SEMAR_STAGING_TOKEN_A"] != env["SEMAR_STAGING_TOKEN_B"],
            "Two distinct staging user access tokens are required.")
    return {
        "api": origin(env["SEMAR_STAGING_API_URL"], "SEMAR_STAGING_API_URL"),
        "supabase": origin(env["SUPABASE_URL"], "SUPABASE_URL"),
        "publishable": env["SUPABASE_PUBLISHABLE_KEY"],
        "a": env["SEMAR_STAGING_TOKEN_A"],
        "b": env["SEMAR_STAGING_TOKEN_B"],
    }


def request(client, method, path, expected=200, **kwargs):
    try:
        result = client.request(method, path, **kwargs)
    except httpx.HTTPError:
        raise CheckFailed("Network request failed; check the staging runtime and connectivity.") from None
    statuses = (expected,) if isinstance(expected, int) else tuple(expected)
    require(result.status_code in statuses, f"Unexpected HTTP status {result.status_code}; expected {statuses}.")
    return result


def wait_job(client, job_id, timeout=180):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        j = request(client, "GET", f"/api/v1/jobs/{job_id}").json()
        if j["status"] == "succeeded":
            return j
        require(j["status"] not in {"failed", "reconciliation", "cancelled"},
                f"Job entered {j['status']}; review staging job detail (not auto-retried).")
        time.sleep(1)
    raise CheckFailed("Worker timeout. Do not automatically retry the job; inspect its state.")


def verify_mp4(raw, report):
    require(0 < len(raw) <= 50 * 1024 * 1024, "Invalid staging MP4 size.")
    require(report["verified_decode"] is True and report["sha256"] == hashlib.sha256(raw).hexdigest()
            and report["bytes"] == len(raw) and not report["media_generated"],
            "Render metadata/checksum does not match downloaded MP4.")
    with tempfile.TemporaryDirectory(prefix="semar-stage-verify-") as tmp:
        f = Path(tmp) / "proof.mp4"
        f.write_bytes(raw)
        try:
            p = subprocess.run(["ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe",
                                "-show_streams", "-show_format", "-of", "json", str(f)],
                               check=True, capture_output=True, timeout=20)
            info = json.loads(p.stdout)
            video = next(s for s in info["streams"] if s["codec_type"] == "video")
            require(video["codec_name"] == "h264" and video["width"] == 1280 and video["height"] == 720
                    and video["avg_frame_rate"] == "24/1"
                    and abs(float(info["format"]["duration"]) - 12) < .2
                    and not any(s["codec_type"] == "audio" for s in info["streams"]),
                    "Downloaded MP4 failed independent format/duration validation.")
            subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-protocol_whitelist", "file,pipe",
                            "-i", str(f), "-f", "null", "-"],
                           check=True, capture_output=True, timeout=45)
        except (OSError, subprocess.SubprocessError, ValueError, KeyError, StopIteration):
            raise CheckFailed("Independent FFmpeg decode/probe failed; install FFmpeg and inspect the proof.") from None
    return {"sha256": report["sha256"], "bytes": len(raw), "duration_seconds": 12,
            "resolution": "1280x720", "codec": "h264", "fps": 24}


def run_workflow(api_a, api_b, sb_a, sb_b, anon):
    health = request(api_a, "GET", "/api/v1/health").json()
    require(health.get("persistence") == "supabase", "Target is not an actual Supabase-backed engine.")
    require(health.get("model_hub_enabled") is False, "Disable Model Hub for the no-spend staging smoke test.")
    identities = [request(c, "GET", "/auth/v1/user").json() for c in (sb_a, sb_b)]
    owners = [str(uuid.UUID(x["id"])) for x in identities]
    require(owners[0] != owners[1] and not any(x.get("is_anonymous") is True for x in identities),
            "Use two distinct, non-anonymous test accounts.")
    require(all(request(c, "GET", "/api/v1/session").json().get("mode") == "supabase" for c in (api_a, api_b)),
            "Engine Auth session verification failed.")
    run_id = uuid.uuid4().hex
    p = request(api_a, "POST", "/api/v1/projects", 201, json={
        "title": "STAGING SMOKE " + run_id, "brief": "An original guardian finds courage in the mist.",
        "duration_seconds": 12, "ratio": "16:9", "language": "Indonesian"
    }).json()
    pid = str(uuid.UUID(p["id"]))
    path = "/api/v1/projects/" + pid
    require(p.get("owner_id") == owners[0], "Project was not bound to the verified Supabase user.")
    # Print only the exact newly-created fixture ID, not any credentials or existing project data.
    print(json.dumps({"created_test_project": pid, "run": run_id, "retained_for_inspection": True}), flush=True)
    request(api_b, "GET", path, 404)
    require(not any(row["id"] == pid for row in request(api_b, "GET", "/api/v1/projects").json()),
            "Another user can list the test project.")
    spec = {"request_key": str(uuid.uuid4()), "mode": "deterministic_local"}
    first = request(api_a, "POST", path + "/plans", 202, json=spec).json()
    second = request(api_a, "POST", path + "/plans", 202, json=spec).json()
    require(first["id"] == second["id"], "Idempotent planning request produced a duplicate job.")
    plan = wait_job(api_a, first["id"])
    require(plan["result"]["plan"]["execution_mode"] == "deterministic_local",
            "Unexpected external planning mode.")
    digest = plan["result"]["digest"]
    assets = request(api_a, "POST", path + "/demo-assets", 201).json()
    require(len(assets) == 2, "Expected two original demo images.")
    shots = plan["result"]["plan"]["shots"]
    require(len(shots) == 2, "Expected two shots for deterministic 12-second test.")
    render_request = {"request_key": str(uuid.uuid4()), "plan_job_id": plan["id"], "digest": digest,
                      "assets": {s["id"]: assets[i]["id"] for i, s in enumerate(shots)}}
    request(api_a, "POST", path + "/renders", 409, json=render_request)
    request(api_a, "POST", path + "/approval", json={"plan_job_id": plan["id"], "digest": digest, "revision": 0})
    request(api_a, "POST", path + "/approval", 409, json={"plan_job_id": plan["id"], "digest": digest, "revision": 0})
    render = wait_job(api_a, request(api_a, "POST", path + "/renders", 202, json=render_request).json()["id"])
    request(api_b, "GET", "/api/v1/jobs/" + render["id"] + "/download", 404)
    download = request(api_a, "GET", "/api/v1/jobs/" + render["id"] + "/download")
    require(download.headers.get("content-type", "").split(";")[0] == "video/mp4", "Unexpected output type.")
    proof = verify_mp4(download.content, render["result"])
    # A valid private asset is known to exist via the completed API render; try direct access
    # using each user and anonymous requests. Only the service gateway should read it.
    media_id = str(uuid.UUID(assets[0]["id"]))
    object_path = f"semar-engine-media-v21/{owners[0]}/{pid}/{media_id}.webp"
    for c in (sb_a, sb_b, anon):
        request(c, "GET", "/rest/v1/semar_v21_projects", (401, 403, 404), params={"id": "eq." + pid})
        request(c, "GET", "/storage/v1/object/authenticated/" + object_path, (400, 401, 403, 404))
        request(c, "GET", "/storage/v1/object/public/" + object_path, (400, 401, 403, 404))
    return {"result": "PASS", "run": run_id, "test_project_id": pid, "render_job_id": render["id"],
            "proof": proof, "isolation": "two authenticated users + anonymous direct REST/Storage denied",
            "model_hub": "not called", "synthetic_fixtures_retained": True}


def main():
    try:
        s = settings(os.environ)
        kwargs = {"timeout": httpx.Timeout(30, connect=10), "follow_redirects": False, "trust_env": False}
        with httpx.Client(base_url=s["api"], headers={"Authorization": "Bearer " + s["a"]}, **kwargs) as aa, \
             httpx.Client(base_url=s["api"], headers={"Authorization": "Bearer " + s["b"]}, **kwargs) as ab, \
             httpx.Client(base_url=s["supabase"], headers={"apikey": s["publishable"], "Authorization": "Bearer " + s["a"]}, **kwargs) as sa, \
             httpx.Client(base_url=s["supabase"], headers={"apikey": s["publishable"], "Authorization": "Bearer " + s["b"]}, **kwargs) as sb, \
             httpx.Client(base_url=s["supabase"], headers={"apikey": s["publishable"]}, **kwargs) as anon:
            print(json.dumps(run_workflow(aa, ab, sa, sb, anon), indent=2), flush=True)
        return 0
    except CheckFailed as exc:
        print("BLOCKED/FAILED: " + str(exc))
        return 1
    except Exception:
        print("BLOCKED/FAILED: unexpected staging response. Review the approved runtime logs; credentials omitted.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
