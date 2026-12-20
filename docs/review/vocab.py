"""Element and attribute names of the pilot Acts and the synthetic fixtures
(Clark notation for namespaced names). Scratch, run 5.
usage: vocab.py <out.json> <xml dir> [<xml dir> ...]

Committed unchanged from work2/run5/vocab.py (queue 05 item 0).
"""
import glob
import json
import sys
from xml.etree import ElementTree as ET

elements, attributes = {}, {}
for directory in sys.argv[2:]:
    for path in sorted(glob.glob(directory + "/*.xml")):
        for _, el in ET.iterparse(path, events=("start",)):
            elements[el.tag] = elements.get(el.tag, 0) + 1
            for name in el.attrib:
                attributes[name] = attributes.get(name, 0) + 1
json.dump({"elements": sorted(elements), "attributes": sorted(attributes)}, open(sys.argv[1], "w"), indent=0)
print(len(elements), "elements", len(attributes), "attributes")
print([e for e in elements if e.startswith("{")], [a for a in attributes if a.startswith("{")])
