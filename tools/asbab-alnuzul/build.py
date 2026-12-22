#!/usr/bin/env python3
"""يبني docs/asbab-alnuzul/asbab.json و asbab.md من entries.txt.
الاستعمال: python3 -I tools/asbab-alnuzul/build.py <مجلد ملفات ara-*.json من fawazahmed0/hadith-api>
نص الآيات من database/quran-uthmani.json (مصحف المنصة)، ونص الحديث كما في المصدر بلا تعديل.
يفشل إن: لم يوجد مرجع، أو خلا نصه من صيغة نزول صريحة، أو لم تُذكر فيه آية من المدى المكتوب (إلا ما راجعناه يدويًا في REVIEWED)."""
import json, re, sys, collections, pathlib
SRC = pathlib.Path(sys.argv[1]); ROOT = pathlib.Path(__file__).resolve().parents[2]
B = {'bu':('bukhari','صحيح البخاري','Sahih al-Bukhari'),'mu':('muslim','صحيح مسلم','Sahih Muslim'),
     'ab':('abudawud','سنن أبي داود','Sunan Abi Dawud'),'ti':('tirmidhi','جامع الترمذي',"Jami' at-Tirmidhi"),
     'na':('nasai','سنن النسائي',"Sunan an-Nasa'i"),'ib':('ibnmajah','سنن ابن ماجه','Sunan Ibn Majah')}
# أرقام عبد الباقي لأحاديث مسلم التي تركها المصدر بلا رقم (تعليقة/متابعة ملحقة بأصلها)
MUSLIM_NO = {7016:'2769',7017:'2769',7020:'2770',7021:'2770',7554:'3030',7555:'3030',7556:'3030'}
REVIEWED = json.loads((pathlib.Path(__file__).parent/'reviewed.json').read_text())
def n(s):
    s = re.sub(r'[\u0610-\u061a\u064b-\u065f\u0670\u0640\u06d6-\u06ed\u08d3-\u08ff\u200b-\u200f\u2060\ufeff]','',s)
    s = re.sub('[أإآٱ]','ا',s).replace('ی','ي').replace('ى','ي').replace('ة','ه').replace('ؤ','و').replace('ئ','ي')
    return re.sub(r'\s+',' ',re.sub(r'[^\u0621-\u064a ]',' ',s)).strip()
db = {k:{h['hadithnumber']:h for h in json.loads((SRC/f'ara-{v[0]}.json').read_text())['hadiths']} for k,v in B.items()}
Q = {s['number']:s for s in json.loads((ROOT/'database/quran-uthmani.json').read_text())['data']['surahs']}
simple = collections.defaultdict(list)          # نص إملائي للمطابقة فقط، لا يُعرض
for v in json.loads((SRC/'q-ara-quransimple.min.json').read_text())['quran']: simple[(v['chapter'],v['verse'])] = n(v['text']).split()
NZ = re.compile(r'(?:^| )(?:[وف]?ا?نزلت?|فنزلت|فانزل)(?= )')
EXPL = re.compile(r'(?:^| )(?:ف(?:ا?نزلت?|اوحي)|و(?:ا?نزلت?|نزلت)|حتي ا?نزلت?|ثم ا?نزلت?|فنزلت|نزلت|نزل|انزل|انزلت|انزلها)(?= )')
def quoted(t, s, a, b):
    t = ' '+t+' '
    for v in range(a,b+1):
        w = simple[(s,v)]
        if any(' '+' '.join(w[i:i+3])+' ' in t for i in range(len(w)-2)): return v
    return None
def excerpt(text, s, a, b):
    w = text.split(); m = [n(x) for x in w]; best = None
    nz = [i for i,x in enumerate(m) if re.fullmatch(r'[وف]?ا?نزلت?',x)]
    hits = [i for i in nz if quoted(' '.join(m[i:i+16]),s,a,b)]      # آخر صيغة نزول تليها الآية
    best = hits[-1] if hits else (nz[0] if nz else len(w))
    lo, hi = max(0,best-45), min(len(w),best+30)
    return ('… ' if lo else '')+' '.join(w[lo:hi])+(' …' if hi<len(w) else '')
