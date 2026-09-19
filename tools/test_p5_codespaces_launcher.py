from pathlib import Path

p=Path(__file__).with_name('start_p5_codespace.ps1')
cmd=Path(__file__).resolve().parents[1]/'SOS_P5_CODESPACES_NOW.cmd'
if not p.is_file():
    raise SystemExit('RED: launcher missing')
if not cmd.is_file():
    raise SystemExit('RED: one-click cmd missing')
s=p.read_text(encoding='utf-8')
required=[
    '/user',
    'settings/billing/usage/summary',
    'product=codespaces',
    'codespaces/machines',
    '.devcontainer/p5/devcontainer.json',
    "'codespace','create'",
    '--idle-timeout',
    '--retention-period',
    'MIN_FREE_CORE_HOURS',
    'MIN_FREE_STORAGE_GB_MONTH',
    'netAmount',
]
for x in required:
    if x not in s:
        raise SystemExit(f'RED: missing {x}')
for bad in ['budget create','settings/billing/budgets','--web']:
    if bad.lower() in s.lower():
        raise SystemExit(f'RED: forbidden paid/interactive surface {bad}')
c=cmd.read_text(encoding='utf-8')
if 'tools\\start_p5_codespace.ps1' not in c:
    raise SystemExit('RED: cmd does not invoke guarded launcher')
if 'No paid fallback was enabled' not in c:
    raise SystemExit('RED: cmd lacks no-paid boundary')
print('P5_CODESPACES_LAUNCHER_STATIC_PASS')
