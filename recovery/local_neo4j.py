"""Project-local Community server management; no Windows services/global Java changes."""
import ctypes
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import time
import uuid
from pathlib import Path

from recovery.assets import ROOT, write_json
from recovery.graph import LOCAL, MARKER, SERVER_VERSION

PORTS = {"primary": (17687, 17474), "test": (17688, 17475), "restore": (17689, 17476)}
# Separate Phase 4 homes retain the original three instances and flat regression target.
PORTS.update({"staging": (17690, 17477), "temporal-test": (17691, 17478), "temporal-restore": (17692, 17479), "phase5-restore": (17693, 17480), "phase5-logical": (17694, 17481)})
PORTS.update({'cade-test':(17695,17482),'cade-rehearsal':(17696,17483),'cade-restore':(17697,17484),'cade-logical':(17698,17485),'phase7-restore':(17699,17486),'phase7-logical':(17700,17487)})


def java_home():
    homes = list((LOCAL / "tools" / "jdk").glob("*/bin/java.exe"))
    if len(homes) != 1:
        raise ValueError("Expected exactly one private JDK")
    return homes[0].parents[1]


def child_environment(home):
    # Deliberate allowlist: no historical Aura, AI provider or Supabase credentials.
    environment = {k: v for k, v in os.environ.items()
                   if k.upper() in {"SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP", "SYSTEMDRIVE", "PROCESSOR_ARCHITECTURE"}}
    environment.update({"JAVA_HOME": str(java_home()), "NEO4J_HOME": str(home), "NEO4J_CONF": str(home / "conf"),
                        "PATH": str(java_home() / "bin") + os.pathsep + str(Path(os.environ["SYSTEMROOT"]) / "System32")})
    return environment


def admin(home, arguments):
    java = java_home() / "bin" / "java.exe"
    command = [str(java), "-cp", str(home / "lib" / "*"), "org.neo4j.cli.AdminTool", *arguments]
    completed = subprocess.run(command, cwd=home, env=child_environment(home), capture_output=True, text=True, timeout=180)
    if completed.returncode:
        (home / "logs" / "admin-last-error.log").write_text(completed.stdout + completed.stderr, encoding="utf-8")
        raise RuntimeError("Neo4j admin operation failed; inspect ignored instance admin log")
    return completed.stdout


def prepare(role):
    if role not in PORTS:
        raise ValueError("Invalid instance role")
    home = LOCAL / "neo4j" / role
    config_path = LOCAL / f"{role}.local.json"
    if home.exists() or config_path.exists():
        raise ValueError("Target already exists; refusing overwrite")
    bolt, http = PORTS[role]
    for port in (bolt, http):
        with socket.socket() as check:
            check.bind(("127.0.0.1", port))
    distribution = LOCAL / "tools" / "neo4j" / f"neo4j-community-{SERVER_VERSION}"
    shutil.copytree(distribution, home)
    (home / "conf" / "neo4j.conf").write_text(
        "server.default_listen_address=127.0.0.1\n"
        "server.default_advertised_address=127.0.0.1\n"
        f"server.bolt.listen_address=127.0.0.1:{bolt}\n"
        f"server.bolt.advertised_address=127.0.0.1:{bolt}\n"
        "server.bolt.enabled=true\n"
        f"server.http.listen_address=127.0.0.1:{http}\n"
        f"server.http.advertised_address=127.0.0.1:{http}\n"
        "server.http.enabled=true\nserver.https.enabled=false\n"
        "dbms.security.auth_enabled=true\ninitial.dbms.default_database=neo4j\n"
        "dbms.usage_report.enabled=false\n"
        "server.memory.heap.initial_size=128m\nserver.memory.heap.max_size=256m\n"
        "server.memory.pagecache.size=128m\n"
        "db.transaction.timeout=30s\n", encoding="utf-8")
    instance_id = str(uuid.uuid4())
    write_json(home / "recovery-instance.json", {"environment": MARKER, "role": role,
               "instance_id": instance_id, "bolt_port": bolt, "http_port": http, "server_version": SERVER_VERSION})
    password = secrets.token_urlsafe(32)
    while password.startswith("-"):
        password = secrets.token_urlsafe(32)
    admin(home, ["dbms", "set-initial-password", password])
    write_json(config_path, {"environment": MARKER, "role": role, "instance_id": instance_id,
               "home": str(home), "uri": f"bolt://127.0.0.1:{bolt}", "database": "neo4j",
               "database_id": None, "username": "neo4j", "password": password})
    return {"role": role, "prepared": True}


