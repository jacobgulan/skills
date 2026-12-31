#!/usr/bin/env python3
"""Launch one bounded smart-delegate-dynamic worker through a vendor CLI (Linux/WSL).

One command starts one worker. The role decides the vendor, model, effort and access;
roles.json is the only place those are set. Standard library only.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import errno
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import re
import select
import shutil
import signal
import socket
import stat
import subprocess
import sys
import threading
import time
import uuid
import zoneinfo


ROOT = Path(os.environ.get('SD_WORKERS_HOME') or (Path.home() / '.cache' / 'sd-workers'))
SKILL_DIR = Path(__file__).resolve().parent.parent
GUARDIAN = Path(__file__).resolve().with_name('guardian.py')
ROLES_FILE = Path(os.environ.get('SD_ROLES_FILE') or (SKILL_DIR / 'roles.json'))
# Rules the owner writes for one project: where workers may not run and what every worker is told.
# The file is optional and lives outside the skill, so installing a new copy does not remove it.
PROJECT_RULES_FILE = Path(os.environ.get('SD_PROJECT_RULES')
                          or (Path.home() / '.config' / 'sd-workers' / 'project-rules.json'))
EFFORTS = ['low', 'medium', 'high', 'xhigh']
ACCESS = ('read', 'write', 'scratch-write')
VENDORS = ('anthropic', 'openai', 'google')
# What the caller may record about a run. The launcher copies these and never acts on them.
LABELS = ('task_id', 'checkpoint', 'panel_id', 'tag', 'review_tier', 'author_vendor')
REVIEW_TIERS = ('medium', 'medium-wide', 'large', 'critical')   # a small change has no review seats
LABEL = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}')
# Common credential shapes, as a guard against a slip. It cannot recognise every secret.
SECRET_LABEL = re.compile(r'(?:^|[._-])(?:(?:sk|pk|rk)[-_]|gh[opusr]_|github_pat_|glpat-|xox[a-z]-|AKIA|ASIA|AIza|eyJ)'
                          r'[A-Za-z0-9_-]{16,}')
DEFAULT_WORKERS_PER_ORCHESTRATOR = 3
MAX_WORKERS_PER_ORCHESTRATOR = 12
# Variables a harness sets to its own session ID in the commands it runs, in order of preference. The
# Codex ones count only where they are exported: a Windows session does not pass them into WSL by itself.
SESSION_ENV = ('CLAUDE_CODE_SESSION_ID', 'CODEX_THREAD_ID', 'CODEX_SESSION_ID')
# Processes that can stand between an orchestrator and this launcher without being the orchestrator.
PASS_THROUGH = {'sh', 'bash', 'dash', 'zsh', 'fish', 'ksh', 'timeout', 'env', 'nohup', 'setsid', 'nice',
                'stdbuf', 'xargs', 'time', 'sudo', 'script'}
# WSL's own processes above a command started by wsl.exe: Relay(N), SessionLeader, init-systemd(Ubuntu).
# Each wsl.exe call gets a fresh Relay, so none of them says which orchestrator is calling. The kernel
# cuts names to 15 characters, so a closing bracket may be missing.
WSL_WRAPPER = re.compile(r'(Relay|SessionLeader|init|init-systemd)(\(.*)?', re.DOTALL)
COUNT_WORDS = ('Zero', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten',
               'Eleven', 'Twelve')
SCRATCH_MARKER = '.sd-scratch'
MIN_LOG_ENTRIES = 20
# Vendor messages that mean "you are out of allowance", as opposed to an ordinary failure. They are
# matched only against the vendor's own final error, and each must open that error: a number, the word
# "quota", a limit mentioned further in or a CLI giving up after HTTP 429 proves nothing. roles.json
# may replace them under limits.patterns once a real message has been seen.
LIMIT_OPENING = r'\A\s*(?:(?:API )?Error:\s*|stream disconnected before completion:\s*)*(?:429[\s:]+)?'
DEFAULT_LIMIT_PATTERNS = [LIMIT_OPENING + wording for wording in (
    # Claude Code 2.1, observed: "You've hit your Fable limit · resets 3am (America/New_York)"
    r"you(?:'|\u2019)?ve (?:hit|reached) your (?:[\w.-]+ ){0,4}limit\b",
    # Antigravity 1.5.27, observed: "Individual quota reached. Please upgrade your subscription ..."
    r'individual quota reached\b',
    # The rest narrow what the earlier, looser patterns accepted; none has been seen here in a real run.
    r'(?:Claude (?:AI )?)?usage limit(?: (?:was |has been )?(?:reached|exceeded|hit)\b|\.?\s*\Z)',
    r'(?:[\w.-]+ )?(?:5-hour|session|daily|weekly|monthly) limit reached\b',
    r'rate limit (?:reached|exceeded)\b',
    r'\{.{0,80}"type":\s*"rate_limit_error"',
    r'RESOURCE_EXHAUSTED\b.{0,40}\b(?:quota|rate limit|capacity)\b',
    r'resource has been exhausted \(e\.g\. check quota\)',
    r'you(?: have|\'ve)? exceeded your current quota\b',
    r'you have exhausted your (?:daily )?(?:capacity|quota)\b',
    r'quota exceeded\. Check your plan and billing details',
    r'no capacity available for model\b',
    r"(?:you(?:'|\u2019)re|your workspace is) out of (?:credits|extra usage)\b")]
# Limits of this machine or of the run itself. A message naming one is never about the allowance,
# whichever pattern it also matches, including the owner's own.
NOT_ALLOWANCE = re.compile(
    r'\b(?:disk|inodes?|file ?system|storage|EDQUOT|ENOSPC|EMFILE|ENFILE|EAGAIN|errno|os error|no space left|'
    r'file descriptors?|open files|out of memory|context|max[ _-]?turns|(?:turns?|steps?|time|memory|tool(?:[ -]calls?)?|'
    r'(?:output|input) tokens?|message size) limit|tool (?:call|use|error|execution|failed))\b', re.IGNORECASE)
DEFAULT_COOLDOWN_MINUTES = 60
MAX_MARK_MINUTES = 7 * 24 * 60   # a reset time read from a vendor's message is never trusted past a week
# Time, step and token limits for one run. roles.json may replace them under `defaults` and, for one
# role, under that role's `limits`; a flag on the command line wins over both.
DEFAULT_RUN_LIMITS = {'timeout_seconds': 900, 'max_steps': 60, 'max_tokens': 600000}
RUN_LIMIT_FLAGS = {'timeout_seconds': 'timeout', 'max_steps': 'max_steps', 'max_tokens': 'max_tokens'}
# Folders Antigravity's headless mode refuses to read whatever its settings say (agy 1.5.27, observed:
# `.cache` is refused; `.sd`, `.codex`, `.github`, `.config` and git-ignored files are read). A required
# file under one of them is handed to a Google read worker at a readable path instead.
DEFAULT_GOOGLE_UNREADABLE_DIRS = ['.cache']
REQUIRED_COPY_DIR = 'sd-required'
DEFAULT_NO_ANSWER_RETRIES = 1
OUTCOMES = ('accepted', 'accepted-after-followup', 'reworked', 'rejected', 'unused')
MAX_SLOT_WAIT_SECONDS = 7200   # a wait for a free slot is always bounded
SLOT_POLL_SECONDS = 1.0
MEMORY_SAMPLE_SECONDS = 2.0    # how often a running worker's memory is read
# Where the machine's available memory is read. The variable is for the tests.
MEMINFO_FILE = Path(os.environ.get('SD_MEMINFO_FILE') or '/proc/meminfo')

CONTRACT_COMMON = (
    'You are a bounded worker for an orchestrating agent. Follow the brief below and the '
    'current repository requirements. Do not delegate, including through skills, sub-agents '
    'or agent tools; return requests for more agents to the orchestrator. Do not commit, '
    'push, publish, install global software or contact anyone. Do not retry or work around '
    'a denied action. Stop dependent work when requirements or permitted tools are missing, '
    'report the blocker, and continue independent authorized work when useful. Return the '
    'shortest complete report, normally no more than 500 words. Completing this run does '
    'not mean the orchestrator has accepted the result.'
)
CONTRACT_ACCESS = {
    'read': (
        'This assignment is read-only. Do not create, edit, move or delete files, and do '
        'not write patch text for copying: report findings and requirements instead. Give '
        'a file and line, or a failing input, for every finding.'
    ),
    'write': (
        'Change only the files the brief assigns to you, in this working directory. '
        'Preserve unrelated work. Work in small coherent steps so a checkable artifact '
        'exists if you are interrupted. Leave your changes uncommitted: git commit and git '
        'push are refused here, and the orchestrator commits. Report changed paths, the checks '
        'you ran and their results. Keep implementation in files, not in the report.'
    ),
    'scratch-write': (
        'This working directory is a disposable scratch copy. Create and edit files only '
        'inside it. Nothing here is merged as written: another writer integrates it, so '
        'list every file you created or changed and how to run the result.'
    ),
}
CONTRACT_VENDOR = {
    'anthropic': '',
    'openai': (
        'Before you finish, list each numbered item in the brief as DONE (verified) or '
        'BLOCKED (exact cause); do not stop while an item you can complete is open. End '
        'with a section titled "Obstacles and unverified assumptions", even if it is '
        'empty. Prefer the smallest change consistent with existing patterns.'
    ),
    'google': (
        'Ground every claim: exact file path, line number and, where relevant, the command '
        'output you observed. When a finding concerns changed behaviour, list the callers '
        'or consumers you checked. Say plainly what you did not check.'
    ),
}


# Added for Google read roles only. Antigravity cannot ask for approval in a headless run, and a
# single refused tool call ends the run with an empty answer.
CONTRACT_GOOGLE_READ = (
    'Use only your file viewing and search tools, on files inside this working directory. Do '
    'not run terminal or shell commands, and do not open anything outside this directory or '
    'under a folder named {unreadable}. This run cannot approve those actions, and one refused '
    'call ends it with no answer at all. If you cannot finish without one, say so in your '
    'report instead of trying it.'
)


class WorkerError(Exception):
    pass


# ---------------------------------------------------------------- roles

def load_roles(path=None):
    path = Path(path or ROLES_FILE)
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        roles, models = data['roles'], data['models']
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise WorkerError(f'Cannot read roles file {path}.') from error
    for name, role in roles.items():
        vendor, access = role.get('vendor'), role.get('access')
        if vendor not in VENDORS or access not in ACCESS:
            raise WorkerError(f'Role {name}: unknown vendor or access.')
        if role.get('model') not in models.get(vendor, {}):
            raise WorkerError(f'Role {name}: model is not listed for {vendor}.')
        if role.get('effort') not in EFFORTS or role.get('max_effort') not in EFFORTS:
            raise WorkerError(f'Role {name}: effort must be one of {EFFORTS}.')
        if EFFORTS.index(role['max_effort']) < EFFORTS.index(role['effort']):
            raise WorkerError(f'Role {name}: max_effort is below effort.')
        entry = models[vendor][role['model']]
        if isinstance(entry, dict):   # effort-qualified IDs: every effort the role allows must be listed
            span = EFFORTS[EFFORTS.index(role['effort']):EFFORTS.index(role['max_effort']) + 1]
            missing = [e for e in span if not (isinstance(entry.get(e), str) and entry[e])]
            if missing:
                raise WorkerError(f'Role {name}: model {role["model"]} lists no ID for effort {", ".join(missing)}.')
        elif not (isinstance(entry, str) and entry):
            raise WorkerError(f'Role {name}: model {role["model"]} must be an ID or an effort-to-ID map.')
        # Standing rules of this skill, enforced where the model is chosen.
        realism = name == 'write-realism'
        if realism and ((vendor, role['model'], entry, access) !=
                        ('openai', 'astra', 'gpt-6.3-astra', 'write') or role.get('fallback')):
            raise WorkerError('write-realism requires GPT-6.3 Astra with write access and no fallback.')
        if vendor == 'openai' and access != 'read' and not realism:
            raise WorkerError(f'Role {name}: OpenAI writes require write-realism.')
        if access == 'write' and vendor != 'anthropic' and not realism:
            raise WorkerError(f'Role {name}: use an Anthropic writer or write-realism.')
        if access == 'scratch-write' and vendor != 'google':
            raise WorkerError(f'Role {name}: scratch-write is the Google new-work lane.')
        check_fallback(name, role, models)
        check_run_limits(f'Role {name}', role.get('limits'))
    check_run_limits('defaults', data.get('defaults'))
    no_answer_settings(data)
    tier_settings(data)
    unreadable_dirs(data)
    for vendor, table in models.items():
        for alias, model_id in table.items():
            ids = list(model_id.values()) if isinstance(model_id, dict) else [model_id]
            if 'sonnet' in (alias + ' '.join(str(i) for i in ids)).lower():
                raise WorkerError('Sonnet is not used in this skill; remove it from roles.json.')
    pool_settings(data)
    return data


def check_run_limits(where, table):
    if table is None:
        return
    if not isinstance(table, dict) or set(table) - set(RUN_LIMIT_FLAGS):
        raise WorkerError(f'{where}: limits may set only {", ".join(RUN_LIMIT_FLAGS)}.')
    for key, value in table.items():
        whole = key != 'timeout_seconds'
        good = (not isinstance(value, bool) and isinstance(value, int if whole else (int, float))
                and math.isfinite(value) and value > 0)
        if not good:
            raise WorkerError(f'{where}: {key} must be a positive {"whole " if whole else ""}number.')


def run_limits(data, role_name):
    """The limits one run of this role gets when no flag says otherwise."""
    return {**DEFAULT_RUN_LIMITS, **(data.get('defaults') or {}),
            **(data['roles'][role_name].get('limits') or {})}


def no_answer_settings(data):
    """(times a run that ended with no answer is tried again on the same seat, whether the role's
    fallback seats are then used)."""
    settings = data.get('limits') if isinstance(data.get('limits'), dict) else {}
    retries = settings.get('no_answer_retries', DEFAULT_NO_ANSWER_RETRIES)
    if isinstance(retries, bool) or not isinstance(retries, int) or not 0 <= retries <= 2:
        raise WorkerError('limits.no_answer_retries must be 0, 1 or 2.')
    fall = settings.get('fallback_on_no_answer', True)
    if not isinstance(fall, bool):
        raise WorkerError('limits.fallback_on_no_answer must be true or false.')
    return retries, fall


def tier_settings(data):
    """How much one changed line in a test file counts toward the size that makes a change large.
    1 counts it fully, which is the rule as first written; 0 leaves tests out of the size."""
    settings = data.get('tier') if isinstance(data.get('tier'), dict) else {}
    weight = settings.get('test_line_weight', 1)
    if isinstance(weight, bool) or not isinstance(weight, (int, float)) or not 0 <= weight <= 1:
        raise WorkerError('tier.test_line_weight must be a number from 0 to 1.')
    return weight


def unreadable_dirs(data):
    names = data.get('google_unreadable_dirs', DEFAULT_GOOGLE_UNREADABLE_DIRS)
    if not isinstance(names, list) or not all(isinstance(n, str) and n and '/' not in n for n in names):
        raise WorkerError('google_unreadable_dirs must be a list of folder names.')
    return names


def fallback_list(role):
    fallback = role.get('fallback')
    if fallback is None:
        return []
    return fallback if isinstance(fallback, list) else [fallback]


def check_fallback(name, role, models):
    """Fallback seats are tried in order when the seat before them is out of allowance. They keep
    the role's access and lens, so the same standing rules apply to them."""
    seen = {(role['vendor'], role['model'])}
    for seat in fallback_list(role):
        vendor, alias, effort = (seat.get(k) for k in ('vendor', 'model', 'effort')) if isinstance(seat, dict) else (None,) * 3
        if vendor not in VENDORS or effort not in EFFORTS:
            raise WorkerError(f'Role {name}: each fallback needs a vendor, a model and an effort.')
        if (vendor, alias) in seen:
            raise WorkerError(f'Role {name}: fallback {vendor}/{alias} repeats a model already in the chain.')
        seen.add((vendor, alias))
        entry = models.get(vendor, {}).get(alias)
        model = entry.get(effort) if isinstance(entry, dict) else entry
        if not (isinstance(model, str) and model):
            raise WorkerError(f'Role {name}: fallback model {alias} has no ID for effort {effort}.')
        if role['access'] != 'read' and vendor != 'anthropic':
            # Astra is never a fallback writer; Google writes only as the primary seat of a scratch role.
            raise WorkerError(f'Role {name}: only an Anthropic model can be the fallback for a writing role.')


def fallback_specs(data, role_name):
    role = data['roles'][role_name]
    specs = []
    for seat in fallback_list(role):
        entry = data['models'][seat['vendor']][seat['model']]
        specs.append({'role': role_name, 'vendor': seat['vendor'], 'model_alias': seat['model'],
                      'model': entry.get(seat['effort']) if isinstance(entry, dict) else entry,
                      'effort': seat['effort'], 'access': role['access'], 'lens': role.get('lens', '')})
    return specs


def resolve(data, role_name, effort=None):
    role = data['roles'].get(role_name)
    if role is None:
        raise WorkerError(f'Unknown role {role_name}; run the roles command for the list.')
    if role.get('enabled') is False:
        raise WorkerError(f'Role {role_name} is not enabled: {role.get("disabled_reason", "no reason given")}')
    chosen = effort or role['effort']
    low, high = EFFORTS.index(role['effort']), EFFORTS.index(role['max_effort'])
    if chosen not in EFFORTS or not low <= EFFORTS.index(chosen) <= high:
        raise WorkerError(f'Role {role_name} allows effort {role["effort"]} to {role["max_effort"]}.')
    entry = data['models'][role['vendor']][role['model']]
    model = entry.get(chosen) if isinstance(entry, dict) else entry
    if not model:   # no fallback to another effort's ID
        raise WorkerError(f'Role {role_name}: no model ID is listed for effort {chosen}.')
    return {'role': role_name, 'vendor': role['vendor'], 'model_alias': role['model'],
            'model': model, 'effort': chosen,
            'access': role['access'], 'lens': role.get('lens', '')}


# ---------------------------------------------------------------- shared helpers

def positive_int(value):
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError('must be positive')
    return number


def positive_float(value):
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError('must be finite and positive')
    return number


def cli_label(value):
    """A caller's identifier on the command line: one short plain token, so it holds no path, address or
    free text. The refusals never repeat the value, which may be something that was not meant to be recorded."""
    if not LABEL.fullmatch(value):
        raise argparse.ArgumentTypeError(
            'must be 1 to 64 ASCII letters, digits, ".", "_" or "-", starting with a letter or digit')
    if SECRET_LABEL.search(value):
        raise argparse.ArgumentTypeError('looks like a credential; use a plain identifier')
    return value


def add_label_flags(parser):
    parser.add_argument('--task-id', type=cli_label, metavar='ID', help='Task this run belongs to.')
    parser.add_argument('--checkpoint', type=cli_label, metavar='ID', help='Frozen state under work, such as a commit ID.')
    parser.add_argument('--panel-id', type=cli_label, metavar='ID', help='One ID shared by the seats of one review round.')
    parser.add_argument('--tag', type=cli_label, metavar='WORD',
                        help='One word that keeps a batch or evaluation apart in `stats`. Leave it out for ordinary work.')


def given_labels(args):
    """The labels on this command line. One that was not given is left out, never recorded as null."""
    return {name: getattr(args, name) for name in LABELS if getattr(args, name) is not None}


def find_binary(names, extra=()):
    for name in names:
        found = shutil.which(name)
        candidates = ([Path(found)] if found else []) + [Path.home() / d / name for d in extra]
        for candidate in candidates:
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return str(candidate)
    return None


