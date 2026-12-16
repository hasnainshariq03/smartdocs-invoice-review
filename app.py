from flask import Flask, request, render_template, jsonify
from decimal import Decimal
from pathlib import Path
from io import BytesIO
import base64, json, os, re, sqlite3, subprocess, unicodedata
import fitz
from PIL import Image, ImageOps

app = Flask(__name__)
app.config.update(MAX_CONTENT_LENGTH=8*1024*1024, SECRET_KEY=os.getenv('SECRET_KEY') or os.urandom(32))
DB = os.getenv('INVOICE_DB', 'reviews-usd.sqlite3')
DEFAULT_CURRENCY = 'USD'
CURRENCY_SYMBOLS = {'USD': '$', 'GBP': '£', 'EUR': '€'}
FIELDS = ('vendor','number','issue','due','po','currency','subtotal','tax','total')
EXAMPLES = Path(__file__).parent/'samples'

def canonical(s):
    return ''.join(c for c in unicodedata.normalize('NFKC',s).casefold() if c.isalnum())

def connect():
    db=sqlite3.connect(DB)
    db.row_factory=sqlite3.Row
    db.execute('CREATE TABLE IF NOT EXISTS register (supplier_key TEXT, number_key TEXT, data TEXT, recorded_at TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(supplier_key,number_key))')
    for vendor, number, total in [('Northbridge Office Supplies','CHAIRS-220','200.00'),('Eastbank Stationery','ST-119','72.00'),('Severn Lighting','SL-602','360.00'),('Alder Printworks','AP-018','95.00')]:
        record=dict(vendor=vendor,number=number,total=total,currency=DEFAULT_CURRENCY,demo_paid=True)
        db.execute("INSERT OR IGNORE INTO register VALUES (?,?,?,'2026-12-08 09:00:00')",(canonical(vendor),canonical(number),json.dumps(record)))
    db.commit()
    return db

def ocr(img):
    img=ImageOps.exif_transpose(img)
    thumb=img.convert('RGB')
    thumb.thumbnail((650,900))
    body=thumb.crop((0,round(thumb.height*.30),thumb.width,thumb.height))
    blue_ink=sum(b>r+35 and b>g+22 for r,g,b in body.getdata())>=20
    img=img.convert('L')
    if img.width * img.height > 24_000_000:
        raise ValueError('Image is too large to read.')
    img=ImageOps.autocontrast(img)
    if img.width < 1500:
        img=img.resize((1500,round(img.height*1500/img.width)))
    dest=BytesIO()
    img.save(dest,format='PNG')
    try:
        tsv=subprocess.run(['tesseract','stdin','stdout','-l','eng','--oem','1','--psm','6','tsv'],input=dest.getvalue(),stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,timeout=18).stdout.decode()
        from collections import defaultdict
        groups=defaultdict(list)
        scores=[]
        for row in tsv.splitlines()[1:]:
            cells=row.split('\t',11)
            if len(cells)==12 and cells[0]=='5' and cells[11].strip():
                groups[tuple(cells[1:5])].append(cells[11])
                scores.append(float(cells[10]))
        warnings=['[Possible pen annotation]'] if blue_ink else []
        if not scores or sum(scores)/len(scores)<82 or sum(x<60 for x in scores)>=3:
            warnings.append('[Low scan confidence]')
        return '\n'.join([' '.join(group) for group in groups.values()]+warnings)
    except (FileNotFoundError, subprocess.SubprocessError) as exc:
        raise ValueError('Scan could not be read. Check Tesseract is installed, or try a clearer image.') from exc

