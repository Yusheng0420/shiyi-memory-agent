"""Launch the local model and browser without requiring PowerShell 7."""
import json
import subprocess
import sys
import time
from urllib.request import urlopen

from shiyi import config

ROOT = config.ROOT


def healthy():
    try:
        with urlopen(config.LLM_URL + "/health", timeout=2) as response:
            if json.load(response).get("status") != "ok":
                return False
        with urlopen(config.LLM_URL + "/v1/models", timeout=2) as response:
            return any(m.get("id")==config.MODEL_ALIAS for m in json.load(response).get("data",[]))
    except (OSError, ValueError):
        return False


def start():
    model = None
    if healthy():
        print("检测到已有模型服务，直接复用。", flush=True)
    else:
        exe = config.llama_exe()
        if not exe.exists():
            raise SystemExit(f"找不到本地模型运行库：{exe}")
        model = subprocess.Popen([str(exe), *config.llama_args()], cwd=str(config.RUNTIME),
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(90):
            time.sleep(1)
            if model.poll() is not None:
                raise SystemExit(f"千问启动失败。请检查模型路径以及 {config.LLM_PORT} 端口是否已被占用。")
            if healthy():
                break
        else:
            raise SystemExit("千问服务启动超时。")
    try:
        return subprocess.call([sys.executable, "-X", "utf8", "-m", "shiyi.webapp", "--open"], cwd=ROOT)
    finally:
        if model and model.poll() is None:
            model.terminate()
            model.wait()


if __name__ == "__main__":
    print("正在启动拾忆，浏览器会自动打开。按 Ctrl+C 停止。", flush=True)
    try:
        sys.exit(start())
    except KeyboardInterrupt:
        pass