out, bad, used = [], [], set()
for ln in (pathlib.Path(__file__).parent/'entries.txt').read_text().splitlines():
    s,a,b,refs,ar,en = ln.split('|'); s,a,b = int(s),int(a),int(b); key = f'{s}:{a}-{b}'
    if b>len(Q[s]['ayahs']) or a>b: bad.append((key,'مدى خاطئ')); continue
    R = []
    for r in refs.split(','):
        k,num = r[:2],int(r[2:]); h = db[k].get(num); id_ = f'{key}/{r}'
        if not h or not h['text'].strip(): bad.append((id_,'لا نص')); continue
        t = n(h['text'])
        if not EXPL.search(t) and id_ not in REVIEWED: bad.append((id_,'لا صيغة نزول'))
        if not quoted(t,s,a,b) and id_ not in REVIEWED: bad.append((id_,'الآية غير مذكورة فيه'))
        used.add(id_)
        no = str(num)
        if k=='mu':
            no = h.get('arabicnumber'); no = str(no).split('.')[0] if no else MUSLIM_NO.get(num)
            if not no: bad.append((id_,'رقم مسلم مفقود')); no='؟'
        R.append(dict(book=B[k][1],bookEn=B[k][2],number=no,grades=h['grades'],_h=h,_k=k))
    if not R: continue
    sah = [r for r in R if r['_k'] in('bu','mu')]
    weak = [g for r in R[:1] for g in r['grades'] if re.search('Daif|Munkar',g['grade'])]
    status = 'sahihayn' if sah else ('disputed' if weak else 'authenticated')
    main = (sah or R)[0]; seen=set(); L=[]
    for r in R:
        if (r['book'],r['number']) in seen: continue
        seen.add((r['book'],r['number'])); L.append({x:r[x] for x in('book','bookEn','number','grades') if r[x]})
    out.append(dict(id=f'{s}_{a}_{sum(1 for o in out if o["surah"]==s and o["from"]==a)+1}',surah=s,**{'from':a,'to':b},
        surahName=Q[s]['name'],surahNameEn=Q[s]['englishName'],
        ayahs=[dict(n=x['numberInSurah'],text=x['text']) for x in Q[s]['ayahs'][a-1:b]],
        status=status,sababAr=ar,sababEn=en,evidence=dict(book=main['book'],bookEn=main['bookEn'],number=main['number'],
        excerpt=excerpt(main['_h']['text'],s,a,b),full=main['_h']['text']),refs=L))
for r in REVIEWED:
    if r not in used: bad.append((r,'استثناء غير مستعمل'))
for x in bad: print(*x)
if bad: sys.exit(1)
D = ROOT/'docs/asbab-alnuzul'; D.mkdir(exist_ok=True)
(D/'asbab.json').write_text(json.dumps(out,ensure_ascii=False,indent=1)+'\n')
ST = {'sahihayn':'في الصحيحين أو أحدهما','authenticated':'صححه أو حسّنه المحدثون','disputed':'مختلف في تصحيحه — للمراجعة قبل النشر'}
GR = lambda g: '، '.join(f"{NM.get(x['name'],x['name'])}: {TR(x['grade'])}" for x in g)
NM = {'Al-Albani':'الألباني','Zubair Ali Zai':'زبير علي زئي','Shuaib Al Arnaut':'شعيب الأرناؤوط','Ahmad Muhammad Shakir':'أحمد شاكر','Bashar Awad Maarouf':'بشار عواد','Muhammad Muhyi Al-Din Abdul Hamid':'محيي الدين عبد الحميد','Abu Ghuddah':'أبو غدة','Muhammad Fouad Abd al-Baqi':'فؤاد عبد الباقي'}
def TR(g):
    for a,b in [('Isnaad Sahih','إسناده صحيح'),('Sahih Isnaad','صحيح الإسناد'),('Isnaad Hasan','إسناده حسن'),('Hasan Isnaad','حسن الإسناد'),('Daif Isnaad','ضعيف الإسناد'),('Hasan Sahih','حسن صحيح'),('Lighairihi','لغيره'),('Sahih - Agreed Upon','متفق عليه'),('Sahih Bukhari','في البخاري'),('Sahih Muslim','في مسلم'),('Sahih','صحيح'),('Hasan','حسن'),('Daif','ضعيف'),('Munkar','منكر'),('Isnaad','الإسناد')]: g=g.replace(a,b)
    return g
