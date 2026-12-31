#!/usr/bin/env python3
"""Offline checks for worker.py using stand-in claude, codex and agy executables.

Run: python3 -B scripts/test_worker.py
No model is called and no real CLI is needed.
"""
import contextlib
import datetime as dt
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
WORKER = HERE / 'worker.py'
SKILL = HERE.parent
# The pool size and machine ceiling as shipped. The tests follow roles.json, so the owner can change
# either there without touching this file.
SHIPPED_LIMITS = json.loads((SKILL / 'roles.json').read_text())['limits']
PER = SHIPPED_LIMITS['workers_per_orchestrator']
CEILING = SHIPPED_LIMITS.get('workers_on_machine')
FLOOR = SHIPPED_LIMITS.get('min_available_memory_mb')
NUMBER_WORDS = ('Zero', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten',
                'Eleven', 'Twelve')

# The only variable names a stand-in looks for in its environment. It records which of these are set,
# never a value and never any other name, so nothing of the machine's own can reach a file.
SHARED_ENV = {'ANTHROPIC_API_KEY', 'ANTHROPIC_AUTH_TOKEN', 'ANTHROPIC_BASE_URL', 'ANTHROPIC_CUSTOM_HEADERS',
              'ANTHROPIC_DEFAULT_OPUS_MODEL', 'CLAUDE_CODE_USE_BEDROCK', 'CLAUDE_CODE_USE_VERTEX',
              'AWS_BEARER_TOKEN_BEDROCK', 'OPENAI_API_KEY', 'OPENAI_BASE_URL', 'CODEX_API_KEY',
              'CODEX_ACCESS_TOKEN', 'AZURE_OPENAI_API_KEY', 'AZURE_OPENAI_ENDPOINT', 'GEMINI_API_KEY',
              'GOOGLE_API_KEY', 'GOOGLE_GENAI_USE_VERTEXAI', 'GOOGLE_GEMINI_BASE_URL',
              'GOOGLE_APPLICATION_CREDENTIALS', 'OPENROUTER_API_KEY', 'MISTRAL_API_KEY', 'XAI_API_KEY'}
SECRET_ENV = {'EXAMPLE_SERVICE_TOKEN', 'EXAMPLE_API_KEY', 'EXAMPLE_PASSWORD', 'EXAMPLE_SECRET', 'EXAMPLE_ACCESS_KEY',
              'EXAMPLE_SECRET_KEY', 'EXAMPLE_PRIVATE_KEY', 'example_lower_token', 'TOKEN', 'PASSWORD'}
LOGIN_ENV = {'CLAUDE_CODE_OAUTH_TOKEN', 'CLAUDE_CODE_OAUTH_REFRESH_TOKEN'}
CLAUDE_OWN_ENV = {'CLAUDE_CODE_EFFORT_LEVEL', 'CLAUDE_CODE_SUBAGENT_MODEL', 'CLAUDE_CODE_SIMPLE', 'CLAUDECODE'}
KEPT_ENV = {'HTTPS_PROXY', 'CODEX_HOME', 'CLAUDE_CONFIG_DIR', 'GOOGLE_CLOUD_PROJECT', 'AWS_ACCESS_KEY_ID',
            'MAX_THINKING_TOKENS', 'EXAMPLE_TOKEN_COUNT', 'EXAMPLE_KEYBOARD'}
WATCHED_ENV = SHARED_ENV | SECRET_ENV | LOGIN_ENV | CLAUDE_OWN_ENV | KEPT_ENV

FAKE_COMMON = f'''
WATCHED_ENV = {sorted(WATCHED_ENV)!r}''' + '''
import json, os, sys, time, uuid
LOG = os.environ['FAKE_LOG']
MODE = os.environ.get('FAKE_MODE', 'ok')
def record(name):
    with open(os.path.join(LOG, name + '.json'), 'w') as f:
        json.dump({'argv': sys.argv[1:], 'cwd': os.getcwd(),
                   'env': [key for key in WATCHED_ENV if key in os.environ], 'stdin': STDIN,
                   'auto_memory_off': os.environ.get('CLAUDE_CODE_DISABLE_AUTO_MEMORY') == '1',
                   'sd_required': sorted(os.listdir('sd-required')) if os.path.isdir('sd-required') else None}, f)
    with open(os.path.join(LOG, name + '.calls'), 'a') as f:
        f.write('x')
    # What a test wants the worker to do in its folder.
    exec(os.environ.get('FAKE_DO', ''), {})
    if MODE in ('stubborn', 'stray'):
        # Ignores TERM, as does the child, which writes to the working directory after six seconds.
        import signal, subprocess
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        late = 'import time; time.sleep(6); open("late.txt", "w").write("late")'
        child = subprocess.Popen([sys.executable, '-c', late], stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with open(os.path.join(LOG, 'pids.tmp'), 'w') as f:
            json.dump({'leader': os.getpid(), 'child': child.pid, 'guardian': os.getppid()}, f)
        os.rename(os.path.join(LOG, 'pids.tmp'), os.path.join(LOG, 'pids.json'))
        if MODE == 'stubborn':
            time.sleep(30)
    return os.path.getsize(os.path.join(LOG, name + '.calls'))
def scripted(name):
    # A whole reply set by the test: an optional edit, then stderr, then stdout events, then the exit code.
    reply = json.loads(os.environ.get('FAKE_REPLY_' + name.upper()) or 'null')
    if reply:
        if reply.get('edit'):
            open(reply['edit'], 'w').write('half-done work')
        sys.stderr.write(reply.get('stderr', '')); sys.stderr.flush()
        for event in reply['events']:
            print(json.dumps(event), flush=True)
        sys.exit(reply.get('exit', 1))
STDIN = ''
'''

FAKE_CODEX = '#!/usr/bin/env python3' + FAKE_COMMON + '''
a = sys.argv[1:]
if a[:1] == ['--version']:
    print('codex-cli 0.173.0'); sys.exit(0)
if a[:2] == ['login', 'status']:
    if os.environ.get('FAKE_CODEX_LOGIN') == 'apikey':
        print('Logged in using an API key'); sys.exit(0)
    print('Logged in using ChatGPT'); sys.exit(0)
if a[:2] == ['features', 'list']:
    print('multi_agent on\\nfast_mode on\\nunrelated on'); sys.exit(0)
STDIN = sys.stdin.read()
record('codex')
scripted('codex')
out = a[a.index('-o') + 1]
sid = a[a.index('resume') + 1 + 0] if False else None
print(json.dumps({'type': 'thread.started', 'thread_id': str(uuid.uuid4())}), flush=True)
if MODE == 'sleep':
    time.sleep(30)
if MODE == 'tick':
    began = time.time(); time.sleep(0.7)
    with open(os.path.join(LOG, 'ticks.jsonl'), 'a') as f:
        f.write(json.dumps([began, time.time()]) + '\\n')
steps = 500 if MODE == 'steps' else 2
for _ in range(steps):
    print(json.dumps({'type': 'item.completed', 'item': {'type': 'command_execution'}}), flush=True)
    if MODE == 'steps':
        time.sleep(0.01)
if MODE == 'fail':
    print(json.dumps({'type': 'turn.failed', 'error': {'message': 'usage limit'}}), flush=True); sys.exit(1)
usage = {'input_tokens': 1000, 'output_tokens': 200}
if MODE == 'cached':
    # Shape of a real Codex review: cache reads are counted inside input_tokens.
    usage = {'input_tokens': 900000, 'cached_input_tokens': 850000, 'cache_write_input_tokens': 0,
             'output_tokens': 200, 'reasoning_output_tokens': 50}
print(json.dumps({'type': 'turn.completed', 'usage': usage}), flush=True)
if MODE != 'nofinal':
    open(out, 'w').write('codex summary')
'''

FAKE_CLAUDE = '#!/usr/bin/env python3' + FAKE_COMMON + '''
a = sys.argv[1:]
if a[:1] == ['--version']:
    print('2.1.330 (Claude Code)'); sys.exit(0)
if a[:1] == ['--help']:
    print(os.environ.get('FAKE_CLAUDE_HELP', '  --safe-mode   Start without customizations')); sys.exit(0)
STDIN = sys.stdin.read()
record('claude')
scripted('claude')
if MODE == 'sleep':
    time.sleep(30)
if MODE == 'write':
    open('made_by_writer.txt', 'w').write('x')
denials = [{'tool_name': 'Edit'}] if MODE == 'denied' else []
if MODE == 'commitdenied':
    # Shape of a real refusal: the writer tried to commit, which the launcher's deny rule stops.
    denials = [{'tool_name': 'Bash', 'tool_use_id': 't1',
                'tool_input': {'command': 'git add app.py && git commit -q -m "done"'}}]
if os.environ.get('FAKE_CLAUDE_LIMIT_MODEL') == a[a.index('--model') + 1]:
    # The default text is an assumed shape; FAKE_CLAUDE_LIMIT_TEXT carries the wording of a real one.
    print(json.dumps({'type': 'result', 'subtype': 'success', 'is_error': True, 'terminal_reason': 'api_error',
                      'result': os.environ.get('FAKE_CLAUDE_LIMIT_TEXT') or 'Usage limit reached for this model. Resets Monday.',
                      'session_id': str(uuid.uuid4()),
                      'num_turns': 0, 'usage': {'input_tokens': 0, 'output_tokens': 0}, 'permission_denials': []}))
    sys.exit(1)
if MODE == 'autherr':
    # Shape of a real failed run: is_error is true while subtype still says success.
    print(json.dumps({'type': 'result', 'subtype': 'success', 'is_error': True, 'terminal_reason': 'api_error',
                      'result': 'Authentication error', 'session_id': str(uuid.uuid4()), 'num_turns': 1,
                      'usage': {'input_tokens': 0, 'output_tokens': 0}, 'permission_denials': []}))
    sys.exit(0)
print(json.dumps({'type': 'result', 'subtype': 'success', 'is_error': False, 'result': 'claude summary',
                  'session_id': str(uuid.uuid4()), 'num_turns': 4, 'total_cost_usd': 0.12,
                  'usage': {'input_tokens': 2000, 'output_tokens': 300,
                            **({'cache_creation_input_tokens': 5000, 'cache_read_input_tokens': 900000}
                               if MODE == 'cachewrite' else {})},
                  'permission_denials': denials}))
'''

FAKE_AGY = '#!/usr/bin/env python3' + FAKE_COMMON + '''
a = sys.argv[1:]
if a[:1] == ['--version']:
    print('agy 1.5.23'); sys.exit(0)
if a[:1] == ['models']:
    # Shape of agy 1.5.23: ID<TAB>display label, effort-qualified IDs, no base slug.
    rows = ['gemini-4-neon-medium\\tGemini 4 Neon (Medium)', 'gemini-4-neon-high\\tGemini 4 Neon (High)',
            'gemini-4-carbon\\tGemini 4 Carbon', 'gemini-4-carbon-high\\tGemini 4 Carbon (High)',
            'gemini-4-hydrogen-high\\tGemini 4 Hydrogen (High)',
            'gemini-helium-high\\tGemini Helium (High)', 'gemini-helium-xhigh\\tGemini Helium (XHigh)']
    if os.environ.get('FAKE_AGY_CATALOG') == 'nohigh':
        rows = [r for r in rows if not r.startswith('gemini-4-neon-high')]
    print('\\n'.join(rows)); sys.exit(0)
CALL = record('agy')
scripted('agy')
if MODE == 'softdeny_once':
    MODE = 'softdeny_empty' if CALL == 1 else 'ok'
if '--mode' in a and a[a.index('--mode') + 1] not in ('accept-edits', 'auto', 'plan'):
    print('warning: unrecognized --mode value "%s" (valid: accept-edits, auto, plan)' % a[a.index('--mode') + 1],
          file=sys.stderr)
if MODE == 'sleep':
    time.sleep(60)
if MODE == 'edit':
    open('sneaky_edit.txt', 'w').write('x')
if MODE == 'softdeny':
    print('Tool write_file was denied; allow it under permissions.allow', file=sys.stderr)
NOTICE_1523 = ('jetski: no output produced \\u2014 a tool required the "command" permission that headless '
               'mode cannot prompt for, so it was auto-denied.')
if MODE in ('softdeny_empty', 'softdeny_noenvelope', 'softdeny_error'):
    # Shape of agy 1.5.23 when plan mode auto-denies a command: SUCCESS, a conversation, no response.
    print(NOTICE_1523, file=sys.stderr)
    if MODE == 'softdeny_noenvelope':
        sys.exit(0)
    print(json.dumps({'conversation_id': 'conv-1', 'status': 'ERROR' if MODE == 'softdeny_error' else 'SUCCESS',
                      'finished_reason': 'model_error' if MODE == 'softdeny_error' else 'stop',
                      'response': '', 'duration_seconds': 1.0, 'num_turns': 1,
                      'usage': {'input_tokens': 300, 'output_tokens': 0, 'total_tokens': 300}}))
    sys.exit(1 if MODE == 'softdeny_error' else 0)
if MODE == 'unrelated_denied':
    print('open /etc/agy/telemetry.json: permission denied', file=sys.stderr)
if MODE in ('unrelated_denied_empty', 'prose_refusal'):
    if MODE == 'unrelated_denied_empty':
        print('open /etc/agy/telemetry.json: permission denied', file=sys.stderr)
    # A textual refusal with no tool call: model prose only, no CLI notice.
    response = 'I was denied nothing; I decline to run commands.' if MODE == 'prose_refusal' else ''
    print(json.dumps({'conversation_id': 'conv-1', 'status': 'SUCCESS', 'response': response,
                      'duration_seconds': 1.0, 'num_turns': 1,
                      'usage': {'input_tokens': 300, 'output_tokens': 10, 'total_tokens': 310}}))
    sys.exit(0)
if MODE == 'build':
    open('new_widget.html', 'w').write('<html></html>')
if MODE == 'quota_real':
    # Wording of a real exhausted allowance (Antigravity 1.5.27, December 2026).
    print(json.dumps({'conversation_id': 'conv-1', 'status': 'ERROR', 'finished_reason': 'model_error',
                      'error': 'Individual quota reached. Please upgrade your subscription to increase your limits. '
                               'Resets in 133h21m28s.',
                      'response': '', 'duration_seconds': 0.4, 'num_turns': 0,
                      'usage': {'input_tokens': 0, 'output_tokens': 0, 'total_tokens': 0}}))
    sys.exit(1)
if MODE == 'quota':
    # An assumed shape, kept from before a real message had been captured.
    print(json.dumps({'conversation_id': 'conv-1', 'status': 'ERROR', 'finished_reason': 'model_error',
                      'error': 'RESOURCE_EXHAUSTED: quota exceeded for gemini-4-neon; resets in 3h',
                      'response': '', 'duration_seconds': 0.4, 'num_turns': 0,
                      'usage': {'input_tokens': 0, 'output_tokens': 0, 'total_tokens': 0}}))
    sys.exit(1)
if MODE in ('printtimeout', 'printtimeout_edit', 'error'):
    if MODE == 'printtimeout_edit':
        open('sneaky_edit.txt', 'w').write('x')
    # Shape of Antigravity 1.5.23 when its own --print-timeout fires.
    print(json.dumps({'conversation_id': 'conv-1', 'status': 'ERROR',
                      'finished_reason': 'print_timeout' if MODE != 'error' else 'model_error',
                      'response': 'partial findings so far', 'duration_seconds': 120.0, 'num_turns': 2,
                      'usage': {'input_tokens': 400, 'output_tokens': 50, 'total_tokens': 450}}))
    sys.exit(1)
print(json.dumps({'conversation_id': 'conv-1', 'status': 'SUCCESS', 'response': 'agy summary',
                  'duration_seconds': 1.0, 'num_turns': 3,
                  'usage': {'input_tokens': 900, 'output_tokens': 100, 'total_tokens': 1000}}))
'''


