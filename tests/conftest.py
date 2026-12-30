import os, tempfile
os.environ.setdefault("OVERBILL_DB", os.path.join(tempfile.mkdtemp(prefix="ob-test-"), "test.db"))
