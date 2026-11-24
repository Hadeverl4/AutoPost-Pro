"""Static UI ID inventory using Python standard library only."""
import re
from html.parser import HTMLParser
from pathlib import Path

WEB = Path(__file__).resolve().parents[1]/"web"
SCRIPTS = {f.name:f.read_text(encoding="utf-8",errors="replace") for f in WEB.glob("*.js")}

class Scanner(HTMLParser):
    def __init__(self):
        super().__init__()
        self.scripts=[]
        self.ids=[]
        self.controls=[]
    def handle_starttag(self, tag, raw):
        attrs=dict(raw)
        ident=attrs.get("id")
        if ident:self.ids.append(ident)
        if tag=="script" and attrs.get("src"):self.scripts.append(attrs["src"])
        if tag=="button" and ident:self.controls.append(ident)

for filename in ("index.html","native_admin_standalone.html","support_user.html","support_staff.html",
                 "admin.html","technical.html","login.html"):
    scanner=Scanner()
    scanner.feed((WEB/filename).read_text(encoding="utf-8",errors="replace"))
    scripts="\n".join(v for name,v in SCRIPTS.items()
                      if any(name in ref for ref in scanner.scripts))
    missing=[ident for ident in scanner.controls if ident not in scripts]
    duplicates=[x for x in set(scanner.ids) if scanner.ids.count(x)>1]
    print(filename,"controls",len(scanner.controls),"unreferenced",len(missing),missing,"duplicate_ids",duplicates)
