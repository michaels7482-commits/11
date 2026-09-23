#!/usr/bin/env python3
import os
import shutil
from pathlib import Path
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

DEFAULT_TIMEOUT = float(os.environ.get("SOS_UI_SMOKE_TIMEOUT", "20"))
DEBUG_DIR = os.environ.get("SOS_UI_SMOKE_DEBUG_DIR", "").strip()


def resolve_adb() -> str:
    candidates = []
    for key in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        root = os.environ.get(key, "").strip()
        if root:
            candidates.append(Path(root) / "platform-tools" / "adb.exe")
    local = os.environ.get("LOCALAPPDATA", "").strip()
    if local:
        candidates.append(Path(local) / "Android" / "Sdk" / "platform-tools" / "adb.exe")
    found = shutil.which("adb") or shutil.which("adb.exe")
    if found:
        candidates.append(Path(found))
    for candidate in candidates:
        try:
            if candidate.is_file():
                return str(candidate)
        except OSError:
            pass
    raise SystemExit("adb.exe not found via ANDROID_HOME/ANDROID_SDK_ROOT/LOCALAPPDATA/PATH")


ADB = resolve_adb()


def capture_debug(reason: str) -> None:
    if not DEBUG_DIR:
        return
    try:
        root = Path(DEBUG_DIR)
        root.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        label = re.sub(r"[^A-Za-z0-9_.-]+", "_", reason)[:80] or "failure"
        prefix = root / f"{stamp}-{label}"
        remote = "/sdcard/ui-smoke-debug.xml"
        subprocess.run([ADB, "shell", "uiautomator", "dump", remote], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=4)
        with Path(str(prefix) + ".xml").open("wb") as fh:
            subprocess.run([ADB, "exec-out", "cat", remote], check=False, stdout=fh, stderr=subprocess.DEVNULL, timeout=4)
        with Path(str(prefix) + ".png").open("wb") as fh:
            subprocess.run([ADB, "exec-out", "screencap", "-p"], check=False, stdout=fh, stderr=subprocess.DEVNULL, timeout=4)
        with Path(str(prefix) + "-window.txt").open("wb") as fh:
            subprocess.run([ADB, "shell", "dumpsys", "window", "windows"], check=False, stdout=fh, stderr=subprocess.DEVNULL, timeout=4)
    except Exception:
        pass


def abort(message: str) -> None:
    capture_debug(message)
    raise SystemExit(message)


def recovered_local_evidence_path(remote_path: str) -> Path | None:
    if not DEBUG_DIR or not remote_path:
        return None
    name = Path(remote_path.replace('\\', '/')).name
    if not name:
        return None
    root = Path(DEBUG_DIR).parent
    root.mkdir(parents=True, exist_ok=True)
    return root / name


