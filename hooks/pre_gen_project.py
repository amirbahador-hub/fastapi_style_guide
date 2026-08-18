"""Validate the answers before anything is written to disk."""

import re
import sys

MODULE_RE = re.compile(r"^[a-z][a-z0-9_]*$")
MODEL_RE = re.compile(r"^[A-Z][A-Za-z0-9]*$")
SLUG_RE = re.compile(r"^[a-z][a-z0-9-]*$")

project_slug = "{{ cookiecutter.project_slug }}"
example_module = "{{ cookiecutter.example_module }}"
example_model = "{{ cookiecutter.example_model }}"
api_prefix = "{{ cookiecutter.api_prefix }}"

errors = []

if not SLUG_RE.match(project_slug):
    errors.append(
        f"project_slug '{project_slug}' is not a valid directory name "
        "(lowercase letters, digits and dashes, starting with a letter)."
    )

if not MODULE_RE.match(example_module):
    errors.append(
        f"example_module '{example_module}' is not a valid python package name "
        "(lowercase letters, digits and underscores, starting with a letter)."
    )

# A package of this name under app/ would shadow one of the template's modules.
RESERVED_MODULES = {
    "api",
    "app",
    "cli",
    "constants",
    "core",
    "exceptions",
    "health",
    "logging",
    "schemas",
    "scripts",
    "security",
    "tests",
    "types",
    "users",
}

if example_module in RESERVED_MODULES:
    errors.append(f"example_module '{example_module}' collides with a module the template ships.")

if not MODEL_RE.match(example_model):
    errors.append(f"example_model '{example_model}' must be a PascalCase class name.")

if not api_prefix.startswith("/") or api_prefix.endswith("/"):
    errors.append(f"api_prefix '{api_prefix}' must start with '/' and must not end with '/'.")

if errors:
    for error in errors:
        print(f"ERROR: {error}")
    sys.exit(1)
