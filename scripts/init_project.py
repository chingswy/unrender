#!/usr/bin/env python3
"""Create or refresh an unrender project: copy the whitelisted skill folders 1:1 into it.

    python3 scripts/init_project.py output/<name>

Copies unrender/, scripts/ and references/ (replacing the project's copies), makes the
project a git repository with tmp/ ignored. Refuses when the project has uncommitted
edits in those folders: they belong in the skill.
"""
import shutil, subprocess, sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
FOLDERS = ['unrender', 'scripts', 'references']
IGNORE = ['tmp/', '__pycache__/', '.DS_Store', '*.blend', '*.blend1', '*.exr']


def git(project, *args):
    return subprocess.run(['git', '-C', str(project), *args], check=True, capture_output=True, text=True).stdout


def main():
    if len(sys.argv) != 2 or sys.argv[1].startswith('-'):
        sys.exit(__doc__)
    project = Path(sys.argv[1]).resolve()
    if project == SKILL:
        sys.exit('Choose a project directory separate from the skill source')
    project.mkdir(parents=True, exist_ok=True)
    if not (project / '.git').exists():
        git(project, 'init', '-q')
    dirty = git(project, 'status', '--porcelain', '--', *FOLDERS)
    if dirty:
        sys.exit(f'uncommitted edits in copied folders, move them to the skill first:\n{dirty}')
    for name in FOLDERS:
        shutil.rmtree(project / name, ignore_errors=True)
        shutil.copytree(SKILL / name, project / name, ignore=shutil.ignore_patterns('__pycache__', '.DS_Store'))
    requirements = project / 'requirements.txt'
    if not requirements.exists():
        shutil.copy2(SKILL / 'requirements.txt', requirements)
    gitignore = project / '.gitignore'
    lines = gitignore.read_text().splitlines() if gitignore.exists() else []
    gitignore.write_text('\n'.join(lines + [p for p in IGNORE if p not in lines]) + '\n')
    (project / 'tmp').mkdir(exist_ok=True)
    print('copied', ', '.join(FOLDERS), 'into', project)


if __name__ == '__main__':
    main()
