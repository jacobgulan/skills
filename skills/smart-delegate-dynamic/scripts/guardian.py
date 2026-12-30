#!/usr/bin/env python3
"""Private helper of worker.py: start one vendor CLI and make sure its processes end with the run.

worker.py starts this with one end of a socket pair and copies of the locks the run holds. It is the
vendor's parent, in a session of its own, so it outlives a launcher that is killed. The other end of
the socket is the launcher's lifeline: when it closes, on purpose or because the launcher died, every
process left in the vendor's session is stopped. The locks are free only once this process has exited.
"""
import contextlib
import json
import os
import select
import signal
import socket
import subprocess
import sys
import time

STOP_GRACE_SECONDS = 3.0
POLL_SECONDS = 0.05


def live_groups(session):
    """Process groups that still have a running member in the vendor's session."""
    groups = set()
    for name in filter(str.isdigit, os.listdir('/proc')):
        try:
            with open(f'/proc/{name}/stat', 'rb') as stream:
                raw = stream.read()
            fields = raw[raw.rindex(b')') + 2:].split()
            # A dead main thread reads as a zombie while the process's other threads are still finishing.
            ended = fields[0] in (b'Z', b'X') and int(fields[17]) <= 1
            if int(fields[3]) == session and not ended:
                groups.add(int(fields[2]))
        except (OSError, ValueError, IndexError):
            continue   # gone, or cut short as it went; the other groups must still be stopped
    return groups


def signal_groups(groups, number):
    for group in groups:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(group, number)


def end_session(leader):
    """TERM, a grace period, then KILL until nothing runs. The leader has not been reaped, so its
    number cannot have passed to an unrelated process."""
    signal_groups(live_groups(leader), signal.SIGTERM)
    deadline = time.monotonic() + STOP_GRACE_SECONDS
    while True:
        groups = live_groups(leader)
        if not groups:
            signal_groups([leader], signal.SIGKILL)   # catches a fork that the scan of /proc missed
            groups = live_groups(leader)
            if not groups:
                return
        if time.monotonic() >= deadline:
            signal_groups(groups, signal.SIGKILL)
        time.sleep(POLL_SECONDS)


def exit_code(leader, flags=0):
    """The leader's return code as subprocess gives it, or None while it runs. Does not reap it."""
    info = os.waitid(os.P_PID, leader, os.WEXITED | os.WNOWAIT | flags)
    if info is None:
        return None
    return info.si_status if info.si_code == os.CLD_EXITED else -info.si_status


def main():
    control = socket.socket(fileno=int(sys.argv[1]))
    stopping = []
    for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        # A handler, not SIG_IGN: the vendor would inherit an ignored signal.
        if signal.getsignal(number) is not signal.SIG_IGN:
            signal.signal(number, lambda *_: stopping.append(True))

    def report(**message):
        with contextlib.suppress(OSError):   # the launcher may be gone
            control.sendall(json.dumps(message).encode() + b'\n')

    with control.makefile('rb') as stream:
        line = stream.readline()
    if not line.endswith(b'\n'):
        return   # the launcher died before it had asked for anything
    request = json.loads(line)
    try:
        vendor = subprocess.Popen(request['cmd'], cwd=request['cwd'], env=request['env'], start_new_session=True)
    except OSError as error:
        report(error=[error.errno, error.strerror, error.filename])
        return
    try:
        # Only the vendor may hold the pipes, or the launcher would miss a closed one.
        null = os.open(os.devnull, os.O_RDWR)
        os.dup2(null, 0)
        os.dup2(null, 1)
        report(pid=vendor.pid)
        while (code := exit_code(vendor.pid, os.WNOHANG)) is None and not stopping:
            if select.select([control], [], [], POLL_SECONDS)[0]:
                break   # nothing more is ever sent, so this is the end of the lifeline
        if code is None:   # it may have exited since the last look, before anything here stopped it
            code = exit_code(vendor.pid, os.WNOHANG)
        if code is not None:
            report(exit=code, before_stop=True)
        end_session(vendor.pid)
        if code is None:
            report(exit=exit_code(vendor.pid), before_stop=False)
    except BaseException:
        signal_groups([vendor.pid], signal.SIGKILL)
        raise


if __name__ == '__main__':
    main()
