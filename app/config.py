"""Local configuration, loaded from project .env and environment variables."""
import os
from pathlib import Path
from dataclasses import dataclass
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent

@dataclass(frozen=True)
class Settings:
    db_path: Path
    provider: str
    semantic: bool
    openai_key: str
    openai_model: str
    gemini_key: str
    gemini_model: str
    cache_dir: Path

    @classmethod
    def from_env(cls):
        load_dotenv(ROOT / '.env', override=False)
        provider = os.getenv('ANSWER_PROVIDER', 'extractive').strip().lower()
        if provider not in ('extractive', 'openai', 'gemini'):
            raise ValueError('ANSWER_PROVIDER must be extractive, openai, or gemini')
        semantic = os.getenv('SEMANTIC_SEARCH', 'false').lower() in ('true','1','yes')
        return cls(Path(os.getenv('EVIDENCE_DB', str(ROOT/'data'/'evidence.sqlite3'))),
                   provider, semantic, os.getenv('OPENAI_API_KEY','').strip(),
                   os.getenv('OPENAI_MODEL','gpt-4o-mini').strip(),
                   os.getenv('GEMINI_API_KEY','').strip(),
                   os.getenv('GEMINI_MODEL','gemini-3.5-flash-lite').strip(),
                   Path(os.getenv('MODEL_CACHE_DIR', str(ROOT/'data'/'model_cache'))))
