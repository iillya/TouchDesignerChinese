"""Produce offline translation drafts for review; never edit the UI dictionary.

Optional build-time dependencies: CTranslate2 and SentencePiece. Models and
drafts must stay outside this repository. The shipped display patch does not
depend on this tool, a model, Python packages, or a translation service.
"""
from __future__ import annotations
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
from pathlib import Path
import re
import time
from audit_dictionary import ROOT, audit, audit_helps, dictionary

TECHNICAL = re.compile(
    r'`[^`]+`|https?://[^\s]+|'
    r'\b[A-Za-z_]\w*\s*(?:\+=|-=|\*=|/=|=)[^.;\r\n]+|'
    r"\b(?:[A-Za-z_]\w*\.)*[A-Za-z_]\w*\([^()\r\n]*\)(?:\.[A-Za-z_]\w*)*|"
    r'\b\d+[x×]\d+\b|\b(?:\d+ +){1,3}\d+\b|\b\d+(?:\.\d+)?\b|'
    r'\b(?:TOP|CHOP|SOP|DAT|MAT|COMP|POP|GLSL|GPU|CPU|RGBA|RGB|UV|XYZ|Tscript|Python)\b')
TERMS = (
    (r'\boperators?\b', '算子'),
    (r'\bcook(?:s|ing|ed)?\b', '计算'),
    (r'\bnormal vectors?\b', '法线向量'),
    (r'\bnormals\b', '法线'),
    (r'\brender(?:s|ing|ed)?\b', '渲染'),
    (r'\binstances?\b', '实例'),
    (r'\battributes?\b', '属性'),
    (r'\bparameters?\b', '参数'),
    (r'\bchannels?\b', '通道'),
)

def mask(text, vector_components):
    replacements = []
    def protect(value, target=None):
        index, letters = len(replacements), ''
        while True:
            letters = chr(65 + index % 26) + letters
            index = index // 26 - 1
            if index < 0: break
        marker = 'ZXQ' + letters + 'QXZ'
        replacements.append((marker, value if target is None else target))
        return marker
    text = TECHNICAL.sub(lambda m: protect(m.group()), text)
    for pattern, target in TERMS:
        text = re.sub(pattern, lambda m: protect(m.group(), target), text, flags=re.I)
    if vector_components:
        text = re.sub(r'\bcomponents?\b', lambda m: protect(m.group(), '分量'), text, flags=re.I)
    return text, replacements

def restore(text, replacements):
    errors = []
    for marker, target in replacements:
        # SentencePiece sometimes inserts spaces inside a copied marker. Only
        # restore the exact ASCII sequence, allowing whitespace between letters.
        pattern = r'\s*'.join(re.escape(char) for char in marker)
        matches = list(re.finditer(pattern, text))
        if len(matches) != 1:
            errors.append('protected-token-count:' + marker + ':' + str(len(matches)))
        else:
            text = re.sub(pattern, lambda m: target, text)
    if re.search(r'ZXQ|QXZ|⁇', text):
        errors.append('unrestored-or-unknown-token')
    text = re.sub(r'(?<=[\u3400-\u9fff]) +(?=[\u3400-\u9fff，。；：！？])', '', text)
    text = re.sub(r' +([，。；：！？])', r'\1', text)
    return text, errors

def candidates(metadata, translations, scope):
    if scope == 'help':
        rows, _ = audit_helps(metadata, translations)
        return rows
    _, rows, _, _ = audit(metadata, translations)
    return rows

