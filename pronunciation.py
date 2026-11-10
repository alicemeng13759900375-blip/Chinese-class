"""Context/phrase pronunciation plans. Never changes a subtitle or teaching script."""
import hashlib,json,re,unicodedata
PIN=re.compile(r'^[a-zvü]+[1-5]$');HAN=re.compile(r'[\u3400-\u9fff]')
def validate_rules(rules):
 if not isinstance(rules,list) or len(rules)>300:raise ValueError('发音规则须为不超过300条的列表。')
 ids=set();phrases=set()
 for r in rules:
  if not isinstance(r,dict):raise ValueError('发音规则格式无效。')
  phrase=r.get('phrase','');pins=r.get('pinyin',[]);id=r.get('id','')
  if not re.fullmatch(r'[a-zA-Z0-9_-]{1,50}',id) or id in ids:raise ValueError('发音规则编号重复或无效。')
  ids.add(id)
  if not isinstance(phrase,str) or not 2<=len(phrase)<=30 or not all(HAN.fullmatch(c) for c in phrase):raise ValueError('只允许2—30字的词语/语境规则，不使用单字全局覆盖。')
  if phrase in phrases:raise ValueError('词语或语境重复，请编辑原规则或使用更完整的语境。')
  phrases.add(phrase)
  if not isinstance(pins,list) or len(pins)!=len(phrase) or not all(isinstance(p,str) and PIN.fullmatch(p) for p in pins):raise ValueError('每个汉字对应一个带1—5声调数字的拼音；儿化另作审核。')
  if len(str(r.get('note','')))>500:raise ValueError('备注过长。')
 return rules
def normalize(text):
 if not isinstance(text,str) or not text.strip() or len(text)>1200:raise ValueError('请输入1—1200字的中文台词。')
 if '<' in text or '>' in text or '[[' in text:raise ValueError('原文不接受未审核的SSML、系统语音指令或标记。')
 return re.sub(r'[ \t]+',' ',unicodedata.normalize('NFC',text)).strip()
def plan(text,rules):
 text_original=text;spoken=normalize(text);validate_rules(rules);chosen=[];taken=set()
 for r in sorted(rules,key=lambda r:-len(r['phrase'])):
  for m in re.finditer(re.escape(r['phrase']),spoken):
   slots=set(range(m.start(),m.end()))
   if slots&taken:continue
   chosen.append({**r,'start':m.start(),'end':m.end()});taken|=slots
 chosen.sort(key=lambda r:r['start'])
 warnings=['连续第三声及跨词停顿仍需人工试听；实验前端仅处理分词内及部分合并词的变调。'];uncovered=[{'char':c,'at':i} for i,c in enumerate(spoken) if c in '调长重处行得干教' and i not in taken]
 if uncovered:warnings.append('存在未被语境词典覆盖的易混读字，需结合整句试听。')
 if any(r.get('erhua') for r in chosen):warnings.append('儿化需重点人工试听；Kokoro校正分支没有强制儿化合成，不能把独立“儿”音判为已通过。')
 if any(c in spoken for c in '一不'):warnings.append('“一/不”变调需要结合后续声调与停顿试听。')
 return {'original':text_original,'normalized':spoken,'matches':chosen,'uncovered':uncovered,'warnings':warnings,'rules_hash':hashlib.sha256(json.dumps(rules,sort_keys=True,ensure_ascii=False).encode()).hexdigest()}
def kokoro_phonemes(prepared):
 """Use Kokoro's documented raw-phoneme interface and Misaki's tone processor.
 The model's 1.0 IPA vocabulary is retained; no unsupported SSML/pinyin flags.
 """
 from pypinyin import lazy_pinyin,Style
 import jieba.posseg as psg
 from misaki.zh import ZHG2P
 from misaki.tone_sandhi import ToneSandhi
 text=prepared['normalized'];overrides={r['start']+j:p for r in prepared['matches'] for j,p in enumerate(r['pinyin'])};tone=ToneSandhi();phonemes=[];surface=[]
 for m in re.finditer(r'[\u3400-\u9fff]+|[^\u3400-\u9fff]+',text):
  part=m.group()
  if not HAN.match(part):phonemes.append(ZHG2P.map_punctuation(part));continue
  py=lazy_pinyin(part,style=Style.TONE3,neutral_tone_with_five=True)
  for i in range(len(py)):
   if m.start()+i in overrides:py[i]=overrides[m.start()+i]
  words=tone.pre_merge_for_modify(list(psg.lcut(part)));offset=0
  for word,pos in words:
   word_start=m.start()+offset;base=py[offset:offset+len(word)];offset+=len(word)
   if len(base)!=len(word):raise ValueError('分词与拼音位置不一致，停止生成。')
   changed=tone.modified_tone(word,pos,list(base))
   # Misaki neutralizes isolated 得/地/的 by default; explicit contextual
   # readings (e.g. 我得再: dei3) take priority over that generic heuristic.
   for j,c in enumerate(word):
    if c in '得地的' and word_start+j in overrides and base[j][-1]!='5' and changed[j][-1]=='5':changed[j]=base[j]
   surface.append({'word':word,'base':base,'surface':changed})
   phonemes.append(''.join(ZHG2P.py2ipa(p) for p in changed))
 # Misaki's Kokoro-1.0 legacy frontend removes this non-syllabic combining mark.
 return ' '.join(phonemes).replace(chr(815),''),surface