def quiet(cmd, env, timeout=20):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=timeout)
    except (subprocess.SubprocessError, OSError):
        return None


def last_json_object(text):
    """The last top-level JSON object in text, or None. Tolerates leading noise."""
    text = text.strip()
    with contextlib.suppress(ValueError):
        value = json.loads(text)
        return value if isinstance(value, dict) else None
    for line in reversed(text.splitlines()):
        with contextlib.suppress(ValueError):
            value = json.loads(line)
            if isinstance(value, dict):
                return value
    return None


def non_negative_int(value):
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def no_tokens(usage, *required):
    """Whether the vendor positively reports that a run used no tokens: every required count is there,
    and every count there is is zero. A missing or unreadable report is not evidence."""
    if not isinstance(usage, dict) or any(non_negative_int(usage.get(key)) is None for key in required):
        return False
    return not any(value for key, value in usage.items() if key.endswith('_tokens'))


def utc_now():
    return dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def process_info(pid):
    """(name, parent pid, start time) of a process, read from /proc; None if it is gone."""
    try:
        text = Path(f'/proc/{int(pid)}/stat').read_text()
        rest = text[text.rfind(')') + 2:].split()
        return text[text.find('(') + 1:text.rfind(')')], int(rest[1]), rest[19]
    except (OSError, ValueError, IndexError, TypeError):
        return None


def process_alive(pid, started):
    info = process_info(pid)
    return bool(info) and info[2] == started


def orchestrator_pool(explicit=None):
    """Say which orchestrator this job belongs to. Each orchestrator has its own pool of workers.

    In order: a name given with --pool or SD_POOL; the session ID the harness puts in the commands it
    runs; the nearest process above this one that is not a shell or a wrapper; and, failing all of
    those, one pool shared by everything that could not be told apart. A command started through
    wsl.exe has only WSL's own processes above it, so without a name or an ID it uses the shared pool."""
    key = source = None
    named = explicit if explicit is not None else os.environ.get('SD_POOL')
    if named is not None:
        if not named.strip():
            raise WorkerError('The pool name is empty; give --pool or SD_POOL a name, or leave it out.')
        key, source = 'name:' + named.strip(), '--pool' if explicit is not None else 'SD_POOL'
    if key is None:
        for name in SESSION_ENV:
            if os.environ.get(name):
                key, source = f'{name}:{os.environ[name]}', name
                break
    if key is None:
        pid = os.getppid()
        for _ in range(40):
            info = process_info(pid)
            if pid <= 1 or info is None or WSL_WRAPPER.fullmatch(info[0]):
                break
            if info[0] not in PASS_THROUGH and not info[0].startswith('python'):
                key, source = f'process:{pid}:{info[2]}', f'process {pid} ({info[0]})'
                break
            pid = info[1]
    if key is None:
        key, source = 'machine', 'no orchestrator found, so the shared pool'
    pool_id = hashlib.sha256(key.encode('utf-8')).hexdigest()[:16]
    return {'id': pool_id, 'source': source, 'dir': ROOT / 'pools' / pool_id}


def pool_settings(data):
    """(workers one orchestrator may run at once, ceiling for the whole machine or None, least
    available memory in MB a new worker may start with or None)."""
    settings = data.get('limits') if isinstance(data.get('limits'), dict) else {}
    per = settings.get('workers_per_orchestrator', DEFAULT_WORKERS_PER_ORCHESTRATOR)
    if isinstance(per, bool) or not isinstance(per, int) or not 1 <= per <= MAX_WORKERS_PER_ORCHESTRATOR:
        raise WorkerError('limits.workers_per_orchestrator must be a whole number from 1 to '
                          f'{MAX_WORKERS_PER_ORCHESTRATOR}.')
    ceiling = settings.get('workers_on_machine')
    if ceiling is not None and (isinstance(ceiling, bool) or not isinstance(ceiling, int) or ceiling < per):
        raise WorkerError('limits.workers_on_machine must be a whole number no smaller than '
                          'limits.workers_per_orchestrator, or be left out for no ceiling.')
    floor = settings.get('min_available_memory_mb')
    if floor is not None and (isinstance(floor, bool) or not isinstance(floor, int) or floor < 1):
        raise WorkerError('limits.min_available_memory_mb must be a whole number of megabytes above 0, '
                          'or be left out for no memory check.')
    return per, ceiling, floor


def count_word(number):
    return COUNT_WORDS[number] if 0 <= number < len(COUNT_WORDS) else str(number)


def available_memory_mb():
    """What the kernel says new work could use without swapping (MemAvailable), in MB. None where it
    cannot be read; a memory floor then lets the job through rather than stopping all work."""
    try:
        for line in MEMINFO_FILE.read_text(encoding='utf-8').splitlines():
            if line.startswith('MemAvailable:'):
                return int(line.split()[1]) // 1024
    except (OSError, ValueError, IndexError):
        pass
    return None


TRACE_COUNT = 64
TRACE_BYTES = 1024 * 1024
TRACE_TTL = 7 * 86400
EVENT_BYTES = 2 * 1024 * 1024
REPORT_BYTES = 4 * 1024 * 1024


def proc_row(pid):
    # Never retain arbitrary comm, argv, cwd or environment values.
    try:
        raw = Path('/proc', str(pid), 'stat').read_bytes()
        end = raw.rindex(b')')
        fields = raw[end + 2:].split()
        comm = raw[raw.index(b'(') + 1:end]
        name = comm.decode('ascii') if re.fullmatch(
            rb'python(?:3(?:\.\d{1,2})?)?|node|codex|claude|agy|git|bash|sh|rg|sleep', comm) else 'other'
        return dict(pid=pid, ppid=int(fields[1]), session=int(fields[3]),
                    start_ticks=int(fields[19]), rss_kib=int(fields[21]) * os.sysconf('SC_PAGE_SIZE') // 1024,
                    command=name + ' [redacted]')
    except (OSError, ValueError, IndexError):
        return None


def process_tree(pid, session=None):
    children, rows = {}, {}
    with os.scandir('/proc') as entries:
        for entry in entries:
            if entry.name.isdigit() and (row := proc_row(int(entry.name))):
                rows[row['pid']] = row
                children.setdefault(row['ppid'], []).append(row['pid'])
    pending = [n for n, r in rows.items() if session and r['session'] == session]
    pending.append(pid)
    while pending:
        n = pending.pop()
        if row := rows.pop(n, None):
            pending.extend(children.get(n, ()))
            yield row


def prune_traces(root):
    # Lock the launch record for the lifetime of a trace. Never prune live runs.
    now = time.time()
    old = sorted((p for p in root.iterdir() if re.fullmatch(r'\d{8}T\d{6}Z-[a-f0-9]{8}', p.name)
                  and not p.is_symlink() and p.is_dir()), reverse=True)
    for index, folder in enumerate(old):
        with contextlib.suppress(OSError):
            if index < TRACE_COUNT - 1 and now - folder.stat().st_mtime < TRACE_TTL:
                continue
            with (folder / 'launch.jsonl').open('rb') as launch:
                fcntl.flock(launch, fcntl.LOCK_EX | fcntl.LOCK_NB)
                for name in ('previous.jsonl', 'samples.jsonl', 'launch.jsonl'):
                    (folder / name).unlink(missing_ok=True)
                folder.rmdir()


class Trace:
    """Separate from raw logs. One locked launch file and two bounded sample segments."""
    def __init__(self, action):
        self.stamp = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ-') + uuid.uuid4().hex[:8]
        self.folder = ROOT / 'traces' / self.stamp
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.child = self.thread = self.launch = None
        self.disabled = False
        try:
            root = self.folder.parent
            root.mkdir(mode=0o700, parents=True, exist_ok=True)
            st = root.lstat()
            if root.is_symlink() or st.st_uid != os.getuid() or st.st_mode & 0o077:
                raise PermissionError('private trace storage required')
            prune_traces(root)
            self.folder.mkdir(mode=0o700)
            self.launch = self.open_private('launch.jsonl')
            fcntl.flock(self.launch, fcntl.LOCK_EX)
            self.boot = str(uuid.UUID(Path('/proc/sys/kernel/random/boot_id').read_text().strip()))
            self.hz = os.sysconf('SC_CLK_TCK')
            launcher = proc_row(os.getpid())
            if not launcher:
                raise OSError('missing launcher')
            launcher['command'] = 'python3 worker.py ' + action + ' [redacted]'
            self.write(self.launch, 'launch', process=launcher)
            self.thread = threading.Thread(target=self.loop, daemon=True)
            self.thread.start()
        except (OSError, ValueError, RuntimeError):
            self.disable()

    def open_private(self, name):
        return open(self.folder / name, 'ab', opener=lambda p, flags: os.open(
            p, flags | os.O_NOFOLLOW | os.O_EXCL, 0o600))

    def disable(self):
        if not self.disabled:
            print('Warning: private process tracing unavailable or incomplete.', file=sys.stderr)
        self.disabled = True
        self.stop.set()

    def write(self, stream, event, **data):
        record = dict(event=event, utc=dt.datetime.now(dt.timezone.utc).isoformat(),
                      boot_id=self.boot, boot_seconds=time.clock_gettime(time.CLOCK_BOOTTIME),
                      ticks_per_second=self.hz, run=self.stamp, **data)
        stream.write(json.dumps(record, separators=(',', ':')).encode() + b'\n')
        stream.flush()
        os.fsync(stream.fileno())

    def attach(self, pid):
        with self.lock:
            self.child = pid
            if self.disabled:
                return
            try:
                self.write(self.launch, 'spawn', process=proc_row(pid) or dict(pid=pid, unavailable=True))
            except OSError:
                self.disable()
        self.sample()

    def sample(self):
        with self.lock:
            if self.disabled:
                return
            try:
                rows = list(process_tree(os.getpid(), self.child))
                path = self.folder / 'samples.jsonl'
                if path.exists() and path.stat().st_size >= TRACE_BYTES:
                    path.replace(self.folder / 'previous.jsonl')
                if path.exists():
                    stream = open(path, 'ab', opener=lambda p, flags: os.open(p, flags | os.O_NOFOLLOW, 0o600))
                else:
                    stream = self.open_private(path.name)
                with stream:
                    self.write(stream, 'sample', processes=rows[:512], omitted=max(0, len(rows)-512),
                               tree_rss_kib=sum(r['rss_kib'] for r in rows),
                               available_mb=available_memory_mb())
            except (OSError, ValueError):
                self.disable()

    def loop(self):
        while not self.stop.wait(MEMORY_SAMPLE_SECONDS):
            self.sample()

    def close(self):
        self.stop.set()
        if self.thread and self.thread.ident is not None:
            self.thread.join()
        if self.launch:
            self.launch.close()


def text_lines(path):
    """Match str.splitlines without retaining whole files or even whole lines."""
    if path.is_symlink() or not path.is_file():
        return 0
    total, partial = 0, False
    with path.open(encoding='utf-8') as source:
        for block in iter(lambda: source.read(65536), ''):
            parts = block.splitlines(keepends=True)
            total += len(parts)
            partial = block[-1] not in '\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029'
            total -= partial
    return total + partial


def pump_output(source, output, adapter):
    # Keep complete raw logs. Never parse a partial event as a separate action.
    oversized = False
    for line in iter(lambda: source.readline(EVENT_BYTES + 1), b''):
        output.write(line)
        if len(line) > EVENT_BYTES:
            oversized = True
            while line and not line.endswith(b'\n'):
                line = source.readline(65536)
                output.write(line)
        else:
            adapter.feed(line)
        output.flush()
    return oversized


def report_text(path, tail=False):
    """At most REPORT_BYTES from the start of a file, or from its end, and whether any of it was left out."""
    with path.open('rb') as stream:
        skipped = max(0, os.fstat(stream.fileno()).st_size - REPORT_BYTES) if tail else 0
        stream.seek(skipped)
        raw = stream.read(REPORT_BYTES + 1)
    return raw[:REPORT_BYTES].decode('utf-8', 'replace'), bool(skipped) or len(raw) > REPORT_BYTES



def tree_memory_mb(root_pid):
    """Resident memory, in MB, of a worker and everything it started: each process in its session
    or descended from it. A page shared by several processes is counted once for each, so the sum
    reads high. None where /proc cannot be read."""
    found = {}
    try:
        names = [entry.name for entry in os.scandir('/proc') if entry.name.isdigit()]
    except OSError:
        return None
    for name in names:
        try:
            text = Path('/proc', name, 'stat').read_text()
            rest = text[text.rfind(')') + 2:].split()
            found[int(name)] = (int(rest[1]), int(rest[3]), int(rest[21]))   # parent, session, pages
        except (OSError, ValueError, IndexError):
            continue

    def belongs(pid):
        seen = set()
        while pid in found and pid not in seen:
            if pid == root_pid or found[pid][1] == root_pid:
                return True
            seen.add(pid)
            pid = found[pid][0]
        return False

    pages = sum(found[pid][2] for pid in found if belongs(pid))
    return round(pages * os.sysconf('SC_PAGE_SIZE') / 1048576)


class MemoryWatch:
    """Reads a running worker's memory every few seconds and keeps the extremes for its result."""

    def __init__(self, pid):
        self.pid, self.peak, self.samples, self.due = pid, None, 0, 0.0
        self.at_start = self.lowest = available_memory_mb()

    def sample(self):
        now = time.monotonic()
        if now < self.due:
            return
        self.due = now + MEMORY_SAMPLE_SECONDS
        used, free = tree_memory_mb(self.pid), available_memory_mb()
        if used is not None:
            self.peak, self.samples = max(self.peak or 0, used), self.samples + 1
        if free is not None:
            self.lowest = free if self.lowest is None else min(self.lowest, free)

    def record(self):
        return {'peak_mb': self.peak, 'samples': self.samples, 'available_at_start_mb': self.at_start,
                'lowest_available_mb': self.lowest}


