"""Check a saved VC 5.1 starting layout without running the simulation."""
from pathlib import Path
import re
import sys
import zipfile


def check_layout(path):
    with zipfile.ZipFile(path) as data:
        if data.testzip() is not None:
            raise ValueError("Damaged archive")
        text = data.read("layout.rsc").decode("utf-8")
    parts = {}
    for block in text.split('Node "rSimResource"')[1:]:
        name, node = re.search(r'^Name "(.+)"\s+Id (\d+)', block, re.M).groups()
        key = name.split()[0]
        if key in parts:
            raise ValueError("Duplicate station: " + name)
        parts[key] = (node, set(re.findall(r"^ConnectionNode (\d+)", block, re.M)), name)
        if key.startswith(("P0", "FP0")) and '<process name=\\"' + key + '\\"' not in block:
            raise ValueError("Missing process label: " + key)
    expected = {"Crate": "Crate", "Empty": "Empty Crate", "Generic": "Generic Labeled Box"}
    for prefix, n, model in [
        ("C", 8, "Conveyor"), ("P", 8, "Process Node"), ("FP", 2, "Feeder Process"),
        ("R", 3, "Generic Articulated Robot"), ("TC", 3, "Robot Transport Controller"),
        ("F", 1, "Feeder"),
    ]:
        for i in range(1, n + 1):
            label = f"{prefix}{i:02d}"
            expected[label] = label + " " + model
    if {key: item[2] for key, item in parts.items()} != expected:
        raise ValueError("Unexpected station list. Verify component names and counts.")
    chains = ["P01 C01 C02 C03 C04 P02", "P03 C05 P04", "P05 C06",
              "F01 C07 P06", "P07 C08", "TC01 R01", "TC02 R02", "TC03 R03"]
    for chain in chains:
        steps = chain.split()
        for a, b in zip(steps, steps[1:]):
            if parts[a][0] not in parts[b][1] or parts[b][0] not in parts[a][1]:
                raise ValueError(f"Missing physical connection: {a} / {b}")
    print("OK: 28 components, 10 process labels, 14 connected pairs.")


if __name__ == "__main__":
    check_layout(Path(sys.argv[1]))
