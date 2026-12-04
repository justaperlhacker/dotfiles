#!/usr/bin/env python3
"""Make DMS show the "BT 3.0-1" keyboard as connected.

Why this exists
---------------
The kernel does not emit MGMT_EV_DEVICE_CONNECTED for this keyboard's
device-initiated BR/EDR connections (see Linux commit 48adce305dc6 and
BlueZ issue #2485).  BlueZ therefore keeps org.bluez.Device1.Connected
false even though the HID link is live.  DMS faithfully renders that false
value, so the keyboard looks disconnected while it actually works.

DMS extracts its QML tree into $XDG_RUNTIME_DIR/dms-shell/<rev>/ and treats
the tree as immutable, but extraction is keyed only on .dankrev, so a
patched tree is reused for the rest of the boot.  A fresh tree appears after
each reboot or DMS update, which is why this patcher runs from the session
autostart.

The patch is display-only: it treats a live HID input device with this
keyboard's MAC as connected.  It is idempotent and all-or-nothing: if DMS
changes any anchor, nothing is written and the caller is told to skip.

Usage: dms-bt-keyboard-patch.py [--force] [--tree DIR]
Prints CHANGED, UNCHANGED, WAIT, SKIPPED or ERROR.
"""

from __future__ import annotations

import glob
import os
import shutil
import sys

PATCH_VERSION = "v1"
MARKER = f"DMS BT 3.0-1 keyboard patch {PATCH_VERSION}: begin"
MARKER_PREFIX = "DMS BT 3.0-1 keyboard patch"
CACHE_HOME = os.environ.get("XDG_CACHE_HOME") or os.path.join(
    os.path.expanduser("~"), ".cache"
)
CACHE_ROOT = os.path.join(CACHE_HOME, "dms-bt-keyboard-patch")

# Anchors are exact snippets from the DMS 2.1.2 QML tree.  A mismatch means
# DMS changed; refuse to half-apply instead of guessing.
SERVICE_INJECT = (
    '    readonly property var log: Log.scoped("BluetoothService")\n',
    '''    readonly property var log: Log.scoped("BluetoothService")

    // --- DMS BT 3.0-1 keyboard patch v1: begin ---
    // The kernel never reports this keyboard's device-initiated BR/EDR
    // connections to BlueZ (commit 48adce305dc6), so Device1.Connected
    // stays false while the HID link is live.  Use the live HID input
    // device as the source of truth for display purposes.
    readonly property string _btKeyboardAddress: "d4:47:65:c1:f2:7c"
    property bool _btKeyboardLinkPresent: false

    function isBtKeyboard(dev) {
        return !!dev && String(dev.address || "").toLowerCase() === root._btKeyboardAddress;
    }

    function isActuallyConnected(dev) {
        if (!dev)
            return false;
        return dev.connected || (root._btKeyboardLinkPresent && root.isBtKeyboard(dev));
    }

    Timer {
        interval: 3000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: btKeyboardProbe.running = true
    }

    Process {
        id: btKeyboardProbe
        command: ["grep", "-qi", "d4:47:65:c1:f2:7c", "/proc/bus/input/devices"]
        onExited: exitCode => {
            const present = exitCode === 0;
            if (present === root._btKeyboardLinkPresent)
                return;
            root._btKeyboardLinkPresent = present;
            const kb = root.adapter?.devices?.values?.find(d => root.isBtKeyboard(d));
            root.log.info("DMS-BT-PATCH: BT 3.0-1 HID link " + (present ? "present" : "absent")
                + " (bluezConnected=" + (kb ? kb.connected : "n/a")
                + ", effective=" + root.isActuallyConnected(kb) + ")");
        }
    }
    // --- DMS BT 3.0-1 keyboard patch v1: end ---
''',
)

SERVICE_CONNECTED = (
    """        let isConnected = false;
        adapter.devices.values.forEach(dev => {
            if (dev.connected)
                isConnected = true;
        });
        return isConnected;
""",
    """        let isConnected = false;
        adapter.devices.values.forEach(dev => {
            if (root.isActuallyConnected(dev))
                isConnected = true;
        });
        return isConnected;
""",
)

TILE_PATCHES = [
    (
        "        return adapter.devices.values.find(dev => dev && (dev.paired || dev.trusted) && dev.connected) || null;\n",
        "        return adapter.devices.values.find(dev => dev && (dev.paired || dev.trusted) && BluetoothService.isActuallyConnected(dev)) || null;\n",
    ),
    (
        "                    return Number(b.connected) - Number(a.connected);\n",
        "                    return Number(BluetoothService.isActuallyConnected(b)) - Number(BluetoothService.isActuallyConnected(a));\n",
    ),
    (
        "                        active: device.connected,\n",
        "                        active: BluetoothService.isActuallyConnected(device),\n",
    ),
    (
        "                            if (device.connected) {\n",
        "                            if (BluetoothService.isActuallyConnected(device)) {\n",
    ),
]

