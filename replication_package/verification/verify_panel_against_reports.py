import re, pandas as pd, sys
import sys
# Usage: python verification/verify_panel_against_reports.py <folder with rYYYY.txt / rYYYY_decoded.txt>
# rYYYY.txt = `pdftotext -layout` of the CEATM report of year YYYY (testing.kg);
# for 2007, 2009 and 2010 decode the glyph-shifted Cyrillic first (code point + 0x1D6 for U+0180..U+02AF).
D=sys.argv[1] if len(sys.argv)>1 else "ceatm_reports"
raw=pd.read_csv("audit/source_pipeline_panel_2006_2025_original.csv")
clean=pd.read_csv("data/ort_audited_clean_district_panel_2006_2025.csv")
keep=set(zip(clean.year,clean.district_id))
def norm(s): return re.sub(r'\s+',' ',str(s).replace('ё','е').replace('й','и')).strip().lower()
def numtoks(line):
    toks=line.replace(',', '.').split()
    vals=set()
    for i,tk in enumerate(toks):
        tk2=re.sub(r'[^\d.]','',tk)
        if re.fullmatch(r'\d+(\.\d+)?',tk2):
            vals.add(float(tk2))
            if i+1<len(toks):
                nx=re.sub(r'[^\d.]','',toks[i+1])
                if re.fullmatch(r'\d{1,2}',tk2) and re.fullmatch(r'\d{3}(\.\d+)?',nx):
                    vals.add(float(tk2+nx))
    return vals
res=[]
for y in sorted(raw.year.unique()):
    if y==2014: continue
    import os
    fn=f"{D}/r{y}_decoded.txt" if os.path.exists(f"{D}/r{y}_decoded.txt") else f"{D}/r{y}.txt"
    try: txt=open(fn,encoding="utf8",errors="ignore").read()
    except FileNotFoundError: continue
    lines=[(norm(l),l) for l in txt.split('\n')]
    for _,r in raw[raw.year==y].iterrows():
        lab=norm(r.raw_source_name); lab_short=norm(r.district_name)
        cands=[l for nl,l in lines if (lab and lab in nl) or (lab_short and lab_short in nl)]
        status="LABEL_NOT_FOUND"; best=None
        for l in cands:
            nums=numtoks(l)
            hp=any(abs(n-r.participants_count)<0.5 for n in nums)
            hm=any(abs(n-r.mean_score)<0.051 for n in nums)
            hg=(not pd.isna(r.grant_admitted_count)) and any(abs(n-r.grant_admitted_count)<0.5 for n in nums)
            sc=hp+hm+hg
            if best is None or sc>best[0]: best=(sc,hp,hm,hg,l.strip()[:110])
        if best:
            sc,hp,hm,hg,l=best
            status="MATCH_ALL" if sc==3 else ("MATCH_P_MEAN" if hp and hm else ("PARTIAL" if sc>0 else "NO_NUM_MATCH"))
        res.append(dict(year=y,district_id=r.district_id,label=r.raw_source_name,in_clean=(y,r.district_id) in keep,status=status,line=best[4] if best else ""))
R=pd.DataFrame(res)
R.to_csv("verification/panel_verification_against_reports.csv",index=False)
print(pd.crosstab(R.year,R.status))
print("\nIn audited clean panel only:")
print(R[R.in_clean].status.value_counts())
