"""Strip the parts of the template the user opted out of, then tidy up.

The template renders conditional import blocks, so which imports a file ends up
with -- and therefore their correct order -- depends on the answers and on the
name chosen for the example module. Rather than encode every permutation in
jinja, the generated tree is handed to ruff at the end. If ruff is not on the
PATH the project is still perfectly valid; `make fix` does the same thing.
"""

import os
import shutil
import subprocess
import sys

LICENSE = "{{ cookiecutter.license }}"
USE_AUTH = "{{ cookiecutter.use_auth }}"
CACHE_BACKEND = "{{ cookiecutter.cache_backend }}"
USE_GITHUB_ACTIONS = "{{ cookiecutter.use_github_actions }}"


def delete(path: str) -> None:
    if os.path.isfile(path):
        print(f"removing file: {path}")
        os.remove(path)
    elif os.path.isdir(path):
        print(f"removing directory: {path}")
        shutil.rmtree(path)


if LICENSE == "None":
    delete("LICENSE")

if USE_AUTH == "n":
    delete("app/users")
    delete("app/security")
    delete("cli/create_admin.py")
    delete("tests/component/users")
    delete("tests/unit/users")

if CACHE_BACKEND != "postgres-unlogged":
    delete("cli/purge_cache.py")
    delete("tests/component/test_cache.py")

if CACHE_BACKEND == "none":
    delete("app/core/cache.py")
    delete("app/core/utils.py")  # only holds the helper the cache uses
    delete("tests/mocks")

if USE_GITHUB_ACTIONS == "n":
    delete(".github")

def tidy() -> None:
    """Sort imports and format the generated tree, best effort."""
    runners = [["ruff"], [sys.executable, "-m", "ruff"]]
    for runner in runners:
        try:
            subprocess.run(
                [*runner, "check", "--select", "I", "--fix", "--quiet", "."],
                check=True,
                capture_output=True,
            )
            subprocess.run([*runner, "format", "--quiet", "."], check=True, capture_output=True)
        except (FileNotFoundError, subprocess.CalledProcessError):
            continue
        else:
            print("tidied imports and formatting with ruff")
            return

    print("ruff not found: run `make fix` after `make install` to tidy imports")


tidy()

print("")
print("Done. Next steps:")
print("  cd {{ cookiecutter.project_slug }}")
print("  cp .env.example .env")
print("  make install")
print("  make up          # start postgres{% if cookiecutter.cache_backend == 'redis' %} and redis{% endif %}")
print("  make migrate")
print("  make run")
