"""One-off: print the structure of MubiMap's coming-soon page so the parser can be written."""
import re, urllib.request
URL = "https://mubimap.com/coming-soon-to-mubi/"
req = urllib.request.Request(URL, headers={"User-Agent": "mubi-woobi personal site (github.com/superklooom/mubi-woobi)"})
html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
print("length", len(html))
print("json-ld:", len(re.findall(r'application/ld\+json', html)), "| __NEXT_DATA__:", "__NEXT_DATA__" in html)
body = html[html.find("<body"):]
k = body.find("Lighthouse")
print("=== body around first film ===")
print(body[max(0, k - 1500): k + 1800])
for m in list(re.finditer(r"From", body))[:3]:
    print("=== From ctx ===", body[max(0, m.start()-300): m.start()+200].replace("\n"," "))