def take_lock(folder, stem, count):
    for number in range(count):
        candidate = (folder / f'{stem}-{number}.lock').open('a+')
        try:
            fcntl.flock(candidate, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            candidate.close()
            continue
        return candidate
    return None


def release_lock(handle):
    with contextlib.suppress(OSError):
        handle.seek(0)
        handle.truncate()
    # Closed, not unlocked: a guardian still stopping its worker holds a copy, and the lock with it.
    handle.close()


def directory_ids(root):
    """Device and inode of a directory, then of each one above it. Tells one directory under two names,
    such as a bind mount or another letter case on a mounted Windows drive."""
    found = []
    for path in (root, *root.parents):
        with contextlib.suppress(OSError):
            info = path.stat()
            found.append([info.st_dev, info.st_ino])
    return found


def claim_root(root):
    """Reserve a resolved directory for one writer, in every pool, or refuse if a running writer has it,
    one above it or one inside it. The claim is the lock on the returned file, so one left by a dead
    run counts for nothing and is removed here."""
    folder = ROOT / 'writers'
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    ids = directory_ids(root)
    with (folder / 'registry.lock').open('a') as registry:
        fcntl.flock(registry, fcntl.LOCK_EX)   # one job at a time looks and claims
        for path in folder.glob('*.claim'):
            with path.open(encoding='utf-8') as other:
                try:
                    fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    held = json.load(other)
                    theirs = Path(held['root'])
                    if (root.is_relative_to(theirs) or theirs.is_relative_to(root)
                            or ids[0] in held['ids'] or held['ids'][0] in ids):
                        raise WorkerError(f'Another writer is still running in {theirs}, which overlaps {root}; no '
                                          'worker was started and no attempt was used. Wait for it to finish, or '
                                          'give this writer a worktree of its own.') from None
                else:
                    path.unlink()
        claim = (folder / f'{uuid.uuid4().hex}.claim').open('w', encoding='utf-8')
        try:
            fcntl.flock(claim, fcntl.LOCK_EX | fcntl.LOCK_NB)
            json.dump({'root': str(root), 'ids': ids}, claim)
            claim.flush()
        except BaseException:
            claim.close()
            raise
        return claim


def take_slot(pool, per, ceiling, floor):
    """A slot in this orchestrator's pool and, if the machine has a ceiling, one under that too;
    then, if a memory floor is set, enough available memory to start. Returns (handles, None), or
    (None, 'pool'), (None, 'machine') or (None, 'memory') for whichever stood in the way."""
    mine = take_lock(pool['dir'], 'worker', per)
    if mine is None:
        return None, 'pool'
    handles = [mine]
    if ceiling is not None:
        shared = take_lock(ROOT, 'machine', ceiling)
        if shared is None:
            release_lock(mine)
            return None, 'machine'
        handles.append(shared)
    if floor is not None:
        available = available_memory_mb()
        if available is not None and available < floor:
            for handle in handles:
                release_lock(handle)
            return None, 'memory'
    return handles, None


def full_message(which, per, ceiling, floor, waited):
    if which == 'pool':
        busy = f'{count_word(per)} workers {"were still" if waited else "are already"} running for this orchestrator'
    elif which == 'machine':
        busy = f'The machine-wide ceiling of {ceiling} workers {"was still" if waited else "is"} reached'
    else:
        busy = (f'The machine\'s available memory ({available_memory_mb()} MB now) {"was still" if waited else "is"} '
                f'below the floor of {floor} MB')
    if waited:
        return (f'{busy} after waiting {waited:g} seconds for a free slot; no worker was started and no '
                'attempt was used.')
    if which == 'memory':
        return f'{busy}; no worker was started and no attempt was used. Wait for memory to free.'
    return f'{busy}; wait for one to finish.'


@contextlib.contextmanager
def worker_slot(wait_seconds, pool, per, ceiling, floor, holder, write_root=None):
    """Hold one of this orchestrator's worker slots for the length of a run. Other orchestrators on
    the machine have pools of their own. With wait_seconds, a job that finds its pool full, the
    machine's ceiling reached or too little memory available waits instead of being refused; it
    yields how long it waited. Waiting jobs start in no particular order.
    A writer's directory is claimed once a slot is held. pool['locks'] lists all the run holds."""
    pool['dir'].mkdir(parents=True, exist_ok=True, mode=0o700)
    note = pool['dir'] / 'pool.json'
    if not note.exists():
        note.write_text(json.dumps({'source': pool['source'], 'first_seen_utc': utc_now()}), encoding='utf-8')
    own = process_info(os.getpid())
    me = {**holder, 'pid': os.getpid(), 'pid_started': own[2] if own else None}
    ticket = pool['dir'] / f'waiting-{os.getpid()}.json'
    began = time.monotonic()
    handles, full = take_slot(pool, per, ceiling, floor)
    try:
        if handles is None and wait_seconds:
            ticket.write_text(json.dumps({**me, 'since_utc': utc_now()}), encoding='utf-8')
        while handles is None:
            left = wait_seconds - (time.monotonic() - began)
            if left <= 0:
                raise WorkerError(full_message(full, per, ceiling, floor, wait_seconds))
            time.sleep(min(SLOT_POLL_SECONDS, left))
            handles, full = take_slot(pool, per, ceiling, floor)
    except KeyboardInterrupt:
        # Stopped while queued: nothing was launched, so say so instead of dying with a traceback.
        raise WorkerError('Stopped while waiting for a free slot; no worker was started and no attempt '
                          'was used.') from None
    finally:
        ticket.unlink(missing_ok=True)
    claim = None
    try:
        if write_root is not None:
            claim = claim_root(write_root)
        pool['locks'] = handles + ([claim] if claim else [])
        # Who holds the slot, for `status`. The lock itself is what counts; this is only a label.
        # A launcher that was killed never cleared its own, and the file is open for appending.
        handles[0].truncate(0)
        handles[0].write(json.dumps({**me, 'since_utc': utc_now()}))
        handles[0].flush()
        yield round(time.monotonic() - began, 2)
    finally:
        if claim:
            claim.close()
        for handle in handles:
            release_lock(handle)


class StopSignals:
    """The first terminate, interrupt or hang-up signal cancels the run. Later ones do nothing, so they
    cannot cut the cleanup short. While held, a first signal waits for release()."""

    def __init__(self):
        self.requested = self.held = False

    def install(self):
        for number in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            if number != signal.SIGINT or signal.getsignal(number) is not signal.SIG_IGN:
                signal.signal(number, self.receive)

    def receive(self, *_):
        if not self.requested:
            self.requested = True
            if not self.held:
                raise KeyboardInterrupt

    def hold(self):
        self.held = True

    def release(self):
        self.held = False
        if self.requested:
            raise KeyboardInterrupt


STOP = StopSignals()


class GuardedProcess:
    """A vendor process started through guardian.py, used like a Popen. `pid` is the vendor's own, which
    leads its session. wait() returns once nothing in that session runs any more. The guardian
    keeps copies of `locks` until then, even if this launcher is killed."""

    def __init__(self, cmd, cwd, env, stdin=None, stdout=None, stderr=None, locks=()):
        self.pid = self.returncode = None
        self.ended_before_stop = False   # set by wait(): the guardian saw the vendor exit by itself
        self.control, theirs = socket.socketpair()
        with theirs:
            self.guardian = subprocess.Popen(
                [sys.executable, '-I', '-S', '-B', str(GUARDIAN), str(theirs.fileno())], cwd='/', env=env,
                stdin=stdin, stdout=stdout, stderr=stderr, start_new_session=True,
                pass_fds=[theirs.fileno(), *(lock.fileno() for lock in locks)])
        self.stdin, self.stdout = self.guardian.stdin, self.guardian.stdout
        self.replies = self.control.makefile('rb')
        try:
            with contextlib.suppress(BrokenPipeError, ConnectionResetError):   # a guardian that died early
                self.control.sendall(json.dumps({'cmd': cmd, 'cwd': str(cwd), 'env': env}).encode() + b'\n')
            reply = self.reply()
            if 'error' in reply:
                raise OSError(*reply['error'])
            if 'pid' not in reply:
                # Not an OSError: the vendor may have been started just before the guardian died.
                raise WorkerError('The worker guardian ended without saying whether the worker started. Inspect '
                                  '--cwd first; a follow-up or continuation this run reserved counts as used.')
            self.pid = reply['pid']
        except BaseException:
            self.stop()
            self.guardian.wait()
            for stream in filter(None, (self.stdin, self.stdout, self.replies, self.control)):
                stream.close()
            raise

    def reply(self):
        try:
            return json.loads(self.replies.readline() or b'{}')
        except (OSError, ValueError):
            return {}

    def ended(self):
        """Whether the vendor has exited. A reply, or its end, says so; what the vendor left behind may
        still be being stopped, which wait() sees through. Not meaningful once stop() was called."""
        return (self.returncode is not None or self.guardian.poll() is not None
                or bool(select.select([self.control], [], [], 0)[0]))

    def wait(self, timeout=None):
        if self.returncode is None:
            ended = self.guardian.wait(timeout)
            for _ in range(100 if ended else 0):   # the guardian itself was killed: finish its work
                try:
                    os.killpg(self.pid, signal.SIGKILL)
                except ProcessLookupError:
                    break
                time.sleep(0.05)
            reply = self.reply()
            self.returncode = reply.get('exit', ended or -signal.SIGKILL)
            self.ended_before_stop = reply.get('before_stop', False)
            self.replies.close()
            self.control.close()
        return self.returncode

    def stop(self):
        with contextlib.suppress(OSError):
            self.control.shutdown(socket.SHUT_WR)


# ---------------------------------------------------------------- snapshots and scratch copies

SKIP_DIRS = {'.git', 'node_modules', '.venv', 'venv', '__pycache__', '.tox', 'dist', 'build'}


# Bounds on one before-or-after look at a writer's folder. Passing either makes the look incomplete.
SCAN_SECONDS = 300
SCAN_FILES = 500_000
READ_BLOCK = 1024 * 1024
PREVIEW_PATHS = 50   # changed paths shown in a receipt; result.json always has them all


def printable(path):
    """A path as text that can always be written as UTF-8, whatever bytes its name holds."""
    return os.fsencode(path).decode('utf-8', 'backslashreplace')


class ScanBudget:
    """What one look at a folder may still list. It is asked for every path as the path is found, so a
    listing stops at a bound rather than being measured once it is whole."""
    def __init__(self, files, seconds):
        self.left, self.deadline = files, time.monotonic() + seconds
        self.over = False

    def late(self):
        if time.monotonic() > self.deadline:
            self.over = True
        return self.over

    def take(self):
        """Count one more path; False once either bound is passed."""
        if self.left <= 0:
            self.over = True
        if self.late():
            return False
        self.left -= 1
        return True


def git_files(root, problems, budget, copying=False):
    """Tracked plus untracked-but-not-ignored paths, or None where Git cannot list this folder. What
    was left out is added to problems. A list cut short by the budget sets budget.over. For a copy,
    an ignore file that Git could not read is a problem too, since it would let ignored files through."""
    warnings = {b'could not open directory': 'open every folder'}   # Git only warns, and leaves the folder out
    if copying:
        warnings[b'unable to access'] = 'read every ignore file'
    keep = max(map(len, warnings))
    found, warned, name, notes = [], set(), b'', b''
    try:
        with subprocess.Popen(['git', '-C', str(root), 'ls-files', '-co', '--exclude-standard', '-z'],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              env=copy_git_env() if copying else {**os.environ, 'LC_ALL': 'C'}) as git:
            try:
                streams = [git.stdout, git.stderr]
                while streams and not budget.late():
                    wait = min(1, max(0, budget.deadline - time.monotonic()))
                    for stream in select.select(streams, [], [], wait)[0]:
                        block = os.read(stream.fileno(), 65536)
                        if not block:
                            streams.remove(stream)
                        elif stream is git.stderr:
                            notes += block
                            warned.update(text for text in warnings if text in notes)
                            notes = notes[-keep:]
                        else:
                            *names, name = (name + block).split(b'\0')
                            for path in filter(None, names):
                                if not budget.take():
                                    return found
                                found.append(os.fsdecode(path))
                if budget.over:
                    return found
                try:
                    git.wait(max(0, budget.deadline - time.monotonic()))
                except subprocess.TimeoutExpired:
                    budget.over = True
                    return found
            finally:
                if git.poll() is None:
                    git.kill()
    except (OSError, subprocess.SubprocessError) as error:
        raise WorkerError(f'Git could not list the files under {root}.') from error
    if git.returncode:
        return None
    problems += [f'Git could not {what} under {printable(root)}' for text, what in warnings.items() if text in warned]
    return found


def walk(root, problems, budget, everything=False):
    """(path under root, its directory entry) for all but folders, as each is read. Links are named, not
    entered. Generated and dependency folders are passed over unless everything is asked for. A folder
    that cannot be opened is added to problems. Folders waiting to be entered count in the budget too."""
    pending = ['']
    while pending:
        inside = pending.pop()
        try:
            with os.scandir(os.path.join(root, inside)) as entries:
                for entry in entries:
                    folder = entry.is_dir(follow_symlinks=False)
                    if folder and not everything and entry.name in SKIP_DIRS:
                        continue
                    if not budget.take():
                        return
                    if folder:
                        pending.append(f'{inside}{entry.name}/')
                    else:
                        yield inside + entry.name, entry
        except OSError as error:
            # A folder removed meanwhile has no files, but it was not seen to hold none.
            if everything or not isinstance(error, FileNotFoundError):
                problems.append(f'{printable(inside) or "."}: {error.strerror or error}')


def walk_files(root, problems, budget):
    """Every path under root except generated and dependency folders."""
    return [rel for rel, _entry in walk(root, problems, budget)]


def copy_git_env():
    """The environment without what a Git hook sets to name a repository: the folder decides that."""
    named = ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_COMMON_DIR', 'GIT_INDEX_FILE')
    return {**{key: value for key, value in os.environ.items() if key not in named}, 'LC_ALL': 'C'}


def empty_folder(path):
    """Whether path is a folder, not a link to one, that was read and holds nothing."""
    try:
        with os.scandir(path) as entries:
            return not path.is_symlink() and next(entries, None) is None
    except OSError:
        return False


def copy_method(src):
    """'git' in a repository, at any depth, or 'walk' where no folder from src up holds a .git. A
    repository whose ignore rules cannot be applied to src is refused, never walked. Empty .git folders
    above src are no repository, unless another .git there shows that src may be in one."""
    tops = [folder for folder in (src, *src.parents) if os.path.lexists(folder / '.git')]
    if all(folder != src and folder / '.git' != src and empty_folder(folder / '.git') for folder in tops):
        return 'walk'
    top = tops[0]
    env = copy_git_env()
    asked = quiet(['git', '-C', str(src), 'rev-parse', '--is-inside-work-tree', '--show-cdup'], env)
    inside, _, up = asked.stdout.partition('\n') if asked and not asked.returncode else ('', '', '')
    # Git passes over a damaged .git and may answer for a repository further up.
    if inside != 'true' or not os.path.samefile(src / up.rstrip('\n'), top):
        raise WorkerError(f'Git could not read the repository at {printable(top)} for {printable(src)}, so ignored files '
                          'could not be left out and nothing was copied.')
    ignored = quiet(['git', '-C', str(src), 'check-ignore', '-q', '.'], env)
    if ignored is None or ignored.returncode not in (0, 1):
        raise WorkerError(f'Git could not read the ignore rules at {printable(src)}, so nothing was copied.')
    if ignored.returncode == 0:
        raise WorkerError(f'Git ignores the folder {printable(src)}, so nothing was copied. Name a folder that is not '
                          'ignored; a Google role can be given single ignored files with --require-file.')
    return 'git'


def source_files(src):
    """Tracked plus untracked-but-not-ignored files, so uncommitted work is included. A copy is bounded
    by its size, not by a count of files."""
    src, problems = src.resolve(), []
    if copy_method(src) == 'git':
        budget = ScanBudget(math.inf, SCAN_SECONDS)
        listed = git_files(src, problems, budget, copying=True)
        if budget.over or listed is None:
            raise WorkerError(f'Git could not list the files under {printable(src)}.')
    else:
        listed = [p for p in walk_files(src, problems, ScanBudget(math.inf, math.inf))
                  if not (os.path.basename(p) in SKIP_DIRS and (src / p).is_symlink())]
    if problems:
        raise WorkerError('The copy would be incomplete; fix the permissions or narrow --cwd. ' + '; '.join(problems[:3]))
    return listed


@contextlib.contextmanager
def folder_of(root_fd, rel):
    """(open folder holding rel, rel's own name). No folder on the way may be a link."""
    *folders, name = [part for part in rel.split('/') if part]
    here = os.dup(root_fd)
    try:
        for part in folders:
            below = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=here)
            os.close(here)
            here = below
        yield here, name
    finally:
        os.close(here)


def open_regular(folder, name):
    """Open a file for reading without following a link or waiting on a pipe or device."""
    handle = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=folder)
    if not stat.S_ISREG(os.fstat(handle).st_mode):
        os.close(handle)
        raise OSError('not a regular file')
    return handle


def leaves_tree(root, rel, strict=False):
    """Whether following rel, link by link, steps outside root. An absolute link always counts: in a
    copy it would still point at the original. With strict, a step that cannot be read is an OSError."""
    pending, here, links = rel.split('/')[::-1], [], 0
    while pending:
        part = pending.pop()
        if part in ('', '.'):
            continue
        if part == '..':
            if not here:
                return True
            here.pop()
            continue
        here.append(part)
        try:
            target = os.readlink(os.path.join(root, *here))
        except OSError as error:   # not a link, or nothing there
            if strict and error.errno not in (errno.EINVAL, errno.ENOENT, errno.ENOTDIR):
                raise
            continue
        links += 1
        if links > 40 or target.startswith('/'):
            return True
        here.pop()
        pending += target.split('/')[::-1]
    return False


def copy_tree(src, dest, max_mb, extra=()):
    """Copy the files a worker needs, and the (path, path in the copy) pairs in extra. A failure
    leaves no copy behind, and a link that leads outside src is refused, never followed."""
    left = max_mb * 1024 * 1024

    def copy_one(rel, to, needed):
        nonlocal left
        target = dest / to
        try:
            with folder_of(root, rel) as (folder, name):
                mode = os.stat(name, dir_fd=folder, follow_symlinks=False).st_mode
                if stat.S_ISLNK(mode) and not needed and not leaves_tree(src, rel):
                    target.parent.mkdir(parents=True, exist_ok=True)
                    os.symlink(os.readlink(name, dir_fd=folder), target)
                    return
                if not stat.S_ISLNK(mode):
                    if not stat.S_ISREG(mode) and not needed:
                        return
                    handle = open_regular(folder, name)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with open(handle, 'rb') as source, target.open('xb') as output:
                        while block := source.read(READ_BLOCK):
                            left -= len(block)
                            if left < 0:
                                raise WorkerError(f'Copy would exceed {max_mb} MB; narrow --cwd to a subdirectory '
                                                  'or raise --max-copy-mb.')
                            output.write(block)
                        output.flush()
                        info = os.fstat(handle)
                        os.fchmod(output.fileno(), stat.S_IMODE(info.st_mode))
                        os.utime(output.fileno(), ns=(info.st_atime_ns, info.st_mtime_ns))
                    return
        except (FileNotFoundError, NotADirectoryError):
            # Deleted in the working tree, or a folder on the way is now a link, which is checked below.
            if not needed and not leaves_tree(src, rel):
                return
        except OSError as error:
            raise WorkerError(f'Cannot copy {printable(rel)}: {error.strerror or error}.') from error
        raise WorkerError(f'Cannot copy {printable(rel)} safely: it is, or is reached through, a symbolic link that '
                          'leads outside the folder, or it is missing. Remove or ignore the link, or narrow --cwd.')

    dest.mkdir(parents=True, mode=0o700)
    try:
        root = os.open(src, os.O_RDONLY | os.O_DIRECTORY)
        try:
            for rel in dict.fromkeys(source_files(src)):
                copy_one(rel, rel, False)
            for rel, to in extra:
                if rel == to and os.path.lexists(dest / to):
                    continue
                (dest / to).unlink(missing_ok=True)
                copy_one(rel, to, True)
        finally:
            os.close(root)
    except BaseException:
        shutil.rmtree(dest, ignore_errors=True)
        raise


def manifest(folder, ignore=()):
    """Path -> (size, mtime) for every file under folder; cheap enough to run twice per worker."""
    entries = {}
    for base, _dirs, files in os.walk(folder):
        for name in files:
            full = os.path.join(base, name)
            rel = os.path.relpath(full, folder)
            if any(rel.startswith(prefix) for prefix in ignore):
                continue
            with contextlib.suppress(OSError):
                info = os.lstat(full)
                entries[rel] = (info.st_size, info.st_mtime_ns)
    return entries


def manifest_changes(before, after):
    changed = [p for p in after if p not in before or before[p] != after[p]]
    return sorted(changed + [p for p in before if p not in after])


@contextlib.contextmanager
def snapshot_guard():
    """If a run ends in an error, remove its snapshot unless the worker changed it: that is evidence."""
    held = {}
    try:
        yield held
    except BaseException:
        folder, before = held.get('folder'), held.get('before')
        if folder is not None and folder.exists():
            if before is not None and manifest_changes(before, manifest(folder, held['ignore'])):
                print(f'Warning: the worker changed its copy, which was kept: {folder}', file=sys.stderr)
            else:
                shutil.rmtree(folder, ignore_errors=True)
        raise


def scan_method(root):
    """'git' where Git's ignore rules say which files count, otherwise 'walk'."""
    env = {**os.environ, 'LC_ALL': 'C'}
    inside = quiet(['git', '-C', str(root), 'rev-parse', '--is-inside-work-tree'], env)
    if inside is None or inside.returncode:
        if inside is not None and 'not a git repository' in inside.stderr:
            return 'walk'
        if inside is None and not any((folder / '.git').exists() for folder in (root, *root.parents)):
            return 'walk'
        raise WorkerError(f'Git could not read the repository at {root}, so changes could not be reported.')
    if inside.stdout.strip() != 'true':
        return 'walk'
    ignored = quiet(['git', '-C', str(root), 'check-ignore', '-q', '.'], env)
    if ignored is None or ignored.returncode not in (0, 1):
        raise WorkerError(f'Git could not read the ignore rules at {root}, so changes could not be reported.')
    return 'walk' if ignored.returncode == 0 else 'git'   # Git lists nothing inside an ignored folder


def fingerprint(folder, name, deadline):
    """What a path is, by type, permissions and streamed content; 'folder' for a directory."""
    info = os.stat(name, dir_fd=folder, follow_symlinks=False)
    if stat.S_ISDIR(info.st_mode):
        return 'folder'
    if stat.S_ISLNK(info.st_mode):
        return 'link', os.readlink(name, dir_fd=folder)
    if not stat.S_ISREG(info.st_mode):
        return 'special', info.st_mode, info.st_rdev
    for _ in range(3):
        handle = open_regular(folder, name)
        try:
            info, digest = os.fstat(handle), hashlib.sha256()
            left = info.st_size
            while left and (block := os.read(handle, min(left, READ_BLOCK))):
                digest.update(block)
                left -= len(block)
                if time.monotonic() > deadline:
                    raise OSError('the time limit passed while it was read')
            end = os.fstat(handle)
        finally:
            os.close(handle)
        if not left and (info.st_size, info.st_mtime_ns) == (end.st_size, end.st_mtime_ns):
            return 'file', stat.S_IMODE(end.st_mode), end.st_size, digest.hexdigest()
    raise OSError('it kept changing while it was read')


def scan_tree(root, method, known=None):
    """({path: fingerprint, or None where nothing is there}, problems) for the files that count under
    root and every path in known. A path that was not reached is left out, never shown as deleted.
    One budget covers the listing of root and of every repository nested in it. Without known, which
    is a starting look, a listing that was cut short ends the scan."""
    budget = ScanBudget(SCAN_FILES, SCAN_SECONDS)
    entries, problems = {}, []
    state = ROOT.resolve()   # the launcher's own records change during every run
    if state == root:
        raise WorkerError('--cwd is the launcher\'s own records folder; name the project instead.')
    state = str(state.relative_to(root)) if state.is_relative_to(root) else None

    def listing(folder, how):
        if budget.over:
            return []
        try:
            found = git_files(folder, problems, budget) if how == 'git' else None
            if found is None and (how == 'walk' or folder != root):   # a nested .git may be unusable
                found = walk_files(folder, problems, budget)
            if found is not None:
                return found
            problems.append(f'Git could not list the files under {printable(folder)}')
        except WorkerError as error:
            problems.append(printable(str(error)))
        return []

    root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        pending = [*(known or ()), *listing(root, method)]
        while pending and not (budget.over and known is None):
            rel = pending.pop().rstrip('/')
            if rel in entries or (state and (rel == state or rel.startswith(state + '/'))):
                continue
            if time.monotonic() > budget.deadline or len(entries) >= SCAN_FILES:
                budget.over = True
                break
            try:
                with folder_of(root_fd, rel) as (folder, name):
                    found = fingerprint(folder, name, budget.deadline)
            except (FileNotFoundError, NotADirectoryError):
                found = None
            except OSError as error:
                found = ('unread',)
                problems.append(f'{printable(rel)}: {error.strerror or error}')
            if found == 'folder':   # a nested repository or submodule, which Git names but does not list
                found, inner = None, root / rel
                pending += [f'{rel}/{p}' for p in listing(inner, 'git' if os.path.lexists(inner / '.git') else 'walk')]
            entries[rel] = found
    finally:
        os.close(root_fd)
    if budget.over:
        problems.append(over_budget())
    return entries, problems


