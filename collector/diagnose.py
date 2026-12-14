"""One-off: print the structure of MubiMap's coming-soon page so the parser can be written."""
import re, urllib.request
URL = "https://mubimap.com/coming-soon-to-mubi/"
req = urllib.request.Request(URL, headers={"User-Agent": "mubi-woobi personal site (github.com/superklooom/mubi-woobi)"})
html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
print("length", len(html))
print("json-ld:", len(re.findall(r'application/ld\+json', html)), "| __NEXT_DATA__:", "__NEXT_DATA__" in html)
i = html.find("Lighthouse")
print("=== around first film ===")
print(html[max(0, i - 2500): i + 2500])
j = html.find("Incendies")
print("=== around second film ===")
print(html[max(0, j - 1200): j + 1200])
print("=== tail ===")
print(html[-1500:])
