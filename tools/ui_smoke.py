#!/usr/bin/env python3
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET


def dump(path='/sdcard/ui.xml'):
    last_error = None
    for _ in range(5):
        try:
            subprocess.run(['adb', 'shell', 'uiautomator', 'dump', path], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            data = subprocess.check_output(['adb', 'exec-out', 'cat', path], stderr=subprocess.DEVNULL)
            return ET.fromstring(data.decode('utf-8'))
        except Exception as exc:
            last_error = exc
            time.sleep(0.5)
    raise SystemExit('unable to dump UI: ' + str(last_error))


def bounds_tuple(bounds):
    nums = list(map(int, re.findall(r'\d+', bounds)))
    if len(nums) != 4:
        raise SystemExit('bad bounds: ' + bounds)
    return nums


def center(bounds):
    left, top, right, bottom = bounds_tuple(bounds)
    return ((left + right) // 2, (top + bottom) // 2)


def screen_size():
    try:
        out = subprocess.check_output(['adb', 'shell', 'wm', 'size'], stderr=subprocess.DEVNULL).decode('utf-8', 'ignore')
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
    subprocess.check_call(['adb', 'shell', 'input', 'tap', str(x), str(y)])


def matching_nodes(ns, value):
    exact = [n for n in ns if n.attrib.get('text') == value or n.attrib.get('content-desc') == value]
    partial = [n for n in ns if value in n.attrib.get('text', '') or value in n.attrib.get('content-desc', '')]
    return exact or partial


def has_text(ns, value):
    return bool(matching_nodes(ns, value))


def node_is_safely_visible(node):
    width, height = screen_size()
    left, top, right, bottom = bounds_tuple(node.attrib.get('bounds', '[0,0][0,0]'))
    if right <= 0 or bottom <= 0 or left >= width or top >= height:
        return False
    x, y = center(node.attrib['bounds'])
    # Keep generous margins on large screens without making small test devices
    # impossible to use. Fixed 170px bottom padding rejected valid controls on
    # 320x640 emulators even when fully visible.
    top_margin = min(90, max(24, height // 20))
    bottom_margin = min(170, max(48, height // 10))
    return 24 <= x <= width - 24 and top_margin <= y <= height - bottom_margin


def scroll_toward(node):
    width, height = screen_size()
    _, y = center(node.attrib['bounds'])
    if y > height - 170:
        subprocess.call(['adb', 'shell', 'input', 'swipe', str(width // 2), str(int(height * 0.82)), str(width // 2), str(int(height * 0.36)), '350'])
        time.sleep(0.7)
        return True
    if y < 90:
        subprocess.call(['adb', 'shell', 'input', 'swipe', str(width // 2), str(int(height * 0.30)), str(width // 2), str(int(height * 0.72)), '350'])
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


def wait_for_text(value, timeout=12.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        ns = nodes()
        if has_text(ns, value):
            return ns
        time.sleep(0.5)
    raise SystemExit('text not found after wait: ' + value)


def wait_for_tappable_text(value, timeout=12.0):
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
        raise SystemExit('text found but could not be brought safely on-screen for tap: ' + value)
    raise SystemExit('text not found for tap after wait: ' + value)


def wait_for_edit(idx, timeout=12.0):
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
    raise SystemExit(f'edit index {idx} missing or off-screen after wait; found {last_count}')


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
            raise SystemExit('unexpected text found: ' + value)
        return

    if command == 'tap-text':
        tap_node(wait_for_tappable_text(value))
        return

    if command == 'tap-if-text':
        if not tap_if_text(value):
            raise SystemExit(1)
        return

    if command == 'tap-edit':
        tap_node(wait_for_edit(int(value)))
        return

    raise SystemExit('unknown command: ' + command)


if __name__ == '__main__':
    main()