def dump(path='/sdcard/ui.xml'):
    last_error = None
    for attempt in range(5):
        temp = path + '.tmp'
        try:
            subprocess.run([ADB, 'shell', 'rm', '-f', temp], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=4)
            completed = subprocess.run([ADB, 'shell', 'uiautomator', 'dump', '--compressed', temp], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
            if completed.returncode != 0:
                raise RuntimeError('uiautomator dump exit ' + str(completed.returncode))
            data = subprocess.check_output([ADB, 'exec-out', 'cat', temp], stderr=subprocess.DEVNULL, timeout=10)
            root = ET.fromstring(data.decode('utf-8'))
            if path != temp:
                subprocess.run([ADB, 'shell', 'mv', temp, path], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=4)
            return root
        except Exception as exc:
            last_error = exc
            subprocess.run([ADB, 'shell', 'pkill', '-f', 'uiautomator'], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=4)
            time.sleep(min(1.0 + attempt * 0.5, 2.5))
    # Last-resort evidence path: stream validated XML directly to Windows.
    # Do not adb-push a /sdcard path from Git Bash: MSYS rewrites it to a
    # Windows-looking remote path (e.g. C:/Program Files/Git/sdcard/...).
    try:
        raw = subprocess.check_output(
            [ADB, 'exec-out', 'uiautomator', 'dump', '/dev/tty'],
            stderr=subprocess.DEVNULL, timeout=20)
        text = raw.decode('utf-8', 'ignore')
        start = text.find('<?xml')
        end = text.rfind('</hierarchy>')
        if start >= 0 and end >= start:
            data = text[start:end + len('</hierarchy>')].encode('utf-8')
            root = ET.fromstring(data.decode('utf-8'))
            local_evidence = recovered_local_evidence_path(path)
            if local_evidence is not None:
                local_evidence.write_bytes(data)
            return root
    except Exception as exc:
        last_error = exc
    abort('unable to dump UI after bounded recovery: ' + str(last_error))


def bounds_tuple(bounds):
    nums = list(map(int, re.findall(r'\d+', bounds)))
    if len(nums) != 4:
        abort('bad bounds: ' + bounds)
    return nums


def center(bounds):
    left, top, right, bottom = bounds_tuple(bounds)
    return ((left + right) // 2, (top + bottom) // 2)


def screen_size():
    try:
        out = subprocess.check_output([ADB, 'shell', 'wm', 'size'], stderr=subprocess.DEVNULL).decode('utf-8', 'ignore')
        matches = re.findall(r'(\d+)x(\d+)', out)
        if matches:
            w, h = matches[-1]
            return int(w), int(h)
    except Exception:
        pass
    return 1080, 2400


def nodes():
    return list(dump().iter('node'))


def tap_node(node):
    x, y = center(node.attrib['bounds'])
    subprocess.check_call([ADB, 'shell', 'input', 'tap', str(x), str(y)])


def matching_nodes(ns, value):
    needle = value.casefold()
    exact = [n for n in ns if n.attrib.get('text', '').casefold() == needle or n.attrib.get('content-desc', '').casefold() == needle]
    partial = [n for n in ns if needle in n.attrib.get('text', '').casefold() or needle in n.attrib.get('content-desc', '').casefold()]
    return exact or partial


def has_text(ns, value):
    return bool(matching_nodes(ns, value))


def node_is_safely_visible(node):
    width, height = screen_size()
    left, top, right, bottom = bounds_tuple(node.attrib.get('bounds', '[0,0][0,0]'))
    if right <= 0 or bottom <= 0 or left >= width or top >= height:
        return False
    x, y = center(node.attrib['bounds'])
    top_margin = min(90, max(24, height // 20))
    bottom_margin = min(170, max(48, height // 10))
    return 24 <= x <= width - 24 and top_margin <= y <= height - bottom_margin


def scroll_toward(node):
    width, height = screen_size()
    _, y = center(node.attrib['bounds'])
    if y > height - 170:
        subprocess.call([ADB, 'shell', 'input', 'swipe', str(width // 2), str(int(height * 0.82)), str(width // 2), str(int(height * 0.36)), '350'])
        time.sleep(0.7)
        return True
    if y < 90:
        subprocess.call([ADB, 'shell', 'input', 'swipe', str(width // 2), str(int(height * 0.30)), str(width // 2), str(int(height * 0.72)), '350'])
        time.sleep(0.7)
        return True
    return False


def preferred_match(matches):
    clickable = [n for n in matches if n.attrib.get('clickable') == 'true' and n.attrib.get('enabled') != 'false']
    visible_clickable = [n for n in clickable if node_is_safely_visible(n)]
    if visible_clickable:
        return visible_clickable[0]
    visible = [n for n in matches if node_is_safely_visible(n)]
    if visible:
        return visible[0]
    return (clickable or matches)[0]


def wait_for_text(value, timeout=None):
    timeout = DEFAULT_TIMEOUT if timeout is None else timeout
    deadline = time.time() + timeout
    while time.time() < deadline:
        ns = nodes()
        if has_text(ns, value):
            return ns
        time.sleep(0.5)
    abort('text not found after wait: ' + value)


def wait_for_tappable_text(value, timeout=None):
    timeout = DEFAULT_TIMEOUT if timeout is None else timeout
    deadline = time.time() + timeout
    last_match = None
    while time.time() < deadline:
        matches = matching_nodes(nodes(), value)
        if matches:
            candidate = preferred_match(matches)
            last_match = candidate
            if node_is_safely_visible(candidate):
                return candidate
            if scroll_toward(candidate):
                continue
        time.sleep(0.5)
    if last_match is not None:
        abort('text found but could not be brought safely on-screen for tap: ' + value)
    abort('text not found for tap after wait: ' + value)


def wait_for_edit(idx, timeout=None):
    timeout = DEFAULT_TIMEOUT if timeout is None else timeout
    deadline = time.time() + timeout
    last_count = 0
    while time.time() < deadline:
        edits = [n for n in nodes() if n.attrib.get('class') == 'android.widget.EditText']
        last_count = len(edits)
        if idx < len(edits):
            candidate = edits[idx]
            if node_is_safely_visible(candidate):
                return candidate
            if scroll_toward(candidate):
                continue
        time.sleep(0.5)
    abort(f'edit index {idx} missing or off-screen after wait; found {last_count}')


def tap_if_text(value):
    matches = matching_nodes(nodes(), value)
    if not matches:
        return False
    candidate = preferred_match(matches)
    if not node_is_safely_visible(candidate):
        return False
    tap_node(candidate)
    return True


def main():
    if len(sys.argv) < 3:
        raise SystemExit('usage: ui_smoke.py <command> <value>')
    command, value = sys.argv[1], sys.argv[2]
    if command in ('has-text', 'wait-text'):
        wait_for_text(value)
        return
    if command == 'not-text':
        ns = nodes()
        if has_text(ns, value):
            abort('unexpected text found: ' + value)
        return
    if command == 'tap-text':
        tap_node(wait_for_tappable_text(value))
        return
    if command == 'tap-if-text':
        if not tap_if_text(value):
            raise SystemExit(1)
        return
    if command == 'dump-remote':
        dump(value)
        return
    if command == 'tap-edit':
        tap_node(wait_for_edit(int(value)))
        return
    abort('unknown command: ' + command)


if __name__ == '__main__':
    main()
