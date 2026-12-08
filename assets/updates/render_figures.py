"""Regenerate Moon-style figures from saved aggregates and explicitly hypothetical models.
Python 3.10+, matplotlib. Run from any working directory. No external downloads.
"""
from pathlib import Path
import csv, statistics, re, xml.etree.ElementTree as ET
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.ticker import MultipleLocator
base=Path(__file__).resolve().parent
font='Times New Roman' if any(f.name=='Times New Roman' for f in font_manager.fontManager.ttflist) else 'Liberation Serif'
plt.rcParams.update({'font.family':font,'font.size':12,'axes.labelsize':12,'xtick.labelsize':11,'ytick.labelsize':11,'axes.spines.top':False,'axes.spines.right':False,'axes.linewidth':.7,'xtick.major.width':.7,'ytick.major.width':.7,'xtick.direction':'out','ytick.direction':'out','legend.frameon':False,'legend.fontsize':11,'figure.facecolor':'white','axes.facecolor':'white','savefig.facecolor':'white','svg.fonttype':'none','hatch.linewidth':.5})
print('Font:',font)

def save(fig,path,title,desc):
    fig.savefig(path.with_suffix('.png'),dpi=220,bbox_inches='tight',pad_inches=.12)
    fig.savefig(path.with_suffix('.svg'),bbox_inches='tight',pad_inches=.12)
    p=path.with_suffix('.svg'); s=p.read_text(); s=s.replace(f"'{font}'", "'Times New Roman', 'Liberation Serif', serif")
    # matplotlib emits font-family or font shorthand; use explicit serif fallback for browsers
    import html
    s=re.sub(r'(<svg\b[^>]*>)',lambda m:m.group(1).replace('>', ' role="img" aria-labelledby="figure-title figure-desc">',1)+f'\n<title id="figure-title">{html.escape(title)}</title><desc id="figure-desc">{html.escape(desc)}</desc>',s,count=1)
    p.write_text(s); plt.close(fig)

def grid(ax,axis='y'):
    ax.set_axisbelow(True); ax.grid(axis=axis,color='.88',linewidth=.5)

# Data preserved exactly from the master collection.
with (base/'pisa-notebook/table_i8.csv').open(encoding='utf-8') as f:
    rows=[(r['system'],int(r['environmental_science_score']),float(r['participation_percent']),bool(int(r['sampling_caution']))) for r in csv.DictReader(f)]
def corr(rs): return statistics.correlation([r[1] for r in rs],[r[2] for r in rs])
fig,ax=plt.subplots(figsize=(6.5,4.25),layout='constrained')
for flag,marker,label in [(False,'o','Below 500'),(True,'^','500 or above')]:
    group=[r for r in rows if (r[1]>=500)==flag]
    ax.scatter([r[1] for r in group],[r[2] for r in group],s=28,marker=marker,facecolors='black' if flag else 'white',edgecolors='black',linewidths=.65,label=label,zorder=3)
ax.axvline(500,color='.4',lw=.8,ls='--',zorder=1)
for name,offset,ha in [('Korea',(5,9),'left'),('Japan',(5,-12),'left'),('B-S-J-Z (China)',(-5,10),'right'),('Viet Nam',(7,6),'left'),('Indonesia',(-7,7),'right')]:
    r=next(r for r in rows if r[0]==name)
    if name == 'Korea':
        ax.annotate(name,(r[1],r[2]),xytext=(18,-23),textcoords='offset points',fontsize=10,ha='left',arrowprops=dict(arrowstyle='-',color='.4',lw=.55,shrinkA=2,shrinkB=3))
    else:
        ax.annotate('Vietnam' if name == 'Viet Nam' else name,(r[1],r[2]),xytext=offset,textcoords='offset points',fontsize=10,ha=ha)
ax.set(xlabel='Mean environmental science score',ylabel='Students reporting ≥1 environmental activity (%)',xlim=(320,615),ylim=(50,100)); ax.set_xticks([350,400,450,500,550,600]); grid(ax); ax.legend(loc='lower left',ncol=1)
save(fig,base/'pisa-notebook/scatter','Environmental science performance and participation','84 education systems. The vertical axis is the percentage of students reporting at least one of five environment-related activities. Open circles below 500; filled triangles at or above 500. Pearson r = -0.503 overall. System-level estimates.')
thresholds=[None,400,450,475,490,500,510,520]; results=[]
for t in thresholds:
    subset=[r for r in rows if t is None or r[1]>=t]; results.append((t,len(subset),corr(subset)))
fig,ax=plt.subplots(figsize=(6.5,3.8),layout='constrained'); xs=range(len(results))
ax.plot(xs,[r for _,_,r in results],color='black',lw=.9,marker='o',markersize=4)
for x,(_,n,r) in enumerate(results):
    shift = x in (1,2,3,4)
    ax.annotate(f'n = {n}',(x,r),xytext=(-7 if shift else 0,8),textcoords='offset points',ha='right' if shift else 'center',fontsize=10)