def over_budget():
    return f'more than {SCAN_FILES} files and folders or {SCAN_SECONDS} seconds of reading'


def unsafe_links(root):
    """Why a writer confined to root could write outside it through a link, or why that is not known.
    Every folder is entered, also those the comparison passes over. At most a few reasons are given."""
    problems, budget = [], ScanBudget(SCAN_FILES, SCAN_SECONDS)
    for rel, entry in walk(root, problems, budget, everything=True):
        try:
            if entry.is_symlink() and leaves_tree(root, rel, strict=True):
                problems.append(f'{printable(rel)} is a link that is absolute or leads outside')
        except OSError as error:
            problems.append(f'{printable(rel)}: {error.strerror or error}')
        if len(problems) >= 3:
            break
    if budget.over:
        problems.append(over_budget())
    return problems


def files_before(root, access):
    """The state a writer starts from, or a refusal when it cannot be recorded in full. A scratch copy
    may have been used before, so its links are checked again ahead of every writer."""
    try:
        unsafe = unsafe_links(root) if access == 'scratch-write' else []
        if unsafe:
            raise WorkerError('This scratch copy has a link through which a worker could write outside it, or could '
                              'not be checked in full for one. Remove these or start from a new copy; no worker was '
                              'started and no attempt was used: ' + '; '.join(unsafe[:3]))
        method = 'walk' if access == 'scratch-write' else scan_method(root)
        entries, problems = scan_tree(root, method)
    except KeyboardInterrupt:
        raise WorkerError('Stopped while recording the files under --cwd; no worker was started and no attempt '
                          'was used.') from None
    if problems:
        raise WorkerError('The files under --cwd could not all be read, so changes could not be reported. Fix or '
                          'ignore these, or narrow --cwd; no worker was started and no attempt was used: '
                          + '; '.join(problems[:3]))
    return method, entries


def files_changed(root, before):
    """(paths a writer created, edited or deleted, why that list may be incomplete)."""
    method, old = before
    try:
        entries, problems = scan_tree(root, method, old)
    except (OSError, WorkerError, KeyboardInterrupt) as error:
        return [], [printable(str(error)) or 'the comparison was stopped']
    return sorted(p for p, found in entries.items() if found != old.get(p)), problems


# ---------------------------------------------------------------- vendor adapters

# Removed from every vendor's child, whichever vendor it belongs to: model-provider keys, and variables
# that replace a CLI's own login or send its requests somewhere else. SECRET_ENV_SUFFIXES adds the
# tokens, keys and passwords of any other service, by the usual ending of the name in either case. Only
# names are looked at, so a secret under another name, or inside a proxy or database URL, is not found.
PROVIDER_ENV_PREFIXES = ('ANTHROPIC_', 'OPENAI_', 'AZURE_OPENAI_', 'CLAUDE_CODE_USE_')
PROVIDER_ENV = frozenset((
    'CLAUDE_CODE_API_BASE_URL', 'CLAUDE_CODE_API_KEY_FILE_DESCRIPTOR', 'CLAUDE_CODE_CUSTOM_OAUTH_URL',
    'CLAUDE_CODE_SKIP_BEDROCK_AUTH', 'CLAUDE_CODE_SKIP_VERTEX_AUTH', 'CLAUDE_CODE_SKIP_FOUNDRY_AUTH',
    'AWS_BEARER_TOKEN_BEDROCK',
    'CODEX_API_KEY', 'CODEX_ACCESS_TOKEN', 'CODEX_OSS_BASE_URL', 'CODEX_REFRESH_TOKEN_URL_OVERRIDE',
    'GEMINI_API_KEY', 'GEMINI_API_KEY_AUTH_MECHANISM', 'GEMINI_MODEL', 'GOOGLE_API_KEY',
    'GOOGLE_GENERATIVE_AI_API_KEY', 'GOOGLE_GENAI_USE_VERTEXAI', 'GOOGLE_GENAI_USE_GCA',
    'GOOGLE_GEMINI_BASE_URL', 'GOOGLE_VERTEX_BASE_URL', 'GOOGLE_CLOUD_ACCESS_TOKEN',
    'GOOGLE_APPLICATION_CREDENTIALS', 'VERTEX_API_KEY',
    'AI_GATEWAY_API_KEY', 'CEREBRAS_API_KEY', 'COHERE_API_KEY', 'CO_API_KEY', 'DEEPSEEK_API_KEY',
    'FIREWORKS_API_KEY', 'GROQ_API_KEY', 'HF_TOKEN', 'HUGGING_FACE_HUB_TOKEN', 'HUGGINGFACEHUB_API_TOKEN',
    'LITELLM_API_KEY', 'LITELLM_MASTER_KEY', 'MISTRAL_API_KEY', 'NVIDIA_API_KEY', 'OLLAMA_API_KEY',
    'OPENROUTER_API_KEY', 'PERPLEXITY_API_KEY', 'REPLICATE_API_TOKEN', 'TOGETHER_API_KEY', 'XAI_API_KEY'))
SECRET_ENV_SUFFIXES = ('_TOKEN', '_API_KEY', '_ACCESS_KEY', '_SECRET_KEY', '_PRIVATE_KEY', '_PASSWORD', '_SECRET')
# Claude Code's own subscription login when it comes from `claude setup-token`: only Claude gets it.
CLAUDE_LOGIN_ENV = frozenset(('CLAUDE_CODE_OAUTH_TOKEN', 'CLAUDE_CODE_OAUTH_REFRESH_TOKEN'))


def withheld_from_vendors(name):
    """Whether no vendor's child may get this variable. Claude's own login is decided per vendor."""
    return (name == 'SD_ASTRA_CODEX' or name.startswith(PROVIDER_ENV_PREFIXES) or name in PROVIDER_ENV
            or name not in CLAUDE_LOGIN_ENV and f'_{name.upper()}'.endswith(SECRET_ENV_SUFFIXES))


class Adapter:
    vendor = ''
    binaries = ()
    extra_dirs = ('.local/bin', '.npm-global/bin')
    blocked_env = CLAUDE_LOGIN_ENV   # beyond what withheld_from_vendors() names for every vendor
    forced_env = {}
    resumable = True
    uses_stdin = True

    def __init__(self):
        self.session_id = None
        self.steps = 0
        self.max_steps = None
        self.over_steps = threading.Event()
        self.resuming, self.earlier_cost = False, None   # set for a follow-up or continuation

    def environment(self):
        env = os.environ.copy()
        removed = sorted(key for key in env if withheld_from_vendors(key) or key in self.blocked_env)
        for key in removed:
            del env[key]
        env.update(self.forced_env)
        return env, removed

    def executable(self):
        found = find_binary(self.binaries, self.extra_dirs)
        if not found:
            raise WorkerError(f'The {self.binaries[0]} CLI is not installed in this environment.')
        return found

    def inspect(self, executable, env):
        version = quiet([executable, '--version'], env)
        if version is None or version.returncode:
            raise WorkerError(f'Could not run {executable} --version.')
        return {'version': version.stdout.strip(), 'login': 'unchecked', 'ready': True}

    def effective(self, model, executable, info, env):
        """The (executable, info) a run of this model uses, given the default CLI already inspected."""
        return executable, info

    def check_model(self, spec, info):   # vendors with a model catalog override
        return None

    def check_prompt(self, prompt):   # vendors that take the prompt as an argument override
        return None

    def feed(self, line):   # stream consumers override
        return None

    def command(self, executable, spec, args, paths, session_id, info):
        raise NotImplementedError

    def finish(self, stdout_text, stderr_text, paths):
        raise NotImplementedError


class CodexAdapter(Adapter):
    """Codex is read-only except for the validated Astra visualization writer."""
    vendor = 'openai'
    binaries = ('codex',)
    unwanted = ('multi_agent', 'multi_agent_v2', 'fast_mode', 'ultrafast_mode', 'apps',
                'plugins', 'memories')
    step_items = {'command_execution', 'mcp_tool_call', 'web_search', 'file_change',
                  'collab_tool_call'}
    marker = 'Logged in using ChatGPT'
    # Optional compatibility override for Astra on an older system CLI.
    astra_model = 'gpt-6.3-astra'
    astra_refused_by = ('/usr/bin/codex', 'codex-cli 0.174.0')

    def __init__(self):
        super().__init__()
        self.turns = 0
        self.turn_failed = None
        self.usage = None
        self.last_error = None
        self.activity = False   # an item of any kind, or a line that cannot be read as a known event

    def inspect(self, executable, env):
        info = super().inspect(executable, env)
        login = quiet([executable, 'login', 'status'], env)
        listed = quiet([executable, 'features', 'list'], env)
        text = ((login.stdout + '\n' + login.stderr) if login else '').strip()
        method = 'chatgpt' if self.marker in text else ('none' if 'Not logged in' in text else 'other')
        features = []
        if listed and listed.returncode == 0:
            features = sorted({line.split()[0] for line in listed.stdout.splitlines() if line.split()}
                              & set(self.unwanted))
        info.update(login=method, disable_features=features,
                    ready=bool(login) and login.returncode == 0 and method == 'chatgpt')
        if not info['ready']:
            info['fix'] = 'Run codex login in this environment with the ChatGPT plan, not an API key.'
        return info

    def effective(self, model, executable, info, env):
        private = Path(os.environ.get('SD_ASTRA_CODEX') or '.')
        if (model == self.astra_model and (executable, info['version']) == self.astra_refused_by
                and private.is_absolute() and private.is_file() and os.access(private, os.X_OK)):
            return str(private), self.inspect(str(private), env)
        return executable, info

    def command(self, executable, spec, args, paths, session_id, info):
        cmd = [executable, 'exec']
        if session_id:
            cmd.append('resume')
        sandbox = 'read-only'
        if spec['access'] != 'read':
            if (spec['role'], spec['model_alias'], spec['model'], spec['access']) != (
                    'write-realism', 'astra', 'gpt-6.3-astra', 'write'):
                raise WorkerError('Unexpected writable Codex role.')
            sandbox = 'workspace-write'
        quote = json.dumps   # a JSON string is a valid TOML basic string
        cmd += ['--json', '--ignore-user-config', '--skip-git-repo-check', '-m', spec['model'],
                '-c', f'model_reasoning_effort={quote(spec["effort"])}',
                '-c', f'sandbox_mode={quote(sandbox)}',
                '-c', f'approval_policy={quote("never")}',
                '-c', f'web_search={quote("live" if args.web else "disabled")}']
        for feature in info.get('disable_features', []):
            cmd += ['--disable', feature]
        cmd += ['-o', str(paths['summary'])]
        if session_id:
            cmd.append(session_id)
        cmd.append('-')
        return cmd

    def feed(self, line):
        try:
            event = json.loads(line)
        except (ValueError, UnicodeDecodeError):
            self.activity = self.activity or bool(line.strip())
            return
        if not isinstance(event, dict):
            self.activity = True
            return
        kind = event.get('type')
        if kind not in ('thread.started', 'turn.started', 'turn.failed', 'error'):
            self.activity = True
        if kind == 'thread.started':
            self.session_id = event.get('thread_id')
        elif kind == 'item.completed':
            item = event.get('item') if isinstance(event.get('item'), dict) else {}
            if item.get('type') in self.step_items:
                self.steps += 1
                if self.max_steps and self.steps > self.max_steps:
                    self.over_steps.set()
        elif kind == 'turn.completed':
            self.turns += 1
            if isinstance(event.get('usage'), dict):
                self.usage = event['usage']
        elif kind == 'turn.failed':
            error = event.get('error')
            self.turn_failed = (error.get('message') if isinstance(error, dict) else error) or 'turn failed'
        elif kind == 'error':
            self.last_error = event.get('message')

    def finish(self, stdout_text, stderr_text, paths):
        summary = ''
        if paths['summary'].is_file():
            summary, paths['summary_overflow'] = report_text(paths['summary'])
        usage = self.usage if isinstance(self.usage, dict) else {}
        parts = [non_negative_int(usage.get('input_tokens')), non_negative_int(usage.get('output_tokens'))]
        # Codex counts cache reads inside input_tokens; the ceiling is checked without them.
        cached = non_negative_int(usage.get('cached_input_tokens')) or 0
        return {'summary': summary, 'usage': self.usage,
                'tokens': None if None in parts else sum(parts),
                'uncached_tokens': None if None in parts else max(sum(parts) - cached, 0),
                'vendor_failed': bool(self.turn_failed) or not self.turns,
                'vendor_error': self.turn_failed or (None if self.turns else self.last_error),
                # The event stream lists everything a turn did, so a turn that began and failed with
                # nothing in between did no work.
                'unused': bool(self.session_id and self.turn_failed) and not self.activity and not summary.strip(),
                'error': self.turn_failed or self.last_error, 'attention': []}


class ClaudeAdapter(Adapter):
    """Anthropic models through `claude -p`. Tool limits replace the native subagent types."""
    vendor = 'anthropic'
    binaries = ('claude',)
    extra_dirs = ('.local/bin', '.claude/local', '.npm-global/bin')
    # Removed so the role's own model and effort apply, and so nothing switches on --bare, which
    # does not use the subscription login.
    blocked_env = {'CLAUDE_CODE_EFFORT_LEVEL', 'CLAUDE_CODE_SUBAGENT_MODEL', 'CLAUDE_CODE_EXTRA_BODY',
                   'CLAUDE_CODE_SIMPLE', 'CLAUDECODE', 'CLAUDE_CODE_ENTRYPOINT'}
    forced_env = {'CLAUDE_CODE_DISABLE_AUTO_MEMORY': '1'}
    read_tools = ['Read', 'Glob', 'Grep']
    write_tools = ['Read', 'Glob', 'Grep', 'Edit', 'Write', 'Bash']

    def inspect(self, executable, env):
        info = super().inspect(executable, env)
        shown = quiet([executable, '--help'], env)
        info['safe_mode'] = bool(shown and shown.returncode == 0
                                 and re.search(r'(?<![\w-])--safe-mode(?![\w-])', shown.stdout))
        if not info['safe_mode']:   # never started without it: the owner's plugins and hooks would load
            info.update(ready=False, fix='This Claude Code does not list --safe-mode, which workers need to '
                                         'start without user customizations. Update Claude Code.')
        return info

    def command(self, executable, spec, args, paths, session_id, info):
        writes = spec['access'] in ('write', 'scratch-write')
        tools = list(self.write_tools if writes else self.read_tools)
        if args.web:
            tools += ['WebSearch', 'WebFetch']
        deny = ['mcp__*']
        if writes:
            deny += ['Bash(git commit *)', 'Bash(git push *)']
        cmd = [executable, '-p', 'Carry out the assignment supplied on standard input.',
               '--output-format', 'json', '--model', spec['model'], '--effort', spec['effort'],
               # No plugins, hooks or CLAUDE.md, and no user, project or local settings file. Managed
               # policy and the subscription login still apply; --bare would lose the login.
               '--safe-mode', '--setting-sources', '',
               # Agent is absent from --tools, so the worker cannot spawn sub-agents.
               '--tools', ','.join(tools), '--allowedTools', *tools,
               '--disallowedTools', *deny,
               '--permission-mode', 'acceptEdits' if writes else 'dontAsk',
               '--permission-prompts', 'none', '--strict-mcp-config', '--disable-slash-commands',
               '--max-turns', str(args.max_steps)]
        if session_id:
            cmd += ['--resume', session_id]
        else:
            # The JSON result arrives only at the end. Naming the session now means a run that is
            # stopped part-way still has an ID to continue from.
            self.session_id = str(uuid.uuid4())
            cmd += ['--session-id', self.session_id]
        return cmd

    def finish(self, stdout_text, stderr_text, paths):
        result = last_json_object(stdout_text) or {}
        self.session_id = result.get('session_id') or self.session_id
        self.steps = non_negative_int(result.get('num_turns')) or 0
        usage = result.get('usage') if isinstance(result.get('usage'), dict) else None
        parts = [non_negative_int((usage or {}).get('input_tokens')),
                 non_negative_int((usage or {}).get('output_tokens'))]
        denials = result.get('permission_denials') if isinstance(result.get('permission_denials'), list) else []
        # A writer that tries to commit is refused by design and told so; that is not a reason to
        # doubt its report. Every other refusal still is.
        commits = [d for d in denials if self.is_commit_attempt(d)]
        others = len(denials) - len(commits)
        subtype = result.get('subtype')
        failed = bool(result.get('is_error')) or (subtype not in (None, 'success'))
        attention = [f'{others} permission denial(s)'] if others else []
        summary = result.get('result') if isinstance(result.get('result'), str) else ''
        # Claude reports cache writes and cache reads apart from input_tokens; writes are new input.
        written = non_negative_int((usage or {}).get('cache_creation_input_tokens')) or 0
        # With subtype "success" the result text of a failed run is the CLI's own API error; the other
        # subtypes, and these reasons, are the run's own limits.
        own_limit = (subtype not in (None, 'success')
                     or result.get('terminal_reason') in ('max_turns', 'aborted_tools', 'aborted_streaming'))
        return {'summary': summary, 'usage': usage, 'tokens': None if None in parts else sum(parts),
                'served_model': self.served_model(result.get('modelUsage')),
                'step_limited': subtype == 'error_max_turns' or result.get('terminal_reason') == 'max_turns',
                'uncached_tokens': None if None in parts else sum(parts) + written,
                'refused_commit_attempts': len(commits),
                'cost_usd': result.get('total_cost_usd'), 'vendor_failed': failed,
                'vendor_error': summary[:300] if failed and not own_limit else None,
                # The CLI counts its own error message as a turn, so one turn with no tokens is no work.
                'unused': (failed and not own_limit and not denials and not self.new_cost(result.get('total_cost_usd'))
                           and non_negative_int(result.get('num_turns')) in (0, 1)
                           and no_tokens(usage, 'input_tokens', 'output_tokens')),
                # A failed run can still carry subtype "success"; the result text says why.
                'error': (summary[:300] or result.get('terminal_reason') or subtype or 'failed') if failed else None,
                'attention': attention}

    @staticmethod
    def served_model(usage):
        """The one model the CLI reports using. None when it names none or several, or cannot be read."""
        if not isinstance(usage, dict) or len(usage) != 1:
            return None
        (name, counts), = usage.items()
        return name if isinstance(counts, dict) and re.fullmatch(r'[A-Za-z0-9][\w.:/@\[\]-]{0,199}', name) else None

    def new_cost(self, total):
        """Whether the reported cost shows work in this run. The CLI's figure covers the whole session, so
        on a resumed one only a rise above the earlier run's figure does. A cancelled run left no figure to
        compare; the turn and token counts, which are per call, then decide alone."""
        if not total or not self.resuming:
            return bool(total)
        numbers = [value for value in (total, self.earlier_cost)
                   if isinstance(value, (int, float)) and not isinstance(value, bool)]
        if self.earlier_cost is None:
            return not numbers
        return len(numbers) < 2 or total > self.earlier_cost + 1e-9

    @staticmethod
    def is_commit_attempt(denial):
        if not isinstance(denial, dict) or denial.get('tool_name') != 'Bash':
            return False
        tool_input = denial.get('tool_input') if isinstance(denial.get('tool_input'), dict) else {}
        return bool(re.search(r'\bgit\s+(?:-\S+\s+\S+\s+)*(commit|push)\b', str(tool_input.get('command') or '')))


