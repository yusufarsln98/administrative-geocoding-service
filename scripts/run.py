#!/usr/bin/env python
import sys
import subprocess

TASKS = {
    'lint': ['ruff', 'check', '.'],
    'lint-fix': ['ruff', 'check', '.', '--fix'],
    'type-check': ['mypy', '.'],
    'check': None,  # Special case: run lint then type-check
    'start': ['docker', 'compose', 'up', '-d'],
    'stop': ['docker', 'compose', 'down'],
    'manage': [sys.executable, 'manage_osm.py'],
    'archive': ['bash', 'scripts/archive.sh'],
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in TASKS:
        print(f'Usage: {sys.argv[0]} <task_name>')
        print(f"Available tasks: {', '.join(TASKS.keys())}")
        sys.exit(1)

    task_name = sys.argv[1]

    if task_name == 'check':
        res_lint = subprocess.run(['ruff', 'check', '.'])
        res_type = subprocess.run(['mypy', '.'])
        sys.exit(res_lint.returncode or res_type.returncode)

    else:
        cmd = TASKS[task_name]
        res = subprocess.run(cmd)
        sys.exit(res.returncode)


if __name__ == '__main__':
    main()