ax.axhline(0,color='.4',lw=.8,ls='--'); ax.set(xticks=list(xs),xticklabels=['All' if t is None else str(t) for t,_,_ in results],xlabel='Minimum score for inclusion',ylabel='Pearson correlation (r)',ylim=(-1,1.05),xlim=(-.4,7.4)); ax.set_yticks([-1,-.5,0,.5,1]); grid(ax)
save(fig,base/'pisa-notebook/sensitivity','Sensitivity to case selection','Eight overlapping subsets, displayed as ordered categories; sample sizes annotated. The overall correlation is -0.503 (84 systems); at 500 it is +0.758 (13 systems); the largest displayed correlation is +0.787 at 510 (11 systems).')
with (base/'pisa-notebook/threshold-results.csv').open('w') as f:
    w=csv.writer(f); w.writerow(['minimum_score','n','pearson_r']); w.writerows(('All' if t is None else t,n,r) for t,n,r in results)
print('Overall:',len(rows),corr(rows),'no cautions:',corr([r for r in rows if not r[3]])); print(results)
# Published aggregate percentages; no invented uncertainty intervals or counts.
fig,ax=plt.subplots(figsize=(6.5,2.45),layout='constrained'); vals=[55.6,38.0]
ax.barh([1,0],vals,height=.43,color=['.28','.68'],edgecolor='black',linewidth=.6)
ax.set(yticks=[1,0],yticklabels=['Large enterprises','Small and medium-sized\nenterprises'],xlim=(0,100),xlabel='Submitted claims approved (%)'); ax.xaxis.set_major_locator(MultipleLocator(20)); grid(ax,'x'); ax.tick_params(axis='y',length=0)
for y,v in zip([1,0],vals): ax.text(v+2,y,f'{v:.1f}%',va='center',fontsize=12)
save(fig,base/'figures/U06-claim-approval','Occupational disease compensation claim approval','55.6% large enterprises; 38.0% small and medium-sized enterprises. Percent of submitted claims approved, not disease incidence.')
# Two reported medians, not paired observations or inferred distributions.
fig,ax=plt.subplots(figsize=(5.9,3.35),layout='constrained'); ax.bar([0,1],[8,13],width=.4,color=['.68','.28'],edgecolor='black',linewidth=.6)
ax.set(xticks=[0,1],xticklabels=['Before intervention','After intervention'],ylabel='Median assessment score (out of 14)',ylim=(0,15),xlim=(-.6,1.6)); ax.set_yticks(range(0,15,2)); grid(ax)
for x,v in enumerate([8,13]): ax.text(x,v+.35,str(v),ha='center')
save(fig,base/'figures/U09-periodic-table','Median periodic table assessment score','11 students; pretest median 8 of 14, post-test median 13 of 14. One-group design; no comparison group; Wilcoxon signed-rank p = .003.')
# Hypothetical paths retained exactly from Version 2: linear interpolation between knots.
years=[2030,2035,2040,2045,2050]; early=[100,50,30,15,0]; delayed=[100,95,85,65,0]
fig,ax=plt.subplots(figsize=(6.5,3.9),layout='constrained'); ax.fill_between(years,early,delayed,facecolor='.9',edgecolor='.65',linewidth=0,hatch='///',label='Additional cumulative emissions'); ax.plot(years,early,color='black',lw=1.4,label='Earlier reductions'); ax.plot(years,delayed,color='black',lw=1.4,ls='--',label='Delayed reductions')
ax.set(xlabel='Year',ylabel='Annual net CO₂ emissions (index)',xticks=years,ylim=(0,105),xlim=(2030,2050)); ax.set_yticks([0,25,50,75,100]); grid(ax); ax.legend(loc='lower left',bbox_to_anchor=(0,0.01),fontsize=10)
save(fig,base/'figures/U16-emissions-pathways','Hypothetical emissions reduction pathways','Both illustrative paths reach zero in 2050. Shaded area represents additional cumulative CO2 emissions from delayed reductions. Neither represents actual Korean targets.')
# Deterministic vector schematics; retain geometry and remove decoration.
# Source SVGs remain available as versioned templates for reproducibility.
for name in ['U14-bird-glass','U15-rna-editing']:
    s=(base/'diagram-source'/f'{name}.svg').read_text()
    for a,b in {'Arial, sans-serif':'Times New Roman, Liberation Serif, serif','#273b33':'#111111','#567563':'#222222','#e3eff1':'#f7f7f7','#e4ebe6':'#ffffff','rx="4"':'rx="0"','rx="5"':'rx="0"'}.items(): s=s.replace(a,b)
    if name=='U14-bird-glass':
        s=s.replace('fill="#f7f7f7"','fill="#f7f7f7" stroke="#333" stroke-width="1"').replace('>5 cm</text>','>≤ 5 cm</text>').replace('>10 cm maximum</text>','>≤ 10 cm</text>')
    else:
        s=s.replace('fill="#ffffff"','fill="#ffffff" stroke="#444" stroke-width="1"')
    (base/'figures'/f'{name}.svg').write_text(s)
