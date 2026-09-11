#!/usr/bin/env python3
import re
import subprocess
import sys
import xml.etree.ElementTree as ET


def dump(path='/sdcard/ui.xml'):
    subprocess.run(['adb', 'shell', 'uiautomator', 'dump', path], check=False, stdout=subprocess.DEVNULL)
    data = subprocess.check_output(['adb', 'exec-out', 'cat', path])
    return ET.fromstring(data.decode('utf-8'))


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


def main():
    if len(sys.argv) < 3:
        raise SystemExit('usage: ui_smoke.py <command> <value>')
    command, value = sys.argv[1], sys.argv[2]
    ns = nodes()

    if command == 'has-text':
        if not any(value in n.attrib.get('text', '') for n in ns):
            raise SystemExit('text not found: ' + value)
        return

    if command == 'not-text':
        if any(value in n.attrib.get('text', '') for n in ns):
            raise SystemExit('unexpected text found: ' + value)
        return

    if command == 'tap-text':
        matches = [n for n in ns if n.attrib.get('text') == value]
        if not matches:
            matches = [n for n in ns if value in n.attrib.get('text', '')]
        if not matches:
            raise SystemExit('text not found for tap: ' + value)
        tap_node(matches[0])
        return

    if command == 'tap-edit':
        idx = int(value)
        edits = [n for n in ns if n.attrib.get('class') == 'android.widget.EditText']
        if idx >= len(edits):
            raise SystemExit(f'edit index {idx} missing; found {len(edits)}')
        tap_node(edits[idx])
        return

    raise SystemExit('unknown command: ' + command)


if __name__ == '__main__':
    main()
