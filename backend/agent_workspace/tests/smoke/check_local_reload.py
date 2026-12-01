"""Verify Windows reload-child startup without touching source or calling a provider."""  # Stop only this check's owned process tree.

import os  # Choose Windows process flags.
import socket  # Select a free loopback port instead of probing an unrelated server.
from pathlib import Path  # Resolve the checkout and ignored log directory.
import subprocess  # Start the same command taught by the local guide.
import sys  # Reuse the isolated LangHost interpreter.
import time  # Bound readiness polling.
import httpx  # Probe only the local health route.


def main() -> None:  # Prove the reload subprocess uses a compatible event loop.
    backend: Path = Path(__file__).resolve().parents[3]  # Locate the application configuration directory.
    log: Path = backend / "agent_workspace/artifacts/langhost-reload.log"  # Keep startup diagnostics ignored.
    log.parent.mkdir(parents=True, exist_ok=True)  # Support a fresh checkout.
    with socket.socket() as listener:  # Let the operating system choose an unused local port.
        listener.bind(("127.0.0.1", 0))  # Never expose the check on a public interface.
        port: int = listener.getsockname()[1]  # Use only this verification process's selected port.
    with log.open("w", encoding="utf-8") as output:  # Avoid flooding the developer terminal.
        process: subprocess.Popen = subprocess.Popen([sys.executable, str(backend / "serve.py"), "--local", "--reload", "--port", str(port)], cwd=backend, stdout=output, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0, start_new_session=os.name != "nt")  # Use a separate verification port.
        try:  # Reap only the process tree created by this check.
            deadline: float = time.monotonic() + 60  # Allow initial package imports and database setup.
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=2, trust_env=False) as client:  # Keep probes local and credential-free.
                while time.monotonic() < deadline and process.poll() is None:
                    try:
                        if client.get("/api/health").status_code == 200:
                            print("Local reload child became healthy using the shared startup command.")  # Do not claim a model-backed run.
                            return  # Readiness proves the child initialized asynchronous PostgreSQL.
                    except httpx.TransportError:
                        pass  # Startup connection refusal is expected briefly.
                    time.sleep(0.2)  # Avoid busy polling.
            raise RuntimeError("Reload startup failed; inspect the ignored langhost-reload.log.")  # Keep private settings out of the exception.
        finally:  # The reloader owns a child that also needs stopping.
            if os.name == "nt":  # Terminate only the known owned parent and its descendants.
                subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True, check=False)  # No unrelated server process is selected.
            else:  # Stop the process group created explicitly above.
                import signal  # Use the platform's normal termination signal.
                os.killpg(process.pid, signal.SIGTERM)  # Target only this check's new session.
            process.wait(timeout=20)  # Reap the owned launcher.


if __name__ == "__main__":  # Require an explicit startup smoke invocation.
    main()  # Keep ordinary test discovery free of server side effects.
