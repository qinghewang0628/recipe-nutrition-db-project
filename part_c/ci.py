"""Run the same clean Compose acceptance job on a developer machine or CI."""
import argparse
import json
import os
import secrets
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen


def run(output):
    project = "dsc5003-ci-" + secrets.token_hex(6)
    env = dict(os.environ, POSTGRES_PASSWORD=secrets.token_hex(32),
               RECIPE_READER_PASSWORD=secrets.token_hex(32),
               PERSON_C_DB_PORT="0", PERSON_C_API_PORT="0")
    root = Path(__file__).resolve().parents[1]
    output.mkdir(parents=True, exist_ok=True)
    compose = ["docker", "compose", "-p", project, "-f", "part_c/compose.yaml",
               "-f", "part_c/compose.ci.yaml"]

    def command(args, *, capture=False):
        return subprocess.run(compose + args, cwd=root, env=env, check=True,
                              text=True, encoding="utf8", errors="replace",
                              stdout=subprocess.PIPE if capture else None).stdout

    print("CI project", project, flush=True)
    command(["config", "--quiet"])
    try:
        command(["up", "--build", "-d", "--wait", "--wait-timeout", "180"])
        endpoint = "http://" + command(["port", "api", "8503"], capture=True).strip()
        for _ in range(30):
            try:
                with urlopen(endpoint + "/health", timeout=4) as reply:
                    health = json.load(reply)
                break
            except (URLError, ConnectionError, TimeoutError):
                time.sleep(1)
        else:
            raise RuntimeError("Container API did not become ready")
        if health != {"status":"ok","recipes":9997}:
            raise ValueError(f"Unexpected health response: {health}")
        python = ["exec", "-T", "api", "python"]
        runtime = command(python + ["--version"], capture=True).strip()
        ids = {service:command(["ps", "-q", service], capture=True).strip()
               for service in ("db", "api")}
        command(python + ["-m", "unittest", "-v", "part_c.test_business"])
        command(python + ["-m", "part_c.verify_http", "--out", "/tmp/api-checks",
                          "--repeats", "3"])
        command(["cp", "api:/tmp/api-checks/.", str(output.resolve())])
        manifest = dict(project=project, host_health=health, published_api=endpoint,
                        runtime=runtime, containers=ids)
        (output/"container_run.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    finally:
        # The random project owns this run's fresh volume and dynamically assigned ports.
        command(["down", "--volumes", "--remove-orphans", "--rmi", "local"])
    print("PASS: clean Compose initialization, unit, SQL parity and HTTP checks", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    default_output = Path(os.getenv("RUNNER_TEMP") or tempfile.gettempdir())/"dsc5003-api-checks"
    parser.add_argument("--out", type=Path, default=default_output)
    run(parser.parse_args().out)
