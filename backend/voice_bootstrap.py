"""Start the optional isolated worker without interrupting an existing one."""
import subprocess
from urllib.request import urlopen
from backend.settings import PROJECT_ROOT


def main():
    executable = PROJECT_ROOT / ".voice-venv" / "Scripts" / "python.exe"
    if not executable.is_file() or not (PROJECT_ROOT / ".voice-engine" / "rvc").is_dir():
        return
    try:
        with urlopen("http://127.0.0.1:8010/health", timeout=2):
            return
    except OSError:
        pass
    with (PROJECT_ROOT / "voice-server.log").open("ab") as log:
        subprocess.Popen([str(executable), str(PROJECT_ROOT / "voice" / "server.py")],
            cwd=PROJECT_ROOT, stdout=log, stderr=log,
            creationflags=subprocess.CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS)


if __name__ == "__main__":
    main()