def read_document(raw):
    if raw.startswith(b'%PDF-'):
        with fitz.open(stream=raw,filetype='pdf') as pdf:
            if pdf.is_encrypted or not 1 <= len(pdf) <= 4:
                raise ValueError('Use an unlocked PDF with one to four pages.')
            if any(max(page.rect.width,page.rect.height)>1800 for page in pdf):
                raise ValueError('PDF page dimensions exceed the supported limit.')
            chunks, modes=[], []
            for page in pdf:
                lines=page.get_text(sort=True).strip()
                if len(lines)<40:
                    pix=page.get_pixmap(matrix=fitz.Matrix(2,2),alpha=False)
                    lines=ocr(Image.frombytes('RGB',[pix.width,pix.height],pix.samples))
                    modes.append('neural OCR')
                else:
                    modes.append('PDF text')
                chunks.append(lines)
            return '\n'.join(chunks).strip(), ' + '.join(dict.fromkeys(modes))
    with Image.open(BytesIO(raw)) as img:
        if img.format not in ('PNG','JPEG'):
            raise ValueError('Use a PDF, PNG or JPEG file.')
        return ocr(img), 'neural OCR'

PATTERNS = {
    'vendor':r'(?:supplier name|supplier|vendor name|vendor|from|seller|billed by)\s*[:\-]\s*(.+)',
    'number':r'(?:invoice\s*(?:number|no\.?|id|#)|invoice\s*:)\s*[:#\-]?\s*([A-Z0-9][A-Z0-9./_-]*)',
    'issue':r'(?:invoice date|issued on|issue date)\s*[:\-]?\s*(.+)',
    'po':r'(?:purchase order(?: number)?|p\.?o\.?\s*(?:number|no\.?|#)?)\s*[:#\-]?\s*([A-Z0-9][A-Z0-9./_-]*)',
    'due':r'(?:due date|payment due|pay by)\s*[:\-]?\s*(.+)',
    'currency':r'currency\s*[:\-]?\s*([A-Z]{3})',
    'subtotal':r'sub\s*total\s*[:\-]?\s*(?:[£$€]\s*)?([\d,.]+)\s*',
    'tax':r'(?:tax|vat)(?:\s+amount)?\s*[:\-]?\s*(?:[£$€]\s*)?([\d,.]+)\s*',
    'total':r'(?:invoice total|grand total|total due|amount due|total)\s*[:\-]?\s*(?:[£$€]\s*)?([\d,.]+)\s*'
}
ITEM = re.compile(r'(.+?)(?:\s+|\s*\|\s*)(\d+(?:\.\d+)?)(?:\s+|\s*\|\s*)[£$€]?\s*(\d[\d,]*\.\d{2})(?:\s+|\s*\|\s*)[£$€]?\s*(\d[\d,]*\.\d{2})$')
def extract(text):
    lines=[' '.join(unicodedata.normalize('NFKC',line).split()) for line in text.splitlines() if line.strip()]
    output={'items':[], 'evidence':{}, 'conflicts':[], 'source_flags':[]}
    if '[Possible pen annotation]' in text: output['source_flags'].append('Possible handwritten annotation or coloured ink: verify it manually.')
    if '[Low scan confidence]' in text: output['source_flags'].append('Low scan confidence: compare the image against the draft.')
    if re.search(r'\b(surcharge|handwritten|adjustment|handwritten note)\b',text,re.I): output['source_flags'].append('Nonstandard note or surcharge: verify it manually against the original.')
    for field, rex in PATTERNS.items():
        matched=[(m.group(1).strip(),line) for line in lines if (m:=re.fullmatch(rex,line,re.I))]
        distinct={m[0] for m in matched}
        output[field]=matched[0][0] if len(distinct)==1 else ''
        if len(distinct)>1:
            output['conflicts'].append(field)
        if output[field]:
            output['evidence'][field]=matched[0][1]
    if output['currency']:
        output['currency']=output['currency'].upper()
    elif 'currency' not in output['conflicts']:
        symbols={c for c in text if c in '£$€'}
        if len(symbols)>1:
            output['source_flags'].append('Mixed currency symbols. Check the original before selecting a currency.')
        else:
            output['currency']={'£':'GBP','€':'EUR'}.get(next(iter(symbols),''),DEFAULT_CURRENCY)
            output['source_flags'].append(
                f"Currency code not printed or recognized. {output['currency']} is a presumed currency; verify it against the original."
            )
    for line in lines:
        if re.match(r'(?:page|carry|brought|continued)',line,re.I): continue
        if m:=ITEM.fullmatch(line):
            output['items'].append(dict(zip(('description','quantity','unit','amount'),m.groups())))
    return output

