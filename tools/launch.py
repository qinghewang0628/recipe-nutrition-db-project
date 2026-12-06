"""Start the application from a checked-out repository with Docker Compose."""
from pathlib import Path
import argparse
import os
import secrets
import subprocess

ROOT = Path(__file__).resolve().parents[1]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["up", "stop"], nargs="?", default="up")
    action = parser.parse_args().action
    env_file = ROOT / ".recipe-local.env"
    if action == "up":
        for rel in ("part_a/data/clean/recipes.csv", "part_a/data/mappings/ingredient_synonyms.csv", "frontend_part_d/dist/index.html"):
            if not (ROOT / rel).is_file():
                raise SystemExit("Missing " + rel + ". Follow Data preparation and frontend build in the README.")
        if not env_file.exists():
            with env_file.open("x", encoding="ascii") as out:
                for name in ("POSTGRES_PASSWORD", "RECIPE_READER_PASSWORD"):
                    out.write(f"{name}={secrets.token_hex(24)}\n")
            if os.name != "nt":
                env_file.chmod(0o600)
    if not env_file.exists():
        raise SystemExit("Local configuration is missing.")
    cmd = ["docker","compose","--env-file",str(env_file),"-p","dsc5003-pantry-table","-f","part_c/compose.yaml"]
    try:
        subprocess.run(cmd + (["up","-d","--build","--wait"] if action=="up" else ["stop"]),cwd=ROOT,check=True)
    except FileNotFoundError:
        raise SystemExit("Docker Compose is required. See the native PostgreSQL option in README.")
    if action=="up":
        print("Open http://127.0.0.1:8503/ui/")

if __name__ == "__main__":
    main()