class AgyAdapter(Adapter):
    """Google models through `agy -p`. Antigravity has no read-only mode, so read roles run
    on a throwaway copy that is compared before and after."""
    vendor = 'google'
    binaries = ('agy',)
    resumable = False      # a follow-up is a fresh handoff: each run gets a new copy
    uses_stdin = False
    prompt_bytes = 128 * 1024 - 1   # Linux refuses a longer single argument (MAX_ARG_STRLEN, with its end byte)

    def check_prompt(self, prompt):
        size = len(prompt.encode('utf-8'))
        if size > self.prompt_bytes:
            raise WorkerError(f'The assembled prompt is {size} bytes and Antigravity takes at most {self.prompt_bytes}. '
                              'Shorten the brief: put long material in files under --cwd and name each with '
                              '--require-file.')

    @staticmethod
    def catalog_ids(text):
        """`agy models` prints one model per line as ID<TAB>display label; keep only the IDs."""
        ids = []
        for line in text.splitlines():
            model_id = line.split('\t', 1)[0].strip()
            if model_id and model_id not in ids:
                ids.append(model_id)
        return ids

    def inspect(self, executable, env):
        info = super().inspect(executable, env)
        models = quiet([executable, 'models'], env)
        info['models_listed'] = bool(models and models.returncode == 0)
        info['model_names'] = self.catalog_ids(models.stdout) if info['models_listed'] else []
        return info

    def check_model(self, spec, info):
        if not info.get('models_listed'):
            raise WorkerError(f'Could not list agy models to confirm {spec["model"]}; run agy models.')
        if spec['model'] not in info['model_names']:
            raise WorkerError(f'{spec["model"]} is not in the agy models catalog; update roles.json.')

    def command(self, executable, spec, args, paths, session_id, info):
        prompt = paths['brief'].read_text(encoding='utf-8')
        # Pinned on every call: left unset, headless runs default to a mode that edits files.
        # Valid modes are accept-edits, auto and plan; plan is the least-privileged, for reads.
        # The snapshot comparison stays the check that a read run changed nothing.
        mode = 'auto' if spec['access'] == 'scratch-write' else 'plan'
        return [executable, '-p', prompt, '--model', spec['model'], '--effort', spec['effort'],
                '--mode', mode, '--sandbox', '--output-format', 'json',
                '--print-timeout', f'{int(math.ceil(args.timeout))}s']

    def finish(self, stdout_text, stderr_text, paths):
        result = last_json_object(stdout_text) or {}
        self.session_id = result.get('conversation_id')
        self.steps = non_negative_int(result.get('num_turns')) or 0
        usage = result.get('usage') if isinstance(result.get('usage'), dict) else None
        status = result.get('status')
        attention = []
        # A denied tool call still exits 0; the only trace is a notice on stderr.
        denied = self.denied_permission(stderr_text)
        if denied:
            attention.append(f'a tool action was denied: {denied} (see stderr.log)')
        summary = result.get('response') if isinstance(result.get('response'), str) else ''
        reason = result.get('finished_reason')
        # Antigravity's own --print-timeout ends with status ERROR, this reason and a partial response.
        timed_out = status == 'ERROR' and isinstance(reason, str) and reason.lower() == 'print_timeout'
        error = result.get('error') or (status if status not in (None, 'SUCCESS') else None)
        if timed_out:
            error = result.get('error') or 'Antigravity print timeout fired (finished_reason print_timeout)'
            if summary.strip():
                attention.append('partial response kept from a timed-out run')
        # A SUCCESS envelope with a conversation and a recognised denial notice is a soft denial,
        # even when the response is empty; anything else without a response stays a protocol error.
        soft_denied = bool(denied) and status == 'SUCCESS' and bool(self.session_id)
        if soft_denied and not summary.strip() and not error:
            error = f'no response: a tool action was denied ({denied})'
        tokens = non_negative_int((usage or {}).get('total_tokens'))   # cache reads are reported apart
        return {'summary': summary, 'usage': usage, 'tokens': tokens, 'uncached_tokens': tokens,
                'vendor_failed': status not in (None, 'SUCCESS'),
                'vendor_error': result.get('error') if status not in (None, 'SUCCESS') and not timed_out else None,
                'unused': (status == 'ERROR' and not timed_out and not denied and not summary.strip()
                           and non_negative_int(result.get('num_turns')) == 0
                           and no_tokens(usage, 'input_tokens', 'output_tokens', 'total_tokens')),
                'timed_out': timed_out, 'error': error, 'attention': attention,
                'soft_denied': soft_denied, 'denied': denied}

    # Notices the agy CLI itself writes to stderr when headless mode auto-denies a tool.
    # Matched narrowly so unrelated text that merely contains "denied" (an OS "Permission
    # denied", or model prose echoed to stderr) is not mistaken for a tool denial.
    DENIAL_NOTICES = (
        # agy 1.5.23, observed: 'jetski: no output produced — a tool required the "command"
        # permission that headless mode cannot prompt for, so it was auto-denied.'
        re.compile(r'\ba tool required the "([^"\n]+)" permission that headless mode cannot '
                   r'prompt for, so it was auto-denied\b', re.IGNORECASE),
        # Earlier per-tool form: 'Tool write_file was denied; allow it under permissions.allow'.
        re.compile(r'^\s*Tool (\S+) was denied\b.*\bpermissions\.allow\b', re.IGNORECASE | re.MULTILINE),
    )

    @classmethod
    def denied_permission(cls, stderr_text):
        for pattern in cls.DENIAL_NOTICES:
            match = pattern.search(stderr_text or '')
            if match:
                return match.group(1)
        return None


ADAPTERS = {'anthropic': ClaudeAdapter, 'openai': CodexAdapter, 'google': AgyAdapter}


# ---------------------------------------------------------------- run

def read_brief(name):
    try:
        if name == '-':
            raw = sys.stdin.buffer.read(REPORT_BYTES + 1)
        else:
            with Path(name).expanduser().open('rb') as source:
                raw = source.read(REPORT_BYTES + 1)
        if len(raw) > REPORT_BYTES:
            raise WorkerError('Brief exceeds 4 MiB. Pass a short brief and name required files separately.')
        return raw.decode('utf-8-sig')
    except (OSError, UnicodeDecodeError) as error:
        raise WorkerError('Cannot read the UTF-8 brief.') from error


def required_files(cwd, names):
    listed = []
    for name in names:
        problem = f'--require-file must name a readable regular file under --cwd: {name}'
        try:
            target = (cwd / Path(name).expanduser()).resolve(strict=True)
        except (OSError, RuntimeError) as error:
            raise WorkerError(problem) from error
        if not target.is_file() or not os.access(target, os.R_OK) or not target.is_relative_to(cwd):
            raise WorkerError(problem)
        listed.append(target.relative_to(cwd).as_posix())
    return listed


NOT_RESUMABLE = ('timeout', 'step_limit', 'protocol_error', 'scope_violation')


def resumed_labels(args, previous):
    """The earlier run's labels, plus any given now that it did not record. None may change."""
    recorded = {name: previous[name] for name in LABELS if previous.get(name) is not None}
    for name, value in recorded.items():
        if not (value in VENDORS if name == 'author_vendor' else value in REVIEW_TIERS if name == 'review_tier'
                else isinstance(value, str) and LABEL.fullmatch(value) and not SECRET_LABEL.search(value)):
            raise WorkerError(f'The earlier run\'s recorded {name} is not valid; use a fresh handoff.')
    given = given_labels(args)
    changed = [name for name, value in given.items() if recorded.get(name, value) != value]
    if changed:
        raise WorkerError(f'Resume must keep the recorded {", ".join(changed)}. Leave the flag out to inherit it, '
                          'or use a fresh handoff.')
    return {**recorded, **given}


def resume_dir(name):
    """The real folder that --resume-run names. An unknown ~user or a loop of links is a RuntimeError in pathlib."""
    try:
        return Path(name).expanduser().resolve()
    except (OSError, RuntimeError, ValueError) as error:
        raise WorkerError('Cannot resolve the --resume-run path. Pass the exact run directory of the earlier '
                          'call.') from error


def resume_record(args, identity, adapter):
    """Returns (session_id, attempt, continuing, free_used, labels).

    A follow-up normally spends the assignment's second attempt. A run that was `cancelled` was
    stopped from outside, which says nothing about the work, so its first continuation keeps the
    same attempt number. That is allowed once per chain of runs; a second cancel counts."""
    if not args.resume_run:
        return None, 1, False, False, given_labels(args)
    if not adapter.resumable:
        raise WorkerError('This vendor has no resume here; use a fresh handoff for the follow-up.')
    path = resume_dir(args.resume_run) / 'result.json'
    try:
        previous = json.loads(path.read_text())
        adapter.resuming, adapter.earlier_cost = True, previous.get('reported_cost_usd')
        session_id = str(previous['session_id'])
        if not session_id or session_id == 'None':
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise WorkerError('Resume requires a recorded run directory with a session ID.') from error
    if previous.get('identity') != identity:
        raise WorkerError('Resume must keep cwd, role, model, effort and web setting; use a fresh handoff to change them.')
    labels = resumed_labels(args, previous)
    status = previous.get('status')
    if previous.get('followup_claim') == 'released':
        # The denied run gave its reservation back to the run it was resuming. Resuming this record
        # as well would let one reservation be used twice.
        raise WorkerError('That run was refused for allowance before it did any work, so nothing was used. '
                          f'Resume the run it was continuing instead: {previous.get("resume_run")}')
    if status in NOT_RESUMABLE:
        raise WorkerError('Inspect the interrupted run before a fresh, explicitly budgeted handoff.')
    free_used = bool(previous.get('free_continuation_used'))
    continuing = status == 'cancelled' and not free_used
    attempt = previous.get('attempt', 0) + (0 if continuing else 1)
    if attempt > 2:
        raise WorkerError('Initial call plus one follow-up exhausted; return to the orchestrator.')
    return session_id, attempt, continuing, free_used or continuing, labels


class FollowupClaim:
    """A session's reservation of its one follow-up, or of its one free continuation after a cancel.

    The file is created exclusively, so two commands cannot both hold it, and it normally stays for
    good. It is removed only by the command that made it, and only when the worker provably never
    started or the vendor's own record shows an allowance denial before any work."""

    def __init__(self, session_id, continuing=False):
        self.path, self.token, self.may_have_started = None, uuid.uuid4().hex, False
        if not session_id:   # a first call reserves nothing
            return
        name = re.sub(r'[^A-Za-z0-9_.-]', '_', session_id)
        path = ROOT / f'{"continue" if continuing else "resume"}-{name}.claim'
        try:
            handle = path.open('x')
        except FileExistsError as error:
            raise WorkerError('This cancelled run was already continued once.' if continuing else
                              'This session already used or reserved its one follow-up.') from error
        try:
            with handle:
                json.dump({'pid': os.getpid(), 'token': self.token, 'claimed_utc': utc_now()}, handle)
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        self.path = path

    @contextlib.contextmanager
    def launch(self):
        """Wrap the call that starts the worker, and nothing else. From here on the claim is kept,
        whatever happens, unless the start itself fails: GuardedProcess raises OSError or ValueError only
        when the CLI was never executed, and WorkerError when that is not known."""
        self.may_have_started = True
        try:
            yield
        except (OSError, ValueError):
            self.may_have_started = False
            raise

    def release(self):
        """Give the reservation back if the file is still this command's own."""
        if self.path is None:
            return
        with contextlib.suppress(OSError, ValueError, TypeError, KeyError):
            if json.loads(self.path.read_text())['token'] == self.token:
                self.path.unlink()
        self.path = None


@contextlib.contextmanager
def followup_claim(session_id, continuing=False):
    """Hold a FollowupClaim while a run is prepared and started. An error before `launch` gives it
    back; after that it is spent unless `release` is called on proof that no work was done."""
    claim = FollowupClaim(session_id, continuing)
    try:
        yield claim
    except BaseException:
        if not claim.may_have_started:
            claim.release()
        raise


def limit_settings(data):
    settings = data.get('limits') if isinstance(data.get('limits'), dict) else {}
    patterns = settings.get('patterns') or DEFAULT_LIMIT_PATTERNS
    minutes = settings.get('cooldown_minutes')
    return patterns, minutes if isinstance(minutes, (int, float)) and minutes > 0 else DEFAULT_COOLDOWN_MINUTES


def limit_file(vendor, alias):
    return ROOT / f'limit-{vendor}-{alias}.json'


def active_limit(vendor, alias):
    """The current limit marker for one model, or None once it has expired."""
    try:
        marker = json.loads(limit_file(vendor, alias).read_text())
        if float(marker['until']) > time.time():
            return marker
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def reset_minutes(message, now=None):
    """Minutes until the vendor says the allowance returns, or None when its message gives no time.

    Two forms have been seen: a duration ("Resets in 133h21m28s", Antigravity) and a wall-clock
    time with a zone ("resets 3am (America/New_York)", Claude Code)."""
    text = str(message or '')
    span = re.search(r'resets?\s+in\s+((?:\d+\s*[dhms]\s*)+)', text, re.IGNORECASE)
    if span:
        size = {'d': 86400, 'h': 3600, 'm': 60, 's': 1}
        seconds = sum(int(number) * size[unit.lower()]
                      for number, unit in re.findall(r'(\d+)\s*([dhms])', span.group(1), re.IGNORECASE))
        return seconds / 60 if seconds > 0 else None
    clock = re.search(r'resets?\s+(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)(?:\s*\(([^)\s]+)\))?', text, re.IGNORECASE)
    if clock:
        hour, minute = int(clock.group(1)), int(clock.group(2) or 0)
        if not 1 <= hour <= 12 or minute > 59:
            return None
        hour = hour % 12 + (12 if clock.group(3).lower() == 'pm' else 0)
        try:
            zone = zoneinfo.ZoneInfo(clock.group(4)) if clock.group(4) else None
        except (zoneinfo.ZoneInfoNotFoundError, ValueError, OSError):
            return None
        current = (now or dt.datetime.now(dt.timezone.utc)).astimezone(zone)
        target = current.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if target <= current:
            target += dt.timedelta(days=1)
        return (target - current).total_seconds() / 60
    return None


def mark_minutes(message, cooldown):
    """How long to leave a model marked: until the reset the vendor names, plus a minute, when it
    names one; otherwise the standing cooldown."""
    stated = reset_minutes(message)
    if stated is None:
        return cooldown, False
    return min(stated + 1, MAX_MARK_MINUTES), True


def mark_limit(vendor, alias, minutes, reason, run_dir=None, from_message=False):
    ROOT.mkdir(parents=True, exist_ok=True, mode=0o700)
    until = time.time() + minutes * 60
    marker = {'vendor': vendor, 'model': alias, 'until': until, 'reason': str(reason)[:300], 'run_dir': run_dir,
              'reset_time_from_message': bool(from_message),
              'until_utc': dt.datetime.fromtimestamp(until, dt.timezone.utc).isoformat(timespec='seconds')}
    limit_file(vendor, alias).write_text(json.dumps(marker), encoding='utf-8')
    return marker


def all_limits(data):
    found = {}
    for vendor, table in data['models'].items():
        for alias in table:
            marker = active_limit(vendor, alias)
            if marker:
                found[f'{vendor}:{alias}'] = marker
    return found


def seat_name(spec):
    return f'{spec["vendor"]}/{spec["model_alias"]}/{spec["effort"]}'


def limit_message(status, outcome, patterns):
    """The vendor's own out-of-allowance message, if this failed run carries one. Only the final error
    the CLI reports in its structured output is searched, never stderr or the worker's prose."""
    text = outcome.get('vendor_error')
    if status not in ('failed', 'protocol_error') or not outcome['vendor_failed'] or not isinstance(text, str):
        return None
    if NOT_ALLOWANCE.search(text):
        return None
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            line = next((l for l in text.splitlines() if match.group(0).strip() in l), text)
            return line.strip()[:300]
    return None


def may_run_again(result):
    """Whether the same assignment may be started again, here or on another seat. A reader leaves
    nothing behind. A writer may have, so it needs the vendor's own evidence that it never began."""
    return result['identity']['access'] == 'read' or result['no_work_verified']