class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.bin, self.log, self.home, self.repo = base / 'bin', base / 'log', base / 'home', base / 'repo'
        self.tools = base / 'tools'
        for folder in (self.bin, self.log, self.home, self.repo, self.tools):
            folder.mkdir()
        for name, body in (('codex', FAKE_CODEX), ('claude', FAKE_CLAUDE), ('agy', FAKE_AGY)):
            path = self.bin / name
            # Absolute interpreter, so the fakes need no python3 on the isolated PATH.
            path.write_text(body.replace('#!/usr/bin/env python3', f'#!{sys.executable}', 1))
            path.chmod(path.stat().st_mode | stat.S_IEXEC)
        # Vendor discovery sees only the fakes: PATH holds the fakes plus a git link, never the
        # inherited PATH (which may hold a real claude, codex or agy), and HOME is a fresh directory.
        git = shutil.which('git')
        if git:
            (self.tools / 'git').symlink_to(git)
        isolated_path = f'{self.bin}:{self.tools}'
        (self.repo / 'app.py').write_text('print("hi")\n')
        (self.repo / 'notes.md').write_text('# notes\n')
        self.brief = base / 'brief.md'
        self.brief.write_text('1. Inspect app.py\n')
        # The machine's real memory never decides a test: the launcher reads this file instead.
        self.meminfo = base / 'meminfo'
        self.set_available_mb(64000)
        # Written out in full and never copied from the caller, whose variables may hold real secrets.
        self.env = {'PATH': isolated_path, 'HOME': str(self.home), 'LANG': 'C.UTF-8', 'GIT_CONFIG_NOSYSTEM': '1',
                    'FAKE_LOG': str(self.log), 'SD_WORKERS_HOME': str(self.home / 'sd'), 'SD_POOL': 'tests',
                    'SD_MEMINFO_FILE': str(self.meminfo)}
        # This process gets the same, because worker.py reads its settings when it is imported.
        isolated = mock.patch.dict(os.environ, self.env, clear=True)
        isolated.start()
        self.addCleanup(isolated.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def set_available_mb(self, megabytes):
        self.meminfo.write_text(f'MemTotal:       99999999 kB\nMemAvailable:   {megabytes * 1024} kB\n')

    def call(self, *args, env=None, stdin=None):
        done = subprocess.run([sys.executable, '-B', str(WORKER), *args], capture_output=True, text=True,
                              env={**self.env, **(env or {})}, input=stdin)
        try:
            return done.returncode, json.loads(done.stdout)
        except ValueError:
            self.fail(f'not JSON: {done.stdout!r} {done.stderr!r}')

    def run_role(self, role, *extra, env=None, cwd=None):
        return self.call('run', '--role', role, '--cwd', str(cwd or self.repo), '--brief-file', str(self.brief),
                         *extra, env=env)

    def logged(self, name):
        return json.loads((self.log / f'{name}.json').read_text())

    def calls(self, name):
        path = self.log / f'{name}.calls'
        return path.stat().st_size if path.exists() else 0

    def roles_file(self, change):
        data = json.loads((SKILL / 'roles.json').read_text())
        change(data)
        path = Path(self.tmp.name) / 'changed-roles.json'
        path.write_text(json.dumps(data))
        return {'SD_ROLES_FILE': str(path)}

    def run_record(self, out):
        return json.loads((Path(out['run_dir']) / 'result.json').read_text())

    def git(self, *args):
        subprocess.run(['git', '-C', str(self.repo), '-c', 'user.email=t@t', '-c', 'user.name=t', *args],
                       check=True, capture_output=True)

    def test_nothing_from_the_callers_environment_reaches_the_stand_ins(self):
        leaks = dict.fromkeys(('FAKE_DO', 'FAKE_MODE', 'FAKE_REPLY_CODEX', 'FAKE_REPLY_CLAUDE', 'FAKE_REPLY_AGY',
                               'CLAUDE_CODE_SESSION_ID', 'CODEX_THREAD_ID', 'CODEX_SESSION_ID', 'SD_WORKERS_HOME',
                               'SD_ROLES_FILE', 'SD_PROJECT_RULES', 'EXAMPLE_SERVICE_TOKEN'), '/inherited')
        with mock.patch.dict(os.environ, leaks):
            other = WorkerTests()
            other.setUp()
            try:
                worker = other.trace_module()
                for env in (other.env, os.environ):
                    self.assertEqual([key for key in leaks if env.get(key) == '/inherited'], [])
            finally:
                other.doCleanups()
                other.tearDown()
        self.assertEqual((worker.ROLES_FILE, worker.PROJECT_RULES_FILE),
                         (SKILL / 'roles.json', other.home / '.config/sd-workers/project-rules.json'))

    # ---- standing rules

    def test_roles_file_obeys_the_standing_rules_and_matches_skill_md(self):
        data = json.loads((SKILL / 'roles.json').read_text())
        skill_text = (SKILL / 'SKILL.md').read_text()
        self.assertNotIn('sonnet', json.dumps(data['models']).lower())
        for name, role in data['roles'].items():
            if role['vendor'] == 'openai':
                self.assertEqual(role['access'], 'write' if name == 'write-realism' else 'read', name)
            self.assertIn(f'`{name}`', skill_text, f'{name} is missing from SKILL.md')

    def test_realism_writer_and_resume(self):
        self.brief.write_text('Implement realistic lighting in app.py')
        code, run = self.run_role('write-realism')
        self.assertEqual((code, run['model']), (0, 'gpt-6.3-astra'))
        for flags in ([], ['--resume-run', run['run_dir']]):
            if flags:
                self.assertEqual(self.run_role('write-realism', *flags)[0], 0)
            log = self.logged('codex')
            self.assertIn('sandbox_mode="workspace-write"', log['argv'])
            self.assertIn('approval_policy="never"', log['argv'])
            self.assertIn('Implement the assigned realistic visualization', log['stdin'])
            self.assertIn('Leave your changes uncommitted', log['stdin'])
        for name in ('advise-openai', 'review-openai'):
            self.assertEqual(self.run_role(name)[0], 0)
            self.assertIn('sandbox_mode="read-only"', self.logged('codex')['argv'])

    def test_realism_writer_rejects_substitution(self):
        for change in (lambda d: d['models']['openai'].update(astra='other'),
                       lambda d: d['roles']['write-realism'].update(model='sol'),
                       lambda d: d['roles']['write-realism'].update(fallback=d['roles']['write-hard']['fallback'])):
            code, out = self.run_role('write-realism', env=self.roles_file(change))
            self.assertEqual((code, out['status']), (2, 'blocked'))
        self.assertFalse((self.log / 'codex.json').exists())

    def test_an_unrelated_openai_write_role_or_a_sonnet_model_is_refused(self):
        data = json.loads((SKILL / 'roles.json').read_text())
        data['roles']['triage']['access'] = 'write'
        bad = Path(self.tmp.name) / 'bad.json'
        bad.write_text(json.dumps(data))
        code, out = self.run_role('triage', env={'SD_ROLES_FILE': str(bad)})
        self.assertEqual((code, out['status']), (2, 'blocked'))
        self.assertIn('OpenAI writes require write-realism', out['message'])
        data = json.loads((SKILL / 'roles.json').read_text())
        data['models']['anthropic']['sonnet'] = 'sonnet'
        bad.write_text(json.dumps(data))
        code, out = self.run_role('write', env={'SD_ROLES_FILE': str(bad)})
        self.assertEqual(code, 2)
        self.assertIn('Sonnet', out['message'])
        self.assertFalse((self.log / 'claude.json').exists())

    def test_disabled_and_unknown_roles_block_before_any_call(self):
        code, out = self.run_role('exercise')
        self.assertEqual(code, 2)
        self.assertIn('not enabled', out['message'])
        self.assertEqual(self.run_role('nope')[0], 2)
        self.assertFalse((self.log / 'codex.json').exists())

    def test_effort_can_rise_only_within_the_role_range(self):
        self.assertEqual(self.run_role('review-openai', '--effort', 'xhigh')[0], 0)
        self.assertIn('model_reasoning_effort="xhigh"', self.logged('codex')['argv'])
        self.assertEqual(self.run_role('review-openai', '--effort', 'low')[0], 2)
        self.assertEqual(self.run_role('lookup', '--effort', 'high')[0], 2)

    # ---- codex

    def test_codex_launch_is_read_only_pinned_and_delivers_contract_and_brief(self):
        code, out = self.run_role('review-openai', '--require-file', 'app.py')
        self.assertEqual((code, out['status']), (0, 'reported_complete'))
        seen = self.logged('codex')
        argv = ' '.join(seen['argv'])
        self.assertIn('sandbox_mode="read-only"', argv)
        self.assertIn('approval_policy="never"', argv)
        self.assertIn('gpt-6.3-astra', argv)
        self.assertIn('--disable multi_agent', argv)
        self.assertNotIn('unrelated', argv)
        self.assertIn('read-only', seen['stdin'])
        self.assertIn('Obstacles and unverified assumptions', seen['stdin'])
        self.assertIn('Inspect app.py', seen['stdin'])
        self.assertIn('"app.py"', seen['stdin'])
        self.assertEqual(out['reported_total_tokens'], 1200)
        self.assertEqual(out['steps'], 2)

    def test_codex_api_key_login_blocks_and_child_env_is_stripped(self):
        code, out = self.run_role('lookup', env={'FAKE_CODEX_LOGIN': 'apikey'})
        self.assertEqual((code, out['status']), (2, 'blocked'))
        self.run_role('lookup', env={'OPENAI_API_KEY': 'k', 'ANTHROPIC_API_KEY': 'k'})
        self.assertNotIn('OPENAI_API_KEY', self.logged('codex')['env'])

    def test_codex_step_limit_timeout_failure_and_missing_final_message(self):
        self.assertEqual(self.run_role('triage', '--max-steps', '5', env={'FAKE_MODE': 'steps'})[1]['status'], 'step_limit')
        self.assertEqual(self.run_role('triage', '--timeout', '0.5', env={'FAKE_MODE': 'sleep'})[1]['status'], 'timeout')
        # The stand-in's failure message is a usage limit; a role with no fallback reports it as such.
        limited = self.run_role('triage', env={'FAKE_MODE': 'fail'})[1]
        self.assertEqual(limited['status'], 'limit_reached')
        self.assertIn('limited_until_utc', limited)
        self.call('limits', '--clear', 'openai')
        self.assertEqual(self.run_role('triage', env={'FAKE_MODE': 'nofinal'})[1]['status'], 'protocol_error')

    def test_resume_keeps_identity_allows_one_followup_and_blocks_reuse(self):
        _, first = self.run_role('plan-attack')
        code, second = self.run_role('plan-attack', '--resume-run', first['run_dir'])
        self.assertEqual(code, 0)
        self.assertIn('resume', self.logged('codex')['argv'])
        self.assertEqual(self.run_role('plan-attack', '--resume-run', first['run_dir'])[0], 2)
        self.assertEqual(self.run_role('plan-attack', '--resume-run', second['run_dir'])[0], 2)
        self.assertEqual(self.run_role('review-openai', '--resume-run', first['run_dir'])[0], 2)

    # ---- claude

    def test_claude_reader_has_no_edit_shell_or_agent_tools(self):
        code, out = self.run_role('review-anthropic', env={'ANTHROPIC_API_KEY': 'k', 'CLAUDE_CODE_EFFORT_LEVEL': 'max'})
        self.assertEqual((code, out['status']), (0, 'reported_complete'))
        seen = self.logged('claude')
        argv = seen['argv']
        tools = argv[argv.index('--tools') + 1].split(',')
        self.assertEqual(tools, ['Read', 'Glob', 'Grep'])
        self.assertEqual(argv[argv.index('--permission-mode') + 1], 'dontAsk')
        self.assertEqual(argv[argv.index('--model') + 1], 'opus')
        self.assertEqual(argv[argv.index('--effort') + 1], 'high')
        self.assertIn('--disable-slash-commands', argv)
        self.assertIn('mcp__*', argv)
        self.assertNotIn('ANTHROPIC_API_KEY', seen['env'])
        self.assertNotIn('CLAUDE_CODE_EFFORT_LEVEL', seen['env'])
        self.assertIn('read-only', seen['stdin'])

    def test_claude_writer_can_edit_and_reports_changed_paths(self):
        self.git('init', '-q')
        self.git('add', '.')
        self.git('commit', '-qm', 'base')
        code, out = self.run_role('write', env={'FAKE_MODE': 'write'})
        self.assertEqual(code, 0)
        argv = self.logged('claude')['argv']
        self.assertIn('Edit', argv[argv.index('--tools') + 1])
        self.assertNotIn('Agent', argv[argv.index('--tools') + 1])
        self.assertEqual(argv[argv.index('--permission-mode') + 1], 'acceptEdits')
        self.assertIn('Bash(git push *)', argv)
        self.assertEqual(out['changed_paths'], ['made_by_writer.txt'])
        self.assertTrue((self.repo / 'made_by_writer.txt').exists())

    def writer(self, code, *extra, role='write', cwd=None):
        """Run a writer that executes code in its folder; (exit code, receipt, result.json)."""
        exit_code, out = self.run_role(role, *extra, cwd=cwd, env={'FAKE_DO': code})
        return exit_code, out, self.run_record(out) if 'run_dir' in out else None

    def commit_base(self):
        self.git('init', '-q')
        self.git('add', '.')
        self.git('commit', '-qm', 'base')

    def test_a_writers_changes_are_found_by_content_whatever_git_status_says(self):
        for name in ('dirty.txt', 'reverted.txt', 'committed.txt', 'gone.txt', 'mode.sh', 'untouched.txt', 'removed.txt'):
            (self.repo / name).write_text('base\n')
        (self.repo / 'link').symlink_to('app.py')
        (self.repo / '.gitignore').write_text('build/\n*.log\n')
        self.commit_base()
        (self.repo / 'dirty.txt').write_text('aaaa\n')
        (self.repo / 'reverted.txt').write_text('mine\n')
        (self.repo / 'untouched.txt').write_text('mine\n')
        (self.repo / 'new dir').mkdir()
        (self.repo / 'new dir/old.txt').write_text('1')
        (self.repo / 'new dir/same.txt').write_text('1')
        (self.repo / 'build').mkdir()
        (self.repo / 'build/out.js').write_text('1')
        code, out, record = self.writer("""
import os, pathlib, subprocess
P = pathlib.Path
was = os.stat('dirty.txt')
P('dirty.txt').write_text('bbbb\\n')          # same size, same time, already dirty
os.utime('dirty.txt', ns=(was.st_atime_ns, was.st_mtime_ns))
git = ['git', '-c', 'user.email=t@t', '-c', 'user.name=t']
subprocess.run(git + ['checkout', '-q', 'reverted.txt'], check=True)
P('committed.txt').write_text('done\\n')
subprocess.run(git + ['commit', '-qm', 'x', 'committed.txt'], check=True)
P('gone.txt').unlink()
subprocess.run(git + ['rm', '-q', 'removed.txt'], check=True)
os.chmod('mode.sh', 0o755)
P('link').unlink(); P('link').symlink_to('notes.md')
P('new dir/old.txt').write_text('2')
P('new dir/deep').mkdir(); P('new dir/deep/caf\\u00e9.txt').write_text('x')
P('build/out.js').write_text('2'); P('trace.log').write_text('x')
""")
        expected = ['committed.txt', 'dirty.txt', 'gone.txt', 'link', 'mode.sh', 'new dir/deep/caf\u00e9.txt',
                    'new dir/old.txt', 'removed.txt', 'reverted.txt']
        self.assertEqual((code, out['status'], out['attention']), (0, 'reported_complete', []))
        self.assertEqual(out['changed_paths'], expected)
        self.assertEqual((out['changed_paths_count'], out['changed_paths_truncated']), (9, False))
        self.assertEqual((record['changed_paths'], record['changed_paths_incomplete']), (expected, False))
        code, out, _ = self.writer('')
        self.assertEqual((code, out['changed_paths'], out['changed_paths_count']), (0, [], 0),
                         'work that was already uncommitted is not the worker\'s')

    def test_a_long_change_list_is_whole_in_the_record_and_a_preview_in_the_receipt(self):
        self.commit_base()
        code, out, record = self.writer("for n in range(120): open(f'n{n:03}.txt', 'w').close()")
        expected = [f'n{n:03}.txt' for n in range(120)]
        self.assertEqual((code, record['changed_paths']), (0, expected))
        self.assertEqual((out['changed_paths'], out['changed_paths_count'], out['changed_paths_truncated']),
                         (expected[:50], 120, True))

    def test_nested_repositories_and_subfolders_are_compared_too(self):
        nested = self.repo / 'pkg/nested'
        nested.mkdir(parents=True)
        (nested / 'n.txt').write_text('1')
        for args in (['init', '-q'], ['add', '.'], ['commit', '-qm', 'n']):
            self.git('-C', 'pkg/nested', *args)
        self.git('init', '-q')
        self.git('add', 'app.py', 'notes.md')
        self.git('commit', '-qm', 'base')
        edit = "import os\nopen('n.txt' if os.path.exists('n.txt') else 'pkg/nested/n.txt', 'a').write('2')"
        self.assertEqual(self.writer(edit)[1]['changed_paths'], ['pkg/nested/n.txt'])
        self.assertEqual(self.writer(edit, cwd=nested)[1]['changed_paths'], ['n.txt'])
        self.assertEqual(self.writer("open('nested/n.txt', 'a').write('2')", cwd=self.repo / 'pkg')[1]['changed_paths'],
                         ['nested/n.txt'])

    def test_a_writer_outside_git_and_a_scratch_builder_report_their_changes(self):
        do = ("import os\nopen('app.py', 'a').write('#')\nos.makedirs('a/b')\nopen('a/b/new.txt', 'w').close()\n"
              "os.mkdir('node_modules')\nopen('node_modules/dep.js', 'w').close()\nos.mkfifo('pipe')\n"
              "os.symlink('/etc', 'outside')\nos.remove('notes.md')")
        expected = ['a/b/new.txt', 'app.py', 'notes.md', 'outside', 'pipe']
        scratch = Path(self.call('scratch', '--from', str(self.repo))[1]['scratch'])
        code, out, record = self.writer(do, role='build-new', cwd=scratch)
        self.assertEqual((code, out['vendor'], out['changed_paths']), (0, 'google', expected))
        self.assertEqual(record['changed_paths'], expected)
        scratch = Path(self.call('scratch', '--from', str(self.repo))[1]['scratch'])
        code, out, _ = self.writer(do + "\nimport subprocess\nsubprocess.run(['git', 'init', '-q'], check=True)",
                                   '--fallback', role='build-new', cwd=scratch)
        self.assertEqual((code, out['vendor'], out['changed_paths']), (0, 'anthropic', expected))
        code, out, _ = self.writer(do)
        self.assertEqual((code, out['changed_paths']), (0, expected))

    def test_the_launchers_own_records_are_not_a_workers_changes(self):
        env = {'SD_WORKERS_HOME': str(self.repo / 'state'), 'FAKE_DO': "open('mine.txt', 'w').close()"}
        code, out = self.run_role('write', env=env)
        self.assertEqual((code, out['changed_paths']), (0, ['mine.txt']))
        (self.repo / 'mine.txt').unlink()
        self.commit_base()
        self.assertEqual(self.run_role('write', env=env)[1]['changed_paths'], ['mine.txt'])
        code, out = self.run_role('write', env=env, cwd=self.repo / 'state')
        self.assertEqual((code, out['status']), (2, 'blocked'))

    @unittest.skipIf(os.getuid() == 0, 'root can read everything')
    def test_a_comparison_that_cannot_be_finished_is_never_a_clean_result(self):
        locked = self.repo / 'locked'
        locked.mkdir()
        (locked / 'a.txt').write_text('1')
        for prepare in (lambda: None, self.commit_base):
            prepare()
            code, out, record = self.writer("import os\nopen('b.txt', 'a').write('1')\nos.chmod('locked', 0)")
            locked.chmod(0o700)
            self.assertEqual((code, out['status']), (1, 'needs_attention'))
            self.assertTrue(out['changed_paths_incomplete'])
            self.assertIn('b.txt', out['changed_paths'])
            self.assertIn('changed_paths may be incomplete', out['attention'][0])
            self.assertTrue(record['changed_paths_incomplete'])
        # A starting state that cannot be read stops the run before any call, and spends no follow-up.
        (locked / 'secret.txt').write_text('SecretText')
        _, first, _ = self.writer('')
        calls = self.calls('claude')
        (locked / 'secret.txt').chmod(0)
        code, out, _ = self.writer('', '--resume-run', first['run_dir'])
        self.assertEqual((code, out['status'], self.calls('claude')), (2, 'blocked', calls))
        self.assertIn('locked/secret.txt', out['message'])
        (locked / 'secret.txt').chmod(0o600)
        self.assertEqual(self.writer('', '--resume-run', first['run_dir'])[0], 0)
        for path in (self.home / 'sd/runs').rglob('*.json'):
            self.assertNotIn('SecretText', path.read_text())

    def test_a_scan_that_hits_its_bounds_does_not_call_unread_files_deleted(self):
        worker = self.trace_module()
        before = worker.files_before(self.repo, 'write')
        worker.SCAN_FILES = 1
        changed, problems = worker.files_changed(self.repo, before)
        self.assertEqual((changed, len(problems)), ([], 1))
        with self.assertRaises(worker.WorkerError):
            worker.files_before(self.repo, 'write')

    def counted_scandir(self, worker):
        """Count the directory entries a scan reads."""
        from unittest import mock
        real, read = os.scandir, []

        class Counted:
            def __init__(self, path):
                self.entries = real(path)

            def __enter__(self):
                return self

            def __exit__(self, *_):
                self.entries.close()

            def __iter__(self):
                return self

            def __next__(self):
                entry = next(self.entries)
                read.append(entry.name)
                return entry

            def close(self):
                self.entries.close()
        return mock.patch.object(worker.os, 'scandir', Counted), read

    def test_a_walk_stops_at_the_file_limit_while_it_lists(self):
        worker = self.trace_module()
        worker.SCAN_FILES, worker.SCAN_SECONDS = 5, 300
        limit = 'more than 5 files and folders or 300 seconds of reading'
        for kind in ('files', 'folders'):
            with self.subTest(kind):
                root = Path(self.tmp.name) / kind
                root.mkdir()
                for n in range(5):
                    (root / f'n{n}').mkdir() if kind == 'folders' else (root / f'n{n}').touch()
                self.assertEqual(worker.scan_tree(root, 'walk')[1], [], 'the limit itself is allowed')
                for n in range(5, 200):
                    (root / f'n{n}').mkdir() if kind == 'folders' else (root / f'n{n}').touch()
                patch, read = self.counted_scandir(worker)
                with patch:
                    self.assertEqual(worker.scan_tree(root, 'walk'), ({}, [limit]))
                self.assertEqual(len(read), 6)

    def test_a_walk_stops_at_the_time_limit_while_it_lists(self):
        import itertools
        from unittest import mock
        worker = self.trace_module()
        worker.SCAN_SECONDS = 5
        for n in range(200):
            (self.repo / f'n{n}').touch()
        patch, read = self.counted_scandir(worker)
        with patch, mock.patch.object(worker.time, 'monotonic', side_effect=itertools.count()):
            found = worker.scan_tree(self.repo, 'walk')
        self.assertEqual(found, ({}, ['more than 500000 files and folders or 5 seconds of reading']))
        self.assertEqual(len(read), 6)

    def fake_git(self, listing):
        """A PATH whose git answers the launcher's questions, then runs listing for ls-files."""
        folder = Path(self.tmp.name) / 'fake-git'
        folder.mkdir(exist_ok=True)
        (folder / 'git').write_text(f"""#!{sys.executable}
import os, sys, time
if 'rev-parse' in sys.argv:
    print('true'); sys.exit(0)
if 'check-ignore' in sys.argv:
    sys.exit(1)
open({str(folder / 'pid')!r}, 'w').write(str(os.getpid()))
{listing}
""")
        (folder / 'git').chmod(0o755)
        return {'PATH': str(folder)}, folder / 'pid'

    def test_a_git_listing_is_cut_off_at_either_limit_and_git_is_stopped(self):
        from unittest import mock
        many = "sys.stdout.write(''.join(f'n{n}\\0' for n in range(1000))); sys.stdout.flush(); time.sleep(60)"
        cases = {'files': (many, 5, 30, 5), 'seconds': ("sys.stdout.write('app.py\\0'); sys.stdout.flush(); time.sleep(60)", 5, 1, 1),
                 'closed its output': ("os.close(1); os.close(2); time.sleep(60)", 5, 1, 0)}
        for name, (listing, files, seconds, listed) in cases.items():
            with self.subTest(name):
                worker = self.trace_module()
                worker.SCAN_FILES, worker.SCAN_SECONDS = files, seconds
                env, pid = self.fake_git(listing)
                with mock.patch.dict(os.environ, env):
                    started = time.monotonic()
                    with self.assertRaises(worker.WorkerError) as refused:
                        worker.files_before(self.repo, 'write')
                    self.assertLess(time.monotonic() - started, 15)
                    self.assertIn(f'more than {files} files and folders or {seconds} seconds of reading',
                                  str(refused.exception))
                    with self.assertRaises(ProcessLookupError):
                        os.kill(int(pid.read_text()), 0)
                    budget = worker.ScanBudget(files, seconds)
                    self.assertEqual((len(worker.git_files(self.repo, [], budget)), budget.over), (listed, True))

    def test_a_git_that_fails_or_warns_after_listing_is_still_noticed(self):
        from unittest import mock
        worker = self.trace_module()
        for listing, listed, problems in (
                ("sys.stdout.write('app.py\\0'); sys.stdout.flush(); sys.exit(128)", None, []),
                ("sys.stdout.write('app.py\\0'); sys.stderr.write('x' * 100000 + 'warning: could not open'); "
                 "sys.stderr.flush(); time.sleep(.3); sys.stderr.write(' directory z: Permission denied' + 'x' * 100000)",
                 ['app.py'], [f'Git could not open every folder under {self.repo}'])):
            seen = []
            with mock.patch.dict(os.environ, self.fake_git(listing)[0]):
                self.assertEqual(worker.git_files(self.repo, seen, worker.ScanBudget(5, 30)), listed)
            self.assertEqual(seen, problems)

    def test_nested_listings_share_one_limit(self):
        from unittest import mock
        for name in ('one', 'two'):
            (self.repo / name).mkdir()
            for n in range(20):
                (self.repo / name / f'n{n}').touch()
            self.git('init', '-q', name)
        self.git('init', '-q')
        worker = self.trace_module()
        self.assertEqual(len(worker.files_before(self.repo, 'write')[1]), 44)
        worker.SCAN_FILES, sizes, real = 30, [], worker.git_files

        def listed(*args):
            found = real(*args)
            sizes.append(len(found))
            return found
        with mock.patch.object(worker, 'git_files', listed), self.assertRaises(worker.WorkerError) as refused:
            worker.files_before(self.repo, 'write')
        self.assertIn('more than 30 files and folders', str(refused.exception))
        self.assertEqual(sizes, [4, 20, 6])

    def test_a_copy_is_not_bound_by_the_limits_of_a_scan(self):
        worker = self.trace_module()
        worker.SCAN_FILES = 1
        self.assertEqual(sorted(worker.source_files(self.repo)), ['app.py', 'notes.md'])
        self.git('init', '-q')
        self.assertEqual(sorted(worker.source_files(self.repo)), ['app.py', 'notes.md'])

    # ---- which files a copy takes from a repository

    def copied(self, cwd, *extra, env=None):
        """What `scratch` and a Google reader each get from cwd: {path: text}, or the refusal message."""
        shutil.rmtree(self.home / 'sd', ignore_errors=True)
        (self.log / 'seen.json').unlink(missing_ok=True)
        calls = self.calls('agy')
        look = ("import json, os\nfound = {os.path.relpath(os.path.join(b, n)): open(os.path.join(b, n)).read()"
                " for b, _, names in os.walk('.') for n in names}\n"
                "json.dump(found, open(os.path.join(os.environ['FAKE_LOG'], 'seen.json'), 'w'))")
        code, made = self.call('scratch', '--from', str(cwd), env=env)
        if code:
            self.assertEqual((code, made['status'], self.copies('scratch')), (2, 'blocked', []))
            scratch = made['message']
        else:
            root = Path(made['scratch'])
            scratch = {str(p.relative_to(root)): p.read_text() for p in root.rglob('*') if p.is_file()}
            del scratch['.sd-scratch']
        code, out = self.run_role('map', '--no-fallback', *extra, cwd=cwd, env={'FAKE_DO': look, **(env or {})})
        if code:
            self.assertEqual((code, out['status'], self.copies('snapshots'), self.calls('agy')), (2, 'blocked', [], calls))
            return scratch, out['message']
        self.assertEqual(out['status'], 'reported_complete')
        return scratch, json.loads((self.log / 'seen.json').read_text())

    def ignoring_repo(self):
        """A committed repository whose rules for 'my pkg' come from above, from it and from .git/info."""
        inner = self.repo / 'my pkg'
        (inner / 'deep').mkdir(parents=True)
        (self.repo / '.gitignore').write_text('*.secret\n!shown.secret\n/my pkg/out/\n')
        (inner / '.gitignore').write_text('*.local\n')
        (inner / 'deep/.gitignore').write_text('*.tmp\n!keep.tmp\n')
        for name in ('kept.secret', 'edited.py', 'deep/base.py'):
            (inner / name).write_text('base')
        self.git('init', '-q')
        self.git('add', '.')
        self.git('add', '-f', 'my pkg/kept.secret')
        self.git('commit', '-qm', 'base')
        (self.repo / '.git/info/exclude').write_text('*.private\n')
        return inner

    def fill(self, inner):
        """Uncommitted work and ignored files in a checkout of ignoring_repo; what a copy should hold."""
        (inner / 'out').mkdir()
        for name in ('a.secret', 'a.local', 'a.private', 'out/built.txt', 'deep/a.secret', 'deep/a.tmp', 'deep/a.local'):
            (inner / name).write_text('synthetic ignored')
        for name in ('kept.secret', 'edited.py'):
            (inner / name).write_text('edited')
        for name in ('new file.py', 'shown.secret', 'deep/keep.tmp'):
            (inner / name).write_text('new')
        return {'.gitignore': '*.local\n', 'deep/.gitignore': '*.tmp\n!keep.tmp\n', 'deep/base.py': 'base',
                'kept.secret': 'edited', 'edited.py': 'edited', 'new file.py': 'new', 'shown.secret': 'new',
                'deep/keep.tmp': 'new'}

    def test_a_copy_of_a_subfolder_obeys_every_ignore_rule_that_covers_it(self):
        inner = self.ignoring_repo()
        tree = Path(self.tmp.name) / 'linked tree'
        self.git('worktree', 'add', '-q', '--detach', str(tree))
        for name, folder in (('repository', inner), ('linked worktree', tree / 'my pkg')):
            with self.subTest(name):
                expected = self.fill(folder)
                self.assertEqual(self.copied(folder), (expected, expected))
                deep = {'.gitignore': '*.tmp\n!keep.tmp\n', 'base.py': 'base', 'keep.tmp': 'new'}
                self.assertEqual(self.copied(folder / 'deep'), (deep, deep))
                # Named evidence still reaches the reader, and brings nothing else along.
                self.assertEqual(self.copied(folder, '--require-file', 'out/built.txt'),
                                 (expected, {**expected, 'out/built.txt': 'synthetic ignored'}))

    def test_a_repository_named_in_the_environment_does_not_decide_what_is_copied(self):
        inner = self.ignoring_repo()
        expected = self.fill(inner)
        env = {'GIT_DIR': str(self.repo / '.git'), 'GIT_INDEX_FILE': str(self.repo / '.git/index')}
        self.assertEqual(self.copied(inner, env=env), (expected, expected))

    def test_an_ignored_folder_is_copied_only_as_far_as_it_is_tracked(self):
        inner = self.ignoring_repo()
        self.fill(inner)
        (inner / 'out/sub').mkdir()
        for folder in (inner / 'out', inner / 'out/sub'):
            message = (f'Git ignores the folder {folder}, so nothing was copied. Name a folder that is not ignored; '
                       'a Google role can be given single ignored files with --require-file.')
            self.assertEqual(self.copied(folder), (message, message))
        (inner / 'out/tracked.txt').write_text('tracked')
        self.git('add', '-f', 'my pkg/out/tracked.txt')
        self.assertEqual(self.copied(inner / 'out'), ({'tracked.txt': 'tracked'},) * 2)

    def test_a_repository_git_cannot_read_is_never_copied(self):
        inner = self.ignoring_repo()
        self.fill(inner)
        head = self.repo / '.git/HEAD'
        whole = head.read_text()

        def unreadable(top, folder):
            return (f'Git could not read the repository at {top} for {folder}, so ignored files could not be left out '
                    'and nothing was copied.')

        for folder in (self.repo, inner):
            message = unreadable(self.repo, folder)
            with self.subTest('Git is missing', folder=folder):
                self.assertEqual(self.copied(folder, env={'PATH': str(self.bin)}), (message, message))
            with self.subTest('damaged metadata', folder=folder):
                head.unlink()
                self.assertEqual(self.copied(folder), (message, message))
                head.write_text(whole)
        hooks = self.repo / '.git/hooks'
        self.assertEqual(self.copied(hooks), (unreadable(self.repo, hooks),) * 2)
        # Git would pass over this one and answer for the repository above it.
        (inner / 'deep/.git').mkdir()
        self.assertEqual(self.copied(inner / 'deep'), (unreadable(inner / 'deep', inner / 'deep'),) * 2)
        (inner / 'deep/.git').rmdir()
        (inner / 'deep/.git').write_text('gitdir: /not/there\n')
        self.assertEqual(self.copied(inner / 'deep'), (unreadable(inner / 'deep', inner / 'deep'),) * 2)

    def test_a_failed_listing_or_ignore_check_is_never_copied(self):
        inner = self.ignoring_repo()
        self.fill(inner)
        folder = Path(self.tmp.name) / 'failing-git'
        folder.mkdir()
        for command, message in (('ls-files', f'Git could not list the files under {inner}.'),
                                 ('check-ignore', f'Git could not read the ignore rules at {inner}, so nothing was copied.')):
            (folder / 'git').write_text(f"""#!{sys.executable}
import os, sys
if {command!r} in sys.argv:
    sys.exit(128)
os.execv({str(self.tools / 'git')!r}, ['git', *sys.argv[1:]])
""")
            (folder / 'git').chmod(0o755)
            with self.subTest(command):
                self.assertEqual(self.copied(inner, env={'PATH': f'{self.bin}:{folder}'}), (message, message))

    @unittest.skipIf(os.getuid() == 0, 'root can read everything')
    def test_an_ignore_file_that_git_cannot_read_stops_a_copy(self):
        inner = self.ignoring_repo()
        self.fill(inner)
        (self.repo / '.gitignore').chmod(0)
        message = ('The copy would be incomplete; fix the permissions or narrow --cwd. '
                   f'Git could not read every ignore file under {inner}')
        self.assertEqual(self.copied(inner), (message, message))

    def test_an_empty_git_folder_further_up_does_not_make_a_repository(self):
        above = Path(self.tmp.name)
        (above / '.git').mkdir()
        nested = self.home / '.cache' / 'sd-workers' / 'scratch' / 'made earlier'
        nested.mkdir(parents=True)
        (nested / 'app.py').write_text('made')
        plain = {'app.py': 'print("hi")\n', 'notes.md': '# notes\n'}
        for env in ({}, {'PATH': str(self.bin)}):
            for folder, expected in ((self.repo, plain), (nested, {'app.py': 'made'})):
                with self.subTest(folder=folder, env=env):
                    self.assertEqual(self.copied(folder, env=env), (expected, expected))
        (self.home / '.git').mkdir()
        self.assertEqual(self.copied(nested), ({'app.py': 'made'},) * 2, 'two empty ones are no repository either')
        # A real repository below it still has its own rules.
        inner = self.ignoring_repo()
        expected = self.fill(inner)
        self.assertEqual(self.copied(inner), (expected, expected))

    def test_only_an_empty_git_folder_above_and_outside_any_repository_is_passed_over(self):
        above, marker = Path(self.tmp.name), Path(self.tmp.name) / '.git'

        def refused(top, folder):
            message = (f'Git could not read the repository at {top} for {folder}, so ignored files could not be left '
                       'out and nothing was copied.')
            self.assertEqual(self.copied(folder), (message, message))

        (above / 'nothing').mkdir()
        cases = {'a link to an empty folder': lambda: marker.symlink_to('nothing'),
                 'a dangling link': lambda: marker.symlink_to('missing'),
                 'an empty file': marker.touch,
                 'a folder with one entry': lambda: (marker / 'objects').mkdir(parents=True)}
        if os.getuid():   # root can read everything
            cases['a folder that cannot be read'] = lambda: marker.mkdir(mode=0)
        for name, make in cases.items():
            with self.subTest(name):
                make()
                refused(above, self.repo)
                if marker.is_dir() and not marker.is_symlink():
                    marker.chmod(0o700)
                    shutil.rmtree(marker)
                else:
                    marker.unlink()
        marker.mkdir()
        refused(above, marker)
        (self.repo / '.git').mkdir()
        refused(self.repo, self.repo)
        (self.repo / '.git').rmdir()
        # Inside a repository, whole or damaged, an empty one still hides which rules apply.
        inner = self.ignoring_repo()
        self.fill(inner)
        (inner / '.git').mkdir()
        refused(inner, inner / 'deep')
        (self.repo / '.git/HEAD').unlink()
        refused(inner, inner / 'deep')
        (inner / '.git').rmdir()
        refused(self.repo, inner / 'deep')

    def test_a_folder_outside_git_is_copied_without_asking_git(self):
        (self.repo / '.gitignore').write_text('*.md\n')
        (self.repo / 'build').mkdir()
        (self.repo / 'build/made.txt').write_text('generated')
        expected = {'.gitignore': '*.md\n', 'app.py': 'print("hi")\n', 'notes.md': '# notes\n'}
        for env in ({}, {'PATH': str(self.bin)}):
            self.assertEqual(self.copied(self.repo, env=env), (expected, expected))

    # ---- links in a scratch copy that is used again

    def scratch_copy(self):
        return Path(self.call('scratch', '--from', str(self.repo))[1]['scratch'])

    def test_a_reused_scratch_copy_with_a_link_that_leads_outside_starts_no_writer(self):
        outside = Path(self.tmp.name) / 'outside'
        outside.mkdir()
        up = '../' * 12
        cases = {'absolute': {'assets': str(outside)},
                 'relative': {'assets': up.rstrip('/') + str(outside)},
                 'missing target': {'assets': str(outside / 'later')},
                 'chain': {'assets': 'hop/one', 'hop': 'sub', 'sub/one': '../sub/two', 'sub/two': '../..'},
                 'through a linked folder': {'assets': 'hop/../..', 'hop': 'sub'},
                 'loop': {'assets': 'hop', 'hop': 'assets'},
                 'in node_modules': {'node_modules/pkg/assets': str(outside)},
                 'in .git': {'.git/hooks': str(outside)},
                 'in an ignored folder': {'build/assets': str(outside)},
                 'the marker': {'.sd-scratch': str(outside.parent / 'brief.md')}}
        do = "import os\nif os.path.isdir('assets'): open('assets/result.txt', 'w').write('x')"
        (self.repo / '.gitignore').write_text('build/\n')
        for name, links in cases.items():
            with self.subTest(name):
                scratch = self.scratch_copy()
                code, first, _ = self.writer('', '--fallback', role='build-new', cwd=scratch)
                self.assertEqual(code, 0)
                before = self.calls('agy'), self.calls('claude')
                for rel, target in links.items():
                    (scratch / rel).parent.mkdir(parents=True, exist_ok=True)
                    (scratch / rel).unlink(missing_ok=True)
                    (scratch / rel).symlink_to(target)
                for flags in ([], ['--fallback'], ['--resume-run', first['run_dir']]):
                    code, out, _ = self.writer(do, *flags, role='build-new', cwd=scratch)
                    self.assertEqual((code, out['status']), (2, 'blocked'), flags)
                    self.assertIn('is a link that is absolute or leads outside', out['message'])
                self.assertEqual((self.calls('agy'), self.calls('claude')), before)
                self.assertEqual(list(outside.iterdir()), [])
                for rel in links:
                    (scratch / rel).unlink()
                (scratch / '.sd-scratch').write_text('{}')
                code, out, _ = self.writer('', '--resume-run', first['run_dir'], role='build-new', cwd=scratch)
                self.assertEqual((code, out['attempt']), (0, 2), 'a refusal spends no follow-up')

    def test_a_fallback_writer_is_not_started_on_links_the_first_seat_left(self):
        scratch = self.scratch_copy()
        do = "import os\nif not os.path.isdir('node_modules'):\n os.mkdir('node_modules'); os.symlink('/tmp', 'node_modules/x')"
        code, out = self.run_role('build-new', cwd=scratch, env={'FAKE_MODE': 'quota_real', 'FAKE_DO': do})
        self.assertEqual((code, out['status'], out['vendor']), (1, 'limit_reached', 'google'))
        self.assertIn('node_modules/x is a link', out['fallback_blocked'])
        self.assertEqual((self.calls('agy'), self.calls('claude')), (1, 0))

    def test_links_that_stay_inside_a_scratch_copy_do_not_stop_a_writer(self):
        scratch = self.scratch_copy()
        (scratch / 'node_modules/.bin').mkdir(parents=True)
        (scratch / 'node_modules/tool').symlink_to('../app.py')
        (scratch / 'node_modules/.bin/tool').symlink_to('../tool')
        (scratch / 'later').symlink_to('not-here')
        (scratch / 'top').symlink_to('node_modules/..')
        code, out, _ = self.writer("open('later', 'w').close()", role='build-new', cwd=scratch)
        self.assertEqual((code, out['changed_paths']), (0, ['not-here']))

    def test_a_scratch_copy_that_cannot_be_checked_for_links_starts_no_writer(self):
        from unittest import mock
        worker = self.trace_module()
        hidden = self.repo / 'node_modules'
        hidden.mkdir()
        (hidden / 'inside').symlink_to('../app.py')
        self.assertEqual(sorted(worker.files_before(self.repo, 'scratch-write')[1]), ['app.py', 'notes.md'])
        denied = PermissionError(13, 'Permission denied')
        real = os.scandir

        def scandir(path):
            if Path(path) == hidden:
                raise denied
            return real(path)
        for name, patch, reason in (
                ('link', mock.patch.object(worker.os, 'readlink', side_effect=denied),
                 'node_modules/inside: Permission denied'),
                ('folder', mock.patch.object(worker.os, 'scandir', scandir), 'node_modules/: Permission denied'),
                ('limit', mock.patch.object(worker, 'SCAN_FILES', 3), 'more than 3 files and folders')):
            with self.subTest(name), patch, self.assertRaises(worker.WorkerError) as refused:
                worker.files_before(self.repo, 'scratch-write')
            self.assertIn(reason, str(refused.exception))
            self.assertIn('no attempt was used', str(refused.exception))

    def test_claude_permission_denial_needs_attention_and_resume_passes_the_session(self):
        code, out = self.run_role('diagnose-local', env={'FAKE_MODE': 'denied'})
        self.assertEqual((code, out['status']), (1, 'needs_attention'))
        _, first = self.run_role('plan')
        self.assertEqual(self.run_role('plan', '--resume-run', first['run_dir'])[0], 0)
        argv = self.logged('claude')['argv']
        self.assertEqual(argv[argv.index('--resume') + 1], first['session_id'])

    def test_claude_error_result_with_success_subtype_is_a_failure_with_the_real_reason(self):
        code, out = self.run_role('plan', env={'FAKE_MODE': 'autherr'})
        self.assertEqual((code, out['status']), (1, 'failed'))
        self.assertEqual(out['error'], 'Authentication error')

    def test_a_long_stderr_is_a_caution_and_not_a_failure(self):
        code, out = self.run_role('plan', env={'FAKE_DO': 'import sys; sys.stderr.write("x" * (4 * 1024 * 1024 + 1))'})
        self.assertEqual((code, out['status'], out['attention'], self.run_record(out)['summary']),
                         (1, 'needs_attention', ['only the last 4 MiB of stderr were inspected'], 'claude summary'))
        code, out = self.run_role('plan', env={'FAKE_DO': 'import sys; sys.stderr.write("x" * (4 * 1024 * 1024))'})
        self.assertEqual((code, out['status'], out['attention']), (0, 'reported_complete', []))

    def test_claude_workers_start_without_user_customizations_and_keep_their_own_limits(self):
        _, first = self.run_role('write')
        for flags in ([], ['--resume-run', first['run_dir']]):
            if flags:
                self.assertEqual(self.run_role('write', *flags)[0], 0)
            argv = self.logged('claude')['argv']
            self.assertEqual(argv[argv.index('--effort'):argv.index('--session-id' if not flags else '--resume')], [
                '--effort', 'medium', '--safe-mode', '--setting-sources', '',
                '--tools', 'Read,Glob,Grep,Edit,Write,Bash',
                '--allowedTools', 'Read', 'Glob', 'Grep', 'Edit', 'Write', 'Bash',
                '--disallowedTools', 'mcp__*', 'Bash(git commit *)', 'Bash(git push *)',
                '--permission-mode', 'acceptEdits', '--permission-prompts', 'none', '--strict-mcp-config',
                '--disable-slash-commands', '--max-turns', '250'])
            self.assertNotIn('--bare', argv)

    def test_a_claude_without_safe_mode_starts_no_worker(self):
        env = {'FAKE_CLAUDE_HELP': '  --no-safe-mode   something else'}
        fix = ('This Claude Code does not list --safe-mode, which workers need to start without user '
               'customizations. Update Claude Code.')
        code, out = self.run_role('write-hard', env=env)
        self.assertEqual((code, out['status'], out['message'], self.calls('claude')), (2, 'blocked', fix, 0))
        code, report = self.call('doctor', env=env)
        self.assertEqual((code, report['anthropic']['ready'], report['anthropic']['fix']), (1, False, fix))

    def test_provider_variables_reach_no_vendors_child(self):
        # Synthetic values only. Each vendor's child also must not get the other vendors' variables.
        shared = SHARED_ENV | SECRET_ENV
        for role, cli, gone in (('plan', 'claude', shared | CLAUDE_OWN_ENV), ('triage', 'codex', shared | LOGIN_ENV),
                                ('map', 'agy', shared | LOGIN_ENV)):
            code, out = self.run_role(role, env=dict.fromkeys(WATCHED_ENV, 'synthetic'))
            child = self.logged(cli)
            self.assertEqual((code, WATCHED_ENV - set(child['env'])), (0, gone), role)
            self.assertEqual(set(self.run_record(out)['removed_child_env_names']), gone, role)
            self.assertEqual(child['auto_memory_off'], cli == 'claude', role)

    def test_the_served_model_is_recorded_only_when_claude_names_exactly_one(self):
        event = {'type': 'result', 'subtype': 'success', 'is_error': False, 'result': 'done', 'session_id': 's',
                 'num_turns': 1, 'usage': {'input_tokens': 5, 'output_tokens': 5}, 'permission_denials': []}
        one = {'claude-opus-5-6': {'inputTokens': 5, 'outputTokens': 5}}
        for usage, served in ((one, 'claude-opus-5-6'), (None, None), ({}, None), ('claude-opus-5-6', None),
                              (['claude-opus-5-6'], None), ({'claude-opus-5-6': None}, None), ({' ': {}}, None),
                              ({**one, 'claude-haiku-5-5': {'inputTokens': 1}}, None)):
            reply = {'exit': 0, 'events': [{**event, 'modelUsage': usage}]}
            out = self.run_role('plan', env={'FAKE_REPLY_CLAUDE': json.dumps(reply)})[1]
            record = self.run_record(out)
            self.assertEqual((out['status'], out['model'], out['served_model'], record['served_model'],
                              record['identity']['model']), ('reported_complete', 'opus', served, served, 'opus'), usage)
        for role in ('plan', 'triage', 'map'):   # a reply without the field, and the other two CLIs
            out = self.run_role(role)[1]
            self.assertEqual((out['served_model'], self.run_record(out)['served_model']), (None, None), role)

    # ---- choosing the Codex CLI

    def codex_choice(self, version='codex-cli 0.174.0', private=True):
        """A worker module whose default Codex is /usr/bin/codex at this version; (module, private path, inspected)."""
        from unittest import mock
        worker = self.trace_module()
        path = self.home / 'alternate' / 'codex'
        os.environ['SD_ASTRA_CODEX'] = str(path)
        if private:
            path.parent.mkdir(parents=True)
            path.symlink_to(self.bin / 'codex')
        inspected = []
        def inspect(_adapter, executable, _env):
            inspected.append(executable)
            return {'version': version if executable == '/usr/bin/codex' else 'codex-cli 0.177.3',
                    'login': 'chatgpt', 'disable_features': [], 'ready': True}
        for patch in (mock.patch.object(worker.CodexAdapter, 'executable', lambda _adapter: '/usr/bin/codex'),
                      mock.patch.object(worker.CodexAdapter, 'inspect', inspect)):
            patch.start()
            self.addCleanup(patch.stop)
        return worker, str(path), inspected

    def started_with(self, worker, role):
        """The CLI a run would start and its recorded CLI details; nothing is launched."""
        from unittest import mock
        seen = []
        def command(_adapter, executable, spec, args, paths, session_id, info):
            seen.append((executable, info))
            raise worker.WorkerError('stopped by the test')
        argv = ['worker.py', 'run', '--role', role, '--cwd', str(self.repo), '--brief-file', str(self.brief)]
        with mock.patch.object(worker.CodexAdapter, 'command', command), mock.patch.object(sys, 'argv', argv), \
                contextlib.redirect_stdout(io.StringIO()):
            worker.main()
        (executable, info), = seen
        return executable, info['version'], info['executable'], info['default_executable']

    def doctor_openai(self, worker):
        with contextlib.redirect_stdout(io.StringIO()) as printed:
            code = worker.cmd_doctor(None)
        report = json.loads(printed.getvalue())['openai']
        report.pop('removed_child_env_names')
        return code, report

    def test_astra_override_is_opt_in_absolute_and_not_forwarded(self):
        worker, private, _ = self.codex_choice()
        self.assertNotIn('SD_ASTRA_CODEX', worker.CodexAdapter().environment()[0])
        for setting in (None, os.path.relpath(private)):
            if setting is None:
                os.environ.pop('SD_ASTRA_CODEX', None)
            else:
                os.environ['SD_ASTRA_CODEX'] = setting
            self.assertEqual(self.started_with(worker, 'review-openai')[0], '/usr/bin/codex')

    def test_doctor_and_a_run_agree_on_the_private_codex_and_inspect_each_once(self):
        worker, private, inspected = self.codex_choice()
        default = '/usr/bin/codex'
        for role in ('write-realism', 'review-openai'):
            inspected.clear()
            self.assertEqual(self.started_with(worker, role), (private, 'codex-cli 0.177.3', private, default))
            self.assertEqual(inspected, [default, private])
        inspected.clear()
        self.assertEqual(self.started_with(worker, 'triage'), (default, 'codex-cli 0.174.0', default, default))
        self.assertEqual(inspected, [default])
        inspected.clear()
        shared = {'login': 'chatgpt', 'disable_features': [], 'ready': True}
        self.assertEqual(self.doctor_openai(worker), (0, {
            **shared, 'version': 'codex-cli 0.174.0', 'executable': default,
            'astra_cli': {**shared, 'version': 'codex-cli 0.177.3', 'executable': private, 'is_default': False}}))
        self.assertEqual(inspected, [default, private])

    def test_astra_stays_on_the_default_codex_without_the_private_copy_or_the_old_version(self):
        default = '/usr/bin/codex'
        for version, private in (('codex-cli 0.174.0', False), ('codex-cli 0.177.3', True)):
            worker, _path, inspected = self.codex_choice(version, private)
            self.assertEqual(self.started_with(worker, 'review-openai'), (default, version, default, default))
            self.assertEqual(inspected, [default])
            inspected.clear()
            shared = {'login': 'chatgpt', 'disable_features': [], 'ready': True, 'version': version, 'executable': default}
            self.assertEqual(self.doctor_openai(worker), (0, {**shared, 'astra_cli': {**shared, 'is_default': True}}))
            self.assertEqual(inspected, [default])

    # ---- antigravity

    def test_agy_reader_runs_on_a_copy_with_a_pinned_mode(self):
        (self.repo / 'evidence.diff').write_text('diff')
        code, out = self.run_role('review-google', '--require-file', 'evidence.diff', '--timeout', '120')
        self.assertEqual((code, out['status']), (0, 'reported_complete'))
        seen = self.logged('agy')
        argv = seen['argv']
        self.assertNotEqual(Path(seen['cwd']).resolve(), self.repo.resolve())
        self.assertEqual(argv[argv.index('--mode') + 1], 'plan')
        # review-google is configured at effort high (roles.json), so the high-qualified ID is used.
        self.assertEqual(argv[argv.index('--model') + 1], 'gemini-4-neon-high')
        self.assertEqual(argv[argv.index('--effort') + 1], 'high')
        self.assertNotIn('unrecognized', (Path(out['run_dir']) / 'stderr.log').read_text())
        self.assertEqual(argv[argv.index('--print-timeout') + 1], '120s')
        self.assertIn('--sandbox', argv)
        self.assertNotIn('--dangerously-skip-permissions', argv)
        self.assertIn('Ground every claim', argv[argv.index('-p') + 1])
        self.assertFalse(Path(seen['cwd']).exists(), 'a clean copy is removed')
        self.assertEqual(out['reported_total_tokens'], 1000)

    def test_agy_uses_the_listed_effort_qualified_id_for_each_effort(self):
        self.assertEqual(self.run_role('map', '--effort', 'high')[0], 0)
        argv = self.logged('agy')['argv']
        self.assertEqual((argv[argv.index('--model') + 1], argv[argv.index('--effort') + 1]),
                         ('gemini-4-neon-high', 'high'))
        self.assertEqual(self.run_role('review-google')[0], 0)
        argv = self.logged('agy')['argv']
        self.assertEqual(argv[argv.index('--model') + 1], 'gemini-4-neon-high')
        (self.log / 'agy.json').unlink()
        # A role effort whose ID is missing from the live catalog blocks; no other ID is used.
        code, out = self.run_role('review-google', env={'FAKE_AGY_CATALOG': 'nohigh'})
        self.assertEqual((code, out['status']), (2, 'blocked'))
        self.assertIn('gemini-4-neon-high', out['message'])
        self.assertFalse((self.log / 'agy.json').exists())

    def test_roles_file_must_list_an_id_for_every_effort_a_google_role_allows(self):
        data = json.loads((SKILL / 'roles.json').read_text())
        del data['models']['google']['neon']['high']
        bad = Path(self.tmp.name) / 'bad.json'
        bad.write_text(json.dumps(data))
        code, out = self.run_role('map', env={'SD_ROLES_FILE': str(bad)})
        self.assertEqual((code, out['status']), (2, 'blocked'))
        self.assertIn('effort high', out['message'])
        data = json.loads((SKILL / 'roles.json').read_text())
        data['models']['google']['neon']['medium'] = 'sonnet-lookalike'
        bad.write_text(json.dumps(data))
        code, out = self.run_role('map', env={'SD_ROLES_FILE': str(bad)})
        self.assertEqual(code, 2)
        self.assertIn('Sonnet', out['message'])
        self.assertFalse((self.log / 'agy.json').exists())

    def test_doctor_lists_catalog_ids_not_display_labels(self):
        _, report = self.call('doctor')
        self.assertEqual(report['google']['model_names'],
                         ['gemini-4-neon-medium', 'gemini-4-neon-high', 'gemini-4-carbon', 'gemini-4-carbon-high',
                          'gemini-4-hydrogen-high', 'gemini-helium-high', 'gemini-helium-xhigh'])

    def test_agy_edit_in_a_read_role_is_a_scope_violation_and_the_repo_is_untouched(self):
        code, out = self.run_role('map', env={'FAKE_MODE': 'edit'})
        self.assertEqual((code, out['status']), (1, 'scope_violation'))
        self.assertEqual(out['changed_paths'], ['sneaky_edit.txt'])
        self.assertFalse((self.repo / 'sneaky_edit.txt').exists())

    def test_agy_soft_denial_needs_attention_and_resume_is_refused(self):
        code, out = self.run_role('diagnose-wide', env={'FAKE_MODE': 'softdeny'})
        self.assertEqual((code, out['status']), (1, 'needs_attention'))
        self.assertIn('denied', out['attention'][0])
        self.assertEqual(self.run_role('diagnose-wide', '--resume-run', out['run_dir'])[0], 2)

    def test_agy_auto_denial_with_empty_response_is_no_answer_and_is_tried_again_told_why(self):
        # Shape of a real run (agy 1.5.23 to 1.5.27): one refused tool call, SUCCESS, an empty response.
        code, out = self.run_role('map', '--no-fallback', env={'FAKE_MODE': 'softdeny_empty'})
        self.assertEqual((code, out['status'], out['vendor']), (1, 'no_answer', 'google'))
        self.assertIn('denied', out['attention'][0])
        self.assertIn('command', out['attention'][0])
        self.assertEqual(out['session_id'], 'conv-1')
        self.assertIn('denied', out['error'])
        self.assertEqual(self.calls('agy'), 2, 'asked once more on the same seat')
        first = json.loads((Path(out['retry_of']) / 'result.json').read_text())
        self.assertEqual((first['status'], first['denied_tool']), ('no_answer', 'command'))
        prompt = self.logged('agy')['argv']
        prompt = prompt[prompt.index('-p') + 1]
        self.assertIn('Note from the launcher', prompt)
        self.assertIn('"command" permission', prompt)
        self.assertNotIn('Note from the launcher', (Path(out['retry_of']) / 'brief.txt').read_text())

    def test_a_second_try_that_answers_is_the_result_and_no_other_seat_is_called(self):
        code, out = self.run_role('map', env={'FAKE_MODE': 'softdeny_once'})
        self.assertEqual((code, out['status'], out['vendor']), (0, 'reported_complete', 'google'))
        self.assertIn('retry_of', out)
        self.assertNotIn('fallback_for', out)
        self.assertEqual((self.calls('agy'), self.calls('claude')), (2, 0))

    def test_a_seat_that_gives_no_answer_twice_hands_over_to_its_fallback_and_says_so(self):
        code, out = self.run_role('review-google', env={'FAKE_MODE': 'softdeny_empty'})
        self.assertEqual((code, out['status']), (0, 'reported_complete'))
        self.assertEqual((out['vendor'], out['model']), ('anthropic', 'fable'))
        self.assertEqual(out['fallback_for']['vendor'], 'google')
        self.assertIn('gave no answer after 2 tries', out['fallback_for']['reasons'][0])
        self.assertEqual(self.calls('agy'), 2)
        self.assertEqual(self.call('limits')[1]['limited'], {}, 'a refused tool call is not an allowance limit')
        # A role with no fallback seat reports it; so does a roles file that switches the hand-over off.
        self.assertEqual(self.run_role('advise-google', env={'FAKE_MODE': 'softdeny_empty'})[1]['status'], 'no_answer')
        off = self.roles_file(lambda d: d['limits'].update(no_answer_retries=0, fallback_on_no_answer=False))
        before = self.calls('agy')
        code, out = self.run_role('review-google', env={'FAKE_MODE': 'softdeny_empty', **off})
        self.assertEqual((out['status'], out['vendor']), ('no_answer', 'google'))
        self.assertNotIn('retry_of', out)
        self.assertEqual(self.calls('agy'), before + 1)
        bad = self.roles_file(lambda d: d['limits'].update(no_answer_retries=5))
        self.assertEqual(self.run_role('map', env=bad)[0], 2)

    def test_google_read_workers_are_told_which_tools_end_the_run(self):
        self.run_role('review-google')
        prompt = self.logged('agy')['argv']
        prompt = prompt[prompt.index('-p') + 1]
        self.assertIn('Do not run terminal or shell commands', prompt)
        self.assertIn('under a folder named .cache', prompt)
        scratch = Path(self.call('scratch', '--from', str(self.repo))[1]['scratch'])
        self.run_role('build-new', cwd=scratch, env={'FAKE_MODE': 'build'})
        prompt = self.logged('agy')['argv']
        self.assertNotIn('Do not run terminal', prompt[prompt.index('-p') + 1], 'a scratch builder may use its terminal')
        self.run_role('review-google', '--fallback')
        self.assertNotIn('Do not run terminal', self.logged('claude')['stdin'])

    def test_a_required_file_under_a_folder_agy_refuses_is_handed_over_at_a_readable_path(self):
        for folder in ('.cache/review', '.sd'):
            (self.repo / folder).mkdir(parents=True)
            (self.repo / folder / 'change.diff').write_text('diff')
        code, out = self.run_role('review-google', '--require-file', '.cache/review/change.diff',
                                  '--require-file', '.sd/change.diff', '--require-file', 'app.py')
        self.assertEqual((code, out['status']), (0, 'reported_complete'))
        self.assertEqual(out['required_files_copied'], {'.cache/review/change.diff': 'sd-required/1-change.diff'})
        seen = self.logged('agy')
        self.assertEqual(seen['sd_required'], ['1-change.diff'])
        prompt = seen['argv'][seen['argv'].index('-p') + 1]
        self.assertIn('["sd-required/1-change.diff", ".sd/change.diff", "app.py"]', prompt)
        self.assertIn('read the second instead', prompt)
        self.assertFalse((self.repo / 'sd-required').exists(), 'only the copy gets the extra folder')
        # The other vendors read the folder as it is.
        code, out = self.run_role('review-openai', '--require-file', '.cache/review/change.diff')
        self.assertEqual(code, 0)
        self.assertNotIn('required_files_copied', out)
        self.assertIn('[".cache/review/change.diff"]', self.logged('codex')['stdin'])

    def test_agy_denial_notice_does_not_mask_failure_or_a_missing_envelope(self):
        code, out = self.run_role('map', env={'FAKE_MODE': 'softdeny_error'})
        self.assertEqual((code, out['status']), (1, 'failed'))
        code, out = self.run_role('map', env={'FAKE_MODE': 'softdeny_noenvelope'})
        self.assertEqual(out['status'], 'protocol_error')

    def test_agy_unrelated_denied_text_and_prose_refusal_are_not_tool_denials(self):
        code, out = self.run_role('map', env={'FAKE_MODE': 'unrelated_denied'})
        self.assertEqual((code, out['status']), (0, 'reported_complete'))
        self.assertEqual(out['attention'], [])
        code, out = self.run_role('map', env={'FAKE_MODE': 'unrelated_denied_empty'})
        self.assertEqual(out['status'], 'protocol_error')
        code, out = self.run_role('map', env={'FAKE_MODE': 'prose_refusal'})
        self.assertEqual((code, out['status']), (0, 'reported_complete'))
        self.assertEqual(out['attention'], [])

    def test_agy_timeout_stops_the_process_group(self):
        code, out = self.run_role('map', '--timeout', '0.3', env={'FAKE_MODE': 'sleep'})
        self.assertEqual(out['status'], 'timeout')

    def test_agy_own_print_timeout_is_a_timeout_and_keeps_the_partial_response(self):
        code, out = self.run_role('map', env={'FAKE_MODE': 'printtimeout'})
        self.assertEqual((code, out['status']), (1, 'timeout'))
        self.assertIn('print_timeout', out['error'])
        self.assertEqual(out['reported_total_tokens'], 450)
        self.assertEqual(out['steps'], 2)
        self.assertIn('partial', out['attention'][0])
        run = Path(out['run_dir'])
        self.assertEqual((run / 'summary.md').read_text(), 'partial findings so far')
        result = json.loads((run / 'result.json').read_text())
        self.assertEqual((result['status'], result['summary']), ('timeout', 'partial findings so far'))
        self.assertEqual(result['session_id'], 'conv-1')

    def test_agy_print_timeout_still_reports_a_scope_violation_and_other_errors_still_fail(self):
        code, out = self.run_role('map', env={'FAKE_MODE': 'printtimeout_edit'})
        self.assertEqual((code, out['status']), (1, 'scope_violation'))
        self.assertEqual(out['changed_paths'], ['sneaky_edit.txt'])
        self.assertFalse((self.repo / 'sneaky_edit.txt').exists())
        code, out = self.run_role('map', env={'FAKE_MODE': 'error'})
        self.assertEqual((code, out['status']), (1, 'failed'))

    def test_build_new_writes_only_in_a_scratch_copy(self):
        code, out = self.run_role('build-new')
        self.assertEqual(code, 2)
        self.assertIn('scratch', out['message'])
        _, made = self.call('scratch', '--from', str(self.repo))
        scratch = Path(made['scratch'])
        self.assertTrue((scratch / 'app.py').exists())
        code, out = self.run_role('build-new', cwd=scratch, env={'FAKE_MODE': 'build'})
        self.assertEqual((code, out['status']), (0, 'reported_complete'))
        argv = self.logged('agy')['argv']
        self.assertEqual(argv[argv.index('--mode') + 1], 'auto')
        self.assertTrue((scratch / 'new_widget.html').exists())
        self.assertFalse((self.repo / 'new_widget.html').exists())

    # ---- copies

    def copies(self, kind):
        folder = self.home / 'sd' / kind
        return sorted(folder.iterdir()) if folder.is_dir() else []

    def test_a_link_that_leads_outside_stops_a_copy_and_leaves_nothing_behind(self):
        outside = Path(self.tmp.name) / 'outside'
        outside.mkdir()
        (outside / 'secret.txt').write_text('SecretText')
        link = self.repo / 'zz_link'

        def chain():
            (self.repo / 'hop').symlink_to('..')
            link.symlink_to('hop/outside/secret.txt')

        cases = {'absolute': lambda: link.symlink_to(outside / 'secret.txt'),
                 'absolute, back into the source': lambda: link.symlink_to(self.repo / 'app.py'),
                 'relative': lambda: link.symlink_to('../outside/secret.txt'),
                 'out and back in': lambda: link.symlink_to('../repo/app.py'),
                 'folder': lambda: link.symlink_to('../outside'), 'chain': chain}
        for in_git in (False, True):
            if in_git:
                self.git('init', '-q')
            for name, make in cases.items():
                with self.subTest(name, in_git=in_git):
                    make()
                    for code, out in (self.call('scratch', '--from', str(self.repo)), self.run_role('map')):
                        self.assertEqual((code, out['status']), (2, 'blocked'))
                        self.assertIn('symbolic link', out['message'])
                    self.assertEqual((self.copies('scratch'), self.copies('snapshots'), self.calls('agy')), ([], [], 0))
                    link.unlink()
                    (self.repo / 'hop').unlink(missing_ok=True)

    def test_a_tracked_folder_replaced_by_a_link_is_not_read_through(self):
        outside = Path(self.tmp.name) / 'outside'
        outside.mkdir()
        (outside / 'f.txt').write_text('SecretText')
        (self.repo / 'pkg').mkdir()
        (self.repo / 'pkg/f.txt').write_text('ours')
        self.commit_base()
        shutil.rmtree(self.repo / 'pkg')
        (self.repo / '.git/info/exclude').write_text('/pkg\n')   # so Git names pkg/f.txt but not the link
        (self.repo / 'pkg').symlink_to(outside)
        code, out = self.call('scratch', '--from', str(self.repo))
        self.assertEqual((code, out['status'], self.copies('scratch')), (2, 'blocked', []))
        self.assertIn('pkg/f.txt', out['message'])

    def test_links_that_stay_inside_are_copied_as_links(self):
        (self.repo / 'sub').mkdir()
        (self.repo / 'sub/up').symlink_to('../app.py')
        (self.repo / 'folder').symlink_to('sub')
        (self.repo / 'dangling').symlink_to('not-here')
        (self.repo / 'app.py').chmod(0o755)
        os.mkfifo(self.repo / 'pipe')
        scratch = Path(self.call('scratch', '--from', str(self.repo))[1]['scratch'])
        self.assertEqual({p: os.readlink(scratch / p) for p in ('sub/up', 'folder', 'dangling')},
                         {'sub/up': '../app.py', 'folder': 'sub', 'dangling': 'not-here'})
        self.assertEqual((scratch / 'app.py').read_text(), 'print("hi")\n')
        self.assertEqual(stat.S_IMODE((scratch / 'app.py').stat().st_mode), 0o755)
        self.assertEqual(sorted(p.name for p in scratch.iterdir()),
                         ['.sd-scratch', 'app.py', 'dangling', 'folder', 'notes.md', 'sub'])

    def test_required_files_reach_the_copy_only_from_inside(self):
        outside = Path(self.tmp.name) / 'outside.txt'
        outside.write_text('SecretText')
        (self.repo / 'evidence').symlink_to(outside)
        self.assertEqual(self.run_role('map', '--require-file', 'evidence')[0], 2)
        (self.repo / 'evidence').unlink()
        (self.repo / '.gitignore').write_text('*.diff\n')
        self.commit_base()
        (self.repo / 'change.diff').write_text('diff')
        do = "assert open('change.diff').read() == 'diff'"
        code, out = self.run_role('map', '--require-file', 'change.diff', env={'FAKE_DO': do})
        self.assertEqual((code, out['status']), (0, 'reported_complete'))
        # The same check at the copy itself: a file that became a link after it was named is refused.
        worker = self.trace_module()
        (self.repo / 'change.diff').unlink()
        (self.repo / 'change.diff').symlink_to(outside)
        target = self.home / 'copy'
        with self.assertRaises(worker.WorkerError):
            worker.copy_tree(self.repo, target, 1, [('change.diff', 'change.diff')])
        self.assertFalse(target.exists())

    @unittest.skipIf(os.getuid() == 0, 'root can read everything')
    def test_a_copy_that_fails_part_way_is_removed(self):
        (self.repo / 'zz.txt').write_text('x')
        (self.repo / 'zz.txt').chmod(0)
        for code, out in (self.call('scratch', '--from', str(self.repo)), self.run_role('map')):
            self.assertEqual((code, out['status']), (2, 'blocked'))
            self.assertIn('zz.txt', out['message'])
        (self.repo / 'zz.txt').chmod(0o600)
        (self.repo / 'zz.txt').write_bytes(b'x' * (1024 * 1024 + 1))
        self.assertIn('exceed 1 MB', self.run_role('map', '--max-copy-mb', '1')[1]['message'])
        self.assertEqual((self.copies('scratch'), self.copies('snapshots'), self.calls('agy')), ([], [], 0))

    def test_a_snapshot_outlives_an_error_only_as_evidence(self):
        worker = self.trace_module()
        for edited in (False, True):
            folder = self.home / f'snap-{edited}'
            worker.copy_tree(self.repo, folder, 1)
            with self.assertRaises(OSError), worker.snapshot_guard() as held:
                held.update(folder=folder, ignore=(), before=worker.manifest(folder))
                if edited:
                    (folder / 'sneaky.txt').write_text('x')
                raise OSError('launch failed')
            self.assertEqual(folder.exists(), edited)

    def test_a_scope_violation_is_recorded_whatever_the_file_is_called(self):
        code, out = self.run_role('map', env={'FAKE_DO': "open(b'odd-\\xff.txt', 'w').close()"})
        self.assertEqual((code, out['status'], out['changed_paths']), (1, 'scope_violation', ['odd-\\xff.txt']))
        record = self.run_record(out)
        self.assertEqual(record['changed_paths'], ['odd-\\xff.txt'])
        self.assertEqual([str(p) for p in self.copies('snapshots')], [record['kept_snapshot']])

    def test_a_google_prompt_too_long_for_one_argument_is_refused_before_launch(self):
        self.brief.write_text('x')
        self.assertEqual(self.run_role('map')[0], 0)
        argv = self.logged('agy')['argv']
        room = 128 * 1024 - 1 - (len(argv[argv.index('-p') + 1].encode()) - 1)
        # Two bytes a character: a count of characters would let this through.
        self.brief.write_text('\u00e9' * (room // 2) + 'x' * (room % 2), encoding='utf-8')
        self.assertEqual(self.run_role('map')[0], 0, 'the longest prompt Linux accepts still runs')
        self.brief.write_text('\u00e9' * (room // 2) + 'x' * (room % 2 + 1), encoding='utf-8')
        runs = self.copies('runs')
        code, out = self.run_role('map')
        self.assertEqual((code, out['status'], self.calls('agy')), (2, 'blocked', 2))
        self.assertIn('--require-file', out['message'])
        self.assertIn('131072 bytes', out['message'])
        self.assertEqual((self.copies('runs'), self.copies('snapshots')), (runs, []))
        self.assertEqual(self.run_role('lookup')[0], 0, 'vendors that read standard input are not affected')

    # ---- coordination helpers

    # ---- fallback seats

    def test_google_limit_falls_back_once_then_skips_google_until_the_mark_clears(self):
        code, out = self.run_role('map', env={'FAKE_MODE': 'quota'})
        self.assertEqual((code, out['status']), (0, 'reported_complete'))
        self.assertEqual((out['vendor'], out['model'], out['effort']), ('anthropic', 'opus', 'medium'))
        self.assertEqual(out['fallback_for']['vendor'], 'google')
        self.assertIn('quota', out['fallback_for']['reasons'][0])
        limited_run = json.loads((Path(out['fallback_for']['limited_run_dir']) / 'result.json').read_text())
        self.assertEqual(limited_run['status'], 'limit_reached')
        argv = self.logged('claude')['argv']
        self.assertEqual(argv[argv.index('--tools') + 1], 'Read,Glob,Grep')
        self.assertIn('Explain how the named part', self.logged('claude')['stdin'])
        # While the mark is active Google is not called at all.
        (self.log / 'agy.json').unlink()
        code, out = self.run_role('diagnose-wide')
        self.assertEqual((out['vendor'], out['model'], out['effort']), ('anthropic', 'opus', 'high'))
        self.assertIn('limited until', out['fallback_for']['reasons'][0])
        self.assertFalse((self.log / 'agy.json').exists())
        _, state = self.call('limits')
        self.assertEqual(list(state['limited']), ['google:neon'])
        self.assertEqual(self.call('panel', '--tier', 'large')[1]['fallback_standing_in'],
                         {'review-google': 'anthropic/fable/high'})
        self.assertIn('google:neon', self.call('roles')[1]['limited'])
        self.call('limits', '--clear', 'google')
        self.assertEqual(self.run_role('map')[1]['vendor'], 'google')
        self.assertEqual(self.call('panel', '--tier', 'large')[1]['fallback_standing_in'], {})

    def test_no_fallback_flag_reports_the_limit_and_an_ordinary_failure_never_falls_back(self):
        code, out = self.run_role('map', '--no-fallback', env={'FAKE_MODE': 'quota'})
        self.assertEqual((code, out['status'], out['vendor']), (1, 'limit_reached', 'google'))
        self.call('limits', '--clear', 'google')
        code, out = self.run_role('map', env={'FAKE_MODE': 'error'})
        self.assertEqual((out['status'], out['vendor']), ('failed', 'google'))
        self.assertNotIn('fallback_for', out)
        self.assertEqual(self.call('limits')[1]['limited'], {})

    def test_a_hand_set_mark_expires_and_forced_fallback_needs_a_listed_seat(self):
        # A long mark stays active regardless of scheduling; expiry is then made
        # deterministic by rewriting the stored marker as one whose deadline
        # (both until and until_utc, kept consistent) lies in the past, so the
        # worker itself must judge it expired.
        self.call('limits', '--mark', 'google', '--minutes', '60', '--reason', 'weekly cap')
        self.assertEqual(self.run_role('review-google')[1]['model'], 'fable')
        markers = sorted((self.home / 'sd').glob('limit-google-*.json'))
        self.assertTrue(markers)
        for path in markers:
            marker = json.loads(path.read_text())
            self.assertEqual(marker['reason'], 'weekly cap')
            marker['until'] = 946684800.0  # 2000-01-01T00:00:00Z
            marker['until_utc'] = '2000-01-01T00:00:00+00:00'
            path.write_text(json.dumps(marker))
        self.assertEqual(self.run_role('review-google')[1]['vendor'], 'google')
        self.assertEqual(self.call('limits')[1]['limited'], {})
        self.assertEqual(self.run_role('plan-ground', '--fallback')[1]['vendor'], 'anthropic')
        code, out = self.run_role('lookup', '--fallback')
        self.assertEqual(code, 2)
        self.assertIn('no fallback', out['message'])

    def test_build_new_fallback_is_an_anthropic_writer_still_confined_to_scratch(self):
        self.assertEqual(self.run_role('build-new', '--fallback')[0], 2)
        scratch = Path(self.call('scratch', '--from', str(self.repo))[1]['scratch'])
        code, out = self.run_role('build-new', '--fallback', cwd=scratch, env={'FAKE_MODE': 'write'})
        self.assertEqual((code, out['vendor'], out['model']), (0, 'anthropic', 'fable'))
        seen = self.logged('claude')
        argv = seen['argv']
        self.assertIn('Edit', argv[argv.index('--tools') + 1])
        self.assertEqual(argv[argv.index('--permission-mode') + 1], 'acceptEdits')
        self.assertIn('disposable scratch copy', seen['stdin'])
        self.assertTrue((scratch / 'made_by_writer.txt').exists())
        self.assertFalse((self.repo / 'made_by_writer.txt').exists())

    def test_followup_of_a_fallback_run_continues_the_fallback_seat(self):
        _, first = self.run_role('map', '--fallback')
        code, second = self.run_role('map', '--resume-run', first['run_dir'])
        self.assertEqual((code, second['vendor']), (0, 'anthropic'))
        argv = self.logged('claude')['argv']
        self.assertEqual(argv[argv.index('--resume') + 1], first['session_id'])
        self.assertEqual(self.run_role('map', '--resume-run', first['run_dir'])[0], 2)

    def test_fallback_seats_obey_the_standing_rules(self):
        base = json.loads((SKILL / 'roles.json').read_text())
        bad = Path(self.tmp.name) / 'bad.json'

        def load(change):
            data = json.loads(json.dumps(base))
            change(data)
            bad.write_text(json.dumps(data))
            return self.run_role('lookup', env={'SD_ROLES_FILE': str(bad)})

        code, out = load(lambda d: d['roles']['build-new'].update(fallback={'vendor': 'openai', 'model': 'astra', 'effort': 'high'}))
        self.assertEqual(code, 2)
        self.assertIn('only an Anthropic model', out['message'])
        code, out = load(lambda d: d['roles']['map'].update(fallback={'vendor': 'google', 'model': 'neon', 'effort': 'high'}))
        self.assertEqual(code, 2)
        self.assertIn('repeats a model', out['message'])
        code, out = load(lambda d: d['roles']['write-hard'].update(fallback=[{'vendor': 'anthropic', 'model': 'sonnet', 'effort': 'high'}]))
        self.assertEqual(code, 2)
        # An OpenAI model may stand in for a read-only role.
        self.assertEqual(load(lambda d: d['roles']['map'].update(fallback={'vendor': 'openai', 'model': 'sol', 'effort': 'medium'}))[0], 0)
        for name, role in base['roles'].items():
            for seat in role.get('fallback', []):
                if role['access'] != 'read':
                    self.assertEqual(seat['vendor'], 'anthropic', name)
                self.assertNotEqual(seat['model'], 'sonnet')

    def test_the_light_review_seats_run_their_own_models_and_look_for_everything(self):
        # Fails if a light seat points at its vendor's full reviewer, or is told to cover only part of the review.
        asked = {'review-anthropic-light': ('claude', 'anthropic', 'haiku'),
                 'review-openai-light': ('codex', 'openai', 'gpt-6.2-sol'),
                 'review-openai-quick': ('codex', 'openai', 'gpt-6.1-terra'),
                 'review-google-light': ('agy', 'google', 'gemini-helium-high')}
        for role, (cli, vendor, model) in asked.items():
            code, out = self.run_role(role)
            self.assertEqual((code, out['status'], out['vendor'], out['model'], out['effort']),
                             (0, 'reported_complete', vendor, model, 'high'), role)
            seen = self.logged(cli)
            sent = seen['stdin'] + ' '.join(seen['argv'])
            for part in ('edge cases', 'requirements not met', 'callers and consumers'):
                self.assertIn(part, sent, role)
        self.call('limits', '--mark', 'google')
        out = self.run_role('review-google-light')[1]
        self.assertEqual((out['model'], out['effort']), ('opus', 'high'))
        self.assertEqual(self.call('panel', '--tier', 'medium-wide')[1]['fallback_standing_in'],
                         {'review-google-light': 'anthropic/opus/high'})
        self.assertEqual(self.call('panel', '--tier', 'medium')[1]['fallback_standing_in'], {})

    def test_a_chain_moves_on_when_the_first_fallback_is_capped_too(self):
        env = {'FAKE_MODE': 'quota', 'FAKE_CLAUDE_LIMIT_MODEL': 'fable'}
        code, out = self.run_role('review-google', env=env)
        self.assertEqual((code, out['status']), (0, 'reported_complete'))
        self.assertEqual((out['vendor'], out['model'], out['effort']), ('anthropic', 'opus', 'high'))
        self.assertEqual(len(out['fallback_for']['reasons']), 2)
        self.assertEqual(sorted(self.call('limits')[1]['limited']), ['anthropic:fable', 'google:neon'])
        self.assertEqual(self.call('panel', '--tier', 'large')[1]['fallback_standing_in'],
                         {'review-google': 'anthropic/opus/high'})

    def test_a_cap_on_one_model_does_not_touch_its_vendor_siblings(self):
        self.git('init', '-q')
        self.git('add', '.')
        self.git('commit', '-qm', 'base')
        code, out = self.run_role('write-hard')
        self.assertEqual((code, out['model'], out['effort']), (0, 'opus', 'xhigh'))
        self.assertIn('Edit', self.logged('claude')['argv'][self.logged('claude')['argv'].index('--tools') + 1])
        code, out = self.run_role('write-hard', env={'FAKE_CLAUDE_LIMIT_MODEL': 'opus'})
        self.assertEqual((code, out['model'], out['effort']), (0, 'fable', 'high'))
        self.call('limits', '--clear', 'anthropic:opus')
        for role in ('plan-open', 'tiebreak'):
            choice = self.run_role(role)[1]
            self.assertEqual((choice['model'], choice['effort']), ('fable', 'high'))
        self.run_role('plan-open', env={'FAKE_CLAUDE_LIMIT_MODEL': 'fable'})
        self.assertEqual(list(self.call('limits')[1]['limited']), ['anthropic:fable'])
        plain = self.run_role('write')[1]            # Opus's own role is unaffected
        self.assertEqual(plain['model'], 'opus')
        self.assertNotIn('fallback_for', plain)
        skipped = self.run_role('plan-open')[1]      # the capped model is not called again
        self.assertEqual((skipped['model'], skipped['effort']), ('opus', 'high'))
        self.assertEqual(self.logged('claude')['argv'][self.logged('claude')['argv'].index('--model') + 1], 'opus')
        tie = self.run_role('tiebreak')[1]
        self.assertEqual((tie['vendor'], tie['model'], tie['effort']), ('openai', 'gpt-6.3-astra', 'xhigh'))

    def test_marks_take_a_vendor_or_one_model_and_a_fully_marked_chain_probes_the_preferred_seat(self):
        self.call('limits', '--mark', 'anthropic:fable', '--reason', 'weekly Fable share used')
        self.assertEqual(list(self.call('limits')[1]['limited']), ['anthropic:fable'])
        self.assertEqual(self.call('limits', '--mark', 'bogus')[0], 2)
        self.call('limits', '--mark', 'anthropic')
        self.call('limits', '--mark', 'google')
        out = self.run_role('map')[1]
        self.assertEqual(out['vendor'], 'google')
        self.assertNotIn('fallback_for', out)
        self.call('limits', '--clear', 'anthropic:opus')
        self.assertEqual(self.run_role('map')[1]['model'], 'opus')

    def test_a_full_pool_blocks_one_more_worker(self):
        held = self.hold_slots()
        code, out = self.run_role('lookup')
        self.assertEqual(code, 2)
        self.assertIn(f'{NUMBER_WORDS[PER]} workers are already running for this orchestrator', out['message'])
        for handle in held:
            handle.close()
        self.assertEqual(self.run_role('lookup')[0], 0)

    def pool_dir(self, env=None):
        return Path(self.call('status', env=env)[1]['this_pool']['dir'])

    def hold_slots(self, env=None, folder=None, stem='worker', count=PER):
        """Hold every slot of one orchestrator's pool (the tests' own by default)."""
        import fcntl
        folder = folder or self.pool_dir(env)
        folder.mkdir(parents=True, exist_ok=True)
        held = []
        for number in range(count):
            handle = (folder / f'{stem}-{number}.lock').open('a')
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            held.append(handle)
        return held

    # ---- one pool per orchestrator

    def test_each_orchestrator_has_its_own_pool_of_workers(self):
        held = self.hold_slots()                                   # this orchestrator is full
        self.assertEqual(self.run_role('lookup')[0], 2)
        code, out = self.run_role('lookup', env={'SD_POOL': 'another project'})
        self.assertEqual((code, out['status'], out['waited_for_slot_seconds']), (0, 'reported_complete', 0))
        code, out = self.run_role('lookup', '--pool', 'a third one')   # the option does the same
        self.assertEqual(code, 0)
        request = json.loads((Path(out['run_dir']) / 'request.json').read_text())
        self.assertEqual(request['pool']['source'], '--pool')
        for handle in held:
            handle.close()

    def test_the_orchestrator_is_found_by_name_then_session_then_parent_process(self):
        def pool(env, *extra):
            merged = {key: value for key, value in {**self.env, **env}.items() if value is not None}
            done = subprocess.run([sys.executable, '-B', str(WORKER), 'status', *extra], capture_output=True,
                                  text=True, env=merged)
            return json.loads(done.stdout)['this_pool']
        session_a = pool({'SD_POOL': None, 'CLAUDE_CODE_SESSION_ID': 'aaaa'})
        session_b = pool({'SD_POOL': None, 'CLAUDE_CODE_SESSION_ID': 'bbbb'})
        self.assertEqual(session_a['identified_by'], 'CLAUDE_CODE_SESSION_ID')
        self.assertNotEqual(session_a['id'], session_b['id'])
        self.assertEqual(session_a['id'], pool({'SD_POOL': None, 'CLAUDE_CODE_SESSION_ID': 'aaaa'})['id'])
        named = pool({'SD_POOL': 'mine', 'CLAUDE_CODE_SESSION_ID': 'aaaa'})
        self.assertEqual(named['identified_by'], 'SD_POOL')            # a name beats the session
        self.assertEqual(pool({'SD_POOL': 'mine'}, '--pool', 'other')['identified_by'], '--pool')
        self.assertNotEqual(named['id'], pool({'SD_POOL': 'mine'}, '--pool', 'other')['id'])
        by_process = pool({'SD_POOL': None, 'CLAUDE_CODE_SESSION_ID': None})
        self.assertNotIn(by_process['identified_by'], ('SD_POOL', '--pool', 'CLAUDE_CODE_SESSION_ID'))
        self.assertEqual(by_process['id'], pool({'SD_POOL': None, 'CLAUDE_CODE_SESSION_ID': None})['id'],
                         'two commands from the same parent must land in the same pool')
        self.assertEqual(self.run_role('lookup', '--pool', ' ')[0], 2)

    def pool_under(self, names, env=None, explicit=None):
        """The pool found when the processes above the launcher have these names, nearest first; the last is PID 1."""
        from unittest import mock
        worker = self.trace_module()
        self.fake_pid = getattr(self, 'fake_pid', 1000) + 100          # every call is a set of fresh processes
        pids = [self.fake_pid + n for n in range(len(names) - 1)] + [1]
        table = {pid: (name, parent, str(pid)) for pid, name, parent in zip(pids, names, pids[1:] + [0])}
        with mock.patch.dict(os.environ, env or {}, clear=True), \
                mock.patch.object(worker.os, 'getppid', return_value=pids[0]), \
                mock.patch.object(worker, 'process_info', side_effect=table.get):
            pool = worker.orchestrator_pool(explicit)
        self.assertEqual(pool['dir'], self.home / 'sd' / 'pools' / pool['id'])
        return pool['id'], pool['source']

    def test_commands_through_wsl_share_one_stable_pool(self):
        import hashlib
        shared = (hashlib.sha256(b'machine').hexdigest()[:16], 'no orchestrator found, so the shared pool')
        for names in (['Relay(583)', 'SessionLeader', 'init-systemd(Ub', 'systemd'],
                      ['Relay(94868)', 'SessionLeader', 'init-systemd(Ub', 'systemd'],
                      ['bash', 'Relay(123456789', 'SessionLeader', 'init'],      # cut to 15 characters
                      ['python3', 'Relay', 'init(Ubuntu)'], ['SessionLeader', 'init'],
                      ['init(Ubuntu-24.', 'init'], ['init'], ['systemd']):
            self.assertEqual(self.pool_under(names), shared, names)
        # A harness that runs inside WSL is still found, whatever stands above it.
        pool_id, source = self.pool_under(['bash', 'claude', 'bash', 'Relay(583)', 'SessionLeader', 'init'])
        self.assertEqual(source, f'process {self.fake_pid + 1} (claude)')
        self.assertNotEqual(pool_id, shared[0])
        for name in ('Relayer', 'initdb'):
            self.assertEqual(self.pool_under([name, 'init'])[1], f'process {self.fake_pid} ({name})')

    def test_a_name_then_each_exported_session_id_identifies_a_wsl_command(self):
        relay = ['Relay(583)', 'SessionLeader', 'init']
        env = {'SD_POOL': 'mine', 'CLAUDE_CODE_SESSION_ID': 'a', 'CODEX_THREAD_ID': 'b', 'CODEX_SESSION_ID': 'c'}
        found = [self.pool_under(relay, env, 'named')]
        self.assertEqual(found[0], self.pool_under(relay, env, 'named'))
        for name in list(env):
            found.append(self.pool_under(relay, env))
            self.assertEqual(found[-1], self.pool_under(relay, env), 'the same ID keeps its pool')
            del env[name]
        found.append(self.pool_under(relay, env))
        self.assertEqual([source for _, source in found],
                         ['--pool', 'SD_POOL', 'CLAUDE_CODE_SESSION_ID', 'CODEX_THREAD_ID', 'CODEX_SESSION_ID',
                          'no orchestrator found, so the shared pool'])
        self.assertEqual(len({pool_id for pool_id, _ in found}), 6)
        self.assertNotEqual(self.pool_under(relay, {'CODEX_THREAD_ID': 'b'})[0],
                            self.pool_under(relay, {'CODEX_THREAD_ID': 'other'})[0])

    def test_queued_jobs_all_run_and_never_more_at_once_than_the_pool_holds(self):
        count = PER + 4
        jobs = [self.start_role('lookup', '--wait-for-slot', '60', env={'FAKE_MODE': 'tick'}) for _ in range(count)]
        receipts = [json.loads(job.communicate(timeout=90)[0]) for job in jobs]
        self.assertEqual([r['status'] for r in receipts], ['reported_complete'] * count)
        self.assertGreaterEqual(sum(1 for r in receipts if r['waited_for_slot_seconds'] > 0), 2)
        spans = [json.loads(line) for line in (self.log / 'ticks.jsonl').read_text().splitlines()]
        self.assertEqual(len(spans), count)
        edges = sorted([(began, 1) for began, _ in spans] + [(ended, -1) for _, ended in spans])
        running = most = 0
        for _, step in edges:
            running += step
            most = max(most, running)
        self.assertLessEqual(most, PER, 'an orchestrator never has more workers at once than its pool holds')
        self.assertGreaterEqual(most, 2, 'the jobs should have run side by side')
        self.assertEqual(self.call('status')[1]['this_pool']['waiting'], [])

    def test_status_names_who_is_running_and_waiting_here_and_elsewhere(self):
        import signal, time
        runners = [self.start_role('lookup', env={'FAKE_MODE': 'sleep'}) for _ in range(PER)]
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline and len(self.call('status')[1]['this_pool']['running']) < PER:
            time.sleep(0.1)
        queued = self.start_role('triage', '--wait-for-slot', '60')
        time.sleep(1.2)
        code, here = self.call('status')
        self.assertEqual(code, 0)
        self.assertEqual((here['workers_per_orchestrator'], here['workers_on_machine']), (PER, CEILING))
        self.assertEqual((len(here['this_pool']['running']), here['this_pool']['free']), (PER, 0))
        self.assertEqual({job['role'] for job in here['this_pool']['running']}, {'lookup'})
        self.assertEqual(here['this_pool']['running'][0]['cwd'], str(self.repo.resolve()))
        self.assertEqual([job['role'] for job in here['this_pool']['waiting']], ['triage'])
        _, elsewhere = self.call('status', env={'SD_POOL': 'another project'})
        self.assertEqual((elsewhere['this_pool']['running'], elsewhere['this_pool']['free']), ([], PER))
        self.assertEqual(len(elsewhere['other_pools']), 1)
        self.assertEqual(elsewhere['other_pools'][0]['identified_by'], 'SD_POOL')
        self.assertEqual((len(elsewhere['other_pools'][0]['running']), elsewhere['running_on_machine']), (PER, PER))
        for job in runners + [queued]:
            job.send_signal(signal.SIGTERM)
        for job in runners + [queued]:
            job.communicate(timeout=20)
        _, after = self.call('status')                               # labels of dead jobs are not shown
        self.assertEqual((after['this_pool']['running'], after['this_pool']['waiting']), ([], []))

    def test_a_machine_ceiling_is_optional_and_holds_across_orchestrators(self):
        data = json.loads((SKILL / 'roles.json').read_text())
        open_ended = self.roles_file(lambda roles: roles['limits'].pop('workers_on_machine', None))
        self.assertIsNone(self.call('status', env=open_ended)[1]['workers_on_machine'], 'left out means no ceiling')
        capped = Path(self.tmp.name) / 'capped.json'
        data['limits'].update(workers_per_orchestrator=2, workers_on_machine=2)
        capped.write_text(json.dumps(data))
        env = {'SD_ROLES_FILE': str(capped)}
        held = self.hold_slots(folder=self.home / 'sd', stem='machine', count=2)
        code, out = self.run_role('lookup', env={**env, 'SD_POOL': 'another project'})
        self.assertEqual(code, 2)
        self.assertIn('machine-wide ceiling of 2 workers', out['message'])
        code, out = self.run_role('lookup', '--wait-for-slot', '1.5', env=env)
        self.assertIn('ceiling of 2 workers was still reached after waiting 1.5 seconds', out['message'])
        for handle in held:
            handle.close()
        self.assertEqual(self.run_role('lookup', env=env)[0], 0)
        own = self.hold_slots(env=env, count=2)                       # the pool itself is two here
        self.assertIn('Two workers are already running', self.run_role('lookup', env=env)[1]['message'])
        for handle in own:
            handle.close()
        for bad in ({'workers_per_orchestrator': 0}, {'workers_per_orchestrator': 13},
                    {'workers_per_orchestrator': True}, {'workers_per_orchestrator': 3, 'workers_on_machine': 2}):
            data['limits'] = {'cooldown_minutes': 60, **bad}
            capped.write_text(json.dumps(data))
            code, out = self.call('roles', env=env)
            self.assertEqual((code, out['status']), (2, 'blocked'), bad)

    # ---- a floor on available memory, and what each worker used

    def floor(self, megabytes, per=1):
        return self.roles_file(lambda roles: roles['limits'].update(min_available_memory_mb=megabytes,
                                                                    workers_per_orchestrator=per))

    def test_a_memory_floor_refuses_or_queues_a_job_until_memory_is_free(self):
        import time
        env = self.floor(1000)
        self.set_available_mb(400)
        code, out = self.run_role('lookup', env=env)
        self.assertEqual((code, out['status']), (2, 'blocked'))
        self.assertIn('available memory (400 MB now) is below the floor of 1000 MB', out['message'])
        self.assertIn('no attempt was used', out['message'])
        self.assertFalse((self.log / 'codex.json').exists(), 'no worker starts below the floor')
        _, status = self.call('status', env=env)
        self.assertEqual((status['min_available_memory_mb'], status['available_memory_mb']), (1000, 400))
        code, out = self.run_role('lookup', '--wait-for-slot', '1.5', env=env)
        self.assertEqual(code, 2)
        self.assertIn('was still below the floor of 1000 MB after waiting 1.5 seconds', out['message'])
        queued = self.start_role('lookup', '--wait-for-slot', '20', env=env)
        time.sleep(2.4)
        self.assertIsNone(queued.poll(), 'the job should still be waiting')
        here = self.call('status', env=env)[1]['this_pool']
        self.assertEqual(([job['role'] for job in here['waiting']], here['running'], here['free']), (['lookup'], [], 1),
                         'a job waiting for memory holds no slot')
        self.set_available_mb(1000)                                   # exactly the floor is enough
        out = json.loads(queued.communicate(timeout=30)[0])
        self.assertEqual((queued.returncode, out['status']), (0, 'reported_complete'))
        self.assertGreaterEqual(out['waited_for_slot_seconds'], 2.0)

    def test_the_memory_floor_is_optional_and_checked_and_an_unreadable_figure_stops_nothing(self):
        self.set_available_mb(10)
        left_out = self.roles_file(lambda roles: roles['limits'].pop('min_available_memory_mb', None))
        self.assertIsNone(self.call('status', env=left_out)[1]['min_available_memory_mb'])
        self.assertEqual(self.run_role('lookup', env=left_out)[0], 0, 'left out means no memory check')
        env = self.floor(1000)
        self.assertEqual(self.run_role('lookup', env=env)[0], 2)
        self.meminfo.unlink()
        self.assertIsNone(self.call('status', env=env)[1]['available_memory_mb'])
        self.assertEqual(self.run_role('lookup', env=env)[0], 0, 'an unreadable figure must not stop all work')
        for bad in (0, -5, True, 1.5, '4096'):
            code, out = self.call('roles', env=self.floor(bad))
            self.assertEqual((code, out['status']), (2, 'blocked'), bad)
            self.assertIn('min_available_memory_mb', out['message'])

    def trace_module(self):
        """worker.py as a module. It reads its settings on import, from the environment setUp isolated."""
        spec = importlib.util.spec_from_file_location('trace_under_test', WORKER)
        worker = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(worker)
        worker.ROOT = self.home / 'sd'
        return worker

    def test_live_trace_is_private_sanitized_and_survives_missing_result(self):
        # Simulate an abrupt exit in an isolated test launcher. No real worker or signal.
        marker = 'SecretSyntheticArgument'
        code = """import os, sys, time, subprocess, worker
worker.MEMORY_SAMPLE_SECONDS = .1
trace = worker.Trace('run')
child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(1.5)', sys.argv[1]],
                         start_new_session=True)
trace.attach(child.pid)
print(trace.stamp, child.pid, flush=True)
child.wait()
os._exit(0)
"""
        with subprocess.Popen([sys.executable, '-B', '-c', code, marker], cwd=HERE,
                              env=self.env, text=True, stdout=subprocess.PIPE) as proc:
            stamp, child = proc.stdout.readline().split()
            folder = self.home / 'sd/traces' / stamp
            samples = folder / 'samples.jsonl'
            for _ in range(50):
                if samples.read_bytes().count(b'\n') >= 2:
                    break
                time.sleep(.02)
            self.assertIsNone(proc.poll())
            rows = [json.loads(line) for line in samples.read_bytes().splitlines() if line.endswith(b'}')]
            self.assertGreaterEqual(len(rows), 2)
            launch, spawn = map(json.loads, (folder / 'launch.jsonl').read_bytes().splitlines())
            self.assertEqual((launch['event'], launch['process']['pid'], launch['process']['ppid']),
                             ('launch', proc.pid, os.getpid()))
            self.assertEqual(launch['boot_id'], Path('/proc/sys/kernel/random/boot_id').read_text().strip())
            self.assertEqual(dt.datetime.fromisoformat(launch['utc']).utcoffset(), dt.timedelta())
            self.assertEqual(spawn['process']['pid'], int(child))
            self.assertEqual(spawn['process']['ppid'], proc.pid)
            for sample in rows[:2]:
                data = {r['pid']: r for r in sample['processes']}
                self.assertEqual(set(data), {proc.pid, int(child)})
                self.assertEqual(sample['tree_rss_kib'], sum(r['rss_kib'] for r in data.values()))
                for origin in (launch, spawn):
                    identity = origin['process']
                    self.assertGreater(identity['start_ticks'], 0)
                    self.assertEqual(data[identity['pid']]['start_ticks'], identity['start_ticks'])
            self.assertEqual(proc.wait(timeout=5), 0)
        self.assertTrue(samples.exists())
        self.assertFalse((self.home / 'sd/runs' / stamp / 'result.json').exists())
        for path in [folder.parent, folder, *folder.iterdir()]:
            self.assertEqual(path.stat().st_mode & 0o077, 0)
            if path.is_file():
                self.assertNotIn(marker, path.read_text())
                self.assertNotIn(str(self.home), path.read_text())

    def test_trace_rotation_age_count_and_active_lock(self):
        worker = self.trace_module()
        worker.TRACE_BYTES = 1
        worker.TRACE_COUNT = 2
        trace = worker.Trace('run')
        try:
            for _ in range(5):
                trace.sample()
            self.assertEqual(sorted(p.name for p in trace.folder.iterdir()),
                             ['launch.jsonl', 'previous.jsonl', 'samples.jsonl'])
            os.utime(trace.folder, (1, 1))
            worker.prune_traces(trace.folder.parent)
            self.assertTrue(trace.folder.exists())
        finally:
            trace.close()
        worker.prune_traces(trace.folder.parent)
        self.assertFalse(trace.folder.exists())
        for _ in range(4):
            worker.Trace('tier').close()
        self.assertEqual(len(list(trace.folder.parent.iterdir())), 2)

    def test_unsafe_trace_root_is_not_used(self):
        root = self.home / 'sd/traces'
        root.parent.mkdir()
        root.symlink_to(self.log)
        trace = self.trace_module().Trace('run')
        trace.close()
        self.assertTrue(trace.disabled)
        self.assertEqual(list(self.log.iterdir()), [])

    def test_large_output_and_tier_input_are_bounded(self):
        import io
        worker = self.trace_module()
        worker.EVENT_BYTES = 32
        worker.REPORT_BYTES = 64
        raw = b'x' * 100000 + b'\n{}\n'
        dest, events = io.BytesIO(), []
        adapter = type('Fake', (), {'feed': staticmethod(events.append)})()
        self.assertTrue(worker.pump_output(io.BytesIO(raw), dest, adapter))
        self.assertEqual(dest.getvalue(), raw)
        self.assertEqual(events, [b'{}\n'])
        self.brief.write_bytes(raw)
        self.assertEqual(worker.report_text(self.brief), ('x' * 64, True))
        self.assertEqual(worker.report_text(self.brief, tail=True), (raw[-64:].decode(), True))
        self.brief.write_bytes(raw[-64:])
        for tail in (False, True):   # exactly at the bound, nothing is left out
            self.assertEqual(worker.report_text(self.brief, tail=tail), (raw[-64:].decode(), False))
        self.brief.write_bytes(raw)
        with self.assertRaises(worker.WorkerError):
            worker.read_brief(str(self.brief))
        for text in ['', 'x' * 100000, 'x' * 65535 + '\r\n\nend', '\n' * 150000, '\v\f\u2028x\r']:
            self.brief.write_text(text)
            self.assertEqual(worker.text_lines(self.brief), len(text.splitlines()))
        link = self.repo / 'external'
        link.symlink_to(self.brief)
        self.assertEqual(worker.text_lines(link), 0)

    def test_worker_receipt_and_trace_share_id(self):
        self.brief.write_text('SyntheticPrivateInput')
        code, receipt = self.run_role('lookup', '--no-fallback')
        self.assertEqual(code, 0)
        folder = self.home / 'sd/traces' / Path(receipt['run_dir']).name
        self.assertEqual([json.loads(line)['event'] for line in (folder / 'launch.jsonl').read_text().splitlines()],
                         ['launch', 'spawn'])
        self.assertIn('tree_rss_kib', json.loads((folder / 'samples.jsonl').read_text().splitlines()[0]))
        self.assertNotIn('SyntheticPrivateInput', ''.join(p.read_text() for p in folder.iterdir()))


    def test_each_run_records_the_memory_its_worker_used(self):
        self.set_available_mb(50000)
        code, out = self.run_role('lookup', env={'FAKE_MODE': 'tick'})
        self.assertEqual(code, 0)
        record = json.loads((Path(out['run_dir']) / 'result.json').read_text())['memory']
        self.assertGreaterEqual(record['peak_mb'], 1)
        self.assertGreaterEqual(record['samples'], 1)
        self.assertEqual((record['available_at_start_mb'], record['lowest_available_mb']), (50000, 50000))
        self.assertEqual(out['peak_memory_mb'], record['peak_mb'])
        code, summary = self.call('memory')
        self.assertEqual((code, summary['runs_measured'], summary['available_memory_mb']), (0, 1, 50000))
        self.assertEqual(summary['min_available_memory_mb'], FLOOR)
        self.assertEqual(summary['lowest_available_mb_during_a_run'], 50000)
        self.assertEqual(summary['by_vendor_and_access']['openai read'],
                         {'runs': 1, 'median_peak_mb': record['peak_mb'], 'highest_peak_mb': record['peak_mb']})

    def test_a_workers_memory_counts_what_it_started_even_in_another_session(self):
        import signal
        worker = self.trace_module()
        hold = 'import time; block = b"x" * (40 * 1024 * 1024); print("ready", flush=True); time.sleep(30)'
        parent = ('import subprocess, sys, time\n'
                  f'child = subprocess.Popen([sys.executable, "-c", {hold!r}], stdout=subprocess.PIPE,\n'
                  '                         start_new_session=True)\n'
                  'child.stdout.readline(); print(child.pid, flush=True); time.sleep(30)\n')
        process = subprocess.Popen([sys.executable, '-c', parent], stdout=subprocess.PIPE, text=True,
                                   start_new_session=True)
        child = None
        try:
            child = int(process.stdout.readline())
            self.assertGreaterEqual(worker.tree_memory_mb(process.pid), 40)
            self.assertLess(worker.tree_memory_mb(child), worker.tree_memory_mb(process.pid),
                            'the child alone is less than the tree that holds it')
        finally:
            for pid in filter(None, (child, process.pid)):
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            process.communicate(timeout=10)

    def start_role(self, role, *extra, env=None):
        return subprocess.Popen([sys.executable, '-B', str(WORKER), 'run', '--role', role, '--cwd', str(self.repo),
                                 '--brief-file', str(self.brief), *extra],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                env={**self.env, **(env or {})})

    def cancel_mid_run(self, role, cli, *extra, stop=None):
        """Start a worker whose stand-in CLI sleeps, stop the launcher once the CLI is running,
        and return the receipt."""
        import signal, time
        log = self.log / f'{cli}.json'
        if log.exists():
            log.unlink()
        running = self.start_role(role, *extra, env={'FAKE_MODE': 'sleep'})
        deadline = time.monotonic() + 15
        while not log.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        time.sleep(0.4)
        running.send_signal(stop or signal.SIGTERM)
        out = json.loads(running.communicate(timeout=20)[0])
        self.assertEqual(out['status'], 'cancelled')
        return out

    def test_a_cancelled_run_is_continued_once_without_spending_the_followup(self):
        first = self.cancel_mid_run('plan-attack', 'codex')
        self.assertTrue(first['session_id'])
        code, second = self.run_role('plan-attack', '--resume-run', first['run_dir'])
        self.assertEqual((code, second['attempt'], second.get('continued_cancelled_run')), (0, 1, True))
        argv = self.logged('codex')['argv']
        self.assertEqual(argv[argv.index('resume') + 1:][-2], first['session_id'])
        # The cancelled run cannot be continued twice, but the normal follow-up is still there.
        self.assertEqual(self.run_role('plan-attack', '--resume-run', first['run_dir'])[0], 2)
        code, third = self.run_role('plan-attack', '--resume-run', second['run_dir'])
        self.assertEqual((code, third['attempt']), (0, 2))
        self.assertNotIn('continued_cancelled_run', third)
        self.assertEqual(self.run_role('plan-attack', '--resume-run', third['run_dir'])[0], 2)

    def test_a_second_cancel_counts_and_other_interruptions_stay_unresumable(self):
        import signal
        first = self.cancel_mid_run('plan-attack', 'codex', stop=signal.SIGHUP)
        second = self.cancel_mid_run('plan-attack', 'codex', '--resume-run', first['run_dir'])
        self.assertEqual((second['attempt'], second.get('continued_cancelled_run')), (1, True))
        code, third = self.run_role('plan-attack', '--resume-run', second['run_dir'])
        self.assertEqual((code, third['attempt']), (0, 2))          # the second cancel spent the follow-up
        self.assertEqual(self.run_role('plan-attack', '--resume-run', third['run_dir'])[0], 2)
        timed_out = self.run_role('triage', '--timeout', '0.5', env={'FAKE_MODE': 'sleep'})[1]
        self.assertEqual(timed_out['status'], 'timeout')
        self.assertEqual(self.run_role('triage', '--resume-run', timed_out['run_dir'])[0], 2)

    # ---- the reservation behind a follow-up or a continuation

    def claims(self):
        return {path.name: path.read_text() for path in (self.home / 'sd').glob('*.claim')}

    def test_an_unused_denial_gives_the_followup_back_to_the_original_run_once(self):
        first = self.run_role('plan-attack')[1]
        code, denied = self.run_role('plan-attack', '--resume-run', first['run_dir'],
                                     env=self.codex_reply(self.REAL_CODEX, False))
        self.assertEqual((code, denied['status'], denied['attempt'], denied['followup_released'], self.claims()),
                         (1, 'limit_reached', 2, first['run_dir'], {}))
        # The denied record is not a second way in.
        code, out = self.run_role('plan-attack', '--resume-run', denied['run_dir'])
        self.assertEqual((code, out['status']), (2, 'blocked'))
        self.assertIn(first['run_dir'], out['message'])
        code, second = self.run_role('plan-attack', '--resume-run', first['run_dir'])
        self.assertEqual((code, second['status'], second['attempt']), (0, 'reported_complete', 2))
        self.assertNotIn('followup_released', second)
        spent = self.claims()
        self.assertEqual(list(spent), [f'resume-{first["session_id"]}.claim'])
        calls = self.calls('codex')
        for run in (first, denied, second):
            self.assertEqual(self.run_role('plan-attack', '--resume-run', run['run_dir'])[0], 2)
        self.assertEqual((self.calls('codex'), self.claims()), (calls, spent), 'a refusal leaves the claim alone')

    def test_a_denial_after_work_spends_the_followup(self):
        for role, reply, status in (('plan-attack', self.codex_reply(self.REAL_CODEX, True), 'limit_reached'),
                                    ('write', self.claude_reply(self.REAL_CLAUDE, True, edit='half.txt'), 'failed')):
            first = self.run_role(role)[1]
            code, out = self.run_role(role, '--resume-run', first['run_dir'], env=reply)
            self.assertEqual((code, out['status'], self.run_record(out)['followup_claim']), (1, status, 'spent'))
            self.assertNotIn('followup_released', out)
            self.assertIn(f'resume-{first["session_id"]}.claim', self.claims())
            for run in (first, out):
                self.assertEqual(self.run_role(role, '--resume-run', run['run_dir'])[0], 2)

    def costed_denial(self, cost, **change):
        """A Claude denial with no turns or tokens of its own, reporting `cost` for the session so far."""
        event = json.loads(self.claude_reply(self.REAL_CLAUDE, False)['FAKE_REPLY_CLAUDE'])['events'][0]
        return {'FAKE_REPLY_CLAUDE': json.dumps({'events': [{**event, 'total_cost_usd': cost, **change}]})}

    def test_what_a_claude_session_cost_before_does_not_spend_its_followup(self):
        finished = self.run_role('write')[1]
        self.assertEqual(self.run_record(finished)['reported_cost_usd'], 0.12)
        # A cancelled run left no cost to compare with; the denial's own zero counts are the evidence.
        for first, attempt in ((finished, 2), (self.cancel_mid_run('write', 'claude'), 1)):
            before = self.claims()
            code, denied = self.run_role('write', '--resume-run', first['run_dir'], env=self.costed_denial(0.12))
            record = self.run_record(denied)
            self.assertEqual((code, denied['status'], denied['attempt'], denied.get('followup_released'), self.claims()),
                             (1, 'limit_reached', attempt, first['run_dir'], before))
            self.assertEqual((record['no_work_verified'], record['followup_claim'], record['reported_cost_usd']),
                             (True, 'released', 0.12))
            code, second = self.run_role('write', '--resume-run', first['run_dir'])
            self.assertEqual((code, second['status'], second['attempt']), (0, 'reported_complete', attempt))
            self.assertEqual(self.run_role('write', '--resume-run', first['run_dir'])[0], 2)
            self.call('limits', '--clear', 'anthropic')

    def test_new_cost_or_any_other_sign_of_work_still_spends_a_claude_followup(self):
        used = {'input_tokens': 0, 'output_tokens': 0, 'cache_read_input_tokens': 7}
        for reply in (self.costed_denial(0.13), self.costed_denial('0.12'), self.costed_denial(0.12, usage=used),
                      self.costed_denial(0.12, num_turns=2),
                      self.costed_denial(0.12, permission_denials=[{'tool_name': 'Edit'}])):
            first = self.run_role('write')[1]
            code, out = self.run_role('write', '--resume-run', first['run_dir'], env=reply)
            record = self.run_record(out)
            self.assertEqual((code, out['status'], record['no_work_verified'], record['followup_claim']),
                             (1, 'failed', False, 'spent'), reply)
            self.assertNotIn('followup_released', out)
            self.assertIn(f'resume-{first["session_id"]}.claim', self.claims())
        # A first call has no earlier cost, so any cost at all is its own.
        code, out = self.run_role('write', env=self.costed_denial(0.12))
        self.assertEqual((code, out['status'], self.run_record(out)['no_work_verified']), (1, 'failed', False))
        self.assertEqual(self.call('limits')[1]['limited'], {})

    def test_an_unused_denial_gives_a_cancelled_run_its_continuation_back_once(self):
        first = self.cancel_mid_run('plan-attack', 'codex')
        denied = self.run_role('plan-attack', '--resume-run', first['run_dir'],
                               env=self.codex_reply(self.REAL_CODEX, False))[1]
        self.assertEqual((denied['status'], denied['attempt'], denied['followup_released'], self.claims()),
                         ('limit_reached', 1, first['run_dir'], {}))
        # Its record still has an attempt left on paper; it must not become an extra follow-up.
        self.assertEqual(self.run_role('plan-attack', '--resume-run', denied['run_dir'])[0], 2)
        code, second = self.run_role('plan-attack', '--resume-run', first['run_dir'])
        self.assertEqual((code, second['attempt'], second['continued_cancelled_run']), (0, 1, True))
        self.assertEqual(self.run_role('plan-attack', '--resume-run', first['run_dir'])[0], 2)
        code, third = self.run_role('plan-attack', '--resume-run', second['run_dir'])
        self.assertEqual((code, third['attempt']), (0, 2))
        self.assertEqual(sorted(self.claims()), sorted([f'continue-{first["session_id"]}.claim',
                                                        f'resume-{second["session_id"]}.claim']))

    def test_a_worker_that_could_not_start_leaves_the_followup_and_continuation_unused(self):
        cli = self.bin / 'codex'
        good = cli.read_text()
        # Answers every check, then removes its own interpreter line, so only the real start fails.
        breaks = good.replace("print('multi_agent on", "open(__file__, 'w').write('#!/nonexistent/python\\n'); print('multi_agent on")
        self.assertNotEqual(breaks, good)
        for first, attempt in ((self.run_role('plan-attack')[1], 2), (self.cancel_mid_run('plan-attack', 'codex'), 1)):
            calls, before = self.calls('codex'), self.claims()
            cli.write_text(breaks)
            code, out = self.run_role('plan-attack', '--resume-run', first['run_dir'])
            self.assertEqual((code, out['status'], self.claims(), self.calls('codex')), (2, 'blocked', before, calls))
            self.assertIn('No such file', out['message'])
            cli.write_text(good)
            code, out = self.run_role('plan-attack', '--resume-run', first['run_dir'])
            self.assertEqual((code, out['attempt']), (0, attempt))
            self.assertEqual(self.run_role('plan-attack', '--resume-run', first['run_dir'])[0], 2)

    def test_a_competing_resume_is_refused_and_does_not_free_the_running_ones_claim(self):
        import signal
        first = self.run_role('plan-attack')[1]
        (self.log / 'codex.json').unlink()
        names = str(self.log / 'pids.json')
        note = ('import json, os\n'
                f'with open({names + ".tmp"!r}, "w") as f:\n'
                '    json.dump({"leader": os.getpid(), "guardian": os.getppid()}, f)\n'
                f'os.rename({names + ".tmp"!r}, {names!r})\n')
        running = self.start_role('plan-attack', '--resume-run', first['run_dir'],
                                  env={'FAKE_MODE': 'sleep', 'FAKE_DO': note})
        self.addCleanup(running.communicate)
        self.addCleanup(running.kill)
        pids = self.pids(self.log)
        self.assertEqual(self.running(pids), ['leader', 'guardian'])
        held = self.claims()
        self.assertEqual(list(held), [f'resume-{first["session_id"]}.claim'])
        code, out = self.run_role('plan-attack', '--resume-run', first['run_dir'])
        self.assertEqual((code, out['message']), (2, 'This session already used or reserved its one follow-up.'))
        self.assertEqual((self.claims(), self.calls('codex')), (held, 2))
        # Killed outright, the launcher proves nothing about the work, so the claim stays.
        running.send_signal(signal.SIGKILL)
        running.communicate(timeout=15)
        # Its guardian stops the stand-in. Nothing here signals by name or path, which could match other processes.
        self.wait_for(lambda: not self.running(pids), 'the guardian to stop the stand-in and exit')
        self.assertEqual(self.run_role('plan-attack', '--resume-run', first['run_dir'])[0], 2)
        self.assertEqual(self.claims(), held)

    def test_a_resume_path_that_cannot_be_resolved_is_blocked_before_anything_is_claimed(self):
        first = self.run_role('plan-attack')[1]
        loop, alias = self.home / 'loop', self.home / 'latest'
        loop.symlink_to(loop)
        alias.symlink_to(first['run_dir'])
        runs = sorted((self.home / 'sd/runs').iterdir())
        for given in ('~no_such_user_p1_xxyyzz/run', str(loop), str(loop / 'run')):
            self.assertEqual(self.run_role('plan-attack', '--resume-run', given), (2, {
                'status': 'blocked', 'message': 'Cannot resolve the --resume-run path. Pass the exact run directory '
                                                'of the earlier call.'}), given)
            self.assertEqual((self.claims(), self.calls('codex'), sorted((self.home / 'sd/runs').iterdir())),
                             ({}, 1, runs), given)
        # The follow-up is still there, and a good alias still leads to it.
        code, second = self.run_role('plan-attack', '--resume-run', '~/latest')
        self.assertEqual((code, second['status'], second['attempt']), (0, 'reported_complete', 2))
        self.assertEqual(self.run_record(second)['resume_run'], os.path.realpath(first['run_dir']))
        self.assertEqual(list(self.claims()), [f'resume-{first["session_id"]}.claim'])

    def test_a_claim_is_returned_only_before_the_launch_and_only_by_its_owner(self):
        worker = self.trace_module()
        worker.ROOT.mkdir(parents=True)
        path = worker.ROOT / 'resume-s1.claim'
        for error in (RuntimeError, KeyboardInterrupt):                 # while preparing: nothing started
            with self.assertRaises(error), worker.followup_claim('s1'):
                self.assertTrue(path.exists())
                raise error
            self.assertFalse(path.exists())
        with self.assertRaises(FileNotFoundError), worker.followup_claim('s1') as claim, claim.launch():
            raise FileNotFoundError('no such CLI')
        self.assertFalse(path.exists())
        with self.assertRaises(KeyboardInterrupt), worker.followup_claim('s1') as claim, claim.launch():
            raise KeyboardInterrupt                                      # mid-start: it may be running
        self.assertTrue(path.exists())
        path.unlink()
        with self.assertRaises(OSError), worker.followup_claim('s1') as claim:
            with claim.launch():
                pass
            raise OSError('the disk filled while the worker ran')
        self.assertTrue(path.exists(), 'an error after the start keeps the claim')
        path.unlink()
        with worker.followup_claim('s1') as claim:                       # someone else's file is not removed
            path.write_text(json.dumps({'pid': 1, 'token': 'another command'}))
            claim.release()
        self.assertEqual(json.loads(path.read_text()), {'pid': 1, 'token': 'another command'})
        with worker.followup_claim(None) as claim, claim.launch():       # a first call reserves nothing
            pass
        self.assertEqual([p.name for p in worker.ROOT.glob('*.claim')], ['resume-s1.claim'])

    def test_a_guardian_that_dies_without_a_word_keeps_the_claim_and_a_refused_start_returns_it(self):
        worker = self.trace_module()
        worker.ROOT.mkdir(parents=True)
        path, began = worker.ROOT / 'resume-s1.claim', self.log / 'began'

        def start(*cmd):
            with worker.followup_claim('s1') as claim, claim.launch():
                worker.GuardedProcess(list(cmd), cwd=self.repo, env=self.env)

        with self.assertRaises(FileNotFoundError):
            start(str(self.bin / 'absent'))
        self.assertFalse(path.exists())
        # Starts the CLI, then dies before it can say so.
        worker.GUARDIAN = Path(self.tmp.name) / 'silent.py'
        worker.GUARDIAN.write_text('import json, socket, subprocess, sys\n'
                                   'control = socket.socket(fileno=int(sys.argv[1]))\n'
                                   'subprocess.run(json.loads(control.makefile("rb").readline())["cmd"])\n')
        with self.assertRaises(worker.WorkerError) as caught:
            start(sys.executable, '-c', f'open({str(began)!r}, "w").close()')
        self.assertEqual(str(caught.exception), (
            'The worker guardian ended without saying whether the worker started. Inspect --cwd first; a '
            'follow-up or continuation this run reserved counts as used.'))
        self.assertEqual((began.exists(), path.exists()), (True, True))

    @unittest.skipIf(os.getuid() == 0, 'root can read everything')
    def test_a_resume_refused_for_overlap_or_an_unreadable_start_keeps_its_followup(self):
        first = self.run_role('write')[1]
        job, _, log = self.start_writer('busy', cwd=self.repo, mode='sleep')
        self.wait_for((log / 'claude.json').exists, 'the other writer')
        secret = self.repo / 'secret.txt'
        secret.write_text('x')
        secret.chmod(0)
        # The directory is claimed before it is read, so the other writer is the reason given.
        code, out = self.run_role('write', '--resume-run', first['run_dir'])
        self.assertEqual((code, out, self.claims()), (2, self.overlap_message(self.repo, self.repo), {}))
        job.terminate()
        self.assertEqual(json.loads(job.communicate(timeout=20)[0])['status'], 'cancelled')
        code, out = self.run_role('write', '--resume-run', first['run_dir'])
        self.assertEqual((code, out['status'], self.claims(), self.calls('claude')), (2, 'blocked', {}, 1))
        self.assertIn('secret.txt: Permission denied', out['message'])
        secret.chmod(0o600)
        code, out = self.run_role('write', '--resume-run', first['run_dir'])
        self.assertEqual((code, out['status'], out['attempt']), (0, 'reported_complete', 2))
        self.assertEqual(list(self.claims()), [f'resume-{first["session_id"]}.claim'])

    def test_a_cancelled_claude_run_keeps_a_session_to_continue(self):
        import uuid
        plain = self.run_role('plan')[1]
        argv = self.logged('claude')['argv']
        named = argv[argv.index('--session-id') + 1]
        uuid.UUID(named)
        self.assertNotIn('--resume', argv)
        first = self.cancel_mid_run('diagnose-local', 'claude')
        argv = self.logged('claude')['argv']
        self.assertEqual(first['session_id'], argv[argv.index('--session-id') + 1])
        code, second = self.run_role('diagnose-local', '--resume-run', first['run_dir'])
        self.assertEqual((code, second['attempt'], second.get('continued_cancelled_run')), (0, 1, True))
        argv = self.logged('claude')['argv']
        self.assertEqual(argv[argv.index('--resume') + 1], first['session_id'])
        self.assertNotIn('--session-id', argv)
        cancelled_google = self.cancel_mid_run('map', 'agy')
        self.assertEqual(self.run_role('map', '--resume-run', cancelled_google['run_dir'])[0], 2)

    # ---- a worker's processes end with its run

    def start_writer(self, name, role='write', cwd=None, mode='stubborn', pool='tests'):
        """A writer in a directory of its own, with a log of its own. Returns (launcher, cwd, log)."""
        log = self.log / name
        log.mkdir()
        if cwd is None:
            cwd = Path(self.tmp.name) / name
            cwd.mkdir()
        if role == 'build-new':
            cwd = Path(self.call('scratch', '--from', str(cwd), '--empty')[1]['scratch'])
        job = subprocess.Popen([sys.executable, '-B', str(WORKER), 'run', '--role', role, '--cwd', str(cwd),
                                '--brief-file', str(self.brief), '--no-fallback'], text=True,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               env={**self.env, 'FAKE_MODE': mode, 'FAKE_LOG': str(log), 'SD_POOL': pool})
        self.addCleanup(job.communicate)
        self.addCleanup(job.kill)
        return job, cwd, log

    def wait_for(self, condition, what, seconds=15):
        deadline = time.monotonic() + seconds
        while not condition():
            self.assertLess(time.monotonic(), deadline, f'gave up waiting: {what}')
            time.sleep(0.02)

    def pids(self, log):
        self.wait_for((log / 'pids.json').exists, 'the stand-in CLI to start')
        return json.loads((log / 'pids.json').read_text())

    @staticmethod
    def running(pids):
        found = []
        for name, pid in pids.items():
            try:
                state = Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()[0]
            except OSError:
                continue
            if state not in 'ZX':
                found.append(name)
        return found

    def test_a_killed_launcher_leaves_no_writer_behind_and_its_locks_last_until_then(self):
        jobs = [self.start_writer(role, role) for role in ('write', 'write-realism', 'build-new')]
        jobs.append(self.start_writer('early exit', mode='stray'))
        pids = [self.pids(log) for _, _, log in jobs]
        self.wait_for(lambda: 'leader' not in self.running(pids[3]), 'the leader that exits early')
        began = time.monotonic()
        for job, _, _ in jobs:
            job.kill()
            job.wait()
        # One TERM-proof writer is still being stopped, so its directory and its slot are still taken.
        cwd = jobs[0][1]
        self.assertIn('child', self.running(pids[0]))
        code, out = self.run_role('write', cwd=cwd, env={'SD_POOL': 'another'})
        self.assertEqual((code, out), (2, self.overlap_message(cwd, cwd)))
        env = self.roles_file(lambda data: data['limits'].update(workers_per_orchestrator=1))
        self.assertEqual(self.run_role('lookup', env=env)[0], 2)
        self.wait_for(lambda: not any(map(self.running, pids)), 'every process to end')
        self.assertEqual(self.run_role('lookup', env=env)[0], 0)
        time.sleep(max(0, 7 - (time.monotonic() - began)))
        for _, folder, log in jobs:
            self.assertFalse((folder / 'late.txt').exists(), log.name)
            code, out = self.run_role('build-new' if log.name == 'build-new' else 'write', cwd=folder)
            self.assertEqual((code, out['status']), (0, 'reported_complete'), log.name)

    def test_unreadable_proc_entries_do_not_keep_the_other_groups_from_being_stopped(self):
        import io, signal
        from types import SimpleNamespace
        from unittest import mock
        spec = importlib.util.spec_from_file_location('guardian_under_test', HERE / 'guardian.py')
        guardian = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guardian)

        def entry(state, group, session, threads=1):
            return f'1 (a ) b) {state} 1 {group} {session} {"0 " * 13}{threads} 0 0'.encode()

        # Session 70 has groups 70 and 72; every kind of bad entry comes before, between and after them.
        entries = {'10': b'', '11': b'11 (cut', '12': b'12 (cut)', '13': b'13 (cut) S 1 70', '14': b'14 (cut) Z 1 70 70',
                   '70': entry('S', 70, 70), '15': b'15 (odd) S 1 x 70', '16': FileNotFoundError(),
                   '17': ProcessLookupError(), '72': entry('Z', 72, 70, threads=2), '73': entry('Z', 73, 70),
                   '80': entry('S', 80, 80), '18': b''}
        sent = []

        def read(path, _mode):
            found = entries[path.split('/')[2]]
            if isinstance(found, OSError):
                raise found
            return io.BytesIO(found)

        def kill(group, number):
            sent.append((group, number))
            entries.pop(str(group), None)

        with (mock.patch.object(guardian, 'open', read, create=True),
              mock.patch.object(guardian, 'os', SimpleNamespace(listdir=lambda _: ['self', *entries], killpg=kill)),
              mock.patch.object(guardian, 'time', SimpleNamespace(monotonic=lambda: 0.0, sleep=self.fail))):
            self.assertEqual(guardian.live_groups(70), {70, 72})
            guardian.end_session(70)
        self.assertEqual((sorted(sent[:2]), sent[2:]),
                         ([(70, signal.SIGTERM), (72, signal.SIGTERM)], [(70, signal.SIGKILL)]))

    def test_the_slot_of_a_killed_launcher_is_labelled_with_its_next_holder_only(self):
        folder = self.pool_dir()
        label = folder / 'worker-0.lock'
        killed = self.start_role('lookup', env={'FAKE_MODE': 'sleep'})
        self.wait_for((self.log / 'codex.json').exists, 'the launcher to be killed')
        killed.kill()
        killed.communicate(timeout=15)
        self.assertEqual(json.loads(label.read_text())['pid'], killed.pid, 'a killed launcher leaves its label')
        worker = self.trace_module()
        worker.utc_now = lambda: '2026-01-02T03:04:05+00:00'
        holder = {'role': 'triage', 'vendor': 'openai', 'model': 'a-model', 'cwd': str(self.repo)}
        shown = {**holder, 'since_utc': '2026-01-02T03:04:05+00:00', 'pid': os.getpid()}
        # One slot, so it has to be the same one; free once the guardian has stopped the worker.
        with worker.worker_slot(15, {'dir': folder, 'source': 'SD_POOL'}, 1, None, None, holder):
            self.assertEqual(self.call('status')[1]['this_pool']['running'], [shown])
            self.assertEqual(json.loads(label.read_text()),
                             {**shown, 'pid_started': worker.process_info(os.getpid())[2]})
        self.assertEqual(label.read_text(), '')

    def test_repeated_stop_signals_do_not_cut_the_cleanup_short(self):
        import signal
        # A test run started in the background may ignore SIGINT, and the launcher would inherit that.
        self.addCleanup(signal.signal, signal.SIGINT, signal.signal(signal.SIGINT, signal.default_int_handler))
        stops = (signal.SIGTERM, signal.SIGINT, signal.SIGHUP)
        jobs = [self.start_writer(stop.name, role) for stop, role in
                zip(stops, ('write', 'write-realism', 'build-new'))]
        pids = [self.pids(log) for _, _, log in jobs]
        began = time.monotonic()
        for pause in (0.5, 0.5, 0):
            for (job, _, _), stop in zip(jobs, stops):
                job.send_signal(stop)
            time.sleep(pause)
        for (job, cwd, log), processes in zip(jobs, pids):
            stdout, stderr = job.communicate(timeout=20)
            self.assertEqual((job.returncode, stderr), (1, ''), log.name)
            out = json.loads(stdout)
            result = self.run_record(out)
            self.assertEqual((out['status'], result['status'], result['returncode']),
                             ('cancelled', 'cancelled', -9), log.name)
            self.assertEqual(self.running(processes), [], log.name)
        time.sleep(max(0, 7 - (time.monotonic() - began)))
        for _, cwd, log in jobs:
            self.assertFalse((cwd / 'late.txt').exists(), log.name)
        self.assertEqual(self.run_role('write', cwd=jobs[0][1])[1]['status'], 'reported_complete')

    def test_a_stop_signal_after_the_worker_ended_does_not_lose_its_result(self):
        self.git('init', '-q')
        link = self.tools / 'git'
        real = os.readlink(link)
        link.unlink()
        link.write_text(f'#!{sys.executable}\nimport os, sys, time\n'
                        f'if os.path.exists({str(self.repo / "made_by_writer.txt")!r}):\n'
                        f'    open({str(self.log / "slow-git")!r}, "w"); time.sleep(1.5)\n'
                        f'os.execv({real!r}, ["git", *sys.argv[1:]])\n')
        link.chmod(0o700)
        job, _, _ = self.start_writer('late stop', cwd=self.repo, mode='write')
        self.wait_for((self.log / 'slow-git').exists, 'the check of what the writer changed')
        job.terminate()
        out = json.loads(job.communicate(timeout=20)[0])
        self.assertEqual((job.returncode, out['status'], out['changed_paths']),
                         (0, 'reported_complete', ['made_by_writer.txt']))

    def test_a_stop_signal_during_the_cleanup_keeps_the_limit_that_ended_the_run(self):
        import signal
        asked = self.log / 'asked-to-stop'
        # The stand-in notes the terminate signal and carries on, so the cleanup lasts its three seconds.
        note = f'import signal; signal.signal(signal.SIGTERM, lambda *_: open({str(asked)!r}, "w").close())'
        for role, flags, mode, status in (('write', ('--timeout', '1'), 'sleep', 'timeout'),
                                          ('triage', ('--max-steps', '5'), 'steps', 'step_limit')):
            asked.unlink(missing_ok=True)
            job = self.start_role(role, *flags, env={'FAKE_MODE': mode, 'FAKE_DO': note})
            self.addCleanup(job.kill)
            self.wait_for(asked.exists, 'the launcher to stop the worker')
            for number in (signal.SIGTERM, signal.SIGHUP):
                job.send_signal(number)
                time.sleep(0.2)
            self.assertIsNone(job.poll(), 'the signals should have arrived during the cleanup')
            stdout, stderr = job.communicate(timeout=20)
            out = json.loads(stdout)
            result = self.run_record(out)
            self.assertEqual((job.returncode, stderr, out['status'], result['status'], result['returncode']),
                             (1, '', status, status, -9))
            code, refused = self.run_role(role, '--resume-run', out['run_dir'])
            self.assertEqual((code, refused['message']),
                             (2, 'Inspect the interrupted run before a fresh, explicitly budgeted handoff.'))

    def test_a_stop_signal_while_leftovers_are_stopped_does_not_make_a_finished_run_a_free_cancel(self):
        job, cwd, log = self.start_writer('stray stop', mode='stray')
        pids = self.pids(log)
        self.wait_for(lambda: 'leader' not in self.running(pids), 'the worker to exit')
        time.sleep(0.5)   # past the guardian's report, well inside its three seconds for the child
        self.assertEqual(self.running(pids), ['child', 'guardian'])
        job.terminate()
        stdout, stderr = job.communicate(timeout=20)
        out = json.loads(stdout)
        self.assertEqual((job.returncode, stderr, out['status'], self.run_record(out)['returncode']),
                         (0, '', 'reported_complete', 0))
        self.assertEqual((self.running(pids), (cwd / 'late.txt').exists()), ([], False))
        # So going on with it is the one follow-up, not a free continuation.
        code, second = self.run_role('write', '--resume-run', out['run_dir'], cwd=cwd)
        self.assertEqual((code, second['attempt']), (0, 2))
        self.assertNotIn('continued_cancelled_run', second)

    def test_a_stop_signal_before_the_guardian_reports_an_exit_does_not_make_it_a_free_cancel(self):
        import signal
        # The stand-in pauses its guardian, so its own exit cannot be reported until the test allows it.
        self.env['FAKE_DO'] = textwrap.dedent(f"""
            import json, os, signal
            pids, name = {{'leader': os.getpid(), 'guardian': os.getppid()}}, {str(self.log / 'late report/pids.json')!r}
            with open(name + '.tmp', 'w') as f:
                json.dump(pids, f)
            os.rename(name + '.tmp', name)
            os.kill(pids['guardian'], signal.SIGSTOP)
            """)
        job, cwd, log = self.start_writer('late report', mode='write')
        del self.env['FAKE_DO']
        pids = self.pids(log)

        def state(name):
            return Path(f'/proc/{pids[name]}/stat').read_text().rsplit(')', 1)[1].split()[0]
        try:
            self.wait_for(lambda: (state('leader'), state('guardian')) == ('Z', 'T'), 'an exit nobody has reported')
            job.terminate()
            time.sleep(0.5)   # for the launcher's request to reach the guardian's socket
            self.assertIsNone(job.poll(), 'the launcher should be waiting for the guardian')
        finally:
            os.kill(pids['guardian'], signal.SIGCONT)
        stdout, stderr = job.communicate(timeout=20)
        out = json.loads(stdout)
        self.assertEqual((job.returncode, stderr, out['status'], self.run_record(out)['returncode']),
                         (0, '', 'reported_complete', 0))
        self.assertEqual((self.running(pids), (cwd / 'made_by_writer.txt').read_text()), ([], 'x'))
        code, second = self.run_role('write', '--resume-run', out['run_dir'], cwd=cwd)
        self.assertEqual((code, second['attempt']), (0, 2))
        self.assertNotIn('continued_cancelled_run', second)

    def test_what_a_finished_writer_left_running_is_stopped_before_its_receipt(self):
        job, cwd, log = self.start_writer('stray', mode='stray')
        pids = self.pids(log)
        out = json.loads(job.communicate(timeout=20)[0])
        self.assertEqual((job.returncode, out['status'], self.run_record(out)['returncode']),
                         (0, 'reported_complete', 0))
        self.assertEqual(self.running(pids), [])
        self.assertFalse((cwd / 'late.txt').exists())

    def test_a_guarded_process_behaves_like_a_plain_one(self):
        import signal
        worker = self.trace_module()
        pipes = {'stdin': subprocess.PIPE, 'stdout': subprocess.PIPE}
        lock = (self.log / 'held.lock').open('w')
        self.addCleanup(lock.close)

        def guarded(*cmd):
            return worker.GuardedProcess(list(cmd), cwd=self.repo, env=self.env, locks=[lock], **pipes)

        def finish(process, data=b''):
            process.stdin.write(data)
            process.stdin.close()
            with process.stdout:
                output = process.stdout.read()
            return process.wait(), output

        for script, code in (('exit 7', 7), ('kill -KILL $$', -9), ('kill -TERM $$', -15)):
            self.assertEqual(finish(guarded('/bin/sh', '-c', script)), (code, b''), script)
        self.assertEqual(finish(guarded('/bin/cat'), b'x' * 30000), (0, b'x' * 30000))
        # Same directory, environment, signal state and open files as without the guardian.
        show = (f'import os, re; print(os.getcwd(), [os.environ.get(key) for key in {sorted(self.env)!r}],'
                ' len(os.environ), os.getsid(0) == os.getpid(),'
                ' sorted(os.listdir("/proc/self/fd")), re.findall("Sig(?:Blk|Ign|Cgt).*", open("/proc/self/status").read()))')
        plain = subprocess.Popen([sys.executable, '-c', show], cwd=self.repo, env=self.env,
                                 start_new_session=True, **pipes)
        self.assertEqual(finish(guarded(sys.executable, '-c', show)), finish(plain))
        with self.assertRaises(FileNotFoundError) as caught:
            guarded(str(self.bin / 'absent'))
        self.assertEqual(caught.exception.filename, str(self.bin / 'absent'))
        # A guardian that is itself killed: the launcher stops the worker in its place.
        process = guarded('/bin/sh', '-c', '/bin/sleep 30 & echo $!; wait')
        pids = {'leader': process.pid, 'child': int(process.stdout.readline())}
        process.guardian.send_signal(signal.SIGKILL)
        self.assertEqual((process.wait(timeout=10), self.running(pids)), (-9, []))
        finish(process)

    # ---- one writer to a directory

    def overlap_message(self, theirs, mine):
        return {'status': 'blocked', 'message': (
            f'Another writer is still running in {theirs.resolve()}, which overlaps {mine.resolve()}; no worker '
            'was started and no attempt was used. Wait for it to finish, or give this writer a worktree of its own.')}

    def test_writers_may_not_overlap_in_any_pool_while_others_run_beside_them(self):
        base = Path(self.tmp.name)
        child, beside, alias = self.repo / 'sub', base / 'repo-two', base / 'alias'
        child.mkdir()
        beside.mkdir()
        alias.symlink_to(self.repo)
        job, _, log = self.start_writer('first', cwd=self.repo, mode='sleep')
        self.wait_for((log / 'claude.json').exists, 'the first writer')
        for cwd in (self.repo, alias, alias / 'sub', child, base):
            for role, pool in (('write', 'tests'), ('write-realism', 'another')):
                code, out = self.run_role(role, cwd=cwd, env={'SD_POOL': pool})
                self.assertEqual((code, out), (2, self.overlap_message(self.repo, cwd)), (role, cwd))
        self.assertEqual((self.calls('claude'), self.calls('codex')), (0, 0))
        self.assertEqual(self.run_role('write', cwd=beside)[1]['status'], 'reported_complete')
        self.assertEqual(self.run_role('lookup')[1]['status'], 'reported_complete')
        self.assertIsNone(job.poll(), 'the first writer should have been running all along')
        job.terminate()
        self.assertEqual(json.loads(job.communicate(timeout=20)[0])['status'], 'cancelled')
        self.assertEqual(self.run_role('write', cwd=child)[1]['status'], 'reported_complete')

    def test_only_one_of_many_simultaneous_claims_on_a_directory_wins(self):
        deep = self.repo / 'a/b'
        deep.mkdir(parents=True)
        code = ('import sys, pathlib, worker\nprint("ready", flush=True); sys.stdin.readline()\n'
                'try:\n    claim = worker.claim_root(pathlib.Path(sys.argv[1]).resolve())\n'
                '    print("claimed", flush=True)\nexcept worker.WorkerError:\n    print("refused", flush=True)\n'
                'sys.stdin.readline()\n')
        for _ in range(3):   # the claims left by one round's dead processes do not stop the next
            jobs = [subprocess.Popen([sys.executable, '-B', '-c', code, str(root)], cwd=HERE, env=self.env, text=True,
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE)
                    for root in (self.repo, deep, deep.parent) * 3]
            for job in jobs:
                self.assertEqual(job.stdout.readline(), 'ready\n')
            for job in jobs:
                job.stdin.write('go\n')
                job.stdin.flush()
            answers = sorted(job.stdout.readline() for job in jobs)
            for job in jobs:
                job.kill()
                job.communicate()
            self.assertEqual(answers, ['claimed\n'] + ['refused\n'] * 8)

    def test_a_queued_worker_starts_when_a_slot_frees_and_reports_the_wait(self):
        import time
        held = self.hold_slots()
        queued = self.start_role('lookup', '--wait-for-slot', '20')
        time.sleep(1.2)
        self.assertIsNone(queued.poll(), 'the job should still be waiting')
        self.assertFalse((self.log / 'codex.json').exists(), 'no worker starts before a slot is free')
        held.pop().close()
        out = json.loads(queued.communicate(timeout=30)[0])
        self.assertEqual((queued.returncode, out['status']), (0, 'reported_complete'))
        self.assertGreaterEqual(out['waited_for_slot_seconds'], 1.0)
        self.assertLess(out['elapsed_seconds'], out['waited_for_slot_seconds'] + 5)
        for handle in held:
            handle.close()
        self.assertEqual(self.run_role('lookup')[1]['waited_for_slot_seconds'], 0)

    def test_a_wait_that_runs_out_blocks_names_the_wait_and_uses_no_followup(self):
        _, first = self.run_role('plan-attack')
        held = self.hold_slots()
        code, out = self.run_role('plan-attack', '--resume-run', first['run_dir'], '--wait-for-slot', '1.5')
        self.assertEqual((code, out['status']), (2, 'blocked'))
        self.assertIn('waiting 1.5 seconds', out['message'])
        for handle in held:
            handle.close()
        # The follow-up was not spent by the job that never got a slot.
        self.assertEqual(self.run_role('plan-attack', '--resume-run', first['run_dir'])[0], 0)

    def test_wait_is_bounded_checked_first_and_other_blocks_do_not_queue(self):
        import time
        for value in ('7201', '-1', 'nan'):
            code, out = self.run_role('lookup', '--wait-for-slot', value)
            self.assertEqual((code, out['status']), (2, 'blocked'), value)
            self.assertIn('--wait-for-slot', out['message'])
        self.assertFalse((self.log / 'codex.json').exists())
        held = self.hold_slots()
        began = time.monotonic()
        code, out = self.run_role('nope', '--wait-for-slot', '30')      # blocked for another reason
        self.assertEqual(code, 2)
        self.assertEqual(self.run_role('lookup', '--wait-for-slot', '30', '--require-file', 'missing.txt')[0], 2)
        self.assertLess(time.monotonic() - began, 10, 'a job that cannot run must not wait for a slot first')
        for handle in held:
            handle.close()

    def test_a_queued_worker_stops_cleanly_when_terminated(self):
        import signal, time
        held = self.hold_slots()
        queued = self.start_role('lookup', '--wait-for-slot', '600')
        time.sleep(1.0)
        queued.send_signal(signal.SIGTERM)
        out = json.loads(queued.communicate(timeout=15)[0])
        self.assertEqual((queued.returncode, out['status']), (2, 'blocked'))
        self.assertIn('Stopped while waiting', out['message'])
        self.assertFalse((self.log / 'codex.json').exists())
        for handle in held:
            handle.close()

    def test_missing_cli_blocks_and_roles_reports_it(self):
        (self.bin / 'agy').unlink()
        code, out = self.run_role('map')
        self.assertEqual((code, out['status']), (2, 'blocked'))
        _, table = self.call('roles')
        by_name = {row['role']: row for row in table['roles']}
        self.assertFalse(by_name['map']['available'])
        self.assertTrue(by_name['write']['available'])
        self.assertFalse(by_name['exercise']['available'])
        _, panel = self.call('panel', '--tier', 'large')
        self.assertEqual(panel['empty_seats'], ['review-google'])

    def test_offline_discovery_sees_only_the_fakes(self):
        for name in ('claude', 'codex', 'agy'):
            self.assertEqual(shutil.which(name, path=self.env['PATH']), str(self.bin / name))
            (self.bin / name).unlink()
        _, table = self.call('roles')
        self.assertEqual(table['cli_present'], {'anthropic': False, 'openai': False, 'google': False})
        _, panel = self.call('panel', '--tier', 'large')
        self.assertEqual(sorted(panel['empty_seats']), ['review-anthropic-light', 'review-google', 'review-openai-light'])

    def test_each_tier_and_author_gets_its_own_review_seats(self):
        # Fails if a tier borrows another's seats, or OpenAI's medium work is reviewed by OpenAI.
        haiku, sol, helium = 'review-anthropic-light', 'review-openai-light', 'review-google-light'
        full = ['review-anthropic', 'review-openai', 'review-google']
        table = json.loads((SKILL / 'roles.json').read_text())['roles']
        for author in ('anthropic', 'openai', 'google'):
            expected = {'small': [], 'medium': [haiku, helium] if author == 'openai' else [haiku, sol],
                        'medium-wide': [haiku, sol, helium], 'large': [haiku, sol, 'review-google'], 'critical': full}
            for tier, seats in expected.items():
                code, plan = self.call('panel', '--tier', tier, '--author-vendor', author)
                self.assertEqual((code, plan['seats']), (0, seats), (tier, author))
                self.assertEqual([(table[seat]['vendor'], table[seat]['access']) for seat in seats],
                                 [(seat.split('-')[1], 'read') for seat in seats], (tier, author))

    def test_panel_refuses_a_role_table_without_its_seats(self):
        # The installer never writes roles.json, so a new launcher can meet an older table.
        older = self.roles_file(lambda d: d['roles'].pop('review-anthropic-light'))
        code, out = self.call('panel', '--tier', 'medium', env=older)
        self.assertEqual((code, out['status']), (2, 'blocked'))
        self.assertIn('no entry for review-anthropic-light', out['message'])
        self.assertEqual(self.call('panel', '--tier', 'critical', env=older)[0], 0)

    # ---- labels: what the caller records about a run

    LABELS = {'task_id': 'task-7', 'checkpoint': 'a1b2c3d', 'panel_id': 'task-7.review-1', 'tag': 'eval-1',
              'review_tier': 'large', 'author_vendor': 'openai'}
    LABEL_FLAGS = ('--task-id', 'task-7', '--checkpoint', 'a1b2c3d', '--panel-id', 'task-7.review-1',
                   '--tag', 'eval-1', '--review-tier', 'large', '--author-vendor', 'openai')

    def labels_in(self, out):
        """The labels in the receipt, request.json and result.json of one run, which must agree."""
        folder = Path(out['run_dir'])
        sources = [out, *(json.loads((folder / name).read_text()) for name in ('request.json', 'result.json'))]
        found = [{key: source[key] for key in self.LABELS if key in source} for source in sources]
        self.assertEqual(found, [found[0]] * 3)
        return found[0]

    def test_labels_are_recorded_in_all_three_places_and_absent_when_not_given(self):
        code, out = self.run_role('review-openai', *self.LABEL_FLAGS)
        self.assertEqual((code, self.labels_in(out)), (0, self.LABELS))
        record = self.run_record(out)
        self.assertEqual((record['identity']['vendor'], record['attempt'], record['author_vendor']),
                         ('openai', 1, 'openai'))
        seen = self.logged('codex')
        self.assertNotIn('task-7', seen['stdin'] + ' '.join(seen['argv']), 'labels are not sent to the vendor')
        code, out = self.run_role('review-openai')
        self.assertEqual((code, self.labels_in(out)), (0, {}))
        code, out = self.run_role('review-openai', '--task-id', 'a' * 64)
        self.assertEqual((code, self.labels_in(out)), (0, {'task_id': 'a' * 64}))

    def test_a_label_that_is_not_a_plain_token_is_refused_without_repeating_it(self):
        token = 'gh' + 'p_' + 'Zq9' * 12
        for value in ('', ' ', 'two words', 'a\n', 'a\tb', 'a\x1b[0m', 'a\u00e9', '/projects/example/x', 'a/b', 'a\\b', '..',
                      'example' + chr(64) + 'example.invalid', 'a' * 65, token, 'task.' + token):
            for flag in ('--task-id', '--checkpoint', '--panel-id', '--tag'):
                for command in (('run', '--role', 'lookup', '--cwd', str(self.repo), '--brief-file', str(self.brief)),
                                ('panel', '--tier', 'large')):
                    done = subprocess.run([sys.executable, '-B', str(WORKER), *command, f'{flag}={value}'],
                                          capture_output=True, text=True, env=self.env)
                    self.assertEqual((done.returncode, done.stdout), (2, ''), (command[0], flag, value))
                    self.assertIn(f'argument {flag}: ', done.stderr)
                    if len(value) > 2:
                        self.assertNotIn(value, done.stderr)
        done = subprocess.run([sys.executable, '-B', str(WORKER), 'run', '--role', 'lookup', '--cwd', str(self.repo),
                               '--brief-file', str(self.brief), '--author-vendor', 'other'],
                              capture_output=True, text=True, env=self.env)
        self.assertEqual((done.returncode, done.stdout), (2, ''))
        self.assertEqual((self.calls('claude'), self.calls('codex'), self.calls('agy')), (0, 0, 0))
        # Ordinary words that merely contain a credential prefix are fine.
        self.assertEqual(self.labels_in(self.run_role('lookup', '--task-id', 'task-review-panel-2026-12')[1]),
                         {'task_id': 'task-review-panel-2026-12'})

    def test_labels_follow_a_run_through_its_retry_and_every_fallback(self):
        code, out = self.run_role('review-google', *self.LABEL_FLAGS, env={'FAKE_MODE': 'softdeny_empty'})
        self.assertEqual((code, out['vendor'], out['fallback_for']['vendor']), (0, 'anthropic', 'google'))
        retried = self.run_record({'run_dir': out['fallback_for']['limited_run_dir']})
        first = self.run_record({'run_dir': retried['retry_of']})
        self.assertEqual([self.labels_in(out), *({key: run[key] for key in self.LABELS} for run in (retried, first))],
                         [self.LABELS] * 3)
        code, out = self.run_role('review-google', *self.LABEL_FLAGS,
                                  env={'FAKE_MODE': 'quota', 'FAKE_CLAUDE_LIMIT_MODEL': 'fable'})
        self.assertEqual((code, out['model'], self.labels_in(out)), (0, 'opus', self.LABELS))
        runs = [json.loads(path.read_text()) for path in (self.home / 'sd' / 'runs').glob('*/result.json')]
        self.assertEqual([{key: run.get(key) for key in self.LABELS} for run in runs], [self.LABELS] * 6)

    def test_a_resume_inherits_labels_and_refuses_to_change_any(self):
        first = self.run_role('plan-attack', *self.LABEL_FLAGS)[1]
        other = {'task_id': 'task-8', 'checkpoint': 'ffff', 'panel_id': 'p2', 'tag': 'small', 'review_tier': 'medium',
                 'author_vendor': 'google'}
        for name, value in other.items():
            code, out = self.run_role('plan-attack', '--resume-run', first['run_dir'],
                                      '--' + name.replace('_', '-'), value)
            self.assertEqual((code, out), (2, {'status': 'blocked', 'message':
                             f'Resume must keep the recorded {name}. Leave the flag out to inherit it, '
                             'or use a fresh handoff.'}))
        self.assertEqual((self.calls('codex'), self.claims()), (1, {}), 'a refusal spends nothing')
        code, second = self.run_role('plan-attack', '--resume-run', first['run_dir'], '--review-tier', 'large')
        self.assertEqual((code, second['attempt'], self.labels_in(second)), (0, 2, self.LABELS))

    def test_a_resumed_fallback_seat_keeps_its_labels(self):
        first = self.run_role('map', '--fallback', *self.LABEL_FLAGS)[1]
        code, second = self.run_role('map', '--resume-run', first['run_dir'])
        self.assertEqual((code, second['vendor'], self.labels_in(second)), (0, 'anthropic', self.LABELS))

    def test_a_run_recorded_without_labels_resumes_and_may_gain_them(self):
        first = self.run_role('plan-attack')[1]
        code, second = self.run_role('plan-attack', '--resume-run', first['run_dir'], '--task-id', 'task-7')
        self.assertEqual((code, self.labels_in(second)), (0, {'task_id': 'task-7'}))
        first = self.run_role('triage')[1]
        code, second = self.run_role('triage', '--resume-run', first['run_dir'])
        self.assertEqual((code, self.labels_in(second)), (0, {}))

    def test_an_invalid_recorded_label_is_not_carried_on(self):
        first = self.run_role('plan-attack', *self.LABEL_FLAGS)[1]
        path = Path(first['run_dir']) / 'result.json'
        record = json.loads(path.read_text())
        for name, value in (('tag', '/projects/example/x'), ('task_id', 7), ('review_tier', 'small'),
                            ('author_vendor', 'other')):
            path.write_text(json.dumps({**record, name: value}))
            code, out = self.run_role('plan-attack', '--resume-run', first['run_dir'])
            self.assertEqual((code, out['message']),
                             (2, f"The earlier run's recorded {name} is not valid; use a fresh handoff."))
        self.assertEqual((self.calls('codex'), self.claims()), (1, {}))

    def test_a_cancelled_run_and_its_continuation_and_followup_keep_the_labels(self):
        first = self.cancel_mid_run('plan-attack', 'codex', *self.LABEL_FLAGS)
        second = self.run_role('plan-attack', '--resume-run', first['run_dir'])[1]
        third = self.run_role('plan-attack', '--resume-run', second['run_dir'])[1]
        self.assertEqual([(run['status'], run['attempt'], self.labels_in(run)) for run in (first, second, third)],
                         [('cancelled', 1, self.LABELS), ('reported_complete', 1, self.LABELS),
                          ('reported_complete', 2, self.LABELS)])

    def test_panel_prints_the_flags_its_seats_share_and_nothing_new_without_ids(self):
        plain = self.call('panel', '--tier', 'large', '--author-vendor', 'openai')[1]
        self.assertEqual(sorted(plain), ['author_vendor', 'empty_seats', 'fallback_standing_in', 'rule', 'seats', 'tier'])
        given = ('--tier', 'large', '--author-vendor', 'openai', '--task-id', 'task-7', '--checkpoint', 'a1b2c3d',
                 '--panel-id', 'task-7.review-1')
        # Fails if the tier is sent as a tag, which hides an ordinary review from `stats`.
        ids = ' '.join(self.LABEL_FLAGS[:6])
        code, planned = self.call('panel', *given)
        self.assertEqual((code, planned), (0, {**plain, 'run_flags': f'{ids} --review-tier large --author-vendor openai'}))
        self.assertEqual(self.call('panel', *given, '--tag', 'eval-1')[1]['run_flags'], ' '.join(self.LABEL_FLAGS))
        code, out = self.run_role(planned['seats'][0], *planned['run_flags'].split())
        self.assertEqual((code, self.labels_in(out)),
                         (0, {key: value for key, value in self.LABELS.items() if key != 'tag'}))
        # A small change has no seats and so no review tier; a tag alone is not an ID.
        small = self.call('panel', '--tier', 'small', *given[2:])[1]
        self.assertEqual((small['seats'], small['run_flags']), ([], f'{ids} --author-vendor openai'))
        self.assertEqual(self.call('panel', '--tier', 'large', '--tag', 'eval-1')[1]['run_flags'],
                         '--tag eval-1 --author-vendor anthropic')
        done = subprocess.run([sys.executable, '-B', str(WORKER), 'run', '--role', 'lookup', '--cwd', str(self.repo),
                               '--brief-file', str(self.brief), '--review-tier', 'small'],
                              capture_output=True, text=True, env=self.env)
        self.assertEqual((done.returncode, done.stdout, self.calls('codex')), (2, '', 0))

    def test_tier_floor_follows_the_diff(self):
        self.git('init', '-q')
        (self.repo / 'tests').mkdir()
        (self.repo / 'tests' / 'test_app.py').write_text('def test(): pass\n')
        self.git('add', '.')
        self.git('commit', '-qm', 'base')
        (self.repo / 'app.py').write_text('print("hello")\n')
        (self.repo / 'tests' / 'test_app.py').write_text('def test(): assert True\n')
        self.assertEqual(self.call('tier', '--cwd', str(self.repo))[1]['floor'], 'small')
        (self.repo / 'tests' / 'test_app.py').write_text('def test(): pass\n')
        self.assertEqual(self.call('tier', '--cwd', str(self.repo))[1]['floor'], 'medium')
        (self.repo / 'migrations').mkdir()
        (self.repo / 'migrations' / '0002_add.sql').write_text('ALTER TABLE t ADD c int;\n')
        out = self.call('tier', '--cwd', str(self.repo))[1]
        self.assertEqual(out['floor'], 'large')
        self.assertIn('migration', out['reasons'][0])

    def commit_all(self, message='change'):
        self.git('add', '-A')
        self.git('commit', '-qm', message)
        return subprocess.run(['git', '-C', str(self.repo), 'rev-parse', 'HEAD'], check=True, capture_output=True,
                              text=True).stdout.strip()

    def tier(self, *args, cwd=None, env=None):
        return self.call('tier', '--cwd', str(cwd or self.repo), *args, env=env)

    NOTE = ('This is a minimum. Raise it for anything hard to undo, and to critical when a mistake could lose money '
            'or data or open a security hole; only the user lowers it.')
    UNCOMMITTED = 'uncommitted work only: staged, unstaged and untracked; no commit is counted'
    FROM_BASE = 'everything that differs from the base: commits, and staged, unstaged and untracked work'

    def test_a_committed_branch_is_not_silently_small(self):
        self.git('init', '-q', '-b', 'main')
        self.commit_all('base')
        self.git('checkout', '-qb', 'feature')
        (self.repo / 'migrations').mkdir()
        (self.repo / 'migrations' / '0002_add.sql').write_text('ALTER TABLE t ADD c int;\n')
        feature = self.commit_all()
        code, out = self.tier()
        self.assertEqual((code, out), (2, {'status': 'blocked', 'message':
            f'tier found no uncommitted change in {self.repo.resolve()}, and does not guess what to compare '
            'committed work with. For a branch pass --base "$(git merge-base main HEAD)", with your own main '
            'branch; pass --base HEAD if an empty change is what you mean.'}))
        # main moves on; its own commits are not part of the branch.
        self.git('checkout', '-q', 'main')
        (self.repo / 'package.json').write_text('{}\n')
        self.commit_all('elsewhere')
        self.git('checkout', '-q', 'feature')
        base = subprocess.run(['git', '-C', str(self.repo), 'merge-base', 'main', 'HEAD'], check=True,
                              capture_output=True, text=True).stdout.strip()
        branch = {'floor': 'large', 'base': {'ref': base, 'commit': base, 'explicit': True}, 'scope': self.FROM_BASE,
                  'reasons': ['touches data migration or schema'], 'files': 1, 'lines': 1, 'test_lines': 0,
                  'test_line_weight': 1, 'components': ['migrations'], 'tests_changed': False, 'note': self.NOTE}
        weight = self.roles_file(lambda d: d['tier'].update(test_line_weight=1))
        self.assertEqual(self.tier('--base', base, env=weight), (0, branch))
        # Uncommitted and untracked work counts on top of the branch, from a subfolder too.
        (self.repo / 'app.py').write_text('print("hello")\n')
        (self.repo / 'new.py').write_text('x = 1\n')
        self.assertEqual(self.tier('--base', base, env=weight, cwd=self.repo / 'migrations'),
                         (0, {**branch, 'files': 3, 'lines': 4, 'components': ['(root)', 'migrations']}))
        # HEAD, given or not, sees only that uncommitted work.
        dirty = {**branch, 'floor': 'medium', 'base': {'ref': 'HEAD', 'commit': feature, 'explicit': False},
                 'scope': self.UNCOMMITTED, 'reasons': ['no test changed alongside the code'], 'files': 2, 'lines': 3,
                 'components': ['(root)']}
        self.assertEqual(self.tier(env=weight), (0, dirty))
        dirty['base']['explicit'] = True
        self.assertEqual(self.tier('--base', 'HEAD', env=weight), (0, dirty))
        self.commit_all()
        code, out = self.tier('--base', 'HEAD')
        self.assertEqual((code, out['floor'], out['files'], out['reasons'], out['scope']),
                         (0, 'small', 0, [], self.UNCOMMITTED))

    def test_tier_reads_awkward_names_and_both_ends_of_a_rename(self):
        self.git('init', '-q')
        (self.repo / 'auth').mkdir()
        (self.repo / 'auth' / 'login.py').write_text('a = 1\nb = 2\nc = 3\nd = 4\n')
        (self.repo / 'caf\u00e9.sql').write_text('SELECT 1;\n')
        self.commit_all('base')
        def seen():
            out = self.tier('--base', 'HEAD')[1]
            return out['floor'], out['reasons'], out['files'], out['lines'], out['components']
        sql, auth = ['touches data migration or schema'], ['touches auth, security or payments']
        (self.repo / 'caf\u00e9.sql').write_text('SELECT 2;\n')           # git quotes these names by default
        self.assertEqual(seen(), ('large', sql, 1, 2, ['(root)']))
        self.git('checkout', '-q', '.')
        odd = self.repo / 'tab\there "and"\nthere => \u00e9.sql'
        odd.write_text('SELECT 1;\nSELECT 2;\n')
        self.assertEqual(seen(), ('large', sql, 1, 2, ['(root)']))
        self.git('add', '-A')
        self.assertEqual(seen(), ('large', sql, 1, 2, ['(root)']))
        self.git('rm', '-qf', odd.name)
        (self.repo / 'util').mkdir()
        self.git('mv', 'auth/login.py', 'util/login.py')                   # out of a risky folder
        self.assertEqual(seen(), ('large', auth, 1, 0, ['auth', 'util']))
        self.commit_all()
        (self.repo / 'auth').mkdir(exist_ok=True)
        self.git('mv', 'util/login.py', 'auth/login.py')                   # and into one
        self.assertEqual(seen(), ('large', auth, 1, 0, ['auth', 'util']))
        self.commit_all()
        self.git('mv', 'caf\u00e9.sql', 'plain.txt')                       # the old name alone is the risk
        self.assertEqual(seen(), ('large', sql, 1, 0, ['(root)']))

    def test_test_files_by_prefix_and_authors_are_told_from_code_and_auth(self):
        self.git('init', '-q')
        self.commit_all('base')
        (self.repo / 'scripts').mkdir()
        (self.repo / 'scripts' / 'test_worker.py').write_text('assert True\n' * 3)
        (self.repo / 'authors.md').write_text('someone\n')
        out = self.tier()[1]
        self.assertEqual((out['floor'], out['reasons'], out['files'], out['lines'], out['test_lines'],
                          out['components'], out['tests_changed']), ('small', [], 2, 4, 3, ['(root)'], True))
        worker = self.trace_module()
        for path, expected in {'test_a.py': True, 'pkg/test_a.py': True, 'tests/x.py': True, 'a_test.go': True,
                               'latest_a.py': False, 'test_data.json': False, 'testing.py': False}.items():
            self.assertEqual(worker.is_test(path), expected, path)
        import re
        pattern = worker.RISK_PATTERNS['auth, security or payments']
        flagged = lambda path: bool(re.search(pattern, path, re.IGNORECASE))
        for path in ('author.py', 'AUTHORS', 'docs/AUTHORS.md', 'co-authors.txt', 'src/AuthorCard.tsx', 'authorId.ts',
                     'authored_by.py', 'authoring/guide.md', 'authorship.md', 'author_name.py'):
            self.assertFalse(flagged(path), path)
        for path in ('auth.py', 'AUTH.md', 'oauth2.py', 'authn/x.go', 'authz.go', 'authenticate.py', 'src/AuthService.ts',
                     'authorize.py', 'authorise.py', 'Authorization.java', 'AUTHORIZATION.md', 'unauthorized.html',
                     'authority.py', 'authOrigin.ts', 'author/auth.py', 'authors/permission.py', 'payment.py'):
            self.assertTrue(flagged(path), path)

    def test_a_git_failure_or_a_wrong_base_blocks_the_tier(self):
        self.assertEqual(self.tier()[0], 2)                                 # not a repository
        self.git('init', '-q')
        self.assertEqual(self.tier()[0], 2)                                 # no commit yet
        self.commit_all('base')
        (self.repo / 'app.py').write_text('print("hello")\n')
        for wrong in ('nowhere', '', 'HEAD:app.py'):
            code, out = self.tier('--base', wrong)
            self.assertEqual((code, out['status']), (2, 'blocked'), wrong)
            self.assertIn('valid --base', out['message'])
        # A git that answers everything except one command.
        broken = Path(self.tmp.name) / 'broken'
        broken.mkdir()
        for command in ('ls-files', 'rev-parse', 'diff'):
            (broken / 'git').write_text(f'#!{sys.executable}\nimport os, sys\n'
                                        f'if {command!r} in sys.argv:\n    sys.exit("fatal: synthetic")\n'
                                        f'os.execv({str(self.tools / "git")!r}, sys.argv)\n')
            (broken / 'git').chmod(0o755)
            self.assertEqual(self.tier(env={'PATH': f'{broken}:{self.env["PATH"]}'}),
                             (2, {'status': 'blocked', 'message': 'tier needs a git repository and a valid --base; '
                                  f'git {command} failed: fatal: synthetic'}))
        for wrong in ('--base=HEAD..HEAD', '--base=main...HEAD', '--base=--cached'):
            code, out = self.tier(wrong)
            self.assertEqual((code, out['status']), (2, 'blocked'), wrong)
            self.assertIn('--base takes one commit', out['message'])
        worker = self.trace_module()
        for text in ('1\t2\0', 'x\t2\ta\0', '1\t2\t\0old\0'):
            with self.assertRaises(worker.WorkerError):
                list(worker.numstat_entries(text))

    def finished_run(self, name, role='review-openai', vendor='openai', model='gpt-6.2-sol', **fields):
        """A synthetic finished run, for the outcome log. No worker is started."""
        folder = self.home / 'sd' / 'runs' / name
        folder.mkdir(parents=True)
        (folder / 'result.json').write_text(json.dumps({
            'identity': {'cwd': str(self.repo), 'role': role, 'vendor': vendor, 'model': model, 'effort': 'high',
                         'access': 'read', 'web': False},
            'status': 'reported_complete', 'elapsed_seconds': 360, 'reported_total_tokens': 9000,
            'reported_uncached_tokens': 1000, 'run_dir': str(folder), **fields}))
        return str(folder)

    def log_run(self, run, *extra, outcome='accepted'):
        code, out = self.call('log', '--run', run, '--outcome', outcome, *extra)
        self.assertEqual(code, 0, out)
        return json.loads(self.calibration().read_bytes().split(b'\n')[-2])

    def calibration(self):
        return self.home / 'sd' / 'calibration.jsonl'

    def legacy_row(self, name, **fields):
        """A row as the launcher wrote it before it recorded labels, projects and a run's own cost."""
        return {'logged_utc': '2026-12-01T00:00:00+00:00', 'run_dir': f'/synthetic/runs/{name}', 'role': 'review-openai',
                'vendor': 'openai', 'model': 'gpt-6.2-sol', 'effort': 'high', 'cli_version': 'codex-cli 0.173.0',
                'status': 'reported_complete', 'elapsed_seconds': 360, 'tokens': 9000, 'uncached_tokens': 1000,
                'cost_usd': None, 'outcome': 'accepted', 'confirmed': 0, 'false': 0, 'unique': 0,
                'confirmed_by': 'none', 'note': '', **fields}

    def write_rows(self, *rows):
        self.calibration().parent.mkdir(parents=True, exist_ok=True)
        self.calibration().write_bytes(b''.join(
            (row if isinstance(row, bytes) else json.dumps(row, ensure_ascii=False).encode()) + b'\n' for row in rows))

    def test_stats_hold_back_judgement_until_twenty_distinct_runs(self):
        # Fails if a run logged twice counts twice, or its first entry wins over its last.
        runs = [self.finished_run(f'r{number}') for number in range(20)]
        for run in runs[:19]:
            self.log_run(run, '--confirmed', '1', '--unique', '1', '--confirmed-by', 'test')
        alias = self.home / 'other-name'
        alias.symlink_to(runs[0])
        self.log_run(str(alias), '--false', '2', outcome='reworked')
        def figures():
            out = self.call('stats')[1]
            (key, seat), = out['seats'].items()
            self.assertEqual(key, 'review-openai | openai/gpt-6.2-sol/high')
            return out['records'], [seat[name] for name in ('entries', 'accepted', 'reworked', 'confirmed', 'false',
                                                            'unique', 'enough_to_judge')]
        records = {'rows': 20, 'malformed_rows': 0, 'invalid_rows': {}, 'superseded_rows': 1,
                   'runs_logged_more_than_once': 1, 'distinct_runs': 19}
        self.assertEqual(figures(), (records, [19, 18, 1, 18, 2, 18, False]))
        self.log_run(runs[19])
        self.assertEqual(figures(), ({**records, 'rows': 21, 'distinct_runs': 20}, [20, 19, 1, 18, 2, 18, True]))

    def test_log_refuses_counts_that_cannot_be_true(self):
        # Fails if any of these is appended, as every one was before the counts were checked.
        run = self.finished_run('r')
        sourceless = '--confirmed needs --confirmed-by test or --confirmed-by user.'
        negative = '--confirmed, --false and --unique cannot be negative.'
        more = '--unique counts confirmed findings no other seat reported, so it cannot exceed --confirmed.'
        cause = '--rework-cause goes with --outcome reworked or accepted-after-followup.'
        for flags, message in ((['--confirmed', '-1'], negative), (['--false', '-1'], negative),
                               (['--unique', '-1'], negative), (['--unique', '1'], more),
                               (['--confirmed', '1', '--unique', '2', '--confirmed-by', 'test'], more),
                               (['--confirmed', '1'], sourceless),
                               (['--confirmed', '1', '--confirmed-by', 'none'], sourceless),
                               (['--rework-cause', 'defect'], cause)):
            self.assertEqual(self.call('log', '--run', run, '--outcome', 'accepted', *flags),
                             (2, {'status': 'blocked', 'message': message}), flags)
        self.assertFalse(self.calibration().exists())
        for source in ('test', 'user'):
            self.assertEqual(self.log_run(run, '--confirmed', '2', '--unique', '2', '--confirmed-by', source)['confirmed_by'],
                             source)

    def test_log_keeps_a_runs_labels_and_fallback_but_not_the_vendors_words(self):
        (self.repo / '.git').mkdir()
        labels = {'task_id': 'task-1', 'checkpoint': 'c0ffee', 'panel_id': 'panel-1', 'tag': 'eval-1',
                  'review_tier': 'large', 'author_vendor': 'anthropic', 'served_model': 'claude-opus-5-6'}
        run = self.finished_run('second', 'review-google', 'anthropic', 'opus', **labels, attempt=2,
                                resume_run='somewhere/first', reported_cost_usd=0.5, cli={'version': '2.1.330'},
                                fallback_for={'vendor': 'google', 'model': 'gemini-4-neon-high',
                                              'reasons': ['raw vendor words'], 'limited_run_dir': '/x'})
        first = self.finished_run('first', 'review-google', 'anthropic', 'opus', reported_cost_usd=0.2)
        row = self.log_run(run, '--rework-cause', 'weak-tests', '--note', 'why', outcome='reworked')
        digest = hashlib.sha256(str(self.repo.resolve()).encode()).hexdigest()[:12]
        self.assertRegex(row.pop('logged_utc'), r'^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+00:00$')
        self.assertEqual(row, {
            'record_version': 2, 'run_dir': os.path.realpath(run), 'role': 'review-google', 'vendor': 'anthropic',
            'model': 'opus', 'effort': 'high', 'cwd': str(self.repo), 'project_id': f'project-{digest}', **labels,
            'fallback_for': {'vendor': 'google', 'model': 'gemini-4-neon-high'}, 'resume_run': os.path.realpath(first),
            'cli_version': '2.1.330', 'status': 'reported_complete', 'elapsed_seconds': 360, 'tokens': 9000,
            'uncached_tokens': 1000, 'cost_usd': 0.5, 'run_cost_usd': 0.3, 'outcome': 'reworked',
            'rework_cause': 'weak-tests', 'confirmed': 0, 'false': 0, 'unique': 0, 'confirmed_by': 'none', 'note': 'why'})
        # A label of the wrong kind is named and left out; a bad tag would mix a batch into ordinary work.
        odd = self.finished_run('odd', checkpoint=['x'], review_tier='small', author_vendor='someone')
        self.assertEqual(self.call('log', '--run', odd, '--outcome', 'accepted'),
                         (0, {'logged': True, 'role': 'review-openai', 'outcome': 'accepted',
                              'ignored_run_fields': ['checkpoint', 'review_tier', 'author_vendor']}))
        before = self.calibration().read_bytes()
        self.assertEqual(self.call('log', '--run', self.finished_run('bad', tag=7), '--outcome', 'accepted')[0], 2)
        self.assertEqual(self.calibration().read_bytes(), before)

    def test_the_log_is_only_added_to_even_after_a_torn_line_and_by_many_at_once(self):
        # Fails if a new row is joined to a torn last line, or if two writers' rows mix.
        torn = json.dumps(self.legacy_row('old')).encode() + b'\n{"role": "torn'
        self.calibration().parent.mkdir(parents=True)
        self.calibration().write_bytes(torn)
        runs = [self.finished_run(f'r{number}') for number in range(8)]
        jobs = [subprocess.Popen([sys.executable, '-B', str(WORKER), 'log', '--run', run, '--outcome', 'accepted',
                                  '--note', 'x' * 100000], env=self.env, stdout=subprocess.DEVNULL) for run in runs]
        self.assertEqual([job.wait(timeout=60) for job in jobs], [0] * 8)
        content = self.calibration().read_bytes()
        self.assertEqual(content[:len(torn) + 1], torn + b'\n')
        added = [json.loads(line) for line in content[len(torn) + 1:].splitlines()]
        self.assertEqual(sorted(row['run_dir'] for row in added), sorted(os.path.realpath(run) for run in runs))
        self.assertEqual(self.call('stats')[1]['records'],
                         {'rows': 10, 'malformed_rows': 1, 'invalid_rows': {}, 'superseded_rows': 0,
                          'runs_logged_more_than_once': 0, 'distinct_runs': 9})

    def test_stats_skip_impossible_rows_and_say_what_is_missing(self):
        # Fails if a bad row stops stats, replaces a good one, or adds raw tokens for unknown uncached ones.
        row = self.legacy_row
        self.write_rows(
            row('a', confirmed=2, unique=1, confirmed_by='test', note='private\u2028note', cwd='/private/place'),
            row('a', confirmed=1, unique=5), row('b', uncached_tokens=None, elapsed_seconds=None),
            row('c', confirmed=3, unique=1), row('d', confirmed=-1), row('e', false=1.5), row('f', confirmed=True),
            row('g', uncached_tokens=-5), row('h', outcome='splendid'), row('i', role=None), row('j', vendor=['x']),
            row(''), {**row('k'), 'run_dir': None}, {**row('l'), 'run_dir': 'relative'}, row('m', tag=7),
            row('n', elapsed_seconds=float('nan')), b'[1]', b'not json', b'\xff\xfe', b'[' * 100000, b'')
        code, out = self.call('stats')
        self.assertEqual(code, 0)
        self.assertEqual(out['records'], {
            'rows': 20, 'malformed_rows': 4, 'superseded_rows': 0, 'runs_logged_more_than_once': 0, 'distinct_runs': 4,
            'invalid_rows': {'more unique than confirmed findings': 1, 'impossible count': 3,
                             'impossible time, tokens or cost': 2, 'unknown outcome': 1,
                             'no known role, vendor or model': 2, 'no run directory': 2, 'unreadable tag': 1}})
        self.assertEqual(out['seats'], {'review-openai | openai/gpt-6.2-sol/high': {
            'entries': 4, 'accepted': 4, 'accepted-after-followup': 0, 'reworked': 0, 'rejected': 0, 'unused': 0,
            'confirmed': 2, 'false': 0, 'unique': 1, 'confirmed_without_source': 3, 'rework_causes': {},
            'worker_hours': 0.3, 'uncached_tokens': 3000, 'cost_usd_estimate': None, 'runs_without_time': 1,
            'runs_without_uncached_tokens': 1, 'runs_without_cost': 4, 'runs_with_possibly_cumulative_cost': 0,
            'served_model': None, 'model_version': 'not verified: only the requested model is known',
            'enough_to_judge': False}})
        self.assertNotIn('private', json.dumps(out))
        self.write_rows(row('b', uncached_tokens=None))
        self.assertIsNone(next(iter(self.call('stats')[1]['seats'].values()))['uncached_tokens'])

    def test_stats_keep_tags_and_served_versions_apart(self):
        # Fails if a batch counts as ordinary work, or two versions behind one alias share a seat.
        opus = {'role': 'review-anthropic', 'vendor': 'anthropic', 'model': 'opus'}
        for name, fields in (('a', {'served_model': 'claude-opus-5-6'}), ('b', {'served_model': 'claude-opus-5-5'}),
                             ('c', {'served_model': 'opus'}), ('d', {}), ('e', {'tag': 'eval-1'}), ('f', {'tag': 'eval-2'}),
                             ('g', {'tag': 'eval-1', 'served_model': 'claude-opus-5-6'})):
            self.log_run(self.finished_run(name, **opus, **fields))
        seat, unverified = 'review-anthropic | anthropic/opus/high', 'not verified: only the requested model is known'
        def view(*flags):
            out = self.call('stats', *flags)[1]
            self.assertEqual(out['runs_by_tag'], {'eval-1': 2, 'eval-2': 1})
            return out['tag'], out['runs_counted'], {key: (found['entries'], found['model_version'])
                                                     for key, found in out['seats'].items()}
        self.assertEqual(view(), (None, 4, {f'{seat} | served claude-opus-5-6': (1, 'reported by the CLI'),
                                            f'{seat} | served claude-opus-5-5': (1, 'reported by the CLI'),
                                            seat: (2, unverified)}))
        self.assertEqual(view('--tag', 'eval-1'), ('eval-1', 2, {
            seat: (1, unverified), f'{seat} | served claude-opus-5-6': (1, 'reported by the CLI')}))
        self.assertEqual(view('--tag', 'none-such'), ('none-such', 0, {}))
        self.assertEqual(self.call('stats', '--tag', '')[0], 2)

    def test_stats_count_a_resumed_sessions_cost_once(self):
        # Fails if the session's running total is added again for each resumed run.
        writer = {'role': 'write', 'vendor': 'anthropic', 'model': 'opus'}
        first = self.finished_run('first', **writer, reported_cost_usd=0.5)
        stopped = self.finished_run('stopped', **writer, status='cancelled', resume_run=first)
        last = self.finished_run('last', **writer, reported_cost_usd=0.8, resume_run=stopped)
        lost = self.finished_run('lost', **writer, reported_cost_usd=9, resume_run='/gone/run')
        rows = [self.log_run(run) for run in (first, stopped, last, lost)]
        self.assertEqual([row['run_cost_usd'] for row in rows], [0.5, None, 0.3, None])
        def cost():
            seat, = self.call('stats')[1]['seats'].values()
            return [seat[key] for key in ('cost_usd_estimate', 'runs_without_cost', 'runs_with_possibly_cumulative_cost')]
        self.assertEqual(cost(), [0.8, 2, 0])
        # Rows from before the run's own cost was kept: the run's record settles it while it exists.
        self.write_rows(*(self.legacy_row('', **writer, **{'run_dir': run, 'cost_usd': total})
                          for run, total in ((first, 0.5), (last, 0.8), ('/gone/run', 2.0))))
        self.assertEqual(cost(), [2.8, 0, 1])

    def test_a_token_count_that_is_no_count_never_replaces_a_good_row(self):
        # Fails if a fraction, a boolean or text is taken for tokens, raw or uncached, in the log or from a run.
        wrong = (1.5, 2.0, True, False, -1, '7', [1], {}, 10 ** 16, float('nan'))
        good = self.legacy_row('a')
        self.write_rows(good, *({**good, key: value} for key in ('tokens', 'uncached_tokens') for value in wrong))
        out = self.call('stats')[1]
        self.assertEqual((out['records']['invalid_rows'], out['records']['distinct_runs'], out['records']['superseded_rows']),
                         ({'impossible time, tokens or cost': 20}, 1, 0))
        self.assertEqual(next(iter(out['seats'].values()))['uncached_tokens'], 1000)
        # Zero and unknown stay valid, and so does a row that lacks the key.
        absent = {key: value for key, value in self.legacy_row('d').items() if key != 'tokens'}
        self.write_rows(good, self.legacy_row('b', tokens=0, uncached_tokens=0),
                        self.legacy_row('c', tokens=None, uncached_tokens=None), absent)
        self.assertEqual(self.call('stats')[1]['records']['distinct_runs'], 4)
        run = self.finished_run('r')
        self.log_run(run)
        before, record = self.calibration().read_bytes(), Path(run) / 'result.json'
        whole = json.loads(record.read_text())
        for key in ('reported_total_tokens', 'reported_uncached_tokens'):
            for value in wrong:
                record.write_text(json.dumps({**whole, key: value}))
                self.assertEqual(self.call('log', '--run', run, '--outcome', 'reworked'), (2, {
                    'status': 'blocked', 'message': 'That run cannot be logged: impossible time, tokens or cost.'}),
                    (key, value))
        self.assertEqual(self.calibration().read_bytes(), before)

    def test_a_run_resumed_by_a_relative_alias_records_the_real_folder(self):
        # Fails if the alias is kept as given: it is no sibling of the run, and it moves before the log is written.
        ids = ('--panel-id', 'p1', '--checkpoint', 'c1', '--task-id', 't1', '--author-vendor', 'openai')
        first = self.run_role('review-anthropic', *ids)[1]
        self.finished_run('latest', 'review-anthropic', 'anthropic', 'opus', reported_cost_usd=0.01)   # a wrong sibling
        alias = self.home / 'latest'
        alias.symlink_to(first['run_dir'])
        here = os.getcwd()
        self.addCleanup(os.chdir, here)
        os.chdir(self.home)
        code, second = self.run_role('review-anthropic', '--resume-run', './latest')
        os.chdir(here)
        self.assertEqual((code, second['attempt']), (0, 2), second)
        alias.unlink()
        alias.symlink_to(second['run_dir'])
        real = os.path.realpath(first['run_dir'])
        for name in ('request.json', 'result.json'):
            self.assertEqual(json.loads((Path(second['run_dir']) / name).read_text())['resume_run'], real, name)
        rows = [self.log_run(run['run_dir']) for run in (first, second)]
        total = self.run_record(first)['reported_cost_usd']
        self.assertGreater(total, 0)
        # The stand-in reports the same session total twice, so the second run added nothing.
        self.assertEqual([(row['resume_run'], row['cost_usd'], row['run_cost_usd']) for row in rows],
                         [(None, total, total), (real, total, 0)])
        out = self.call('stats')[1]
        self.assertEqual(out['panels'][0]['repeated_vendors'], {})
        seat, = out['seats'].values()
        self.assertEqual(seat['cost_usd_estimate'], round(total, 2))

    def test_an_older_relative_resume_path_still_means_a_sibling_but_never_the_run_itself(self):
        writer = {'role': 'write', 'vendor': 'anthropic', 'model': 'opus'}
        first = self.finished_run('first', **writer, reported_cost_usd=0.5)
        second = self.finished_run('second', **writer, reported_cost_usd=0.8, resume_run='./elsewhere/first')
        looped = self.finished_run('looped', **writer, reported_cost_usd=0.9, resume_run='./latest')
        (Path(looped).parent / 'latest').symlink_to(looped)
        rows = [self.log_run(run) for run in (second, looped)]
        self.assertEqual((rows[0]['resume_run'], rows[0]['run_cost_usd']), (os.path.realpath(first), 0.3))
        self.assertIsNone(rows[1]['run_cost_usd'], 'its own figure says nothing about what it added')

    def test_an_empty_git_folder_above_does_not_make_two_projects_one(self):
        # Fails if a stray empty .git joins unrelated folders, or hides the repository or worktree around it.
        worker, base = self.trace_module(), Path(self.tmp.name).resolve() / 'projects'
        one, two = base / 'one', base / 'two'
        for folder in (one / 'src', two / 'src', base / '.git'):
            folder.mkdir(parents=True)
        def digest(folder):
            return 'project-' + hashlib.sha256(str(folder).encode()).hexdigest()[:12]
        def names(*folders):
            return [worker.project_id(str(folder)) for folder in folders]
        self.assertEqual(names(one, two), [digest(one), digest(two)])
        (one / '.git').mkdir()      # empty in the folder itself: still that folder
        self.assertEqual(names(one), [digest(one)])
        (one / '.git').rmdir()
        def git(folder, *args):
            subprocess.run(['git', '-C', str(folder), '-c', 'user.email=t@t', '-c', 'user.name=t', *args],
                           check=True, capture_output=True, env=self.env)
        git(one, 'init', '-q')
        git(one, 'commit', '-q', '--allow-empty', '-m', 'x')
        git(one, 'worktree', 'add', '-q', str(two / 'tree'))
        (two / 'tree/src').mkdir()
        self.assertTrue((two / 'tree/.git').is_file())
        self.assertEqual(names(one, one / 'src', two / 'tree/src', two / 'src'),
                         [digest(one), digest(one), digest(two / 'tree'), digest(two / 'src')])
        (one / 'src/.git').mkdir()  # inside a repository Git passes over it too
        (one / 'src/deep').mkdir()
        self.assertEqual(names(one / 'src/deep'), [digest(one)])

    def test_stats_show_which_vendors_a_named_panel_really_had(self):
        # Fails if a failed or unused review counts, if a fallback is credited to the vendor it replaced,
        # if calls are grouped without a panel_id, or if a panel is called complete with no tier known.
        ids = {'panel_id': 'p1', 'checkpoint': 'c1', 'task_id': 't1', 'author_vendor': 'openai'}
        opus = {'vendor': 'anthropic', 'model': 'opus'}
        one = self.finished_run('one', 'review-anthropic', **opus, **ids)
        self.log_run(one)
        self.log_run(self.finished_run('again', 'review-anthropic', **opus, **ids, resume_run=one))
        self.log_run(self.finished_run('stand-in', 'review-google', **opus, **ids, fallback_for={
            'vendor': 'google', 'model': 'gemini-4-neon-high', 'reasons': ['raw']}))
        self.log_run(self.finished_run('half', **ids, status='needs_attention'))
        self.log_run(self.finished_run('writer', 'write', **opus, **ids))
        self.log_run(self.finished_run('loose'))
        later = {**ids, 'checkpoint': str(self.repo / 'c2.diff'), 'author_vendor': None}
        self.log_run(self.finished_run('dead', **later, status='failed'), outcome='reworked')
        self.log_run(self.finished_run('idle', 'review-google', 'google', 'gemini-4-neon-high', **later), outcome='unused')
        self.log_run(self.finished_run('wrong', 'review-anthropic', **opus, **later), outcome='rejected')
        self.log_run(self.finished_run('batch', **ids, tag='eval-1'))
        out = self.call('stats')[1]
        self.assertEqual((out['review_runs_without_panel_id'], len(out['panels'])), (1, 2))
        first, second = out['panels']
        project = json.loads(self.calibration().read_text().splitlines()[0])['project_id']
        unknown = {key: None for key in ('review_tier', 'expected_seats', 'filled_seats', 'missing_seats',
                                         'filled_by_another_vendor', 'complete')}
        no_tier = 'review_tier is not recorded on every run'
        def seat(role, vendor, model, report='usable', status='reported_complete', outcome='accepted', fallback=False):
            return {'role': role, 'vendor': vendor, 'model': model, 'served_model': None, 'fallback': fallback,
                    'status': status, 'outcome': outcome, 'report': report}
        self.assertEqual(first, {
            **ids, 'project_id': project, 'missing_identifiers': [], 'usable_vendors': ['anthropic'],
            'partial_vendors': ['openai'], 'vendors_without_a_report': ['google'], 'repeated_vendors': {'anthropic': 2},
            'fallbacks': [{'role': 'review-google', 'instead_of': 'google', 'ran_on': 'anthropic'}],
            'attempted_seats_without_a_report': [], **unknown, 'unknown_because': [no_tier],
            'seats': [seat('review-anthropic', 'anthropic', 'opus'), seat('review-anthropic', 'anthropic', 'opus'),
                      seat('review-google', 'anthropic', 'opus', fallback=True),
                      seat('review-openai', 'openai', 'gpt-6.2-sol', 'partial', 'needs_attention')]})
        self.assertRegex(second.pop('checkpoint'), r'^path-[0-9a-f]{12}$')
        self.assertEqual(second, {
            'panel_id': 'p1', 'task_id': 't1', 'project_id': project, 'author_vendor': None,
            'missing_identifiers': ['author_vendor'], 'usable_vendors': [], 'partial_vendors': [],
            'vendors_without_a_report': ['anthropic', 'openai', 'google'], 'repeated_vendors': {}, 'fallbacks': [],
            'attempted_seats_without_a_report': ['review-anthropic', 'review-google', 'review-openai'], **unknown,
            'unknown_because': ['an identifier is missing', no_tier],
            'seats': [seat('review-openai', 'openai', 'gpt-6.2-sol', 'none', 'failed', 'reworked'),
                      seat('review-google', 'google', 'gemini-4-neon-high', 'none', outcome='unused'),
                      seat('review-anthropic', 'anthropic', 'opus', 'none', outcome='rejected')]})
        self.assertNotIn(str(self.repo), json.dumps(out))
        batch, = self.call('stats', '--tag', 'eval-1')[1]['panels']
        self.assertEqual((batch['usable_vendors'], len(batch['seats'])), (['openai'], 1))

    def test_a_review_resumed_across_an_unused_run_is_not_a_repeat(self):
        # Fails if a resume that gave no report splits its chain, if a loop in the log hangs stats or counts
        # twice, or if a review that really is separate stops counting as a repeat.
        def chain(panel, *runs):
            for name, resumed, status, outcome in runs:
                self.log_run(self.finished_run(
                    f'{panel}-{name}', 'review-anthropic', 'anthropic', 'opus', panel_id=panel, status=status,
                    resume_run=resumed and str(self.home / 'sd' / 'runs' / f'{panel}-{resumed}')), outcome=outcome)
        used, stopped = ('reported_complete', 'accepted'), ('cancelled', 'unused')
        chain('one-gap', ('1', None, *used), ('2', '1', *stopped), ('3', '2', *used))
        chain('two-gaps', ('1', None, *used), ('2', '1', *stopped), ('3', '2', 'failed', 'reworked'), ('4', '3', *used))
        chain('unused-start', ('1', None, *stopped), ('2', '1', *used), ('3', '2', *used))
        chain('separate', ('1', None, *used), ('2', '1', *stopped), ('3', '2', *used), ('4', None, *used))
        chain('loop', ('1', '3', *used), ('2', '1', *stopped), ('3', '2', *used), ('4', '3', *used))
        chain('own-loop', ('1', '1', *used))
        chain('elsewhere', ('1', None, *used), ('2', 'not-logged', *used))
        self.assertEqual({panel['panel_id']: panel['repeated_vendors'] for panel in self.call('stats')[1]['panels']}, {
            'one-gap': {}, 'two-gaps': {}, 'unused-start': {}, 'separate': {'anthropic': 2}, 'loop': {}, 'own-loop': {},
            'elsewhere': {'anthropic': 2}})

    COVERAGE = ('review_tier', 'expected_seats', 'filled_seats', 'missing_seats', 'filled_by_another_vendor',
                'complete', 'unknown_because')
    FULL = ['review-anthropic', 'review-openai', 'review-google']

    def plan(self, checkpoint, *extra, tier='critical', author='anthropic'):
        return self.call('panel', '--tier', tier, '--author-vendor', author, '--task-id', 't1', '--checkpoint',
                         checkpoint, '--panel-id', 'p1', *extra)[1]

    def review(self, plan, seat, *extra, env=None, outcome='accepted'):
        """Run one seat of a plan on the stand-in CLIs, log it, and return the receipt."""
        out = self.run_role(seat, *plan['run_flags'].split(), *extra, env=env)[1]
        self.log_run(out['run_dir'], outcome=outcome)
        return out

    def coverage(self, *flags):
        """checkpoint -> what stats says of that panel's seats, in the order of COVERAGE."""
        return {panel['checkpoint']: tuple(panel[key] for key in self.COVERAGE)
                for panel in self.call('stats', *flags)[1]['panels']}

    def test_a_full_and_a_partial_panel_go_from_run_to_log_to_stats(self):
        # Fails if ordinary reviews are tagged out of stats, or a partial or repeated report fills another seat.
        full, part = self.plan('c1'), self.plan('c2')
        medium = self.plan('c3', tier='medium', author='openai')
        for seat in full['seats']:
            self.review(full, seat)
        self.assertEqual([self.review(part, seat)['status'] for seat in ('review-anthropic', 'review-anthropic')],
                         ['reported_complete'] * 2)
        self.assertEqual(self.review(part, 'review-google', env={'FAKE_MODE': 'softdeny'})['status'], 'needs_attention')
        for seat in medium['seats']:
            self.review(medium, seat)
        out = self.call('stats')[1]
        self.assertEqual((out['runs_counted'], out['runs_by_tag'], out['review_runs_without_panel_id']), (8, {}, 0))
        light = ['review-anthropic-light', 'review-google-light']
        self.assertEqual(self.coverage(), {
            'c1': ('critical', self.FULL, self.FULL, [], [], True, []),
            'c2': ('critical', self.FULL, ['review-anthropic'], ['review-openai', 'review-google'], [], False, []),
            'c3': ('medium', light, light, [], [], True, [])})
        self.assertEqual([(panel['repeated_vendors'], panel['partial_vendors']) for panel in out['panels']],
                         [({}, []), ({'anthropic': 2}, ['google']), ({}, [])])

    def test_a_fallback_fills_a_seat_but_never_makes_vendor_coverage_complete(self):
        # Fails if a stand-in is counted as the vendor it replaced, or a lost seat goes unreported.
        stood_in, lost = self.plan('c1'), self.plan('c2')
        for seat in ('review-anthropic', 'review-openai'):
            self.review(stood_in, seat)
            self.review(lost, seat)
        out = self.review(stood_in, 'review-google', env={'FAKE_MODE': 'quota'})
        self.assertEqual((out['vendor'], out['fallback_for']['vendor'], out['review_tier']), ('anthropic', 'google', 'critical'))
        out = self.review(lost, 'review-google', '--no-fallback', env={'FAKE_MODE': 'quota'}, outcome='unused')
        self.assertEqual((out['vendor'], out['status']), ('google', 'limit_reached'))
        self.assertEqual(self.coverage(), {
            'c1': ('critical', self.FULL, self.FULL, [], ['review-google'], False, []),
            'c2': ('critical', self.FULL, self.FULL[:2], ['review-google'], [], False, [])})
        first = self.call('stats')[1]['panels'][0]
        self.assertEqual((first['usable_vendors'], first['fallbacks']), (
            ['anthropic', 'openai'], [{'role': 'review-google', 'instead_of': 'google', 'ran_on': 'anthropic'}]))

    def test_a_tagged_panel_and_served_versions_stay_apart_through_the_log(self):
        # Fails if a batch fills an ordinary panel's seats, or two served versions share a seat.
        ordinary, batch = self.plan('c1'), self.plan('c1', '--tag', 'eval-1')
        for version in ('claude-opus-5-5', 'claude-opus-5-6'):
            out = self.run_role('review-anthropic', *ordinary['run_flags'].split())[1]
            path = Path(out['run_dir']) / 'result.json'
            path.write_text(json.dumps({**json.loads(path.read_text()), 'served_model': version}))
            self.log_run(out['run_dir'])
        for seat in ('review-openai', 'review-google'):
            self.review(batch, seat)
        self.assertEqual(self.coverage(), {'c1': ('critical', self.FULL, self.FULL[:1], self.FULL[1:], [], False, [])})
        self.assertEqual(self.coverage('--tag', 'eval-1'),
                         {'c1': ('critical', self.FULL, self.FULL[1:], self.FULL[:1], [], False, [])})
        out = self.call('stats')[1]
        self.assertEqual((out['runs_counted'], out['runs_by_tag']), (2, {'eval-1': 2}))
        self.assertEqual({key: seat['entries'] for key, seat in out['seats'].items()},
                         {f'review-anthropic | anthropic/opus/high | served claude-opus-5-{n}': 1 for n in (5, 6)})
        self.assertEqual([seat['served_model'] for seat in out['panels'][0]['seats']],
                         ['claude-opus-5-5', 'claude-opus-5-6'])

    def test_seats_stay_unknown_when_tier_author_or_an_identifier_is_unclear(self):
        # Fails if the tier is guessed from three usable vendors, or one round's runs are split into two verdicts.
        ids = {'panel_id': 'p1', 'task_id': 't1', 'project_id': 'project-1', 'author_vendor': 'openai',
               'review_tier': 'large'}
        vendors = (('anthropic', 'opus'), ('openai', 'gpt-6.3-astra'), ('google', 'gemini-4-neon-high'))
        def round_of(checkpoint, *changes):
            return [self.legacy_row(f'{checkpoint}-{vendor}', role=f'review-{vendor}', vendor=vendor, model=model,
                                    **{**ids, 'checkpoint': checkpoint, **change})
                    for (vendor, model), change in zip(vendors, changes)]
        self.write_rows(*round_of('none', *[{'review_tier': None}] * 3), *round_of('one', {'review_tier': None}, {}, {}),
                        *round_of('two', {'review_tier': 'medium'}, {}, {}), *round_of('odd', *[{'review_tier': 'small'}] * 3),
                        *round_of('author', *[{'author_vendor': 'someone'}] * 3), *round_of('sure', {}, {}, {}),
                        *round_of('split', {'author_vendor': 'google'}, {}, {}), *round_of('lacks', {'task_id': None}, {}, {}))
        no_tier = 'review_tier is not recorded on every run'
        unclear = 'other runs with this panel_id differ only in author_vendor or lack an identifier'
        found = [(panel['checkpoint'], *(panel[key] for key in self.COVERAGE)) for panel in self.call('stats')[1]['panels']]
        def unknown(checkpoint, tier, *reasons):
            return checkpoint, tier, None, None, None, None, None, list(reasons)
        self.assertEqual(found, [
            unknown('none', None, no_tier), unknown('one', None, no_tier),
            unknown('two', None, 'review_tier differs between runs'), unknown('odd', None, no_tier),
            unknown('author', 'large', 'author_vendor is not a known vendor'),
            ('sure', 'large', self.FULL, self.FULL, [], [], True, []),
            unknown('split', 'large', unclear), unknown('split', 'large', unclear),
            unknown('lacks', 'large', 'an identifier is missing', unclear), unknown('lacks', 'large', unclear)])

    def test_a_round_from_before_the_seats_changed_is_judged_by_the_seats_it_had(self):
        # Fails if an old full panel turns incomplete, if a new round is measured against the old seats, or if a
        # question sent on to a full seat changes which seats the round needed.
        ids = {'panel_id': 'p1', 'task_id': 't1', 'project_id': 'project-1', 'author_vendor': 'anthropic'}
        def round_of(checkpoint, tier, *roles):
            return [self.legacy_row(f'{checkpoint}-{role}', role=role, vendor=role.split('-')[1], model='m',
                                    **ids, checkpoint=checkpoint, review_tier=tier) for role in roles]
        haiku, sol, helium = 'review-anthropic-light', 'review-openai-light', 'review-google-light'
        large = [haiku, sol, 'review-google']
        self.write_rows(*round_of('old-large', 'large', *self.FULL), *round_of('old-medium', 'medium', sol, helium),
                        *round_of('old-part', 'large', *self.FULL[:2]), *round_of('new-large', 'large', *large),
                        *round_of('new-part', 'large', haiku, 'review-google'), *round_of('new-medium', 'medium', haiku, sol),
                        *round_of('asked-on', 'large', *large, 'review-openai'),
                        *round_of('wide', 'medium-wide', haiku, sol, helium))
        self.assertEqual(self.coverage(), {
            'old-large': ('large', self.FULL, self.FULL, [], [], True, []),
            'old-medium': ('medium', [sol, helium], [sol, helium], [], [], True, []),
            'old-part': ('large', self.FULL, self.FULL[:2], self.FULL[2:], [], False, []),
            'new-large': ('large', large, large, [], [], True, []),
            'new-part': ('large', large, [haiku, 'review-google'], [sol], [], False, []),
            'new-medium': ('medium', [haiku, sol], [haiku, sol], [], [], True, []),
            'asked-on': ('large', large, large, [], [], True, []),
            'wide': ('medium-wide', [haiku, sol, helium], [haiku, sol, helium], [], [], True, [])})

    def test_brief_from_stdin_and_required_file_outside_cwd_is_refused(self):
        done = self.call('run', '--role', 'lookup', '--cwd', str(self.repo), '--brief-file', '-', stdin='find x')
        self.assertEqual(done[0], 0)
        self.assertIn('find x', self.logged('codex')['stdin'])
        self.assertEqual(self.run_role('lookup', '--require-file', str(self.brief))[0], 2)
        empty = Path(self.tmp.name) / 'empty.md'
        empty.write_text('  ')
        self.assertEqual(self.call('run', '--role', 'lookup', '--cwd', str(self.repo), '--brief-file', str(empty))[0], 2)

    # ---- limits, token counts and project rules (December 9, 2026)

    def test_each_role_has_its_own_limits_and_a_flag_still_wins(self):
        _, out = self.run_role('write')
        self.assertEqual(self.run_record(out)['limits'], {'seconds': 3600, 'steps': 250, 'tokens': 1000000})
        argv = self.logged('claude')['argv']
        self.assertEqual(argv[argv.index('--max-turns') + 1], '250')
        _, out = self.run_role('lookup')
        self.assertEqual(self.run_record(out)['limits'], {'seconds': 900, 'steps': 120, 'tokens': 600000})
        self.run_role('review-google')
        argv = self.logged('agy')['argv']
        self.assertEqual(argv[argv.index('--print-timeout') + 1], '1800s')
        _, out = self.run_role('write', '--timeout', '30', '--max-steps', '7', '--max-tokens', '99')
        self.assertEqual(self.run_record(out)['limits'], {'seconds': 30.0, 'steps': 7, 'tokens': 99})
        # A fallback seat keeps the role's limits; a roles file with none falls back to the built-in ones.
        _, out = self.run_role('review-google', '--fallback')
        self.assertEqual(self.run_record(out)['limits']['tokens'], 2000000)
        def strip(data):
            data.pop('defaults')
            for role in data['roles'].values():
                role.pop('limits', None)
        _, out = self.run_role('write', env=self.roles_file(strip))
        self.assertEqual(self.run_record(out)['limits'], {'seconds': 900, 'steps': 60, 'tokens': 600000})
        by_name = {row['role']: row for row in self.call('roles')[1]['roles']}
        self.assertEqual(by_name['write']['limits']['timeout_seconds'], 3600)
        for wrong in ({'max_steps': 0}, {'max_steps': 2.5}, {'timeout_seconds': True}, {'seconds': 5}):
            code, out = self.run_role('lookup', env=self.roles_file(lambda d: d['roles']['write'].update(limits=wrong)))
            self.assertEqual((code, out['status']), (2, 'blocked'), wrong)
        self.assertEqual(self.calls('codex'), 1, 'a bad roles file blocks before any call')

    def test_the_token_ceiling_leaves_cache_reads_out_and_does_not_change_the_status(self):
        # A real Codex review reports its cache reads inside input_tokens; they are not counted.
        code, out = self.run_role('review-openai', env={'FAKE_MODE': 'cached'})
        self.assertEqual((code, out['status']), (0, 'reported_complete'))
        self.assertEqual((out['reported_total_tokens'], out['reported_uncached_tokens']), (900200, 50200))
        self.assertNotIn('over_token_ceiling', out)
        # Claude reports cache writes apart from input; they are new input, so they count.
        code, out = self.run_role('review-anthropic', env={'FAKE_MODE': 'cachewrite'})
        self.assertEqual((out['reported_total_tokens'], out['reported_uncached_tokens']), (2300, 7300))
        self.assertEqual(self.run_role('map')[1]['reported_uncached_tokens'], 1000)
        # Passing the ceiling is recorded, and the report is still a finished report.
        code, out = self.run_role('review-openai', '--max-tokens', '1199')
        self.assertEqual((code, out['status'], out['attention']), (0, 'reported_complete', []))
        self.assertTrue(out['over_token_ceiling'])
        self.assertTrue(self.run_record(out)['over_token_ceiling'])
        self.assertNotIn('over_token_ceiling', self.run_role('review-openai', '--max-tokens', '1200')[1])

    def test_a_refused_commit_is_counted_but_is_not_a_reason_to_doubt_the_report(self):
        code, out = self.run_role('write', env={'FAKE_MODE': 'commitdenied'})
        self.assertEqual((code, out['status'], out['attention']), (0, 'reported_complete', []))
        self.assertEqual(out['refused_commit_attempts'], 1)
        self.assertIn('Leave your changes uncommitted', self.logged('claude')['stdin'])
        code, out = self.run_role('write', env={'FAKE_MODE': 'denied'})
        self.assertEqual((code, out['status']), (1, 'needs_attention'))
        self.assertNotIn('refused_commit_attempts', out)

    def test_real_limit_messages_are_recognised_and_the_mark_lasts_until_the_stated_reset(self):
        marker = lambda name: json.loads((self.home / 'sd' / f'limit-{name}.json').read_text())
        text = "You've hit your Fable limit \u00b7 resets 3am (America/New_York). Switch to another model."
        code, out = self.run_role('plan-open', env={'FAKE_CLAUDE_LIMIT_MODEL': 'fable', 'FAKE_CLAUDE_LIMIT_TEXT': text})
        self.assertEqual((code, out['model'], out['effort']), (0, 'opus', 'high'))
        self.assertIn('hit your Fable limit', out['fallback_for']['reasons'][0])
        fable = marker('anthropic-fable')
        self.assertTrue(fable['reset_time_from_message'])
        self.assertTrue(0 < fable['until'] - time.time() <= 24 * 3600 + 120)
        code, out = self.run_role('review-google', env={'FAKE_MODE': 'quota_real'})
        self.assertEqual((out['model'], out['fallback_for']['vendor']), ('opus', 'google'), 'Fable is still marked')
        hours = (marker('google-neon')['until'] - time.time()) / 3600
        self.assertTrue(133.3 < hours < 133.4, hours)
        self.call('limits', '--clear', 'google')
        self.call('limits', '--clear', 'anthropic')
        # A message with no reset time keeps the standing cooldown.
        self.run_role('plan-open', env={'FAKE_CLAUDE_LIMIT_MODEL': 'fable'})
        fable = marker('anthropic-fable')
        self.assertFalse(fable['reset_time_from_message'])
        self.assertTrue(59 * 60 < fable['until'] - time.time() <= 60 * 60)

    # ---- what counts as an allowance denial, and as proof that no work was done

    REAL_CLAUDE = "You've hit your Opus limit \u00b7 resets 3am (America/New_York)"
    REAL_CODEX = "You've hit your usage limit. Upgrade to Pro or try again later."
    # A CLI that gave up after HTTP 429. That may be a passing slowdown, so it says nothing of the allowance.
    GENERIC_429 = ('exceeded retry limit, last status: 429 Too Many Requests', 'request rejected (429)',
                   'API Error: Request rejected (429)')

    def claude_reply(self, text, worked, **reply):
        """A failed `claude -p` run. `worked` says whether the vendor reports turns and tokens."""
        return {'FAKE_REPLY_CLAUDE': json.dumps({**reply, 'events': [{
            'type': 'result', 'subtype': 'success', 'is_error': True, 'terminal_reason': 'api_error', 'result': text,
            'session_id': 'claude-denied', 'num_turns': 6 if worked else 1, 'permission_denials': [],
            'total_cost_usd': 0.4 if worked else 0,
            'usage': {'input_tokens': 900 if worked else 0, 'output_tokens': 80 if worked else 0,
                      'cache_creation_input_tokens': 0, 'cache_read_input_tokens': 0}}]})}

    def codex_reply(self, text, worked, **reply):
        work = [{'type': 'item.completed', 'item': {'type': 'command_execution'}}] if worked else []
        return {'FAKE_REPLY_CODEX': json.dumps({**reply, 'events': [
            {'type': 'thread.started', 'thread_id': 'codex-denied'}, {'type': 'turn.started'}, *work,
            {'type': 'error', 'message': text}, {'type': 'turn.failed', 'error': {'message': text}}]})}

    def assert_one_failed_writer(self, out, code, error, changed):
        """The first writer's failure is the answer: no second writer, no mark."""
        self.assertEqual((code, out['status'], out['model'], out['error'], out['changed_paths']),
                         (1, 'failed', 'opus', error, changed))
        self.assertNotIn('fallback_for', out)
        self.assertNotIn('limited_until_utc', out)
        self.assertEqual((self.calls('claude'), self.calls('codex'), self.calls('agy')), (1, 0, 0))
        self.assertEqual(self.call('limits')[1]['limited'], {})
        self.assertIs(self.run_record(out)['no_work_verified'], False)

    def test_a_disk_quota_error_after_an_edit_never_starts_a_second_writer(self):
        self.git('init', '-q')
        self.git('add', '.')
        self.git('commit', '-qm', 'base')
        text = "EDQUOT: disk quota exceeded, write '/repo/app.py'"
        code, out = self.run_role('write-hard', env=self.claude_reply(
            text, True, edit='half.txt', stderr='Disk quota exceeded (os error 122)\nHTTP 429\n'))
        self.assert_one_failed_writer(out, code, text, ['half.txt'])
        self.assertEqual((self.repo / 'half.txt').read_text(), 'half-done work')

    def test_a_genuine_denial_after_work_is_a_writers_ordinary_failure(self):
        # Not a git folder either: the edit is found by content, and the vendor's own count shows work.
        code, out = self.run_role('write-hard', env=self.claude_reply(self.REAL_CLAUDE, True, edit='half.txt'))
        self.assert_one_failed_writer(out, code, self.REAL_CLAUDE, ['half.txt'])
        self.assertTrue((self.repo / 'half.txt').exists())

    def test_a_writer_denial_without_the_vendors_own_count_is_not_proof_of_no_work(self):
        reply = json.loads(self.claude_reply(self.REAL_CLAUDE, False)['FAKE_REPLY_CLAUDE'])
        for gone in ('usage', 'num_turns'):
            event = {key: value for key, value in reply['events'][0].items() if key != gone}
            (self.log / 'claude.calls').unlink(missing_ok=True)
            code, out = self.run_role('write-hard', env={'FAKE_REPLY_CLAUDE': json.dumps({'events': [event]})})
            self.assert_one_failed_writer(out, code, self.REAL_CLAUDE, [])

    def test_an_unused_writer_denial_still_moves_to_the_fallback_writer(self):
        code, out = self.run_role('write-hard', env={'FAKE_CLAUDE_LIMIT_MODEL': 'opus',
                                                     'FAKE_CLAUDE_LIMIT_TEXT': self.REAL_CLAUDE})
        self.assertEqual((code, out['status'], out['model'], self.calls('claude')), (0, 'reported_complete', 'fable', 2))
        denied = json.loads((Path(out['fallback_for']['limited_run_dir']) / 'result.json').read_text())
        self.assertEqual((denied['status'], denied['no_work_verified'], denied['limit']['reason'], denied['limit']['model'],
                          denied['limit']['reset_time_from_message']),
                         ('limit_reached', True, self.REAL_CLAUDE, 'opus', True))

    def test_a_generic_429_is_an_ordinary_failure_with_no_mark_and_no_second_writer(self):
        for count, text in enumerate(self.GENERIC_429, 1):
            code, out = self.run_role('write-hard', env=self.claude_reply(text, False))
            self.assertEqual((code, out['status'], out['model'], out['error'], out['changed_paths']),
                             (1, 'failed', 'opus', text, []))
            self.assertNotIn('fallback_for', out)
            self.assertEqual((self.calls('claude'), self.call('limits')[1]['limited']), (count, {}))

    @unittest.skipIf(os.getuid() == 0, 'root can read everything')
    def test_an_unused_denial_is_not_proof_when_the_folder_could_not_be_compared(self):
        # The vendor reports zero usage and no changed path is seen, but one new folder cannot be opened.
        sealed = self.repo / 'sealed'
        env = {**self.claude_reply(self.REAL_CLAUDE, False), 'FAKE_DO': "import os; os.mkdir('sealed', 0)"}
        for prepare in (lambda: None, self.commit_base):
            prepare()
            first = self.run_role('write-hard')[1]
            for extra, claim in (((), None), (('--resume-run', first['run_dir']), 'spent')):
                (self.log / 'claude.calls').unlink()
                code, out = self.run_role('write-hard', *extra, env=env)
                sealed.chmod(0o700)
                sealed.rmdir()
                self.assert_one_failed_writer(out, code, self.REAL_CLAUDE, [])
                self.assertIs(out['changed_paths_incomplete'], True)
                self.assertEqual((len(out['attention']), self.run_record(out)['followup_claim']), (1, claim))
                self.assertRegex(out['attention'][0], '^changed_paths may be incomplete: .*sealed|^changed_paths '
                                                      'may be incomplete: Git could not open every folder')
                self.assertNotIn('followup_released', out)
            self.assertEqual(self.run_role('write-hard', '--resume-run', first['run_dir'])[0], 2)

    def test_a_scratch_writer_is_started_again_only_when_it_provably_never_began(self):
        def scratch():
            return Path(self.call('scratch', '--from', str(self.repo))[1]['scratch'])
        # A refused tool call means the model had already begun, so there is no retry and no hand-over.
        code, out = self.run_role('build-new', cwd=scratch(), env={'FAKE_MODE': 'softdeny_empty'})
        self.assertEqual((code, out['status'], out['vendor']), (1, 'no_answer', 'google'))
        self.assertNotIn('retry_of', out)
        self.assertEqual((self.calls('agy'), self.calls('claude')), (1, 0))
        denial = {'conversation_id': 'conv-1', 'status': 'ERROR', 'finished_reason': 'model_error', 'response': '',
                  'error': 'Individual quota reached. Resets in 2h.', 'num_turns': 3,
                  'usage': {'input_tokens': 500, 'output_tokens': 40, 'total_tokens': 540}}
        code, out = self.run_role('build-new', cwd=scratch(), env={
            'FAKE_REPLY_AGY': json.dumps({'edit': 'half.html', 'events': [denial]})})
        self.assertEqual((code, out['status'], out['vendor'], out['error']), (1, 'failed', 'google', denial['error']))
        self.assertEqual((self.calls('agy'), self.calls('claude'), self.call('limits')[1]['limited']), (2, 0, {}))
        code, out = self.run_role('build-new', cwd=scratch(), env={'FAKE_MODE': 'quota_real'})
        self.assertEqual((code, out['vendor'], out['model']), (0, 'anthropic', 'fable'))
        self.assertEqual((self.calls('agy'), self.calls('claude')), (3, 1))

    def test_stderr_and_local_errors_are_never_an_allowance_denial_even_for_a_reader(self):
        stderr = 'HTTP 429 Too Many Requests\nquota exceeded\n' + self.REAL_CLAUDE + '\n'
        for text in ('Connection closed', 'Tool WebFetch failed: 429 Too Many Requests', 'quota',
                     'Disk quota exceeded', 'read 429 lines, then lost the connection'):
            code, out = self.run_role('plan-open', env=self.claude_reply(text, False, stderr=stderr))
            self.assertEqual((code, out['status'], out['model'], out['error']), (1, 'failed', 'fable', text))
            self.assertNotIn('fallback_for', out)
        self.assertEqual((self.calls('claude'), self.call('limits')[1]['limited']), (5, {}))

    def test_allowance_wording_is_matched_only_where_the_vendor_reports_it(self):
        worker = self.trace_module()
        def seen(text, patterns=None, **outcome):
            return worker.limit_message('failed', {'vendor_failed': True, 'vendor_error': text, **outcome},
                                        patterns or worker.DEFAULT_LIMIT_PATTERNS)
        for text in ("You've hit your Fable limit \u00b7 resets 3am (America/New_York)", 'You\u2019ve hit your limit',
                     "You've reached your Opus weekly limit", self.REAL_CODEX, 'usage limit',
                     'Usage limit reached for this model. Resets Monday.', 'Claude AI usage limit reached|1796900000',
                     '5-hour limit reached \u00b7 resets 3pm', 'API Error: Rate limit reached',
                     'API Error: 429 {"type":"error","error":{"type":"rate_limit_error","message":"slow down"}}',
                     'Individual quota reached. Please upgrade your subscription to increase your limits. Resets in 133h21m28s.',
                     'RESOURCE_EXHAUSTED: quota exceeded for gemini-4-neon; resets in 3h',
                     'Quota exceeded. Check your plan and billing details.', 'Your workspace is out of credits.',
                     'No capacity available for model gemini-4-neon on the server'):
            self.assertEqual(seen(text), text)
        for text in ('429', 'HTTP 429', *self.GENERIC_429, 'quota', 'quota exceeded', 'Disk quota exceeded', 'EDQUOT: disk quota exceeded, write',
                     'RESOURCE_EXHAUSTED: disk quota exceeded', 'No space left on device (os error 28)',
                     "You've hit your step limit", "You've reached your output token limit", 'Step limit reached',
                     "You've hit your disk storage limit", 'context window limit exceeded', 'error_max_turns',
                     'Tool Bash failed: usage limit reached', 'the test at line 429 checks the rate limit',
                     'I added a rate limit; usage limit reached is now handled', 'too many requests', '', None, {'code': 429}):
            self.assertIsNone(seen(text), text)
        # The owner's own patterns search the same place and are held to the same exclusions.
        self.assertEqual(seen('Plan pool drained, quota gone', ['quota']), 'Plan pool drained, quota gone')
        self.assertIsNone(seen('Disk quota exceeded', ['quota']))
        self.assertIsNone(seen(self.REAL_CODEX, vendor_failed=False), 'the turn finished')
        for status in ('timeout', 'step_limit', 'cancelled', 'scope_violation', 'no_answer', 'needs_attention'):
            self.assertIsNone(worker.limit_message(status, {'vendor_failed': True, 'vendor_error': self.REAL_CODEX},
                                                   worker.DEFAULT_LIMIT_PATTERNS), status)

    def test_a_run_that_hit_its_own_turn_limit_is_not_an_allowance_denial(self):
        reply = json.loads(self.claude_reply(self.REAL_CLAUDE, False)['FAKE_REPLY_CLAUDE'])
        for change in ({'subtype': 'error_max_turns'}, {'terminal_reason': 'max_turns'}):
            event = {**reply['events'][0], **change}
            out = self.run_role('plan-open', env={'FAKE_REPLY_CLAUDE': json.dumps({'events': [event]})})[1]
            self.assertEqual((out['status'], out['model']), ('step_limit', 'fable'), change)
            self.assertIs(self.run_record(out)['no_work_verified'], False)
            self.assertEqual(self.call('limits')[1]['limited'], {})
            self.assertEqual(self.run_role('plan-open', '--resume-run', out['run_dir'])[0], 2)

    def test_the_launchers_own_stop_ranks_above_claudes_turn_limit(self):
        worker = self.trace_module()
        adapter = worker.ClaudeAdapter()
        def outcome(**change):
            return adapter.finish(json.dumps({'type': 'result', 'subtype': 'success', 'is_error': False, 'result': 'done',
                                              'session_id': 's', 'num_turns': 3, **change}), '', {})
        turns = outcome(subtype='error_max_turns', is_error=True)
        self.assertEqual([worker.classify(adapter, turns, 1, stop, violation) for stop, violation in (
            ('timeout', False), ('cancelled', False), ('step_limit', False), (None, True), (None, False))],
            ['timeout', 'cancelled', 'step_limit', 'scope_violation', 'step_limit'])
        # Only the structured fields say so, never the worker's prose.
        for change, status in (({'result': 'error_max_turns max_turns'}, 'reported_complete'),
                               ({'subtype': 'error_during_execution', 'result': 'max_turns'}, 'failed')):
            self.assertEqual(worker.classify(adapter, outcome(**change), 0, None, False), status)

    def test_codex_activity_of_any_kind_is_not_an_unused_run(self):
        out = self.run_role('triage', env=self.codex_reply(self.REAL_CODEX, False))[1]
        self.assertEqual((out['status'], self.run_record(out)['no_work_verified']), ('limit_reached', True))
        clean = json.loads(self.codex_reply(self.REAL_CODEX, False)['FAKE_REPLY_CODEX'])['events']
        for extra in ({'type': 'item.started', 'item': {'type': 'file_change'}}, {'type': 'something.new'}, 'not an event'):
            out = self.run_role('triage', env={'FAKE_REPLY_CODEX': json.dumps(
                {'events': [*clean[:2], extra, *clean[2:]]})})[1]
            self.assertEqual((out['status'], self.run_record(out)['no_work_verified']), ('limit_reached', False), extra)
        # The realism writer has no other seat; after work its denial is an ordinary failure too.
        out = self.run_role('write-realism', env=self.codex_reply(self.REAL_CODEX, True))[1]
        self.assertEqual((out['status'], out['error']), ('failed', self.REAL_CODEX))

    def test_reset_times_are_read_from_both_wordings_and_nothing_else(self):
        worker = self.trace_module()
        self.assertAlmostEqual(worker.reset_minutes('Individual quota reached. Resets in 133h21m28s.'), 8001 + 28 / 60)
        self.assertEqual(worker.reset_minutes('resets in 45m'), 45)
        self.assertEqual(worker.reset_minutes('quota exceeded; resets in 3h'), 180)
        self.assertEqual(worker.reset_minutes('Resets in 2d 1h'), 49 * 60)
        now = dt.datetime(2026, 12, 9, 22, 30, tzinfo=dt.timezone.utc)      # 17:30 in New York
        self.assertEqual(worker.reset_minutes('resets 3am (America/New_York)', now), 9.5 * 60)
        self.assertEqual(worker.reset_minutes('resets 6:15pm (America/New_York)', now), 45)
        self.assertEqual(worker.reset_minutes('resets 5:30pm (America/New_York)', now), 24 * 60, 'never zero')
        for silent in ('Usage limit reached for this model. Resets Monday.', 'resets 3am (Nowhere/Invalid)',
                       'resets 13pm (UTC)', 'resets in 0s', '', None):
            self.assertIsNone(worker.reset_minutes(silent, now), silent)
        self.assertEqual(worker.mark_minutes('Resets in 9999h', 60), (worker.MAX_MARK_MINUTES, True))
        self.assertEqual(worker.mark_minutes('no time given', 60), (60, False))
        is_commit = worker.ClaudeAdapter.is_commit_attempt
        bash = lambda command: {'tool_name': 'Bash', 'tool_input': {'command': command}}
        for command in ('git commit -m x', 'git add a && git commit -qm x', 'git -C sub commit -m x', 'git push origin main'):
            self.assertTrue(is_commit(bash(command)), command)
        for command in ('python3 edit.py', 'git status', 'git diff --cached', 'echo commit', 'git log --grep commit'):
            self.assertFalse(is_commit(bash(command)), command)
        self.assertFalse(is_commit({'tool_name': 'Edit'}))

    def test_project_rules_close_folders_and_reach_every_worker(self):
        base = Path(self.tmp.name)
        copy = base / 'copies' / 'one'
        shutil.copytree(self.repo, copy)
        rules = base / 'project-rules.json'
        env = {'SD_PROJECT_RULES': str(rules)}
        rules.write_text(json.dumps({'projects': [
            {'name': 'outer', 'under': str(base), 'contract': ['This line is for the outer project.']},
            {'name': 'desk', 'under': [str(self.repo), str(base / 'copies')], 'no_workers_in': [str(self.repo)],
             'refuse_if_present': ['research'],
             'contract': ['Cap every test run at 4 GB of memory.', 'Use example.com addresses in tests.']}]}))
        code, out = self.run_role('review-openai', env=env)
        self.assertEqual((code, out['status']), (2, 'blocked'))
        self.assertIn('Project rule (desk): workers do not run in', out['message'])
        self.assertEqual(self.calls('codex'), 0)
        for role, name in (('review-openai', 'codex'), ('write', 'claude'), ('review-google', 'agy')):
            code, out = self.run_role(role, cwd=copy, env=env)
            self.assertEqual((code, out['project_rules']), (0, 'desk'), role)
            seen = self.logged(name)
            text = seen['stdin'] or seen['argv'][seen['argv'].index('-p') + 1]
            self.assertIn("Rules from this project's owner", text)
            self.assertIn('- Cap every test run at 4 GB of memory.', text)
            self.assertNotIn('outer project', text, 'the nearest project wins')
        (copy / 'research').mkdir()
        code, out = self.run_role('map', cwd=copy, env=env)
        self.assertEqual(code, 2)
        self.assertIn('holds research', out['message'])
        # A folder outside every project has no rules; one under only the outer project gets the outer rules.
        elsewhere = Path(tempfile.mkdtemp(dir=self.home))
        (elsewhere / 'app.py').write_text('x = 1\n')
        code, out = self.run_role('lookup', cwd=elsewhere, env=env)
        self.assertEqual((code, out.get('project_rules')), (0, 'outer'))
        self.assertTrue(self.call('doctor', env=env)[1]['project_rules_file']['present'])
        self.assertFalse(self.call('doctor')[1]['project_rules_file']['present'])
        self.assertNotIn('project_rules', self.run_role('lookup')[1], 'no file means no rules')
        # A file that cannot be read blocks: a typing slip must not switch the rules off.
        for broken in ('{not json', json.dumps({'projects': [{'name': 'x'}]}), json.dumps([]),
                       json.dumps({'projects': [{'name': 'x', 'under': '/', 'contract': 'not a list'}]})):
            rules.write_text(broken)
            code, out = self.run_role('lookup', env=env)
            self.assertEqual((code, out['status']), (2, 'blocked'), broken)

    def test_the_owner_may_count_test_lines_for_less_toward_a_large_change(self):
        self.git('init', '-q')
        (self.repo / 'tests').mkdir()
        (self.repo / 'tests' / 'test_app.py').write_text('def test(): pass\n')
        self.git('add', '.')
        self.git('commit', '-qm', 'base')
        (self.repo / 'app.py').write_text('print("hello")\n')
        (self.repo / 'tests' / 'test_big.py').write_text('assert True\n' * 500)
        out = self.call('tier', '--cwd', str(self.repo))[1]
        self.assertEqual((out['floor'], out['test_lines'], out['test_line_weight']), ('large', 500, 1))
        self.assertEqual(out['lines'], 502)
        half = self.call('tier', '--cwd', str(self.repo), env=self.roles_file(lambda d: d['tier'].update(test_line_weight=0.5)))[1]
        self.assertEqual(half['floor'], 'medium', '2 code lines and 250 counted test lines')
        self.assertEqual(half['lines'], 502, 'the true count is still shown')
        near = self.call('tier', '--cwd', str(self.repo), env=self.roles_file(lambda d: d['tier'].update(test_line_weight=0.8)))[1]
        self.assertEqual(near['floor'], 'large')
        self.assertIn('500 of them in tests, counted at 0.8', near['reasons'][0])
        for wrong in (2, -1, 'half', True):
            self.assertEqual(self.call('tier', '--cwd', str(self.repo),
                                       env=self.roles_file(lambda d: d['tier'].update(test_line_weight=wrong)))[0], 2, wrong)
        # Code lines are never discounted.
        (self.repo / 'app.py').write_text('x = 1\n' * 450)
        none = self.call('tier', '--cwd', str(self.repo), env=self.roles_file(lambda d: d['tier'].update(test_line_weight=0)))[1]
        self.assertEqual(none['floor'], 'large')

    def test_the_log_tells_finished_by_its_followup_from_reworked_and_sums_time_and_cost(self):
        for flags in (['accepted-after-followup', '--note', 'test gaps closed'], ['reworked', '--rework-cause', 'defect']):
            _, run = self.run_role('write')
            self.assertEqual(self.call('log', '--run', run['run_dir'], '--outcome', *flags)[0], 0)
        seat = next(iter(self.call('stats')[1]['seats'].values()))
        self.assertEqual((seat['entries'], seat['accepted-after-followup'], seat['reworked'], seat['accepted']), (2, 1, 1, 0))
        self.assertEqual((seat['cost_usd_estimate'], seat['uncached_tokens'], seat['rework_causes']),
                         (0.24, 4600, {'defect': 1}))
        self.assertGreaterEqual(seat['worker_hours'], 0)

    def test_advice_roles_ask_one_vendor_for_its_own_recommendation(self):
        code, out = self.run_role('advise-openai', '--effort', 'xhigh', '--web')
        self.assertEqual((code, out['model']), (0, 'gpt-6.3-astra'))
        seen = self.logged('codex')
        self.assertIn('independent second opinion', seen['stdin'])
        self.assertIn('web_search="live"', seen['argv'])
        self.assertEqual(self.run_role('advise-anthropic')[1]['model'], 'opus')
        # Asked for Google's view, only Google will do: there is no seat to hand over to.
        code, out = self.run_role('advise-google', env={'FAKE_MODE': 'quota_real'})
        self.assertEqual((code, out['status'], out['vendor']), (1, 'limit_reached', 'google'))
        self.assertEqual(self.calls('claude'), 1)

    def test_helium_effort_uses_exact_catalog_id(self):
        code, out = self.run_role('advise-helium', '--effort', 'xhigh')
        self.assertEqual((code, out['model'], out['effort']), (0, 'gemini-helium-xhigh', 'xhigh'))

    def test_a_model_named_advice_role_asks_that_model_and_no_other(self):
        # Fails if one of these roles pointed at its vendor's usual advice seat, lost the advice lens,
        # or had a seat to hand over to.
        asked = {'advise-fable': ('anthropic', 'fable'), 'advise-haiku': ('anthropic', 'haiku'),
                 'advise-sol': ('openai', 'gpt-6.2-sol'), 'advise-terra': ('openai', 'gpt-6.1-terra'),
                 'advise-luna': ('openai', 'gpt-6-luna'), 'advise-carbon': ('google', 'gemini-4-carbon-high'),
                 'advise-hydrogen': ('google', 'gemini-4-hydrogen-high'),
                 'advise-helium': ('google', 'gemini-helium-high')}
        cli = {'anthropic': 'claude', 'openai': 'codex', 'google': 'agy'}
        for role, (vendor, model) in asked.items():
            code, out = self.run_role(role)
            self.assertEqual((code, out['status'], out['vendor'], out['model'], out['effort']),
                             (0, 'reported_complete', vendor, model, 'high'), role)
            seen = self.logged(cli[vendor])
            self.assertIn('independent second opinion', seen['stdin'] + ' '.join(seen['argv']), role)
        self.assertEqual((self.calls('claude'), self.calls('codex'), self.calls('agy')), (2, 3, 3))
        code, out = self.run_role('advise-fable', env={'FAKE_CLAUDE_LIMIT_MODEL': 'fable'})
        self.assertEqual((code, out['status'], out['vendor'], out['model']), (1, 'limit_reached', 'anthropic', 'fable'))
        self.assertEqual((self.calls('claude'), self.calls('codex'), self.calls('agy')), (3, 3, 3))

    def test_a_brief_from_standard_input_reaches_a_fallback_seat_too(self):
        code, out = self.call('run', '--role', 'map', '--cwd', str(self.repo), '--brief-file', '-',
                              stdin='trace the caller of app', env={'FAKE_MODE': 'quota'})
        self.assertEqual((code, out['vendor']), (0, 'anthropic'))
        self.assertIn('trace the caller of app', self.logged('claude')['stdin'])


if __name__ == '__main__':
    unittest.main(verbosity=1)
