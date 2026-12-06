"""Rebuild public prompts and native tables using archived source observations."""
from pathlib import Path
import tempfile
import prepare

original = Path(__file__).resolve().parent
prepare.NATIVE = original / "来源快照"
with tempfile.TemporaryDirectory() as directory:
    prepare.ROOT = Path(directory)
    prepare.main()
    for name in ("hidden.json", "prompts.json"):
        assert (original / name).read_bytes() == (prepare.ROOT / name).read_bytes(), name
        print(f"{name}: reproduced")
