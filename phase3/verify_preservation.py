"""Read-only final checkpoint, protected-input and local backup verification."""
import json
import subprocess
import sys
from pathlib import Path
from recovery.assets import ROOT, ARTIFACTS, verify_originals, sha256, write_json
from recovery.graph import verify_database


def main():
    assets = verify_originals()
    graph = verify_database(ARTIFACTS / "historical-recovery.json", ROOT / ".recovery-local/primary.local.json")
    backups = json.loads((ARTIFACTS / "backup-results.json").read_text(encoding="utf-8"))
    verified = {}
    for kind in ("native", "logical"):
        entry = backups[kind]
        actual = sha256(ROOT / entry["archive"])
        assert actual == entry["sha256"]
        verified[kind] = {"sha256": actual, "unchanged": True}
    git = lambda *args: subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()
    checkpoint = git("rev-parse", "HEAD")
    assert checkpoint.startswith("9e8699b")
    phase2_diff = git("diff", "--name-only", "HEAD", "--", "recovery", "crime-intelligence-platform/graph/import_data.py")
    assert not phase2_diff
    ignored = subprocess.run(["git", "check-ignore", ".recovery-local/primary.local.json", ".recovery-local/auth.local.json", ".recovery-local/phase3-evidence/session.local.json"],cwd=ROOT,capture_output=True,text=True)
    assert ignored.returncode == 0 and len(ignored.stdout.splitlines()) == 3
    sys.path.insert(0,str(ROOT/"crime-intelligence-platform"))
    from app import create_app, PROTECTED
    from application_config import ApplicationConfig
    app = create_app(ApplicationConfig(recovery_config_path=str(ROOT/".recovery-local/primary.local.json")))
    routes = [{"path":str(rule),"methods":sorted(rule.methods-{"HEAD","OPTIONS"}),"access":"protected" if rule.endpoint in PROTECTED else "public","handler":rule.endpoint} for rule in app.url_map.iter_rules() if rule.endpoint!="static"]
    write_json(ROOT/"phase3/evidence/endpoints.json",routes)
    write_json(ROOT/"phase3/evidence/preservation.json",{"checkpoint":checkpoint,"branch":git("branch","--show-current"),"protectedAssets":assets,"primaryDatabase":graph,"backups":verified,"phase2FilesUnchangedSinceCheckpoint":True,"machineLocalConfigurationsIgnored":True})
    from services.analytics import AnalyticsService
    metrics=app.extensions["analytics"].national()
    predictions={name:app.extensions["legacy_model"].predict_state(app.extensions["analytics"].state(name)) for name in ("andhra pradesh","delhi","nagaland")}
    write_json(ROOT/"phase3/evidence/reconciliation.json",{"metrics":metrics,"sampleExperimentalPredictions":predictions})
    app.extensions["database"].close()
    print("Six assets and both backups unchanged; primary 36 nodes/0 relationships; Phase 2 tooling unchanged")


if __name__ == "__main__": main()
