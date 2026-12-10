#!/usr/bin/env python3
"""Verify that the settings agree wherever they are written down.

source/Options.mc lists the settings for the watch's menu, resources/settings/settings.xml for
the phone's screen, and resources/properties/properties.xml declares their properties. A value
offered in one place and not another, or in another order, would be a setting that does
something else on the phone than on the watch, and nothing else would notice. For each setting
the three must have the same key, name, values and default, in one order, and the phone's list
must number its values 0, 1, 2, ... as the watch does. Every string they name must exist.

Pure Python, no SDK.
"""
import re
import sys
import xml.etree.ElementTree as ET

OPTIONS = 'source/Options.mc'
PHONE = 'resources/settings/settings.xml'
PROPERTIES = 'resources/properties/properties.xml'
STRINGS = 'resources/strings/strings.xml'
# Storage with no setting: it keeps the property table there.
MARKER = 'settingsSchema'

fail = []


def ok(cond, msg):
    print(f"  {'OK  ' if cond else 'FAIL'}  {msg}")
    if not cond:
        fail.append(msg)


def strings(text):
    return re.findall(r'Rez\.Strings\.(\w+)', text)


def watch():
    """[(key, name, values or None for an on/off setting, default)] from Options.mc."""
    code = open(OPTIONS, encoding='utf-8').read()
    colours = strings(re.search(r'function colours\(\).*?\n    }', code, re.S).group(0))
    found = []
    for entry in re.split(r'\bnew Option\(', code[code.index('function all()'):])[1:]:
        key, name, rest = re.match(r'"(\w+)", Rez\.Strings\.(\w+),(.*)', entry, re.S).groups()
        # The default is the last argument: the last number before the call's closing bracket.
        values, default = re.match(r'(.*),\s*(\d+)\)', rest, re.S).groups()
        found.append((key, name, None if values.strip() == 'null'
                      else strings(values) + (colours if 'colours()' in values else []), int(default)))
    return found


def reference(text, kind):
    return text.removeprefix(f'@{kind}.')


def phone():
    found = []
    for setting in ET.parse(PHONE).getroot().findall('setting'):
        config = setting.find('settingConfig')
        values = None
        if config.get('type') == 'list':
            entries = config.findall('listEntry')
            values = [reference(e.text.strip(), 'Strings') for e in entries]
            numbers = [e.get('value') for e in entries]
            ok(numbers == [str(i) for i in range(len(entries))],
               f"{PHONE}: {setting.get('propertyKey')} must number its values from 0 up")
        found.append((reference(setting.get('propertyKey'), 'Properties'),
                      reference(setting.get('title'), 'Strings'), values))
    return found


print("\nSETTINGS")
on_watch, on_phone = watch(), phone()
ok(len(on_watch) > 0, f"{OPTIONS} must list the settings")
ok([o[0] for o in on_watch] == [s[0] for s in on_phone],
   f"{PHONE} must have the settings of {OPTIONS}, in its order")
by_key = {s[0]: s for s in on_phone}
declared = {p.get('id'): (p.get('type'), (p.text or '').strip()) for p in ET.parse(PROPERTIES).getroot().findall('property')}
ok(MARKER in declared, f"{PROPERTIES} must declare {MARKER}")
ok([k for k in declared if k != MARKER] == [o[0] for o in on_watch],
   f"{PROPERTIES} must declare the settings of {OPTIONS}, in its order")
known = {s.get('id') for s in ET.parse(STRINGS).getroot().findall('string')}
for key, name, values, default in on_watch:
    _, title, entries = by_key.get(key, (None, None, None))
    ok((title, entries) == (name, values), f"{key} must have the same name and values on the phone and on the watch")
    expected = ('boolean', 'true' if default else 'false') if values is None else ('number', str(default))
    ok(declared.get(key) == expected, f"{key} must be declared as a {expected[0]}, {expected[1]} by default")
    ok(default < len(values or [0, 1]), f"{key}'s default must be one of its values")
    missing = [s for s in [name] + (values or []) if s not in known]
    ok(not missing, f"{key}'s texts must be in {STRINGS}" + (f": {', '.join(missing)} missing" if missing else ""))

print(f"\n{'ALL CONSISTENT' if not fail else f'{len(fail)} PROBLEM(S)'}\n")
sys.exit(1 if fail else 0)
