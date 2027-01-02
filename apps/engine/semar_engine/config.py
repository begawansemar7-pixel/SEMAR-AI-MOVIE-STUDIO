from dataclasses import dataclass
from pathlib import Path
import os, uuid
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[3]
DEV_USER = "00000000-0000-4000-8000-000000000021"

@dataclass
class Config:
    mode: str = "local"
    data_dir: Path = ROOT / ".semar-data"
    dev_token: str = ""
    supabase_url: str = ""
    supabase_publishable_key: str = ""
    supabase_service_key: str = ""
    supabase_bucket: str = "semar-engine-media-v21"
    hub_url: str = ""
    hub_key: str = ""
    hub_model: str = ""
    hub_enabled: bool = False
    hub_max_run_cost_usd: float = 0.0
    hub_max_tokens: int = 1800
    web_dir: Path = ROOT / "apps/studio-web"
    max_upload: int = 25 * 1024 * 1024
    max_render_seconds: int = 90
    lease_seconds: int = 1800
    ffmpeg: str = "ffmpeg"
    ffprobe: str = "ffprobe"

    @property
    def max_output_bytes(self):
        # The shared Supabase staging bucket has a 50 MiB cap.
        # Local composition retains the previous 100 MiB output limit.
        return (50 if self.mode=="supabase" else 100) * 1024 * 1024

    @classmethod
    def from_env(cls):
        g=os.getenv
        c=cls(mode=g("SEMAR_MODE","local"), data_dir=Path(g("SEMAR_DATA_DIR",str(ROOT/".semar-data"))),
            dev_token=g("SEMAR_DEV_TOKEN",""),supabase_url=g("SUPABASE_URL","").rstrip("/"),
            supabase_publishable_key=g("SUPABASE_PUBLISHABLE_KEY",g("SUPABASE_ANON_KEY","")),
            supabase_service_key=g("SUPABASE_SERVICE_ROLE_KEY",""),
            supabase_bucket=g("SUPABASE_STORAGE_BUCKET","semar-engine-media-v21"),
            hub_url=g("MODEL_HUB_BASE_URL","").rstrip("/"),hub_key=g("MODEL_HUB_API_KEY",""),
            hub_model=g("MODEL_HUB_MODEL",""),hub_enabled=g("MODEL_HUB_ENABLE_EXTERNAL","0")=="1",
            hub_max_run_cost_usd=float(g("MODEL_HUB_MAX_RUN_COST_USD","0")),
            hub_max_tokens=int(g("MODEL_HUB_MAX_OUTPUT_TOKENS","1800")))
        c.validate()
        return c

    def validate(self):
        if self.mode not in ("local","supabase"): raise ValueError("SEMAR_MODE must be local or supabase")
        if self.mode=="local" and len(self.dev_token)<24: raise ValueError("Set SEMAR_DEV_TOKEN to a random token of at least 24 characters")
        if self.mode=="supabase":
            if not (self.supabase_url and self.supabase_publishable_key and self.supabase_service_key): raise ValueError("Supabase server configuration is incomplete")
            u=urlparse(self.supabase_url)
            if (u.scheme!="https" and not (u.scheme=="http" and u.hostname in ("127.0.0.1","localhost","::1"))) or not u.hostname or u.username or u.password or u.query or u.fragment or u.path not in ("","/"): raise ValueError("SUPABASE_URL must be HTTPS or loopback HTTP and have no path")
        if self.hub_enabled:
            u=urlparse(self.hub_url)
            if u.scheme!="https" or not u.hostname or u.username or u.password or u.query or u.fragment or not u.path.endswith("/v1") or not self.hub_key or not self.hub_model:
                raise ValueError("An HTTPS Model Hub URL, API key and model are required")
            if not 0 < self.hub_max_run_cost_usd <= 1000 or not 100 <= self.hub_max_tokens <= 4096: raise ValueError("Configure an operator-reviewed estimated cost ceiling and bounded output tokens")
        self.data_dir.mkdir(parents=True,exist_ok=True)
