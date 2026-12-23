from pathlib import Path

p = Path("src/analytics/features.py")
s = p.read_text(encoding="utf-8")
edits = [
    ('dup = d.duplicated(["company_id", "Y"]).sum()',
     'key = ["company_id", "Y" if k == "profitandloss" else "ym"]\n        dup = d.duplicated(key).sum()'),
    ('d = d.drop_duplicates(["company_id", "Y"], keep="last")',
     'd = d.drop_duplicates(key, keep="last")'),
    ('bs.drop(columns=["id", "year", "ym"]), on=["company_id", "Y"]',
     'bs.drop(columns=["id", "year", "Y"]), on=["company_id", "ym"]'),
    ('cf.drop(columns=["id", "year", "ym"]), on=["company_id", "Y"]',
     'cf.drop(columns=["id", "year", "Y"]), on=["company_id", "ym"]'),
]
if all(new in s for _, new in edits):
    print("already fixed")
else:
    for old, new in edits:
        assert s.count(old) == 1, f"not found: {old}"
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8")
    print("features.py fixed")
m = Path("Makefile")
m.write_bytes(m.read_bytes().replace(b"src.analytics.ratios", b"src.analytics.build_ratios"))
