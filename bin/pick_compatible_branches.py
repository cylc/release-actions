#!/usr/bin/env python
# /// script
# requires-python = ">=3.11"
# dependencies = ["packaging"]
# ///
"""Determine compatible branches of Cylc components from local dependencies.

Reads the dependency specifiers from pyproject.toml and maps
e.g. `cylc-flow==8.7.*` -> `8.7.x`. If the branch does not exist in the
target repository (or no version can be determined) falls back to `master`.

Writes `<component>=<branch>` lines to $GITHUB_OUTPUT, e.g.
`cylc-flow=cylc/cylc-flow@8.7.x`
"""

import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

from packaging.requirements import InvalidRequirement, Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name

# {package-name: gh-repo}
COMPONENTS = {
    'cylc-flow': 'cylc/cylc-flow',
    'cylc-uiserver': 'cylc/cylc-uiserver',
    'cylc-rose': 'cylc/cylc-rose',
    'metomi-rose': 'metomi/rose',
}
FALLBACK_BRANCH = 'master'


def parse_requirement(req_str: str) -> Requirement | None:
    """Parse and return a requirement, or return None if invalid."""
    try:
        return Requirement(req_str)
    except InvalidRequirement:
        return None


def get_dependencies(project_dir: str | Path) -> dict[str, SpecifierSet]:
    """Get the cylc/metomi dependency specifiers from pyproject.toml.

    Args:
        project_dir: The directory containing the pyproject.toml file.

    Returns:
        Mapping of package names to their version specifiers.
    """
    data = tomllib.loads(Path(project_dir, 'pyproject.toml').read_text())
    return {
        name: req.specifier
        for req_str in data.get('project', {}).get('dependencies', [])
        if (req := parse_requirement(req_str)) is not None
        if (name := canonicalize_name(req.name)) in COMPONENTS
    }


def list_versions_on_github(repo: str) -> list[str]:
    """List all versions corresponding to `*.*.x` branches on the given repo.

    Args:
        repo: The GitHub repository in the form 'user/repo'.

    Returns:
        Version strings (excluding the `.x` suffix) in descending order.
    """
    try:
        result = subprocess.run(
            ['git', 'ls-remote', '--heads', f'https://github.com/{repo}', '*.*.x'],
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        )
    except Exception:
        print(f"::error::Could not query {repo}", file=sys.stderr)
        raise
    return sorted(
        (
            line.split(maxsplit=1)[1].removeprefix('refs/heads/').removesuffix('.x')
            for line in result.stdout.splitlines()
        ),
        # Natural sort:
        key=lambda x: tuple(map(int, x.split('.'))),
        # Sort highest versions first:
        reverse=True,
    )


def write_summary(mapping: dict[str, str], output_file: str | Path) -> None:
    """Write the mapping as a table to the GitHub Actions job summary."""
    with open(output_file, 'a') as output:
        print('### Selected branches\n', file=output)
        print('| Package | Branch |\n| --- | --- |', file=output)
        for package, value in mapping.items():
            print(f'| {package} | `{value}` |', file=output)


def write_github_output(mapping: dict[str, str], output_file: str | Path) -> None:
    """Write the package=repo@branch to the GitHub action output."""
    print(mapping)
    with open(output_file, 'a') as output:
        for package, value in mapping.items():
            print(f'{package}={value}', file=output)


def from_dependencies() -> dict[str, str]:
    """Determine compatible branches of Cylc components based on the project
    dependencies.

    This sets a GitHub action output for each Cylc component.

    Returns:
        A mapping of package names to their compatible branches in the form 'repo@branch'.
    """
    project_dir = os.environ.get('LOCAL_SOURCE', '').split('[', maxsplit=1)[0]
    dependencies = get_dependencies(project_dir or Path.cwd())

    ret: dict[str, str] = {}
    for package, repo in COMPONENTS.items():
        if (spec := dependencies.get(package)):
            for version in list_versions_on_github(repo):
                if version in spec:
                    branch = f'{version}.x'
                    break
            else:  # no break
                branch = FALLBACK_BRANCH
                print(
                    f"::warning::{package} falling back to {FALLBACK_BRANCH}",
                    file=sys.stderr,
                )

            ret[package] = f'{repo}@{branch}'

    return ret


def from_meta_release(meta_release: str) -> dict[str, str]:
    """Get the compatible branches for a given Cylc meta-release.

    This sets a GitHub action output for each Cylc component.

    Args:
        meta_release:
            The Cylc meta-release e.g. 8.0, 8.1, 8.2, etc.

    Returns:
        A mapping of package names to their compatible branches in the form 'repo@branch'.
    """
    # load the meta-release metadata - how meta
    with open('branches.json', 'r') as info:
        data = json.load(info)

    if (not (meta_dict := data['meta_releases'].get(meta_release))):
        sys.exit(f"::error::No meta-release found for: {meta_release}")

    # extract the compatible Cylc component versions
    return {
        repo.split('/', maxsplit=1)[1].replace('-', '_'): f'{repo}@{branch}'
        for repo, branch in meta_dict.items()
    }


if __name__ == '__main__':
    mapping = (
        from_meta_release(meta_release)
        if (meta_release := os.environ.get('META_RELEASE'))
        else from_dependencies()
    )
    write_github_output(mapping, os.environ['GITHUB_OUTPUT'])
    write_summary(mapping, os.environ['GITHUB_STEP_SUMMARY'])
