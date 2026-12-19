"""Writes each procedure as one self-contained file into procedures/dist/, which is what the
backend signs and what the tests run. Usage: python3 procedures/build.py"""

from pathlib import Path

folder = Path(__file__).parent
library = (folder / "gamer_lib.py").read_text()
output = folder / "dist"
output.mkdir(exist_ok=True)
for source in sorted(folder.glob("*.py")):
    if source.name in ("gamer_lib.py", "linux_endpoint.py", "build.py"):
        continue
    text = source.read_text()
    if source.name in ("boot.py", "shutdown.py"):
        text = text.replace("from linux_endpoint import *\n", (folder / "linux_endpoint.py").read_text(), 1)
    assert "from gamer_lib import *\n" in text, f"{source.name} does not import gamer_lib"
    (output / source.name).write_text(text.replace("from gamer_lib import *\n", library, 1))
    print(output / source.name)
