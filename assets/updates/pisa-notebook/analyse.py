"""Descriptive analysis of rounded OECD PISA 2025 Table I.8 aggregates.
Source: https://www.oecd.org/en/publications/pisa-2025-results-volume-i_73451bc5-en/full-report/executive-summary_3701b0ef.html
Complete pairs only, OECD average excluded. Each system counts equally.
No student-level inference or survey-estimation variance calculation.
Requires Python 3.10+; optional matplotlib for figures.
"""
import csv, statistics, pathlib
base=pathlib.Path(__file__).resolve().parent
with (base/'table_i8.csv').open(encoding='utf-8') as f:
    rows=[(r['system'],int(r['environmental_science_score']),float(r['participation_percent']),bool(int(r['sampling_caution']))) for r in csv.DictReader(f)]
def correlation(data):
    return statistics.correlation([r[1] for r in data],[r[2] for r in data])
thresholds=[None,400,450,475,490,500,510,520]
results=[]
for t in thresholds:
    subset=[r for r in rows if t is None or r[1]>=t]
    results.append((t,len(subset),correlation(subset)))
print('Minimum score, n, r')
for t,n,r in results: print(t,n,round(r,4))
no_flags=[r for r in rows if not r[3]]
high=[r for r in rows if r[1]>=500]
print('No sampling flags:',len(no_flags),correlation(no_flags))
print('High subset without B-S-J-Z:',len(high)-1,correlation([r for r in high if r[0]!='B-S-J-Z (China)']))
print('High subset without flags:',len([r for r in high if not r[3]]),correlation([r for r in high if not r[3]]))

# Optional: regenerate all figures when the complete source package is present.
if __name__ == '__main__':
    import argparse
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--render', action='store_true', help='Also regenerate figures from the complete source package (requires Matplotlib)')
    if cli.parse_args().render:
        import runpy
        runpy.run_path(str(base.parent / 'render_figures.py'), run_name='__main__')
