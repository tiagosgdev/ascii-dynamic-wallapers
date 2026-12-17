# Puts the backdrop made by lighthouse-plate.py into web/lighthouse.html.
# Usage: python3 tools/lighthouse-embed.py <folder lighthouse-plate.py wrote to>
import base64, re, sys
src = sys.argv[1]
page = "web/lighthouse.html"
html = open(page).read()
for key, name, kind in (("plate", "ground.jpg", "jpeg"), ("ink", "ink.jpg", "jpeg"), ("mask", "mask.png", "png")):
    uri = f"data:image/{kind};base64," + base64.b64encode(open(f"{src}/{name}", "rb").read()).decode()
    html, n = re.subn(rf'(\n  {key}: ")[^"]*(",)', lambda m: m.group(1) + uri + m.group(2), html, count=1)
    assert n == 1, key
open(page, "w").write(html)
print("embedded", len(html), "bytes")