def money(s):
    cleaned=str(s).strip().replace(',','')
    if not re.fullmatch(r'\d{1,12}(?:\.\d{1,2})?',cleaned):
        raise ValueError
    return Decimal(cleaned)

def display_money(value, currency):
    symbol=CURRENCY_SYMBOLS.get(currency, f'{currency} ' if re.fullmatch(r'[A-Z]{3}',currency or '') else '')
    return f'{symbol}{value:,.2f}'

def validate(data):
    from datetime import date
    out=[]
    high_risk=[]
    def reconcile(expected,actual,label):
        delta=abs(expected-actual)
        if delta:
            currency=data.get('currency','')
            e,a,d=(display_money(v,currency) for v in (expected,actual,delta))
            msg=f'{label}: expected {e}, read {a} (difference {d}).'
            (high_risk if delta>Decimal('0.02') else out).append(msg if delta>Decimal('0.02') else 'Minor rounding variance. '+msg)
    for field in FIELDS:
        if not data.get(field):
            name={'po':'Purchase order (PO) number','number':'Invoice number','issue':'Invoice date','due':'Due date','total':'Grand total'}.get(field,field.capitalize())
            (high_risk if field in ('vendor','number','total') else out).append(f'{name} is missing or unreadable.')
    if data.get('currency') and not re.fullmatch(r'[A-Z]{3}',data['currency']):
        out.append('Enter a three-letter currency code.')
    dates={}
    for f in ('issue','due'):
        if data.get(f):
            try:
                if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',data[f]):
                    raise ValueError
                dates[f]=date.fromisoformat(data[f])
            except ValueError:
                out.append(f'{f.capitalize()} date must be verified and entered as YYYY-MM-DD.')
    if len(dates)==2 and dates['due']<dates['issue']:
        out.append('Due date is before issue date.')
    amounts={}
    for f in ('subtotal','tax','total'):
        if data.get(f):
            try: amounts[f]=money(data[f])
            except ValueError: (high_risk if f=='total' else out).append(f'{f.capitalize()} is not a supported amount.')
    if len(amounts)==3:
        expected=amounts['subtotal']+amounts['tax']
        reconcile(expected,amounts['total'],'Subtotal + tax versus grand total')
    if not data.get('items'):
        out.append('No line items found. Add or verify them against the original.')
    all_amounts=[]
    for idx,item in enumerate(data.get('items',[]),1):
        try:
            if not item.get('description'): raise ValueError
            qty=money(item['quantity'])
            unit,amount=money(item['unit']),money(item['amount'])
            if qty<=0: raise ValueError
            reconcile(qty*unit,amount,f'Line {idx}: quantity × unit price versus line total')
            all_amounts.append(amount)
        except (KeyError,ValueError):
            out.append(f'Line {idx}: enter a description, positive quantity, unit price and amount.')
    if all_amounts and len(all_amounts)==len(data.get('items',[])) and 'subtotal' in amounts:
        reconcile(sum(all_amounts),amounts['subtotal'],'Sum of line totals versus subtotal')
    return high_risk,out

def reviewed(data):
    data={k: (str(v).strip()[:250] if k!='items' else v[:80]) for k,v in data.items() if k in (*FIELDS,'items')}
    data['items']=[{k:str(item.get(k,'')).strip()[:250] for k in ('description','quantity','unit','amount')} for item in data.get('items',[]) if isinstance(item,dict)]
    return data

