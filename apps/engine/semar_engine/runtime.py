from .store import SQLiteStore,SupabaseStore
from .storage import LocalStorage,SupabaseStorage

def runtime(cfg):
    cfg.validate()
    if cfg.mode=="local":return SQLiteStore(cfg.data_dir/"engine.sqlite3"),LocalStorage(cfg.data_dir/"media")
    return SupabaseStore(cfg),SupabaseStorage(cfg)
