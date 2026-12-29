"""Locks the CAD process in before the first line of generated code runs. Linux only, needs no extra rights and also works inside the container.

Three things, each inherited by every child process and impossible to take back:
- Files (Landlock): readable are only Python with its packages, the system libraries and the folder of this job. Writable are the job folder and a
  temporary folder of its own. The API key, .env, the database, other projects and /proc of the server are out of reach. Links cannot be created.
- Network (seccomp): no socket of any kind can be opened.
- Other processes (seccomp, from Landlock version 6 also signals): no reading or tracing of the memory of other processes.

Windows and macOS do not offer this. There the import list, the clean environment and the time limit remain, see report().
"""
import ctypes
import os
import platform
import struct
import sys
import sysconfig
from pathlib import Path

HERE = Path(__file__).resolve().parent
MACHINES = {"x86_64": 0xC000003E, "aarch64": 0xC00000B7}   # AUDIT_ARCH, protects against calls of a foreign architecture
# Same numbers on both machines
LANDLOCK_CREATE, LANDLOCK_ADD, LANDLOCK_RESTRICT = 444, 445, 446
PR_SET_NO_NEW_PRIVS, PR_SET_SECCOMP, SECCOMP_MODE_FILTER = 38, 22, 2

# Landlock rights, bit by bit
EXECUTE, WRITE_FILE, READ_FILE, READ_DIR, REMOVE_DIR, REMOVE_FILE = (1 << i for i in range(6))
MAKE_DIR, MAKE_REG = 1 << 7, 1 << 8
TRUNCATE = 1 << 14   # from version 3
READ = EXECUTE | READ_FILE | READ_DIR
WRITE = READ_FILE | READ_DIR | WRITE_FILE | REMOVE_DIR | REMOVE_FILE | MAKE_DIR | MAKE_REG
ONLY_FILES = EXECUTE | WRITE_FILE | READ_FILE | TRUNCATE   # rights that may be given for a single file
ALL_RIGHTS = {1: 13, 2: 14, 3: 15, 4: 15}   # version: number of known rights, from 5 it is 16

# System calls that open a network connection, reach into other processes or change the system
FORBIDDEN = {
    "x86_64": {"socket": 41, "ptrace": 101, "process_vm_readv": 310, "process_vm_writev": 311, "io_uring_setup": 425, "bpf": 321, "unshare": 272,
               "setns": 308, "mount": 165, "keyctl": 250, "add_key": 248, "request_key": 249, "pidfd_getfd": 438, "perf_event_open": 298, "userfaultfd": 323},
    "aarch64": {"socket": 198, "ptrace": 117, "process_vm_readv": 270, "process_vm_writev": 271, "io_uring_setup": 425, "bpf": 280, "unshare": 97,
                "setns": 268, "mount": 40, "keyctl": 219, "add_key": 217, "request_key": 218, "pidfd_getfd": 438, "perf_event_open": 241, "userfaultfd": 282}}


class NotLocked(RuntimeError):
    """The process could not be locked in although the system should be able to."""


def _libc():
    lib = ctypes.CDLL(None, use_errno=True)
    lib.syscall.restype = ctypes.c_long
    return lib


def _call(lib, *a):
    r = lib.syscall(*(ctypes.c_long(x) if isinstance(x, int) else x for x in a))
    if r < 0:
        e = ctypes.get_errno()
        raise OSError(e, os.strerror(e))
    return r


def landlock_version() -> int:
    """0 if the kernel does not offer Landlock."""
    if not sys.platform.startswith("linux"):
        return 0
    try:
        return _call(_libc(), LANDLOCK_CREATE, None, 0, 1)
    except OSError:
        return 0


def report() -> dict:
    """{"network": bool, "files": bool}: what this machine locks. For the note in the user interface."""
    linux = sys.platform.startswith("linux") and platform.machine() in MACHINES
    return {"network": linux, "files": linux and landlock_version() > 0}


