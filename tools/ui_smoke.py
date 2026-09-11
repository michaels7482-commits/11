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


def center(bounds):
    nums = list(map(int, re.findall(r'\d+', bounds)))
    if len(nums) != 4:
        raise SystemExit('bad bounds: ' + bounds)
    return ((nums[0] + nums[2]) // 2, (nums[1] + nums[3]) // 2)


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
    while time.time() < deadline:
        matches = matching_nodes(nodes(), value)
        if matches:
            return matches[0]
        time.sleep(0.5)
    raise SystemExit('text not found for tap after wait: ' + value)


def wait_for_edit(idx, timeout=12.0):
    deadline = time.time() + timeout
    last_count = 0
    while time.time() < deadline:
        edits = [n for n in nodes() if n.attrib.get('class') == 'android.widget.EditText']
        last_count = len(edits)
        if idx < len(edits):
            return edits[idx]
        time.sleep(0.5)
    raise SystemExit(f'edit index {idx} missing after wait; found {last_count}')


def tap_if_text(value):
    matches = matching_nodes(nodes(), value)
    if matches:
        tap_node(matches[0])
        return True
    return False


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