def config_for_role(role):
    if role not in PORTS:
        raise ValueError("Invalid instance role")
    path = LOCAL / f"{role}.local.json"
    config = json.loads(path.read_text(encoding="utf-8"))
    home = Path(config["home"]).resolve()
    if home != (LOCAL / "neo4j" / role).resolve():
        raise ValueError("Unexpected instance home")
    marker = json.loads((home / "recovery-instance.json").read_text())
    if marker["instance_id"] != config["instance_id"] or marker["environment"] != MARKER or marker["role"] != role:
        raise ValueError("Instance marker mismatch")
    if config["uri"] != f"bolt://127.0.0.1:{PORTS[role][0]}" or config["database"] != "neo4j":
        raise ValueError("Invalid local target")
    return path, config, home


def start(role):
    path, config, home = config_for_role(role)
    runtime_file = home / "runtime.json"
    if runtime_file.exists() and json.loads(runtime_file.read_text()).get("running"):
        raise ValueError("Instance marked running; verify/stop it before another launch")
    for port in PORTS[role]:
        with socket.socket() as check:
            check.bind(("127.0.0.1", port))
    java = java_home() / "bin" / "java.exe"
    controller = LOCAL / "tools" / "controller"
    controller.mkdir(exist_ok=True)
    compiled = subprocess.run([str(java_home() / "bin" / "javac.exe"), "-cp", str(home / "lib" / "*"),
                               "-d", str(controller), str(ROOT / "recovery" / "RecoveryServer.java")],
                              capture_output=True, text=True, timeout=30)
    if compiled.returncode:
        raise RuntimeError("Recovery lifecycle controller compilation failed")
    stop_request = home / "request-stop"
    if stop_request.exists():
        stop_request.unlink()
    command = [str(java), "-Xms128m", "-Xmx256m", "-XX:+UseG1GC", "-XX:+ExitOnOutOfMemoryError",
               "--add-opens=java.base/java.nio=ALL-UNNAMED", "--add-opens=java.base/java.lang=ALL-UNNAMED",
               "-Dfile.encoding=UTF-8", "-cp", str(home / "lib" / "*") + os.pathsep + str(controller),
               "RecoveryServer", str(home), config["instance_id"]]
    info = subprocess.STARTUPINFO()
    info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    info.wShowWindow = 0  # SW_HIDE; user never receives a visible console window.
    with (home / "logs" / "recovery-console.log").open("ab") as log:
        process = subprocess.Popen(command, cwd=home, env=child_environment(home), stdin=subprocess.DEVNULL,
                                   stdout=log, stderr=log, creationflags=subprocess.CREATE_NEW_CONSOLE, startupinfo=info)
    write_json(runtime_file, {"pid": process.pid, "running": True, "instance_id": config["instance_id"], "controller": "RecoveryServer-v1"})
    from neo4j import GraphDatabase
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        if process.poll() is not None:
            write_json(runtime_file, {"pid": process.pid, "running": False, "instance_id": config["instance_id"]})
            raise RuntimeError("Neo4j exited; inspect ignored recovery-console.log")
        try:
            with GraphDatabase.driver(config["uri"], auth=(config["username"], config["password"]), connection_timeout=2) as driver:
                with driver.session(database="neo4j") as session:
                    identity = session.run("CALL db.info() YIELD id, name RETURN id, name").single()
                    if config["database_id"] is not None and config["database_id"] != identity["id"]:
                        raise ValueError("Enrolled database identity changed")
                    config["database_id"] = identity["id"]
                    write_json(path, config)
            return {"role": role, "running": True, "pid": process.pid, "server_version": SERVER_VERSION}
        except ValueError:
            raise
        except Exception:
            time.sleep(1)
    raise TimeoutError("Local Neo4j startup timed out; inspect ignored logs")


def stop(role):
    _, config, home = config_for_role(role)
    runtime = json.loads((home / "runtime.json").read_text())
    if not runtime.get("running"):
        return {"role": role, "running": False, "already_stopped": True}
    pid = runtime["pid"]
    if runtime.get("controller") != "RecoveryServer-v1":
        raise RuntimeError("Unsupported lifecycle controller; do not assume a clean shutdown")
    from recovery.graph import connect, verify_identity
    with connect(config) as driver, driver.session(database=config["database"]) as session:
        verify_identity(session, config)
    log_file = home / "logs" / "neo4j.log"
    log_offset = log_file.stat().st_size
    (home / "request-stop").write_text(config["instance_id"], encoding="utf-8")
    kernel = ctypes.windll.kernel32
    kernel.OpenProcess.restype = ctypes.c_void_p
    handle = kernel.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE only.
    if handle:
        kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        status = kernel.WaitForSingleObject(handle, 60000)
        kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        kernel.CloseHandle(handle)
        if status != 0:
            raise TimeoutError("Graceful database shutdown did not finish")
    with log_file.open("rb") as stream:
        stream.seek(log_offset)
        if b"Stopped." not in stream.read():
            raise RuntimeError("Process exited without verified Neo4j clean shutdown")
    runtime["running"] = False
    runtime["clean_shutdown"] = True
    write_json(home / "runtime.json", runtime)
    return {"role": role, "running": False, "graceful_shutdown": True}