def draft(args):
    import ctranslate2
    import sentencepiece as spm
    destination = args.output.resolve()
    if destination.is_relative_to(ROOT) or destination.exists():
        raise ValueError('Use a fresh output path outside the source project')
    metadata = json.loads(args.metadata.read_text('utf-8'))
    translations = dictionary(args.dictionary)
    rows = candidates(metadata, translations, args.scope)
    if args.limit:
        rows = rows[:args.limit]
    source = spm.SentencePieceProcessor(model_file=str(args.source_tokenizer))
    target = spm.SentencePieceProcessor(model_file=str(args.target_tokenizer))
    engine = ctranslate2.Translator(str(args.model), device='cpu', compute_type='int8', intra_threads=args.threads)
    units = {}
    plans = []
    for row in rows:
        original = row['original']
        contexts = row.get('contexts', [])
        vector = args.scope == 'help' and any(
            isinstance(ctx, dict) and ctx.get('page') in ('Vectors','Arrays','Matrices','Attributes')
            for ctx in contexts)
        parts = re.split(r'(\r\n|\r|\n|\t)', original)
        plan = []
        for part in parts:
            if not part.strip() or part in ('\r\n','\r','\n','\t'):
                plan.append(('literal', part)); continue
            if part in translations:
                plan.append(('literal', translations[part])); continue
            leading = re.match(r'^\s*', part).group()
            trailing = re.search(r'\s*$', part).group()
            clean = part.strip()
            key = (clean, vector)
            if key not in units:
                masked, replacements = mask(clean, vector)
                tokens = ['>>cmn_Hans<<'] + source.encode(masked, out_type=str)
                units[key] = {'source':clean, 'tokens':tokens, 'replacements':replacements}
            plan.append(('translate', key, leading, trailing))
        plans.append(plan)
    pending = [value for value in units.values() if len(value['tokens']) <= 450]
    start = time.time()
    for offset in range(0, len(pending), args.batch_size):
        batch = pending[offset:offset+args.batch_size]
        results = engine.translate_batch([row['tokens'] for row in batch], beam_size=4,
            max_decoding_length=512, max_batch_size=args.batch_size)
        for row, result in zip(batch, results):
            translated, flags = restore(target.decode(result.hypotheses[0]), row['replacements'])
            if len(result.hypotheses[0]) >= 512: flags.append('decoding-limit')
            row.update({'target':translated, 'flags':flags})
        if offset % (10*args.batch_size) == 0:
            print(json.dumps({'translatedSegments':min(offset+args.batch_size,len(pending)),
                'segments':len(pending),'seconds':round(time.time()-start,1)}), flush=True)
    destination.parent.mkdir(parents=True,exist_ok=True)
    flagged = 0
    with destination.open('w',encoding='utf-8') as stream:
        for row, plan in zip(rows,plans):
            parts, flags = [], []
            for item in plan:
                if item[0] == 'literal': parts.append(item[1]); continue
                unit = units[item[1]]
                if 'target' not in unit:
                    parts.append(item[2]+unit['source']+item[3]); flags.append('source-token-limit')
                else:
                    parts.append(item[2]+unit['target']+item[3]); flags.extend(unit['flags'])
            value = ''.join(parts)
            if max(len(row['original'].encode()),len(value.encode())) > 4096: flags.append('dictionary-byte-limit')
            if not re.search('[\u3400-\u9fff]',value): flags.append('no-chinese-text')
            if flags: flagged += 1
            record = dict(row, draft=value, flags=sorted(set(flags)), approved=False)
            stream.write(json.dumps(record,ensure_ascii=False)+'\n')
    summary = {'scope':args.scope,'sources':len(rows),'segments':len(units),'flaggedSources':flagged,
        'seconds':round(time.time()-start,2),'reviewRequired':True,
        'dictionarySHA256':hashlib.sha256(args.dictionary.read_bytes()).hexdigest(),
        'metadataSHA256':hashlib.sha256(args.metadata.read_bytes()).hexdigest(),
        'engineVersion':ctranslate2.__version__, 'model':str(args.model.resolve())}
    destination.with_suffix('.summary.json').write_text(json.dumps(summary,indent=2),'utf-8')
    print(json.dumps(summary),flush=True)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--metadata',type=Path,required=True)
    parser.add_argument('--dictionary',type=Path,default=ROOT/'translations/dictionary_zh.json')
    parser.add_argument('--model',type=Path,required=True)
    parser.add_argument('--source-tokenizer',type=Path,required=True)
    parser.add_argument('--target-tokenizer',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--scope',choices=('help','label'),default='help')
    parser.add_argument('--limit',type=int,default=0)
    parser.add_argument('--batch-size',type=int,default=24)
    parser.add_argument('--threads',type=int,default=6)
    draft(parser.parse_args())
