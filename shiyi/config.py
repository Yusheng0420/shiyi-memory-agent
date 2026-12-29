"""集中配置：本地模型服务、网页服务、检索与记忆保留参数。"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = Path(os.environ.get("MEMORY_AGENT_RUNTIME", ROOT.parent / "tmp" / "q35"))

MODEL_FILE = "model.gguf"
MODEL_ALIAS = "qwen3.5-4b-q4_k_m"
LLM_HOST = os.environ.get("MEMORY_AGENT_LLM_HOST", "127.0.0.1")
LLM_PORT = int(os.environ.get("MEMORY_AGENT_LLM_PORT", "18135"))
LLM_URL = f"http://{LLM_HOST}:{LLM_PORT}"
CONTEXT_SIZE = 8192
THREADS = 6

WEB_HOST = os.environ.get("MEMORY_AGENT_WEB_HOST", "127.0.0.1")
WEB_PORT = int(os.environ.get("MEMORY_AGENT_WEB_PORT", "18731"))
DB_PATH = os.environ.get("MEMORY_AGENT_DB", "memory.sqlite3")

MAX_TURNS = 12
PROMPT_LIMIT = 5600

VECTOR_DIR = ROOT / "models" / "bge"
VECTOR_CUTOFF = 0.45
VECTOR_GAP = 0.07
SLEEP_THRESHOLD = 0.25


def llama_exe(runtime=None):
    return Path(runtime or RUNTIME) / "server" / "llama-server.exe"


def llama_args(runtime=None):
    base = Path(runtime or RUNTIME)
    return ["-m", str(base / MODEL_FILE), "--alias", MODEL_ALIAS,
            "--host", LLM_HOST, "--port", str(LLM_PORT), "-c", str(CONTEXT_SIZE),
            "-t", str(THREADS), "-np", "1", "-ngl", "99", "--reasoning", "off"]