def project_rules(cwd):
    """The owner's rules for the project this folder belongs to, or None. No file means no rules;
    a file that cannot be read blocks the run, so a typing slip never switches the rules off."""
    try:
        data = json.loads(PROJECT_RULES_FILE.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as error:
        raise WorkerError(f'Cannot read the project rules file {PROJECT_RULES_FILE}; fix it or remove it.') from error
    entries = data.get('projects') if isinstance(data, dict) else None
    if not isinstance(entries, list):
        raise WorkerError(f'{PROJECT_RULES_FILE} must hold an object with a "projects" list.')
    best = None
    for entry in entries:
        problem = f'{PROJECT_RULES_FILE}: each project needs a name and an "under" path, and its lists must hold text.'
        if not isinstance(entry, dict) or not isinstance(entry.get('name'), str):
            raise WorkerError(problem)
        roots = entry.get('under')
        roots = [roots] if isinstance(roots, str) else roots
        lists = [roots] + [entry.get(key, []) for key in ('no_workers_in', 'refuse_if_present', 'contract')]
        if not roots or not all(isinstance(group, list) and all(isinstance(item, str) and item for item in group)
                                for group in lists):
            raise WorkerError(problem)
        for root in roots:
            root = Path(root).expanduser().resolve()
            if cwd.is_relative_to(root) and (best is None or len(root.parts) > best[0]):
                best = (len(root.parts), entry)
    return best[1] if best else None


def apply_project_rules(cwd):
    """Refuse a folder the project's owner has ruled out, and return (name, lines for the contract)."""
    rules = project_rules(cwd)
    if rules is None:
        return None, []
    name = rules['name']
    for closed in rules.get('no_workers_in', []):
        if cwd.is_relative_to(Path(closed).expanduser().resolve()):
            raise WorkerError(f'Project rule ({name}): workers do not run in {closed}. Use a separate copy '
                              'of the code as --cwd.')
    for rel in rules.get('refuse_if_present', []):
        if (cwd / rel).exists():
            raise WorkerError(f'Project rule ({name}): this folder holds {rel}, which workers must not be '
                              'given. Use a copy without it as --cwd.')
    return name, list(rules.get('contract', []))


def readable_required(spec, required, hidden):
    """Where a Google read worker is told to find each required file: unchanged, or a copy at a path
    Antigravity will open when the file sits under a folder it refuses. Returns {original: copy}."""
    if spec['vendor'] != 'google' or spec['access'] != 'read':
        return {}
    moved = {}
    for number, rel in enumerate(required, 1):
        if set(Path(rel).parts[:-1]) & set(hidden):
            moved[rel] = f'{REQUIRED_COPY_DIR}/{number}-{Path(rel).name}'
    return moved


def check_scratch(cwd):
    scratch_root = (ROOT / 'scratch').resolve()
    if not (cwd / SCRATCH_MARKER).is_file() or not cwd.is_relative_to(scratch_root):
        raise WorkerError('This role writes only in a scratch copy; create one with the scratch command and pass its path as --cwd.')


def classify(adapter, outcome, returncode, interrupted, violation):
    if interrupted:
        return interrupted
    if violation:
        return 'scope_violation'
    if outcome.get('timed_out'):   # the CLI's own time limit fired; scope checks still rank first
        return 'timeout'
    if outcome.get('step_limited'):   # the CLI's own turn limit, which is the role's step limit
        return 'step_limit'
    if outcome.get('soft_denied') and not returncode and not outcome['vendor_failed']:
        # A known vendor denial notice. With a report it is a caution; with none, no work came back.
        return 'needs_attention' if outcome['summary'].strip() else 'no_answer'
    if adapter.session_id is None and not outcome['summary'].strip():
        return 'protocol_error'
    if returncode or outcome['vendor_failed']:
        return 'failed'
    if not outcome['summary'].strip():
        return 'protocol_error'
    return 'needs_attention' if outcome['attention'] else 'reported_complete'


def execute(data, spec, args, extra_meta=None, hint=None):
    """Run one worker for an already resolved seat and return its full result record."""
    if STOP.requested:   # while the seat before this one was being recorded
        raise WorkerError('Stopped before the next worker was started; no further attempt was used.')
    STOP.held = False
    if args.trace.child is not None:
        args.trace.close()
        args.trace = Trace('run')
    adapter = ADAPTERS[spec['vendor']]()
    adapter.max_steps = args.max_steps
    cwd = Path(args.cwd).expanduser().resolve()
    if not cwd.is_dir():
        raise WorkerError('cwd must be an existing directory (Windows files are under /mnt/<drive>/).')
    rules_name, rules_lines = apply_project_rules(cwd)
    if spec['access'] == 'scratch-write':
        check_scratch(cwd)
    brief = args.brief_text
    if not brief.strip():
        raise WorkerError('A nonempty brief is required.')
    required = required_files(cwd, args.require_file)
    hidden = unreadable_dirs(data)
    moved = readable_required(spec, required, hidden)
    if required:
        brief += ('\n\nRequired files to read (paths are relative to the working directory): '
                  + json.dumps([moved.get(rel, rel) for rel in required]))
    if moved:
        brief += ('\nThis run cannot open the folder some of them were given in, so they were copied. '
                  'Where the brief names the first path, read the second instead: ' + json.dumps(moved))
    if hint:
        brief += '\n\n' + hint
    identity = {'cwd': str(cwd), 'role': spec['role'], 'vendor': spec['vendor'], 'model': spec['model'],
                'effort': spec['effort'], 'access': spec['access'], 'web': bool(args.web)}
    session_id, attempt, continuing, free_used, labels = resume_record(args, identity, adapter)
    env, removed = adapter.environment()
    default = adapter.executable()
    executable, info = adapter.effective(spec['model'], default, adapter.inspect(default, env), env)
    info = {**info, 'executable': executable, 'default_executable': default}
    if not info['ready']:
        raise WorkerError(info.get('fix') or f'{spec["vendor"]} CLI is not ready.')
    adapter.check_model(spec, info)
    google_read = spec['vendor'] == 'google' and spec['access'] == 'read'
    prompt = '\n\n'.join(part for part in (
        CONTRACT_COMMON, CONTRACT_ACCESS[spec['access']], CONTRACT_VENDOR[spec['vendor']],
        CONTRACT_GOOGLE_READ.format(unreadable=' or '.join(hidden) or 'that it refuses') if google_read else '',
        ('Rules from this project\'s owner, which apply to every worker:\n'
         + '\n'.join(f'- {line}' for line in rules_lines)) if rules_lines else '',
        f'Role: {spec["role"]}. {spec["lens"]}', '# Brief\n\n' + brief) if part)
    adapter.check_prompt(prompt)
    pool = orchestrator_pool(args.pool)
    per, ceiling, floor = pool_settings(data)
    # Everything above fails fast; from here the job may queue. The follow-up is claimed, and the
    # worker's own time limit starts, only once a slot is held.
    holder = {'role': spec['role'], 'vendor': spec['vendor'], 'model': spec['model'], 'cwd': str(cwd)}
    writes = spec['access'] != 'read'
    # In this order: the directory is this writer's own before its starting state is recorded, and a
    # follow-up is reserved only once that record is complete.
    with (worker_slot(args.wait_for_slot, pool, per, ceiling, floor, holder, cwd if writes else None) as waited,
          snapshot_guard() as held,
          contextlib.nullcontext(files_before(cwd, spec['access']) if writes else None) as status_before,
          followup_claim(session_id, continuing) as claim):
        stamp = args.trace.stamp
        folder = ROOT / 'runs' / stamp
        folder.mkdir(parents=True, mode=0o700)
        paths = {'brief': folder / 'brief.txt', 'summary': folder / 'summary.md'}
        paths['brief'].write_text(prompt, encoding='utf-8')

        run_cwd, before, snapshot = cwd, None, None
        ignore = tuple(data.get('google_snapshot_ignore', []))
        if google_read:
            snapshot = ROOT / 'snapshots' / stamp
            # Evidence files may be git-ignored, so they are copied explicitly, and once more where
            # Antigravity will open them.
            held.update(folder=snapshot, ignore=ignore)
            copy_tree(cwd, snapshot, args.max_copy_mb, [*((rel, rel) for rel in required), *moved.items()])
            run_cwd, before = snapshot, manifest(snapshot, ignore)
            held['before'] = before

        cmd = adapter.command(executable, spec, args, paths, session_id, info)
        # Labels come before the launcher's own keys, so they can never replace one.
        meta = {**(extra_meta or {}), **labels, 'identity': identity, 'attempt': attempt,
                'continued_cancelled_run': continuing, 'free_continuation_used': free_used,
                'resume_run': args.resume_run, 'cli': info,
                'limits': {'seconds': args.timeout, 'steps': args.max_steps, 'tokens': args.max_tokens},
                'removed_child_env_names': removed, 'ran_in': str(run_cwd),
                'pool': {'id': pool['id'], 'source': pool['source']},
                'project_rules': rules_name, 'required_files_copied': moved}
        (folder / 'request.json').write_text(json.dumps(meta, indent=2), encoding='utf-8')
        started, interrupted = time.monotonic(), None
        grace = 15 if spec['vendor'] == 'google' else 0   # let the CLI's own timeout report first
        with (folder / 'stdout.log').open('wb') as output, (folder / 'stderr.log').open('wb') as errors:
            STOP.hold()   # until the loop below can record a cancel
            with claim.launch():
                process = GuardedProcess(cmd, cwd=run_cwd, env=env,
                                         stdin=subprocess.PIPE if adapter.uses_stdin else subprocess.DEVNULL,
                                         stdout=subprocess.PIPE, stderr=errors, locks=pool['locks'])

            args.trace.attach(process.pid)
            oversized = False

            def pump():
                nonlocal oversized
                oversized = pump_output(process.stdout, output, adapter)

            reader = threading.Thread(target=pump, daemon=True)
            reader.start()
            watch = MemoryWatch(process.pid)
            try:
                STOP.release()
                if adapter.uses_stdin:
                    with contextlib.suppress(BrokenPipeError):
                        process.stdin.write(prompt.encode('utf-8'))
                        process.stdin.close()
                while not process.ended():
                    watch.sample()
                    if time.monotonic() - started > args.timeout + grace:
                        interrupted = 'timeout'
                    elif adapter.over_steps.is_set():
                        interrupted = 'step_limit'
                    if interrupted:
                        break
                    time.sleep(0.05)
                STOP.hold()   # the outcome is settled; a stop signal during the cleanup must not change it
            except KeyboardInterrupt:   # raised once at most, so the cleanup below is not cut short
                if not interrupted and not process.ended():
                    interrupted = 'cancelled'
            if interrupted:
                process.stop()
            process.wait()
            if interrupted == 'cancelled' and process.ended_before_stop:
                interrupted = None   # the stop signal came after the exit, but before the report of it
            reader.join(timeout=5)
            process.stdout.close()
        # Codex events have already been consumed. Its stdout can be very large.
        oversized = oversized and isinstance(adapter, CodexAdapter)
        stdout_text = ''
        if not isinstance(adapter, CodexAdapter):
            stdout_text, oversized = report_text(folder / 'stdout.log')
        stderr_path = folder / 'stderr.log'
        stderr_text, stderr_cut = report_text(stderr_path, tail=True)
        outcome = adapter.finish('' if oversized else stdout_text, stderr_text, paths)
        if oversized or paths.get('summary_overflow'):
            outcome['attention'].append('output exceeded safe parsing limit; inspect local files')
            outcome['error'] = 'oversized worker output'
            outcome.update(vendor_error=None, unused=False)   # part of the record was not read
        if stderr_cut:   # a caution only: the report itself is on stdout or in the summary file
            outcome['attention'].append('only the last 4 MiB of stderr were inspected')

        changed, violation, unread = [], False, []
        if snapshot is not None:
            changed = manifest_changes(before, manifest(snapshot, ignore))
            violation = bool(changed)
            if not violation:
                shutil.rmtree(snapshot, ignore_errors=True)
        elif status_before is not None:
            changed, unread = files_changed(cwd, status_before)
            if unread:   # before the status is decided: an incomplete list is never a clean result
                outcome['attention'].append('changed_paths may be incomplete: ' + '; '.join(unread[:3]))
        changed = [printable(path) for path in changed]

        # The ceiling is checked against tokens that were not cache reads, which is the one count the
        # three vendors' reports have in common. Passing it is recorded on its own and does not
        # change the status: needs_attention is kept for a report that may be incomplete.
        uncached = outcome.get('uncached_tokens')
        over = uncached is not None and uncached > args.max_tokens
        status = classify(adapter, outcome, process.returncode, interrupted, violation)
        attention = list(outcome['attention'])
        result = {**meta, 'status': status, 'returncode': process.returncode,
                  'session_id': adapter.session_id or session_id,
                  'elapsed_seconds': round(time.monotonic() - started, 2), 'steps': adapter.steps,
                  'waited_for_slot_seconds': waited, 'memory': watch.record(),
                  'served_model': outcome.get('served_model'),
                  'reported_usage': outcome['usage'], 'reported_total_tokens': outcome['tokens'],
                  'reported_uncached_tokens': uncached, 'over_token_ceiling': over,
                  'denied_tool': outcome.get('denied'),
                  'refused_commit_attempts': outcome.get('refused_commit_attempts', 0),
                  'reported_cost_usd': outcome.get('cost_usd'), 'attention': attention,
                  'changed_paths': changed, 'changed_paths_incomplete': bool(unread),
                  'kept_snapshot': str(snapshot) if violation else None,
                  'error': outcome['error'] if status != 'reported_complete' else None,
                  'no_work_verified': (status == 'failed' and bool(outcome.get('unused'))
                                       and not changed and not unread),
                  'stderr_tail': stderr_text[-2000:],
                  'summary': outcome['summary'], 'run_dir': str(folder)}
        patterns, minutes = limit_settings(data)
        limit = limit_message(status, outcome, patterns)
        if limit and may_run_again(result):   # out of allowance, not a fault in the work
            result['status'] = 'limit_reached'
            lasting, stated = mark_minutes(outcome['vendor_error'], minutes)
            result['limit'] = mark_limit(spec['vendor'], spec['model_alias'], lasting, limit, str(folder), stated)
        unused_denial = result['status'] == 'limit_reached' and result['no_work_verified']
        result['followup_claim'] = None if not session_id else 'released' if unused_denial else 'spent'
        (folder / 'result.json').write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')
        if unused_denial:   # only once the record that says so, and so cannot be resumed itself, exists
            claim.release()
        if not paths.get('summary_overflow'):
            paths['summary'].write_text(outcome['summary'] if outcome['summary'].strip()
                                    else f'Worker ended: {result["status"]}. Inspect local diagnostics.', encoding='utf-8')
        return result


def receipt_for(result):
    identity = result['identity']
    receipt = {key: result[key] for key in ('status', 'run_dir', 'session_id', 'steps', 'elapsed_seconds',
                                             'waited_for_slot_seconds', 'reported_total_tokens', 'attention')}
    paths = result['changed_paths']
    receipt.update(changed_paths=paths[:PREVIEW_PATHS], changed_paths_count=len(paths),
                   changed_paths_truncated=len(paths) > PREVIEW_PATHS)
    if result.get('changed_paths_incomplete'):
        receipt['changed_paths_incomplete'] = True
    receipt.update(role=identity['role'], vendor=identity['vendor'], model=identity['model'],
                   effort=identity['effort'], attempt=result['attempt'],
                   reported_uncached_tokens=result.get('reported_uncached_tokens'))
    receipt['served_model'] = result.get('served_model')
    receipt['peak_memory_mb'] = (result.get('memory') or {}).get('peak_mb')
    if result.get('over_token_ceiling'):
        receipt['over_token_ceiling'] = True
    if result.get('refused_commit_attempts'):
        receipt['refused_commit_attempts'] = result['refused_commit_attempts']
    for key in ('retry_of', 'project_rules', *LABELS):
        if result.get(key):
            receipt[key] = result[key]
    if result.get('required_files_copied'):
        receipt['required_files_copied'] = result['required_files_copied']
    if result.get('continued_cancelled_run'):
        receipt['continued_cancelled_run'] = True
    if result.get('error'):
        receipt['error'] = str(result['error'])[:300]
    if result.get('fallback_for'):
        receipt['fallback_for'] = result['fallback_for']
    if result.get('followup_claim') == 'released':
        receipt['followup_released'] = result['resume_run']
    if result.get('limit'):
        receipt['limited_until_utc'] = result['limit']['until_utc']
    return receipt


def resumed_seat(args, seats):
    """A follow-up continues whichever seat ran first, including a fallback seat."""
    try:
        previous = json.loads((resume_dir(args.resume_run) / 'result.json').read_text())
        identity = previous['identity']
    except (OSError, ValueError, KeyError, TypeError):
        return seats[0]
    for seat in seats:
        if (identity.get('vendor'), identity.get('model')) == (seat['vendor'], seat['model']):
            return seat
    return seats[0]


def no_answer_hint(result):
    tool = result.get('denied_tool') or 'a tool'
    return ('Note from the launcher: an earlier attempt at this assignment ended with no answer, because it '
            f'called a tool that needs the "{tool}" permission and this run cannot approve it. Do not make '
            'that call. Finish with the tools that work here and say in the report what you could not check.')


def finish_run(result):
    print(json.dumps(receipt_for(result)))
    return 0 if result['status'] == 'reported_complete' else 1


def run_worker(args):
    if not 0 <= args.wait_for_slot <= MAX_SLOT_WAIT_SECONDS:
        raise WorkerError(f'--wait-for-slot must be between 0 and {MAX_SLOT_WAIT_SECONDS} seconds.')
    data = load_roles()
    primary = resolve(data, args.role, args.effort)
    for key, value in run_limits(data, args.role).items():   # a flag wins; otherwise the role's own limits
        if getattr(args, RUN_LIMIT_FLAGS[key]) is None:
            setattr(args, RUN_LIMIT_FLAGS[key], value)
    args.brief_text = read_brief(args.brief_file)   # read once: standard input cannot be read again for a second seat
    retries, fall_on_no_answer = no_answer_settings(data)
    chain = [] if args.no_fallback else fallback_specs(data, args.role)
    if args.fallback and not chain:
        raise WorkerError(f'Role {args.role} has no fallback seat in roles.json.')
    if args.resume_run:
        # Settled once, before any wait: the run is recorded by its real folder, because an alias or a
        # relative path may mean something else by the time the run is logged.
        args.resume_run = str(resume_dir(args.resume_run))
        seat = resumed_seat(args, [primary] + chain)
        note = None if seat is primary else {'fallback_for': {
            'vendor': primary['vendor'], 'model': primary['model'], 'reasons': ['follow-up of a fallback run']}}
        return finish_run(execute(data, seat, args, note))

    seats = chain if args.fallback else [primary] + chain
    reasons = ['requested with --fallback'] if args.fallback else []
    open_seats = []
    for seat in seats:
        marker = active_limit(seat['vendor'], seat['model_alias'])
        if marker:
            reasons.append(f'{seat_name(seat)} limited until {marker["until_utc"]}: {marker["reason"]}')
        else:
            open_seats.append(seat)
    if not open_seats:          # every seat is marked: probe the preferred one instead of giving up
        open_seats, reasons = [seats[0]], []
    result = None
    for index, seat in enumerate(open_seats):
        note = None if seat is primary else {'fallback_for': {
            'vendor': primary['vendor'], 'model': primary['model'], 'reasons': list(reasons),
            'limited_run_dir': result['run_dir'] if result else None}}
        try:
            result = execute(data, seat, args, note)
            for _ in range(retries):
                # The worker called a tool this run cannot approve and the vendor's CLI ended the run
                # with an empty answer. No work came back, so the same seat is asked again, told why.
                if result['status'] != 'no_answer' or not may_run_again(result):
                    break
                result = execute(data, seat, args, {**(note or {}), 'retry_of': result['run_dir']},
                                 hint=no_answer_hint(result))
        except WorkerError as error:
            if result is None:
                raise
            receipt = receipt_for(result)
            receipt['fallback_blocked'] = str(error)
            print(json.dumps(receipt))
            return 1
        if index == len(open_seats) - 1 or not may_run_again(result):
            break
        if result['status'] == 'limit_reached':
            reasons.append(f'{seat_name(seat)} limit reached: {result["limit"]["reason"]}')
        elif result['status'] == 'no_answer' and fall_on_no_answer:
            reasons.append(f'{seat_name(seat)} gave no answer after {retries + 1} tries: {result.get("error")}')
        else:
            break
    return finish_run(result)


# ---------------------------------------------------------------- other commands

def cmd_doctor(_args):
    data = load_roles()
    report = {}
    for vendor, cls in ADAPTERS.items():
        adapter = cls()
        env, removed = adapter.environment()
        try:
            default = adapter.executable()
            info = adapter.inspect(default, env)
            report[vendor] = {**info, 'executable': default, 'removed_child_env_names': removed}
        except WorkerError as error:
            report[vendor] = {'ready': False, 'fix': str(error)}
            continue
        if vendor == 'openai':   # Astra may run on another CLI than the default reported above
            try:
                executable, used = adapter.effective(cls.astra_model, default, info, env)
                report[vendor]['astra_cli'] = {**used, 'executable': executable, 'is_default': executable == default}
            except WorkerError as error:
                report[vendor]['astra_cli'] = {'ready': False, 'fix': str(error), 'is_default': False}
    report['log_root'] = str(ROOT)
    report['project_rules_file'] = {'path': str(PROJECT_RULES_FILE), 'present': PROJECT_RULES_FILE.is_file()}
    pool = orchestrator_pool()
    per, ceiling, floor = pool_settings(data)
    report['pool'] = {'id': pool['id'], 'identified_by': pool['source'], 'workers_per_orchestrator': per,
                      'workers_on_machine': ceiling, 'min_available_memory_mb': floor,
                      'available_memory_mb': available_memory_mb()}
    print(json.dumps(report, indent=2))
    ready = all(report[v].get('ready') for v in ADAPTERS) and report['openai']['astra_cli']['ready']
    return 0 if ready else 1


def pool_activity(folder):
    """Live holders and waiters recorded in one pool folder. A label left by a dead process is ignored."""
    def live(pattern):
        found = []
        for path in sorted(folder.glob(pattern)):
            try:
                info = json.loads(path.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                continue
            if isinstance(info, dict) and process_alive(info.get('pid'), info.get('pid_started')):
                found.append({key: info.get(key) for key in ('role', 'vendor', 'model', 'cwd', 'since_utc', 'pid')})
        return found
    return live('worker-*.lock'), live('waiting-*.json')


def cmd_status(args):
    data = load_roles()
    per, ceiling, floor = pool_settings(data)
    mine = orchestrator_pool(args.pool)
    running, waiting = pool_activity(mine['dir']) if mine['dir'].is_dir() else ([], [])
    others, total = [], len(running)
    pools = ROOT / 'pools'
    for folder in sorted(pools.iterdir()) if pools.is_dir() else []:
        if folder.name == mine['id'] or not folder.is_dir():
            continue
        theirs, queued = pool_activity(folder)
        total += len(theirs)
        if theirs or queued:
            try:
                source = json.loads((folder / 'pool.json').read_text(encoding='utf-8')).get('source')
            except (OSError, ValueError, AttributeError):
                source = None
            others.append({'id': folder.name, 'identified_by': source, 'running': theirs, 'waiting': queued})
    print(json.dumps({'workers_per_orchestrator': per, 'workers_on_machine': ceiling,
                      'min_available_memory_mb': floor, 'available_memory_mb': available_memory_mb(),
                      'this_pool': {'id': mine['id'], 'identified_by': mine['source'], 'dir': str(mine['dir']),
                                    'running': running, 'waiting': waiting, 'free': max(per - len(running), 0)},
                      'other_pools': others, 'running_on_machine': total}, indent=2))
    return 0


def cmd_memory(_args):
    """What measured runs used, so the owner can set the memory floor from figures."""
    _per, _ceiling, floor = pool_settings(load_roles())
    peaks, lowest = {}, None
    for path in (ROOT / 'runs').glob('*/result.json'):
        try:
            result = json.loads(path.read_text(encoding='utf-8'))
            record, identity = result['memory'], result['identity']
            peak, low = record['peak_mb'], record.get('lowest_available_mb')
            kind = f'{identity["vendor"]} {identity["access"]}'
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if isinstance(peak, int):
            peaks.setdefault(kind, []).append(peak)
        if isinstance(low, int):
            lowest = low if lowest is None else min(lowest, low)
    table = {kind: {'runs': len(found), 'median_peak_mb': sorted(found)[len(found) // 2],
                    'highest_peak_mb': max(found)} for kind, found in sorted(peaks.items())}
    print(json.dumps({'min_available_memory_mb': floor, 'available_memory_mb': available_memory_mb(),
                      'runs_measured': sum(len(found) for found in peaks.values()),
                      'lowest_available_mb_during_a_run': lowest, 'by_vendor_and_access': table,
                      'note': "A run's peak is the resident memory of the worker and everything it started, "
                              f'summed and read every {MEMORY_SAMPLE_SECONDS:g} seconds. Shared pages are counted '
                              'once per process, so it reads high; a spike between two readings is missed. '
                              'Only the owner sets the floor, in roles.json.'}, indent=2))
    return 0


def cmd_roles(_args):
    data = load_roles()
    present = {vendor: bool(find_binary(cls.binaries, cls.extra_dirs)) for vendor, cls in ADAPTERS.items()}
    rows = []
    for name, role in data['roles'].items():
        enabled = role.get('enabled') is not False
        chain = fallback_specs(data, name)
        rows.append({'role': name, 'vendor': role['vendor'], 'model': role['model'],
                     'effort': role['effort'], 'max_effort': role['max_effort'], 'access': role['access'],
                     'fallback': [seat_name(seat) for seat in chain],
                     'limits': run_limits(data, name),
                     'available': enabled and present[role['vendor']],
                     'why_not': None if enabled and present[role['vendor']] else
                     (role.get('disabled_reason') if not enabled else 'CLI not installed')})
    print(json.dumps({'as_of': data.get('as_of'), 'review_by': data.get('review_by'),
                      'stale': bool(data.get('review_by')) and dt.date.today().isoformat() > data['review_by'],
                      'cli_present': present,
                      'limited': {key: marker['until_utc'] for key, marker in all_limits(data).items()},
                      'roles': rows}, indent=2))
    return 0


def cmd_scratch(args):
    source = Path(args.source).expanduser().resolve()
    if not source.is_dir():
        raise WorkerError('--from must be an existing directory.')
    target = ROOT / 'scratch' / (dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ-') + uuid.uuid4().hex[:8])
    (ROOT / 'scratch').mkdir(parents=True, exist_ok=True, mode=0o700)
    if args.empty:
        target.mkdir(mode=0o700)
    else:
        copy_tree(source, target, args.max_copy_mb)
    marker = target / SCRATCH_MARKER
    try:
        marker.unlink(missing_ok=True)   # the source may be a scratch copy, or hold a link by this name
        marker.write_text(json.dumps({'source': str(source), 'empty': bool(args.empty)}), encoding='utf-8')
    except BaseException:
        shutil.rmtree(target, ignore_errors=True)
        raise
    print(json.dumps({'scratch': str(target), 'source': str(source)}))
    return 0


FULL_SEATS = {vendor: f'review-{vendor}' for vendor in VENDORS}
LIGHT_SEATS = {vendor: f'review-{vendor}-light' for vendor in VENDORS}


def panel_for(tier, author):
    """The review seats of a tier. The light seats cost least, so the full ones are kept for where they add most."""
    if tier == 'critical':
        return list(FULL_SEATS.values())
    if tier == 'large':
        return [LIGHT_SEATS['anthropic'], LIGHT_SEATS['openai'], FULL_SEATS['google']]
    if tier == 'medium-wide':
        return list(LIGHT_SEATS.values())
    if tier == 'medium':
        return [LIGHT_SEATS['anthropic'], LIGHT_SEATS['google' if author == 'openai' else 'openai']]
    return []


def earlier_panel_for(tier, author):
    """The seats a tier had before December 31, 2026. Only for reading rounds that are already in the log."""
    if tier == 'large':
        return list(FULL_SEATS.values())
    if tier == 'medium':
        return [seat for vendor, seat in {**LIGHT_SEATS, 'anthropic': FULL_SEATS['anthropic']}.items() if vendor != author]
    return panel_for(tier, author)


def logged_panel_for(tier, author, ran):
    """The seats a logged round should have had, given the roles that ran: the earlier ones when it used a seat
    that only they have and none that only today's have."""
    today, earlier = panel_for(tier, author), earlier_panel_for(tier, author)
    return earlier if ran & (set(earlier) - set(today)) and not ran & (set(today) - set(earlier)) else today


def cmd_panel(args):
    data = load_roles()
    seats = panel_for(args.tier, args.author_vendor)
    absent = [seat for seat in seats if seat not in data['roles']]
    if absent:
        raise WorkerError(f'The role table has no entry for {", ".join(absent)}. This launcher needs the roles.json it '
                          'was released with, or one that has those roles.')
    present = {vendor: bool(find_binary(cls.binaries, cls.extra_dirs)) for vendor, cls in ADAPTERS.items()}
    empty = [s for s in seats if not present[data['roles'][s]['vendor']]]
    standing_in = {}
    for seat in seats:
        role = data['roles'][seat]
        chain = fallback_specs(data, seat)
        if chain and active_limit(role['vendor'], role['model']):
            free = [c for c in chain if not active_limit(c['vendor'], c['model_alias'])]
            standing_in[seat] = seat_name(free[0]) if free else 'none: every seat in the chain is limited'
    plan = {'tier': args.tier, 'author_vendor': args.author_vendor, 'seats': seats,
            'empty_seats': empty, 'fallback_standing_in': standing_in,
            'rule': 'small: local checks; medium: the light Anthropic and OpenAI seats, or Anthropic and Google when '
                    'OpenAI wrote it; medium-wide: all three light seats; large: the light Anthropic and OpenAI seats '
                    'and the full Google seat; critical: all three full seats'}
    if args.task_id or args.checkpoint or args.panel_id or args.tag:
        # The same labels for every seat's `run`. A label needs no quoting, so this can be pasted.
        # The tier goes with IDs only, and never as a tag: `stats` leaves tagged runs out of ordinary work.
        named = args.task_id or args.checkpoint or args.panel_id
        args.review_tier = args.tier if named and args.tier in REVIEW_TIERS else None
        plan['run_flags'] = ' '.join(f'--{name.replace("_", "-")} {value}' for name, value in given_labels(args).items())
    print(json.dumps(plan))
    return 0


RISK_PATTERNS = {
    'data migration or schema': r'(^|/)(migrations?|schema|alembic)(/|$)|\.sql$',
    'public interface': r'(^|/)(api|openapi|proto|graphql)(/|$)|\.proto$|openapi\.',
    # "author", "authors", "authored", "authoring" and "authorship" are not auth; authorize, authority and
    # a camel-case authOrigin are. An unclear word such as "authorlist" still counts.
    'auth, security or payments': r'(?!(?-i:[Aa]uthor(s|ed|ing|ship)?(?![a-z])|AUTHOR(S|ED|ING|SHIP)?(?![A-Za-z])))auth|'
                                  r'security|permission|payment|billing|crypto',
    'build, deploy or dependencies': r'(^|/)(Dockerfile|docker-compose|\.github/workflows|terraform|infra|k8s|helm)|'
                                     r'(package(-lock)?\.json|pnpm-lock\.yaml|yarn\.lock|requirements[^/]*\.txt|'
                                     r'pyproject\.toml|poetry\.lock|go\.(mod|sum)|Cargo\.(toml|lock))$',
}
GROUPING_DIRS = {'packages', 'apps', 'services', 'libs', 'modules', 'src', 'internal', 'cmd', 'pkg'}


def component(path):
    parts = path.split('/')
    if len(parts) == 1:
        return '(root)'
    if parts[0] in GROUPING_DIRS and len(parts) > 2:
        return '/'.join(parts[:2])
    return parts[0]


def is_test(path):
    return bool(re.search(r'(^|/)(tests?|__tests__|spec)(/|$)|(_test|\.test|\.spec)\.|(^|/)test_[^/]*\.py$', path))


def tier_git(cwd, *args):
    """Git's output for the tier check. Any failure blocks: a change that cannot be read is not small."""
    try:
        done = subprocess.run(['git', '-C', str(cwd), *args], capture_output=True, timeout=20)
    except (subprocess.SubprocessError, OSError) as error:
        raise WorkerError(f'tier could not run git {args[0]}: {error}') from error
    if done.returncode:
        detail = os.fsdecode(done.stderr).strip().splitlines()[-1:] or [f'exit code {done.returncode}']
        raise WorkerError(f'tier needs a git repository and a valid --base; git {args[0]} failed: {detail[0]}')
    return os.fsdecode(done.stdout)


def numstat_entries(text):
    """(changed lines, paths) for each file in `git diff --numstat -z`. A rename has both its paths."""
    fields = iter(text.split('\0')[:-1])
    try:
        for row in fields:
            added, removed, path = row.split('\t', 2)
            yield (sum(int(n) for n in (added, removed) if n != '-'),
                   (path,) if path else (next(fields), next(fields)))
    except (ValueError, StopIteration) as error:
        raise WorkerError('tier could not read the output of git diff --numstat.') from error


def cmd_tier(args):
    weight = tier_settings(load_roles())
    cwd = Path(args.cwd).expanduser().resolve()
    # From the top of the repository, so tracked and untracked paths are both complete and alike.
    top = Path(tier_git(cwd, 'rev-parse', '--show-toplevel').removesuffix('\n'))
    ref = 'HEAD' if args.base is None else args.base
    if ref.startswith('-') or '..' in ref:
        raise WorkerError('--base takes one commit, not an option or a range. For a branch use '
                          '--base "$(git merge-base main HEAD)", with your own main branch.')
    base = tier_git(top, 'rev-parse', '--verify', ref + '^{}').strip()
    entries = list(numstat_entries(tier_git(top, 'diff', '--numstat', '-z', base, '--')))
    for path in tier_git(top, 'ls-files', '-o', '--exclude-standard', '-z').split('\0')[:-1]:
        count = 0
        with contextlib.suppress(OSError, UnicodeDecodeError):
            count = text_lines(top / path)
        entries.append((count, (path,)))
    if not entries and args.base is None:
        raise WorkerError(f'tier found no uncommitted change in {top}, and does not guess what to compare committed '
                          'work with. For a branch pass --base "$(git merge-base main HEAD)", with your own main '
                          'branch; pass --base HEAD if an empty change is what you mean.')
    if base == tier_git(top, 'rev-parse', '--verify', 'HEAD').strip():
        scope = 'uncommitted work only: staged, unstaged and untracked; no commit is counted'
    else:
        scope = 'everything that differs from the base: commits, and staged, unstaged and untracked work'
    files = [paths for _, paths in entries]
    lines = sum(count for count, _ in entries)
    # A file renamed into or out of the tests counts as code.
    test_lines = sum(count for count, paths in entries if all(map(is_test, paths)))
    # The owner may make a line in a test file count for less toward "large" (tier.test_line_weight).
    sized = (lines - test_lines) + weight * test_lines
    code = [paths for paths in files if not all(map(is_test, paths))]
    components = sorted({component(p) for paths in code for p in paths if not is_test(p)})
    risks = sorted(label for label, pattern in RISK_PATTERNS.items()
                   if any(re.search(pattern, p, re.IGNORECASE) for paths in files for p in paths))
    reasons = []
    if risks:
        reasons.append('touches ' + ', '.join(risks))
    if len(components) >= 3:
        reasons.append(f'{len(components)} components')
    if sized >= 400 or len(files) >= 15:
        reasons.append(f'{lines} changed lines in {len(files)} files' if weight == 1 else
                       f'{lines} changed lines in {len(files)} files ({test_lines} of them in tests, counted at {weight:g})')
    if reasons:
        floor = 'large'
    else:
        if len(components) == 2:
            reasons.append('2 components')
        if lines > 30 or len(files) > 2:
            reasons.append(f'{lines} changed lines in {len(files)} files')
        if code and len(code) == len(files):
            reasons.append('no test changed alongside the code')
        floor = 'medium' if reasons else 'small'
    print(json.dumps({'floor': floor, 'base': {'ref': ref, 'commit': base, 'explicit': args.base is not None},
                      'scope': scope, 'reasons': reasons, 'files': len(files), 'lines': lines,
                      'test_lines': test_lines, 'test_line_weight': weight,
                      'components': components, 'tests_changed': len(code) != len(files),
                      'note': 'This is a minimum. Raise it for anything hard to undo, and to critical when a mistake could '
                              'lose money or data or open a security hole; only the user lowers it.'}))
    return 0


# Set by the run, when the orchestrator gave them; none is ever guessed here.
RUN_LABELS = (*LABELS, 'served_model')
COUNT_FIELDS = ('confirmed', 'false', 'unique')
TOKEN_FIELDS = ('tokens', 'uncached_tokens')
AMOUNT_FIELDS = ('elapsed_seconds', *TOKEN_FIELDS, 'cost_usd', 'run_cost_usd')
REWORK_CAUSES = ('missed-requirement', 'defect', 'weak-tests', 'conventions', 'scope', 'unclear-brief', 'other')


def label(value):
    """A one-line name from a record, or None for anything else."""
    return value if isinstance(value, str) and value.strip() and value.isprintable() else None


def amount(value):
    """A believable number of seconds, tokens or dollars, or None. NaN and infinity fail the comparison."""
    number = isinstance(value, (int, float)) and not isinstance(value, bool)
    return value if number and 0 <= value <= 1e15 else None


def run_result(run_dir):
    try:
        result = json.loads((Path(run_dir) / 'result.json').read_text(encoding='utf-8'))
    except (OSError, ValueError, RecursionError):
        return None
    return result if isinstance(result, dict) else None


def resumed_dir(result, run_dir):
    """The run this one continued. Older records may hold a path relative to a directory nobody recorded;
    run folders are siblings, which settles it."""
    given = result.get('resume_run')
    if label(given) is None:
        return None
    path = Path(os.path.expanduser(given))
    return os.path.realpath(path if path.is_absolute() else Path(run_dir).parent / path.name)


def own_cost(result, run_dir):
    """This run's share of the Claude CLI's cost figure, which covers the whole session: on a resumed run,
    the rise above the nearest earlier run that has a figure. None when that cannot be worked out."""
    total = amount(result.get('reported_cost_usd'))
    earlier = resumed_dir(result, run_dir)
    if total is None or earlier is None:
        return total
    seen = {os.path.realpath(run_dir)}   # an old alias may lead back to this run, which settles nothing
    while earlier not in seen:
        seen.add(earlier)
        previous = run_result(earlier)
        if previous is None:
            return None
        before = amount(previous.get('reported_cost_usd'))
        if before is not None:
            if total < before:
                return 0.0 if result.get('no_work_verified') is True else None
            return round(total - before, 6)
        # A cancelled run leaves no figure, so its cost is first counted here.
        if (following := resumed_dir(previous, earlier)) is None:
            return total
        earlier = following
    return None


def project_id(cwd):
    """Names a project without showing its path: a digest of the repository holding cwd, or of cwd. An
    empty .git folder is no repository, as in copy_method, so it never joins the projects below it."""
    if label(cwd) is None:
        return None
    path = Path(cwd)
    root = next((p for p in (path, *path.parents)
                 if os.path.exists(p / '.git') and not empty_folder(p / '.git')), path)
    return 'project-' + hashlib.sha256(str(root).encode('utf-8', 'surrogateescape')).hexdigest()[:12]


def row_problem(row):
    """Why a row of the outcome log cannot be counted, or None."""
    if any(label(row.get(key)) is None for key in ('role', 'vendor', 'model')) or row['vendor'] not in VENDORS:
        return 'no known role, vendor or model'
    if label(row.get('run_dir')) is None or not os.path.isabs(row['run_dir']):
        return 'no run directory'
    if row.get('outcome') not in OUTCOMES:
        return 'unknown outcome'
    counts = [0 if row.get(key) is None else row[key] for key in COUNT_FIELDS]
    if any(non_negative_int(count) is None or amount(count) is None for count in counts):
        return 'impossible count'
    if counts[2] > counts[0]:
        return 'more unique than confirmed findings'
    if (any(row.get(key) is not None and amount(row[key]) is None for key in AMOUNT_FIELDS)
            or any(row.get(key) is not None and non_negative_int(row[key]) is None for key in TOKEN_FIELDS)):
        return 'impossible time, tokens or cost'
    if row.get('tag') is not None and label(row['tag']) is None:
        return 'unreadable tag'
    return None


def append_row(entry):
    """Add one line to the outcome log. Earlier lines are never touched; one cut short is closed off first."""
    line = json.dumps(entry, ensure_ascii=False).encode('utf-8', 'backslashreplace') + b'\n'
    ROOT.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (ROOT / 'calibration.jsonl').open('a+b') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        if handle.seek(0, os.SEEK_END):
            handle.seek(-1, os.SEEK_END)
            if handle.read(1) != b'\n':
                line = b'\n' + line
        handle.write(line)
        handle.flush()
        os.fsync(handle.fileno())


def cmd_log(args):
    if min(args.confirmed, args.false, args.unique) < 0:
        raise WorkerError('--confirmed, --false and --unique cannot be negative.')
    if args.unique > args.confirmed:
        raise WorkerError('--unique counts confirmed findings no other seat reported, so it cannot exceed --confirmed.')
    if args.confirmed and args.confirmed_by == 'none':
        raise WorkerError('--confirmed needs --confirmed-by test or --confirmed-by user.')
    if args.rework_cause and args.outcome not in ('reworked', 'accepted-after-followup'):
        raise WorkerError('--rework-cause goes with --outcome reworked or accepted-after-followup.')
    run_dir = Path(args.run).expanduser().resolve()
    result = run_result(run_dir)
    if result is None or not isinstance(result.get('identity'), dict):
        raise WorkerError('--run must be a run directory from this launcher.')
    identity = result['identity']
    labels = {key: label(result.get(key)) for key in RUN_LABELS}
    if labels['author_vendor'] not in VENDORS:
        labels['author_vendor'] = None
    if labels['review_tier'] not in REVIEW_TIERS:
        labels['review_tier'] = None
    ignored = [key for key in RUN_LABELS if result.get(key) not in (None, '') and labels[key] is None]
    if 'tag' in ignored:   # dropping it would count a batch run as ordinary work
        raise WorkerError("The run's tag is not a one-line name, so the run cannot be kept apart; nothing was logged.")
    stood_in = result.get('fallback_for')
    cli = result.get('cli')
    entry = {'record_version': 2, 'logged_utc': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
             'run_dir': str(run_dir), 'role': identity.get('role'), 'vendor': identity.get('vendor'),
             'model': identity.get('model'), 'effort': identity.get('effort'),
             'cwd': label(identity.get('cwd')), 'project_id': project_id(identity.get('cwd')), **labels,
             # The seat this one stood in for. The reasons quote the vendor's message, so they stay in the run.
             'fallback_for': {key: label(stood_in.get(key)) for key in ('vendor', 'model')}
                             if isinstance(stood_in, dict) else None,
             'resume_run': resumed_dir(result, run_dir),
             'cli_version': cli.get('version') if isinstance(cli, dict) else None, 'status': result.get('status'),
             'elapsed_seconds': amount(result.get('elapsed_seconds')), 'tokens': result.get('reported_total_tokens'),
             # Not cleaned up: every adapter gives a count or null, so row_problem refuses a damaged record.
             'uncached_tokens': result.get('reported_uncached_tokens'),
             'cost_usd': amount(result.get('reported_cost_usd')), 'run_cost_usd': own_cost(result, run_dir),
             'outcome': args.outcome, 'rework_cause': args.rework_cause, 'confirmed': args.confirmed,
             'false': args.false, 'unique': args.unique, 'confirmed_by': args.confirmed_by, 'note': args.note}
    problem = row_problem(entry)
    if problem:
        raise WorkerError(f'That run cannot be logged: {problem}.')
    append_row(entry)
    receipt = {'logged': True, 'role': entry['role'], 'outcome': entry['outcome']}
    if ignored:
        receipt['ignored_run_fields'] = ignored
    print(json.dumps(receipt))
    return 0


def limit_targets(data, text):
    """`vendor` names every model of that vendor; `vendor:model` names one."""
    vendor, _, alias = text.partition(':')
    table = data['models'].get(vendor)
    if table is None or (alias and alias not in table):
        raise WorkerError(f'Unknown vendor or model {text}; use for example google or anthropic:fable.')
    return [(vendor, a) for a in ([alias] if alias else table)]


def cmd_limits(args):
    data = load_roles()
    _patterns, minutes = limit_settings(data)
    if args.mark:
        for vendor, alias in limit_targets(data, args.mark):
            mark_limit(vendor, alias, args.minutes or minutes, args.reason or 'marked by hand')
    if args.clear:
        for vendor, alias in limit_targets(data, args.clear):
            with contextlib.suppress(OSError):
                limit_file(vendor, alias).unlink()
    print(json.dumps({'limited': all_limits(data), 'cooldown_minutes': minutes,
                      'roles_with_fallback': sorted(n for n, r in data['roles'].items() if r.get('fallback'))}, indent=2))
    return 0


def latest_rows():
    """The last countable row for each run directory in the outcome log, and what was left out."""
    try:
        with (ROOT / 'calibration.jsonl').open('rb') as handle:
            fcntl.flock(handle, fcntl.LOCK_SH)   # never half of a line that is being added
            content = handle.read()
    except FileNotFoundError:
        content = b''
    lines, malformed, invalid, superseded, repeated, latest = 0, 0, {}, 0, set(), {}
    for line in content.split(b'\n'):   # not splitlines: a note may hold other line separators
        if not line.strip():
            continue
        lines += 1
        try:
            row = json.loads(line.decode('utf-8'))
        except (ValueError, RecursionError):
            row = None
        if not isinstance(row, dict):
            malformed += 1
            continue
        problem = row_problem(row)
        if problem:
            invalid[problem] = invalid.get(problem, 0) + 1
            continue
        run = os.path.realpath(row['run_dir'])
        if run in latest:
            superseded += 1
            repeated.add(run)
        latest[run] = row
    return latest, {'rows': lines, 'malformed_rows': malformed, 'invalid_rows': invalid,
                    'superseded_rows': superseded, 'runs_logged_more_than_once': len(repeated),
                    'distinct_runs': len(latest)}


def served_version(row):
    """The model version the CLI reported. A bare alias such as "opus" names no version."""
    served = label(row.get('served_model'))
    return served if served and re.search(r'\d', served) else None


def row_cost(row, run):
    """(cost, certain). A row from before run_cost_usd existed holds the session's figure; the run's own
    record, while it is still there, says how much of that was new."""
    if 'run_cost_usd' in row:
        return row['run_cost_usd'], True
    if row.get('cost_usd') is None:
        return None, True
    result = run_result(run)
    return (row['cost_usd'], False) if result is None else (own_cost(result, run), True)


def seat_table(rows):
    seats = {}
    for run, row in rows.items():
        served = served_version(row)
        key = f'{row["role"]} | {row["vendor"]}/{row["model"]}/{row.get("effort")}' + (f' | served {served}' if served else '')
        seat = seats.setdefault(key, {
            'entries': 0, **{outcome: 0 for outcome in OUTCOMES}, 'confirmed': 0, 'false': 0, 'unique': 0,
            'confirmed_without_source': 0, 'rework_causes': {}, 'worker_hours': None, 'uncached_tokens': None,
            'cost_usd_estimate': None, 'runs_without_time': 0, 'runs_without_uncached_tokens': 0,
            'runs_without_cost': 0, 'runs_with_possibly_cumulative_cost': 0, 'served_model': served,
            'model_version': 'reported by the CLI' if served else 'not verified: only the requested model is known'})
        seat['entries'] += 1
        seat[row['outcome']] += 1
        seat['false'] += row.get('false') or 0
        if row.get('confirmed_by') in ('test', 'user'):
            seat['confirmed'] += row.get('confirmed') or 0
            seat['unique'] += row.get('unique') or 0
        else:
            seat['confirmed_without_source'] += row.get('confirmed') or 0
        if row.get('rework_cause') in REWORK_CAUSES:
            seat['rework_causes'][row['rework_cause']] = seat['rework_causes'].get(row['rework_cause'], 0) + 1
        cost, certain = row_cost(row, run)
        seat['runs_with_possibly_cumulative_cost'] += not certain
        for field, missing, value in (('worker_hours', 'runs_without_time', row.get('elapsed_seconds')),
                                      ('uncached_tokens', 'runs_without_uncached_tokens', row.get('uncached_tokens')),
                                      ('cost_usd_estimate', 'runs_without_cost', cost)):
            if value is None:
                seat[missing] += 1
            else:
                seat[field] = (seat[field] or 0) + value
    for seat in seats.values():
        seat['enough_to_judge'] = seat['entries'] >= MIN_LOG_ENTRIES
        if seat['worker_hours'] is not None:
            seat['worker_hours'] = round(seat['worker_hours'] / 3600, 2)
        if seat['cost_usd_estimate'] is not None:
            seat['cost_usd_estimate'] = round(seat['cost_usd_estimate'], 2)
    return seats


PANEL_KEYS = ('panel_id', 'checkpoint', 'task_id', 'project_id', 'author_vendor')


def shown(value):
    """An identifier as stats prints it: one that is a path becomes a digest."""
    if value and value.startswith(('/', '~')):
        return 'path-' + hashlib.sha256(value.encode('utf-8', 'surrogateescape')).hexdigest()[:12]
    return value


def review_use(row):
    if row['outcome'] in ('rejected', 'unused'):
        return 'none'
    return {'reported_complete': 'usable', 'needs_attention': 'partial'}.get(str(row.get('status')), 'none')


def seat_coverage(key, group, uses, others):
    """The seats a named panel should have had, and which returned a usable review. Null unless every
    identifier is there and the runs agree on tier and author; never guessed from the runs that exist."""
    author = key[PANEL_KEYS.index('author_vendor')]
    # Another group that differs only by its author, or by an identifier one of the two lacks, may be the same round.
    unclear = any(all(name == 'author_vendor' or mine == theirs or (name != 'panel_id' and None in (mine, theirs))
                      for name, mine, theirs in zip(PANEL_KEYS, key, other)) for other in others if other != key)
    tiers = {row.get('review_tier') if row.get('review_tier') in REVIEW_TIERS else None for row in group.values()}
    unknown = [reason for reason, applies in (
        ('an identifier is missing', None in key),
        ('author_vendor is not a known vendor', author not in (None, *VENDORS)),
        ('other runs with this panel_id differ only in author_vendor or lack an identifier', unclear),
        ('review_tier is not recorded on every run', None in tiers),
        ('review_tier differs between runs', len(tiers - {None}) > 1)) if applies]
    found = {'review_tier': None if len(tiers) > 1 else next(iter(tiers)), 'expected_seats': None, 'filled_seats': None,
             'missing_seats': None, 'filled_by_another_vendor': None, 'complete': None, 'unknown_because': unknown}
    if unknown:
        return found
    expected = logged_panel_for(found['review_tier'], author, {row['role'] for row in group.values()})
    ran = {seat: {row['vendor'] for run, row in group.items() if row['role'] == seat and uses[run] == 'usable'}
           for seat in expected}
    # A seat is named after its vendor (review-VENDOR...). Another vendor's review fills it but is not that vendor's.
    other = [seat for seat in expected if ran[seat] and seat.split('-')[1] not in ran[seat]]
    missing = [seat for seat in expected if not ran[seat]]
    return {**found, 'expected_seats': expected, 'filled_seats': [seat for seat in expected if ran[seat]],
            'missing_seats': missing, 'filled_by_another_vendor': other, 'complete': not missing and not other}


def panel_table(rows):
    """Vendor coverage of each panel the orchestrator named. Calls with no panel_id are never grouped."""
    groups = {}
    for run, row in rows.items():
        if row['role'].startswith('review-') and label(row.get('panel_id')):
            groups.setdefault(tuple(label(row.get(key)) for key in PANEL_KEYS), {})[run] = row
    panels = []
    for key, group in groups.items():
        def first_run(run):
            """The run in this panel that a chain of resumes started from. A damaged log may hold a loop, which
            has no start: every run on or behind it gets the same one."""
            chain = []
            while run in group and run not in chain:
                chain.append(run)
                run = label(group[run].get('resume_run'))
            return min(chain[chain.index(run):]) if run in chain else chain[-1]

        uses = {run: review_use(row) for run, row in group.items()}
        reported = {run: row for run, row in group.items() if uses[run] != 'none'}
        usable = {row['vendor'] for run, row in reported.items() if uses[run] == 'usable'}
        partial = {row['vendor'] for row in reported.values()} - usable
        # A follow-up belongs to the review it resumed, also across resumes that gave no report; anything else
        # from the same vendor is a repeat.
        separate = [vendor for vendor, _ in {(row['vendor'], first_run(run)) for run, row in reported.items()}]
        filled = {row['role'] for row in reported.values()}
        seats, fallbacks = [], []
        for run, row in group.items():
            stood_in = row.get('fallback_for')
            seats.append({'role': row['role'], 'vendor': row['vendor'], 'model': row['model'],
                          'served_model': served_version(row), 'fallback': isinstance(stood_in, dict),
                          'status': label(row.get('status')), 'outcome': row['outcome'], 'report': uses[run]})
            if isinstance(stood_in, dict) and run in reported:
                fallbacks.append({'role': row['role'], 'instead_of': label(stood_in.get('vendor')),
                                  'ran_on': row['vendor']})
        panels.append({
            **{name: shown(value) for name, value in zip(PANEL_KEYS, key)},
            'missing_identifiers': [name for name, value in zip(PANEL_KEYS, key) if value is None],
            'usable_vendors': [v for v in VENDORS if v in usable],
            'partial_vendors': [v for v in VENDORS if v in partial],
            'vendors_without_a_report': [v for v in VENDORS if v not in usable | partial],
            'repeated_vendors': {v: separate.count(v) for v in VENDORS if separate.count(v) > 1},
            'fallbacks': fallbacks,
            'attempted_seats_without_a_report': sorted({row['role'] for row in group.values()} - filled),
            **seat_coverage(key, group, uses, groups), 'seats': seats})
    return panels


def cmd_stats(args):
    if args.tag is not None and label(args.tag) is None:
        raise WorkerError('--tag needs the one-line name the runs were given.')
    latest, records = latest_rows()
    tags = {}
    for row in latest.values():
        if row.get('tag') is not None:
            tags[row['tag']] = tags.get(row['tag'], 0) + 1
    rows = {run: row for run, row in latest.items() if row.get('tag') == args.tag}
    reviews = [row for row in rows.values() if row['role'].startswith('review-')]
    print(json.dumps({'minimum_entries_before_any_change': MIN_LOG_ENTRIES, 'tag': args.tag, 'runs_counted': len(rows),
                      'runs_by_tag': {shown(tag): count for tag, count in sorted(tags.items())}, 'records': records,
                      'seats': seat_table(rows), 'panels': panel_table(rows),
                      'review_runs_without_panel_id': sum(label(row.get('panel_id')) is None for row in reviews),
                      'note': 'Numbers only. A seat changes when the user edits roles.json. Each run counts once, by its '
                              'last valid row. Tagged runs are left out unless --tag names them. Tokens are those that '
                              'were not cache reads; null means no run reported any. The cost is the Claude '
                              "CLI's own estimate; it is not a charge, and the other vendors report none. A resumed "
                              "run counts only its rise over the earlier run's figure. Panels show logged reviews only. "
                              "complete means a usable review in every expected seat from the seat's own vendor, so a "
                              'fallback or partial report never makes it true. Null means unknown; unknown_because '
                              'says why.'}, indent=2))
    return 0


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    sub.add_parser('doctor', help='Check each vendor CLI and login; no model call.')
    sub.add_parser('roles', help='Print the role table and which roles can run here.')
    run = sub.add_parser('run', help='Run one worker; launch in the background and wait for exit.')
    run.add_argument('--role', required=True)
    run.add_argument('--cwd', required=True)
    run.add_argument('--brief-file', required=True, help='UTF-8 brief path, or - for stdin.')
    run.add_argument('--require-file', action='append', default=[], metavar='PATH')
    run.add_argument('--effort', choices=EFFORTS, help="Raise effort within the role's allowed range.")
    run.add_argument('--timeout', type=positive_float,
                     help="Seconds. Default: the role's limit in roles.json (the roles command shows it).")
    run.add_argument('--max-steps', type=positive_int, help="Default: the role's limit in roles.json.")
    run.add_argument('--max-tokens', type=positive_int,
                     help="Ceiling on tokens that were not cache reads. Default: the role's limit in roles.json.")
    run.add_argument('--max-copy-mb', type=positive_int, default=500)
    run.add_argument('--web', action='store_true', help='Allow web search for this assignment.')
    run.add_argument('--resume-run', help='Exact prior run directory for the one follow-up.')
    run.add_argument('--wait-for-slot', type=float, default=0.0, metavar='SECONDS',
                     help="If this orchestrator's workers are all busy, wait up to this long for a free slot. "
                          'Default 0: refuse at once.')
    run.add_argument('--pool', metavar='NAME',
                     help='Name the orchestrator this job belongs to: one name per session, the same on every run. '
                          'Normally detected; needed through wsl.exe or a sandbox. See `status`.')
    run.add_argument('--fallback', action='store_true', help="Use the role's fallback seat now.")
    run.add_argument('--no-fallback', action='store_true', help="Never use the fallback seat for this run.")
    add_label_flags(run)
    run.add_argument('--review-tier', choices=REVIEW_TIERS, help='Tier of the review round this run is a seat of.')
    run.add_argument('--author-vendor', choices=VENDORS, help='Vendor that wrote the work this run is about.')
    scratch = sub.add_parser('scratch', help='Create a disposable copy for a scratch-write role.')
    scratch.add_argument('--from', dest='source', required=True)
    scratch.add_argument('--empty', action='store_true', help='Start from an empty folder instead of a copy.')
    scratch.add_argument('--max-copy-mb', type=positive_int, default=500)
    panel = sub.add_parser('panel', help='Name the review seats for a tier and author.')
    panel.add_argument('--tier', choices=['small', *REVIEW_TIERS], required=True)
    panel.add_argument('--author-vendor', choices=VENDORS, default='anthropic')
    add_label_flags(panel)
    tier = sub.add_parser('tier', help='Compute the minimum risk tier from the current diff.')
    tier.add_argument('--cwd', required=True)
    tier.add_argument('--base', metavar='REF',
                      help='Commit to compare the working tree with; for a branch, its merge base with main. '
                           'Default HEAD, which sees uncommitted work only and is refused when there is none.')
    log = sub.add_parser('log', help='Record how a finished run turned out.')
    log.add_argument('--run', required=True)
    log.add_argument('--outcome', choices=list(OUTCOMES), required=True,
                     help='accepted-after-followup: sound as first written, finished by its one follow-up. '
                          'reworked: needed correcting by someone else.')
    log.add_argument('--confirmed', type=int, default=0, help='Findings confirmed by a failing test or the user.')
    log.add_argument('--false', type=int, default=0, help='Findings shown to be wrong.')
    log.add_argument('--unique', type=int, default=0, help='Confirmed findings no other seat reported.')
    log.add_argument('--confirmed-by', choices=['test', 'user', 'none'], default='none',
                     help='Required with --confirmed.')
    log.add_argument('--rework-cause', choices=REWORK_CAUSES,
                     help='Why more work was needed, with reworked or accepted-after-followup.')
    log.add_argument('--note', default='')
    stats = sub.add_parser('stats', help='Summarise the outcome log by seat, and the review panels that were named.')
    stats.add_argument('--tag', metavar='NAME', help='Count only runs with this tag. Default: only runs with none.')
    status = sub.add_parser('status', help='Show who is running and waiting, in this pool and on the machine.')
    status.add_argument('--pool', metavar='NAME', help='Look at a named pool instead of the detected one.')
    sub.add_parser('memory', help='Summarise the memory measured runs used, and show the floor and what is free now.')
    limits = sub.add_parser('limits', help='Show, set or clear a vendor limit marker.')
    limits.add_argument('--mark', metavar='VENDOR[:MODEL]', help='Treat a vendor, or one of its models, as out of allowance.')
    limits.add_argument('--minutes', type=positive_float, help='How long the mark lasts.')
    limits.add_argument('--reason', default='')
    limits.add_argument('--clear', metavar='VENDOR[:MODEL]', help='Remove the mark.')
    args = parser.parse_args()
    STOP.install()
    handlers = {'doctor': cmd_doctor, 'roles': cmd_roles, 'run': run_worker, 'scratch': cmd_scratch,
                'panel': cmd_panel, 'tier': cmd_tier, 'log': cmd_log, 'stats': cmd_stats, 'limits': cmd_limits,
                'status': cmd_status, 'memory': cmd_memory}
    try:
        args.trace = Trace(args.action) if args.action in ('run', 'tier') else None
        try:
            return handlers[args.action](args)
        finally:
            if args.trace:
                args.trace.close()
    except (WorkerError, OSError) as error:
        print(json.dumps({'status': 'blocked', 'message': str(error)}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
