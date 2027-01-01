"""Imprime o SHA-256 do requirements.txt para cache local da compilação."""
import hashlib
from pathlib import Path

print(hashlib.sha256(Path("requirements.txt").read_bytes()).hexdigest())