DETAIL_PATCHES = [
    (
        "        const connected = device.connected;\n",
        "        const connected = BluetoothService.isActuallyConnected(device);\n",
    ),
    (
        """                if (a.connected !== b.connected)
                    return a.connected ? -1 : 1;
""",
        """                const aConnected = BluetoothService.isActuallyConnected(a);
                const bConnected = BluetoothService.isActuallyConnected(b);
                if (aConnected !== bConnected)
                    return aConnected ? -1 : 1;
""",
    ),
    (
        "                        readonly property bool isConnected: modelData.connected\n",
        "                        readonly property bool isConnected: BluetoothService.isActuallyConnected(modelData)\n",
    ),
]

PATCHES = {
    "Services/BluetoothService.qml": [SERVICE_INJECT, SERVICE_CONNECTED],
    "Modules/ControlCenter/Widgets/BluetoothTile.qml": TILE_PATCHES,
    "Modules/ControlCenter/Details/BluetoothDetail.qml": DETAIL_PATCHES,
}


def log(msg: str) -> None:
    print(msg, flush=True)


def find_trees() -> list[str]:
    base = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    pattern = os.path.join(base, "dms-shell", "*")
    return sorted(
        d
        for d in glob.glob(pattern)
        if os.path.isfile(os.path.join(d, "Services", "BluetoothService.qml"))
    )


def backup_root(tree: str) -> str:
    return os.path.join(CACHE_ROOT, os.path.basename(tree))


def read_file(path: str) -> str:
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


def write_file(path: str, text: str) -> None:
    """Write through the extraction's read-only mode, restoring it after."""
    mode = os.stat(path).st_mode & 0o777
    os.chmod(path, mode | 0o200)
    try:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    finally:
        os.chmod(path, mode)


def save_backup(tree: str, rel: str, path: str) -> None:
    dest = os.path.join(backup_root(tree), rel)
    if os.path.exists(dest):
        return
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.copy2(path, dest)


def restore_backup(tree: str, rel: str, path: str) -> bool:
    src = os.path.join(backup_root(tree), rel)
    if not os.path.isfile(src):
        return False
    write_file(path, read_file(src))
    return True


def patch_tree(tree: str, force: bool) -> str:
    service_path = os.path.join(tree, "Services", "BluetoothService.qml")
    service_text = read_file(service_path)
    current = MARKER in service_text
    stale = MARKER_PREFIX in service_text and not current

    if current and not force:
        return "UNCHANGED"
    if stale and not force:
        log(f"SKIPPED: older patch version in {tree}; rerun with --force")
        return "SKIPPED"

    if force:
        # Rebuild from the pristine copies saved on the first application.
        restored = 0
        for rel in PATCHES:
            path = os.path.join(tree, rel)
            if os.path.isfile(path) and restore_backup(tree, rel, path):
                restored += 1
        if restored:
            service_text = read_file(service_path)

    # Validate every anchor before touching any file (all-or-nothing).
    staged: list[tuple[str, str]] = []
    for rel, replacements in PATCHES.items():
        path = os.path.join(tree, rel)
        try:
            text = read_file(path)
        except OSError as exc:
            log(f"ERROR: cannot read {path}: {exc}")
            return "ERROR"
        for old, _new in replacements:
            count = text.count(old)
            if count != 1:
                log(
                    f"ERROR: anchor not found exactly once in {rel} "
                    f"({count} matches); DMS likely changed"
                )
                return "ERROR"
        staged.append((rel, text))

    # Back up the pristine copies, then write the patched text.
    for rel, _text in staged:
        save_backup(tree, rel, os.path.join(tree, rel))
    for rel, _text in staged:
        text = read_file(os.path.join(tree, rel))
        for old, new in PATCHES[rel]:
            text = text.replace(old, new, 1)
        write_file(os.path.join(tree, rel), text)

    return "CHANGED"


def main(argv: list[str]) -> int:
    force = "--force" in argv
    explicit_tree = None
    if "--tree" in argv:
        idx = argv.index("--tree")
        if idx + 1 < len(argv):
            explicit_tree = argv[idx + 1]

    trees = [explicit_tree] if explicit_tree else find_trees()
    if not trees:
        log("WAIT: no extracted DMS UI tree under $XDG_RUNTIME_DIR/dms-shell")
        return 0

    results = []
    for tree in trees:
        if not tree or not os.path.isdir(tree):
            log(f"ERROR: not a DMS UI tree: {tree}")
            return 1
        result = patch_tree(tree, force)
        results.append(result)
        log(f"{result}: {tree}")

    if "ERROR" in results:
        return 1
    if "CHANGED" in results:
        log("CHANGED")
    elif "SKIPPED" in results:
        log("SKIPPED")
    else:
        log("UNCHANGED")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
