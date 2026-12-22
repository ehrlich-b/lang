"""Resource bounds shared by the Linux native test drivers."""
import os
from pathlib import Path
import resource
import signal
import subprocess
import tempfile
import time


def cap():
    # Inherited by the reader, linker, program and their descendants. Never
    # loosen a stricter caller limit.
    for kind, limit in ((resource.RLIMIT_AS, 4 << 30), (resource.RLIMIT_CORE, 0)):
        soft, hard = resource.getrlimit(kind)
        bound = min(x for x in (limit, soft, hard) if x != resource.RLIM_INFINITY)
        resource.setrlimit(kind, (bound, bound))


def run(command, timeout=30, **kwargs):
    """Collect output and Linux peak RSS (largest child, including clang)."""
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        start = time.monotonic()
        with subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                              start_new_session=True, **kwargs) as proc:
            def expired(*_):
                raise subprocess.TimeoutExpired(command, timeout)

            previous = signal.signal(signal.SIGALRM, expired)
            signal.setitimer(signal.ITIMER_REAL, timeout)
            try:
                _, status, usage = os.wait4(proc.pid, 0)
                proc.returncode = os.waitstatus_to_exitcode(status)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                raise
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
                signal.signal(signal.SIGALRM, previous)
        elapsed = time.monotonic() - start
        out.seek(0)
        err.seek(0)
        result = subprocess.CompletedProcess(command, proc.returncode, out.read(), err.read())
        result.seconds = elapsed
        result.mib = usage.ru_maxrss / 1024
        return result


def compiler(path, work):
    if path is not None:
        return path.resolve()
    kernel = os.environ.get("COMPILER", "./out/lang_next")
    if "COMPILER" not in os.environ:
        subprocess.run(["make", "build"], timeout=300, check=True)
    target = Path(work) / "rattle"
    subprocess.run([kernel, "compiler", "rattle", "example/rattle/rattle.lang",
                    "--runtime", "example/rattle/runtime.lang", "-o", target],
                   env=dict(os.environ, LANGBE="llvm"), timeout=300, check=True)
    return target
