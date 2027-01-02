"""Test the staging HTTP driver against local real API/worker and mocked Supabase transport."""
import contextlib
import importlib.util
import io
import threading
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
from fastapi.testclient import TestClient

from semar_engine.api import create_app
from semar_engine.config import Config
from semar_engine.storage import LocalStorage
from semar_engine.store import SQLiteStore
from semar_engine.worker import process_one

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("staging_driver", ROOT / "scripts/verify-engine-staging-http.py")
driver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(driver)

TOKEN_A = "synthetic-user-a"
TOKEN_B = "synthetic-user-b"
USERS = {TOKEN_A: "7c348132-7934-4ece-a308-5750bab250c9", TOKEN_B: "6dea69b1-23b3-43e7-a404-fea50280438d"}


def fake_supabase(req):
    if req.url.path == "/auth/v1/user":
        token = req.headers.get("Authorization", "").removeprefix("Bearer ")
        if token in USERS:
            return httpx.Response(200, json={"id": USERS[token], "is_anonymous": False})
        return httpx.Response(401, json={})
    if req.url.path.startswith(("/rest/v1/", "/storage/v1/")):
        return httpx.Response(403, json={})
    return httpx.Response(404, json={})


class StagingDriverTest(unittest.TestCase):
    def test_config_output_cap(self):
        self.assertEqual(Config(mode="supabase").max_output_bytes, 50 * 1024 * 1024)
        self.assertEqual(Config(mode="local").max_output_bytes, 100 * 1024 * 1024)

    def test_explicit_consent_unique_users_publishable_key(self):
        env = {
            "SEMAR_STAGING_HTTP_TEST": "1", "SEMAR_STAGING_API_URL": "https://engine.invalid",
            "SUPABASE_URL": "https://supabase.invalid", "SUPABASE_PUBLISHABLE_KEY": "sb_publishable_fixture",
            "SEMAR_STAGING_TOKEN_A": TOKEN_A, "SEMAR_STAGING_TOKEN_B": TOKEN_B,
        }
        self.assertEqual(driver.settings(env)["a"], TOKEN_A)
        for changed in [
            {"SEMAR_STAGING_HTTP_TEST": "0"}, {"SUPABASE_PUBLISHABLE_KEY": "sb_secret_fixture"},
            {"SEMAR_STAGING_TOKEN_B": TOKEN_A}, {"SEMAR_STAGING_API_URL": "http://remote.invalid"},
        ]:
            with self.assertRaises(driver.CheckFailed):
                driver.settings({**env, **changed})

    def test_driver_local_actual_ffmpeg_mocked_supabase_transport(self):
        with TemporaryDirectory() as tmp:
            cfg = Config(mode="supabase", data_dir=Path(tmp), supabase_url="https://supabase.invalid",
                         supabase_publishable_key="sb_publishable_fixture", supabase_service_key="fixture-only",
                         hub_enabled=False, web_dir=ROOT / "apps/studio-web")
            store = SQLiteStore(Path(tmp) / "test.sqlite3")
            storage = LocalStorage(Path(tmp) / "media")
            transport = httpx.MockTransport(fake_supabase)
            with httpx.Client(transport=transport) as auth:
                app = create_app(cfg, store=store, storage=storage, auth_client=auth)
                stop = threading.Event()
                errors = []

                def worker():
                    while not stop.is_set():
                        try:
                            if not process_one(cfg, store, storage):
                                stop.wait(.1)
                        except Exception as exc:
                            errors.append(type(exc).__name__)
                            break

                t = threading.Thread(target=worker, daemon=True)
                t.start()
                try:
                    with TestClient(app, headers={"Authorization":"Bearer "+TOKEN_A}) as aa, \
                         TestClient(app, headers={"Authorization":"Bearer "+TOKEN_B}) as ab, \
                         httpx.Client(base_url="https://supabase.invalid", transport=transport,
                                      headers={"Authorization":"Bearer "+TOKEN_A}) as sa, \
                         httpx.Client(base_url="https://supabase.invalid", transport=transport,
                                      headers={"Authorization":"Bearer "+TOKEN_B}) as sb, \
                         httpx.Client(base_url="https://supabase.invalid", transport=transport) as anon:
                        with contextlib.redirect_stdout(io.StringIO()):
                            result = driver.run_workflow(aa, ab, sa, sb, anon)
                    self.assertEqual(result["result"], "PASS")
                    self.assertEqual(result["proof"]["duration_seconds"], 12)
                    # Local test does not establish any live Supabase access.
                    self.assertEqual(errors, [])
                finally:
                    stop.set()
                    t.join(timeout=30)
                    self.assertFalse(t.is_alive())


if __name__ == "__main__":
    unittest.main()