c = collections.Counter(o['status'] for o in out)
md = ['# أسباب النزول الصريحة — مادة علمية بمراجعها','',f"العدد: **{len(out)}** سببًا في **{len({o['surah'] for o in out})}** سورة — "+' · '.join(f'{ST[k]}: {c[k]}' for k in ST),'',
 'نص الآيات من مصحف المنصة `database/quran-uthmani.json`، ونص الحديث منقول من المصدر كما هو. أرقام مسلم بترقيم محمد فؤاد عبد الباقي. الملخص من إعداد المنصة، والحجة نص الحديث.','']
for tier in ST:
    md += [f'# {ST[tier]} ({c[tier]})','']; cur=None
    for o in out:
        if o['status']!=tier: continue
        if o['surah']!=cur: cur=o['surah']; md += [f"## {cur}. {o['surahName']}",'']
        rng = o['from'] if o['from']==o['to'] else f"{o['from']}–{o['to']}"
        md += [f'### الآية {rng}' if o['from']==o['to'] else f'### الآيات {rng}','','﴿'+' '.join(f"{x['text']} ({x['n']})" for x in o['ayahs'][:3])+(' …' if len(o['ayahs'])>3 else '')+'﴾','',
          f"**السبب:** {o['sababAr']}",'',f"**In English:** {o['sababEn']}",'',f"**الدليل** ({o['evidence']['book']} {o['evidence']['number']}): {o['evidence']['excerpt']}",'',
          '**المراجع:** '+' · '.join(f"{r['book']} {r['number']}"+(f" ({GR(r['grades'])})" if r.get('grades') else '') for r in o['refs']),'']
md += ['# مستبعد لأنه غير صريح في السببية','',
 'صحّ إسناده، لكن لفظه «نزلت في كذا» أو بشكٍّ من الراوي أو بلا ذكر نزول، فقد يراد به التفسير لا سبب النزول. لا يُنشر على أنه سبب نزول:','']
md += [f'- {x}' for x in ['البقرة 115: مسلم 700','البقرة 199: البخاري 1665','آل عمران 122: البخاري 4051','آل عمران 172: البخاري 4077','النساء 6: البخاري 4575','النساء 59: البخاري 4584',
 'النساء 65: البخاري 4585 (قال الزبير: «فما أحسب هذه الآيات إلا نزلت في ذلك»)','النساء 127: مسلم 3018','النساء 128: البخاري 4601','الأنفال 16: أبو داود 2648','التوبة 108: أبو داود 44','إبراهيم 27: البخاري 1369',
 'الحج 11: البخاري 4742','الحج 19: البخاري 4743','السجدة 16: الترمذي 3196','الأحزاب 23: البخاري 2805 (قال أنس: «كنا نرى أو نظن»)','الأحزاب 37: البخاري 4787','الأحقاف 10: البخاري 3812 (شك الراوي)',
 'الحجرات 9: البخاري 2691 («فبلغنا أنها أنزلت»)','الممتحنة 1: البخاري 4890 (شك الراوي في رفع ذكر الآية)','الممتحنة 8: البخاري 5978 (من قول ابن عيينة)','العلق 6–19: مسلم 2797 (شك الراوي)']]+['']
(D/'asbab.md').write_text('\n'.join(md)); print(len(out),dict(c),len({o['surah'] for o in out}))