def readable() -> list[Path]:
    """Python, its packages, the system libraries and this folder. Deliberately not the folder above it: .env may be there."""
    python = {Path(p) for p in (sys.prefix, sys.base_prefix, sys.exec_prefix, sys.base_exec_prefix, sysconfig.get_path("stdlib"), sysconfig.get_path("purelib"))}
    system = {Path(p) for p in ("/usr", "/lib", "/lib64", "/bin", "/etc/ld.so.cache", "/etc/ld.so.conf", "/etc/ld.so.conf.d", "/etc/fonts", "/etc/localtime",
                                "/var/cache/fontconfig", "/sys/devices/system", "/sys/fs/cgroup", "/proc/cpuinfo", "/proc/meminfo", "/proc/stat", "/dev/urandom", "/dev/random")}
    # A Python installed directly under / or in the home folder must not open all of it
    too_wide = {Path("/"), Path.home(), Path("/home"), Path("/root")}
    return [HERE, *sorted((python - too_wide) | system)]


def _files(lib, version, read, write):
    everything = (1 << ALL_RIGHTS.get(version, 16)) - 1
    # From version 6: no signals to and no abstract sockets of processes outside
    attributes = struct.pack("QQQ", everything, 0, 3) if version >= 6 else struct.pack("Q", everything)
    ruleset = _call(lib, LANDLOCK_CREATE, attributes, len(attributes), 0)
    try:
        for paths, rights in ((read, READ), (write, WRITE | TRUNCATE)):
            for p in paths:
                try:
                    fd = os.open(p, os.O_PATH | os.O_CLOEXEC)
                except OSError:   # does not exist on this system
                    continue
                try:
                    allowed = rights & everything & (-1 if os.path.isdir(p) else ONLY_FILES)
                    _call(lib, LANDLOCK_ADD, ruleset, 1, struct.pack("=Qi", allowed, fd), 0)
                finally:
                    os.close(fd)
        _call(lib, LANDLOCK_RESTRICT, ruleset, 0)
    finally:
        os.close(ruleset)


def _calls(lib, machine):
    """Filter program for seccomp: forbidden calls fail with “not permitted”, everything else runs."""
    statement = lambda code, k, yes=0, no=0: struct.pack("HBBI", code, yes, no, k)  # noqa: E731
    load, equal, at_least, end = 0x20, 0x15, 0x35, 0x06
    refuse, allow, kill = 0x00050000 | 1, 0x7FFF0000, 0x80000000
    program = [statement(load, 4), statement(equal, MACHINES[machine], 1, 0), statement(end, kill), statement(load, 0)]
    if machine == "x86_64":   # the second numbering of the same calls (x32)
        program += [statement(at_least, 0x40000000, 0, 1), statement(end, refuse)]
    for nr in FORBIDDEN[machine].values():
        program += [statement(equal, nr, 0, 1), statement(end, refuse)]
    program.append(statement(end, allow))
    code = ctypes.create_string_buffer(b"".join(program))
    head = struct.pack("HxxxxxxP", len(program), ctypes.addressof(code))
    if lib.prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, head, 0, 0):
        raise OSError(ctypes.get_errno(), "seccomp")


def lock(write: list[Path], read: list[Path] = ()) -> dict:
    """Locks this process and all its children. Returns what is locked. If a lock that exists here fails, nothing may run: NotLocked."""
    state = report()
    if not state["network"]:
        return state
    lib = _libc()
    try:
        if lib.prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0):
            raise OSError(ctypes.get_errno(), "no_new_privs")
        if state["files"]:
            _files(lib, landlock_version(), [*readable(), *read], [*write, Path("/dev/null"), Path("/dev/shm")])
        _calls(lib, platform.machine())
    except OSError as e:
        raise NotLocked(f"The CAD process could not be isolated ({e}), so the code was not run") from e
    return state


def lock_script(folder):
    """For the scripts of this folder, called before all other imports: threads that already run would stay outside the lock.
    The server names temporary folder and font lists in the environment, see execution.environment()."""
    given = {k: Path(os.environ[k]) for k in ("TMPDIR", "MPLCONFIGDIR", "XDG_CACHE_HOME") if os.environ.get(k)}
    tmp = [given.pop("TMPDIR")] if "TMPDIR" in given else []
    return lock([Path(folder).resolve(), *tmp], list(given.values()))