def evaluate(data,db):
    high_risk,issues=validate(data)
    issues += data.get("source_flags",[])
    if data.get("conflicts"): issues.append("Conflicting source labels: "+", ".join(data["conflicts"]))
    key=(canonical(data.get('vendor','')),canonical(data.get('number','')))
    prior=db.execute('SELECT data, recorded_at FROM register WHERE supplier_key=? AND number_key=?',key).fetchone() if all(key) else None
    return {'issues':high_risk+issues, 'level':'red' if prior or high_risk else 'amber' if issues else 'green', 'status':'Blocked / High Risk' if prior or high_risk else 'Needs Human Look' if issues else 'Safe to Approve', 'prior':{**json.loads(prior['data']),'recorded_at':prior['recorded_at']} if prior else None}, key

@app.get('/')
def home():
    return render_template('index.html',samples=[p.name for p in sorted(EXAMPLES.iterdir()) if p.is_file() and p.suffix in ('.pdf','.png','.jpg','.jpeg')])

@app.post('/extract')
def upload():
    try:
        if name:=request.form.get('sample'):
            path=EXAMPLES/name
            if path.parent!=EXAMPLES or path.name!=name or not path.is_file() or path.suffix not in ('.pdf','.png','.jpg','.jpeg'):
                return jsonify(error='Choose a listed example.'),400
            raw=path.read_bytes()
        else:
            raw=request.files['invoice'].read()
        raw_text,mode=read_document(raw)
    except (ValueError, OSError, KeyError, RuntimeError, fitz.FileDataError, Image.DecompressionBombError) as exc:
        return jsonify(error=str(exc) if type(exc) is ValueError else 'Could not read this file. Use a supported PDF or image.'),400
    data=extract(raw_text)
    from contextlib import closing
    from itsdangerous import URLSafeSerializer
    token=URLSafeSerializer(app.secret_key,salt='invoice-review').dumps([data['source_flags'],data['conflicts']])
    with closing(connect()) as db:
        result,_=evaluate(data,db)
    previews=[]
    if raw.startswith(b'%PDF-'):
        with fitz.open(stream=raw,filetype='pdf') as pdf:
            for page in pdf:
                pix=page.get_pixmap(matrix=fitz.Matrix(1.1,1.1),alpha=False)
                previews.append('data:image/png;base64,'+base64.b64encode(pix.tobytes('png')).decode('ascii'))
    return jsonify(data=data,token=token,mode=mode,text=raw_text[:12000],previews=previews,**result)

@app.post('/review')
def review():
    from contextlib import closing
    body=request.get_json()
    if not isinstance(body,dict) or not isinstance(body.get('data'),dict) or not isinstance(body['data'].get('items',[]),list):
        return jsonify(error='Invalid review data.'),400
    from itsdangerous import URLSafeSerializer, BadSignature
    try: flags,conflicts=URLSafeSerializer(app.secret_key,salt='invoice-review').loads(body.get('token') or '')
    except BadSignature: return jsonify(error='Read the invoice again before review.'),400
    data=reviewed(body['data'])
    if body.get('confirmed') is not True:
        data['source_flags'],data['conflicts']=flags,conflicts
    with closing(connect()) as db, db:
        db.execute('BEGIN IMMEDIATE')
        result,key=evaluate(data,db)
        if body.get('record') is True:
            if body.get('confirmed') is not True or not all(key) or result['issues'] or result['prior']:
                return jsonify(**result,error='Check the invoice and resolve all warnings before recording.'),409
            db.execute('INSERT INTO register(supplier_key,number_key,data) VALUES (?,?,?)',(*key,json.dumps(data)))
            result['recorded']=True
    return jsonify(result)

@app.get('/samples/<name>')
def sample(name):
    from flask import send_from_directory
    if Path(name).suffix not in ('.pdf','.png','.jpg','.jpeg'):
        return '',404
    return send_from_directory(EXAMPLES,name)

@app.errorhandler(413)
def too_big(_error):
    return jsonify(error='The file exceeds the 8 MB upload limit.'),413

if __name__=='__main__':
    app.run()

