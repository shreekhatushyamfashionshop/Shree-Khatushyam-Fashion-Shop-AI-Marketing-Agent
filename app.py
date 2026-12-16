import os, re, hmac, hashlib, sqlite3, time, csv, io, json, threading
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path
import requests
from flask import Flask, request, jsonify, session, send_from_directory
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from werkzeug.utils import secure_filename
from dotenv import load_dotenv

BASE=Path(__file__).resolve().parent
load_dotenv(BASE/'.env')
DB=Path(os.getenv('DATABASE_PATH',str(BASE/'skf.db')))
UPLOADS=BASE/'uploads'; UPLOADS.mkdir(exist_ok=True)
app=Flask(__name__)
app.config['MAX_CONTENT_LENGTH']=25*1024*1024
SECRET=os.getenv('APP_SECRET_KEY','change-this-before-deploying')
serializer=URLSafeTimedSerializer(SECRET,salt='skf-admin-session')
GRAPH_VERSION=os.getenv('GRAPH_API_VERSION','v27.0')
CATEGORIES={'Mens Wear','Kids Wear','Girls Wear','Sarees'}


def now(): return datetime.now(timezone.utc).isoformat()
def db():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
def init_db():
    with db() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS customers(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,phone TEXT NOT NULL UNIQUE,category TEXT NOT NULL,consent_status TEXT NOT NULL DEFAULT 'pending',consent_at TEXT,created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS campaigns(id INTEGER PRIMARY KEY AUTOINCREMENT,category TEXT NOT NULL,content_type TEXT NOT NULL,message TEXT,media_path TEXT,status TEXT NOT NULL,created_at TEXT NOT NULL,total INTEGER DEFAULT 0,sent INTEGER DEFAULT 0,failed INTEGER DEFAULT 0,pending INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS recipients(id INTEGER PRIMARY KEY AUTOINCREMENT,campaign_id INTEGER NOT NULL,customer_id INTEGER NOT NULL,status TEXT NOT NULL DEFAULT 'pending',wamid TEXT,error TEXT,updated_at TEXT,UNIQUE(campaign_id,customer_id));''')
init_db()

def json_error(msg,code=400): return jsonify({'error':msg}),code
def auth(f):
    @wraps(f)
    def inner(*a,**kw):
        raw=request.headers.get('Authorization','')
        if not raw.startswith('Bearer '): return json_error('Login required.',401)
        try: data=serializer.loads(raw[7:],max_age=8*60*60)
        except (BadSignature,SignatureExpired): return json_error('Session expired. Please login again.',401)
        if data.get('role')!='admin': return json_error('Unauthorized.',401)
        return f(*a,**kw)
    return inner

@app.after_request
def cors(resp):
    origins=[x.strip() for x in os.getenv('CORS_ORIGINS','').split(',') if x.strip()]
    origin=request.headers.get('Origin')
    if origin and (origin in origins or '*' in origins):
        resp.headers['Access-Control-Allow-Origin']=origin; resp.headers['Vary']='Origin'; resp.headers['Access-Control-Allow-Headers']='Authorization,Content-Type,X-Hub-Signature-256'; resp.headers['Access-Control-Allow-Methods']='GET,POST,OPTIONS'; resp.headers['Access-Control-Max-Age']='600'
    return resp
@app.route('/api/<path:p>',methods=['OPTIONS'])
def options(p): return ('',204)

@app.get('/health')
def health(): return jsonify({'ok':True,'service':'SKF AI Marketing Agent backend'})
@app.post('/api/login')
def login():
    password=(request.get_json(silent=True) or {}).get('password','')
    expected=os.getenv('ADMIN_PASSWORD','')
    if not expected or not hmac.compare_digest(str(password),expected): return json_error('Invalid admin password.',401)
    return jsonify({'token':serializer.dumps({'role':'admin','issued':now()}),'expires_in_seconds':28800})


def normalize_phone(raw):
    digits=re.sub(r'\D','',str(raw or ''))
    if len(digits)==10: digits='91'+digits
    elif len(digits)==11 and digits.startswith('0'): digits='91'+digits[1:]
    elif len(digits)==12 and digits.startswith('91'): pass
    else: raise ValueError('भारत का valid 10-digit mobile number दर्ज करें।')
    return '+'+digits

def wa_configured(): return all(os.getenv(k) for k in ['WHATSAPP_TOKEN','PHONE_NUMBER_ID'])
def graph_url(edge): return f"https://graph.facebook.com/{GRAPH_VERSION}/{edge}"
def wa_headers(): return {'Authorization':'Bearer '+os.getenv('WHATSAPP_TOKEN','')}
def send_template(to,template,language='hi',components=None):
    if not wa_configured(): return {'ok':False,'error':'WhatsApp Cloud API credentials configured नहीं हैं।'}
    payload={'messaging_product':'whatsapp','to':to.lstrip('+'),'type':'template','template':{'name':template,'language':{'code':language}}}
    if components: payload['template']['components']=components
    try:
        r=requests.post(graph_url(os.getenv('PHONE_NUMBER_ID')+'/messages'),headers={**wa_headers(),'Content-Type':'application/json'},json=payload,timeout=25)
        data=r.json()
        if not r.ok: return {'ok':False,'error':data.get('error',{}).get('message','WhatsApp API error')}
        return {'ok':True,'wamid':(data.get('messages') or [{}])[0].get('id')}
    except requests.RequestException as e: return {'ok':False,'error':str(e)}

@app.post('/api/customers')
@auth
def add_customer():
    d=request.get_json(silent=True) or {}; name=str(d.get('name','')).strip(); category=d.get('category')
    if not name or category not in CATEGORIES: return json_error('Name और valid category जरूरी हैं।')
    try: phone=normalize_phone(d.get('phone'))
    except ValueError as e: return json_error(str(e))
    stamp=now()
    try:
        with db() as c:
            c.execute('INSERT INTO customers(name,phone,category,consent_status,created_at,updated_at) VALUES(?,?,?,?,?,?)',(name,phone,category,'pending',stamp,stamp))
    except sqlite3.IntegrityError: return json_error('यह मोबाइल नंबर पहले से database में है।',409)
    template=os.getenv('OPTIN_TEMPLATE_NAME','skf_optin_request_hi')
    result=send_template(phone,template,os.getenv('OPTIN_TEMPLATE_LANGUAGE','hi'))
    return jsonify({'ok':True,'message':'ग्राहक सेव हो गया। '+('Permission request WhatsApp पर भेज दिया गया।' if result['ok'] else 'Permission message अभी नहीं भेजा गया: '+result['error']),'optin_message_sent':result['ok']})

@app.get('/api/customers')
@auth
def customers():
    with db() as c: rows=c.execute('SELECT id,name,phone,category,consent_status,created_at,consent_at FROM customers ORDER BY id DESC').fetchall()
    return jsonify({'customers':[{'id':r['id'],'name':r['name'],'phone_masked':r['phone'][:4]+'******'+r['phone'][-2:],'category':r['category'],'consent_status':r['consent_status'],'created_at':r['created_at'],'consent_at':r['consent_at']} for r in rows]})
@app.get('/api/customers/export')
@auth
def export_customers():
    out=io.StringIO(); w=csv.writer(out); w.writerow(['Name','Phone','Category','Consent status','Consent at'])
    with db() as c: rows=c.execute('SELECT name,phone,category,consent_status,consent_at FROM customers ORDER BY id').fetchall()
    for r in rows: w.writerow(list(r))
    return jsonify({'csv':'\ufeff'+out.getvalue()})
@app.get('/api/stats')
@auth
def stats():
    with db() as c:
        total=c.execute('SELECT COUNT(*) FROM customers').fetchone()[0]; opted=c.execute("SELECT COUNT(*) FROM customers WHERE consent_status='opted_in'").fetchone()[0]; camps=c.execute('SELECT COUNT(*) FROM campaigns').fetchone()[0]
    return jsonify({'total_customers':total,'opted_in_customers':opted,'campaign_count':camps})

@app.post('/api/campaigns/preview')
@auth
def preview():
    d=request.get_json(silent=True) or {}; cat=d.get('category')
    if cat not in CATEGORIES: return json_error('Invalid category.')
    with db() as c: count=c.execute("SELECT COUNT(*) FROM customers WHERE category=? AND consent_status='opted_in'",(cat,)).fetchone()[0]
    return jsonify({'category':cat,'eligible_count':count,'note':'केवल opted-in customers; opted-out/pending customers excluded.'})

def upload_media(path,content_type):
    if not wa_configured(): return None,'WhatsApp API credentials missing.'
    url=graph_url(os.getenv('PHONE_NUMBER_ID')+'/media')
    try:
        with open(path,'rb') as f: r=requests.post(url,headers=wa_headers(),data={'messaging_product':'whatsapp'},files={'file':(Path(path).name,f,content_type)},timeout=60)
        data=r.json()
        if not r.ok: return None,data.get('error',{}).get('message','Media upload failed')
        return data.get('id'),None
    except requests.RequestException as e: return None,str(e)

def process_campaign(campaign_id, people, kind, message, media_id, template):
    sent=failed=0
    delay=max(0.5,min(float(os.getenv('SEND_DELAY_SECONDS','1.5')),10))
    for p in people:
        with db() as c:
            current=c.execute('SELECT consent_status,phone FROM customers WHERE id=?',(p['id'],)).fetchone()
        if not current or current['consent_status']!='opted_in':
            failed+=1
            with db() as c: c.execute("UPDATE recipients SET status='skipped_optout',updated_at=? WHERE campaign_id=? AND customer_id=?",(now(),campaign_id,p['id']))
            continue
        components=[{'type':'body','parameters':[{'type':'text','text':message[:1024]}]}]
        if kind in ('image','video'):
            components.insert(0,{'type':'header','parameters':[{'type':kind,kind:{'id':media_id}}]})
        result=send_template(current['phone'],template,os.getenv('MARKETING_TEMPLATE_LANGUAGE','hi'),components)
        if result['ok']:
            sent+=1; status='sent'; err=None; wamid=result.get('wamid')
        else:
            failed+=1; status='failed'; err=result.get('error'); wamid=None
        with db() as c:
            c.execute('UPDATE recipients SET status=?,wamid=?,error=?,updated_at=? WHERE campaign_id=? AND customer_id=?',(status,wamid,err,now(),campaign_id,p['id']))
            c.execute('UPDATE campaigns SET sent=?,failed=?,pending=? WHERE id=?',(sent,failed,max(0,len(people)-sent-failed),campaign_id))
        time.sleep(delay)
    with db() as c:
        c.execute('UPDATE campaigns SET status=?,sent=?,failed=?,pending=0 WHERE id=?',('completed' if failed==0 else ('completed_with_errors' if sent else 'failed'),sent,failed,campaign_id))

@app.post('/api/campaigns/send')
@auth
def send_campaign():
    cat=request.form.get('category'); kind=request.form.get('content_type'); message=request.form.get('message','').strip(); media=request.files.get('media')
    if cat not in CATEGORIES or kind not in {'text','image','video'}: return json_error('Category या content type गलत है।')
    if not message: return json_error('Campaign message खाली नहीं हो सकता।')
    if kind!='text' and not media: return json_error('Poster या video file जरूरी है।')
    max_recipients=int(os.getenv('MAX_CAMPAIGN_RECIPIENTS','250'))
    with db() as c: people=c.execute("SELECT id,phone FROM customers WHERE category=? AND consent_status='opted_in' ORDER BY id",(cat,)).fetchall()
    if not people: return json_error('इस category में कोई opted-in customer नहीं है।')
    if len(people)>max_recipients: return json_error(f"Campaign limit {max_recipients} recipients है; selected count {len(people)} है।")
    media_path=None; media_id=None
    if kind!='text':
        filename=secure_filename(media.filename or '')
        ext=Path(filename).suffix.lower(); allowed={'.jpg','.jpeg','.png','.webp'} if kind=='image' else {'.mp4'}
        if ext not in allowed: return json_error('Image के लिए JPG/PNG/WEBP और video के लिए MP4 file चुनें।')
        media_path=str(UPLOADS/f"{int(time.time())}_{filename}"); media.save(media_path)
        mimetype=media.mimetype or ('image/jpeg' if kind=='image' else 'video/mp4')
        media_id,err=upload_media(media_path,mimetype)
        if not media_id: return json_error('Meta media upload failed: '+str(err),502)
    template_key={'text':'TEXT_TEMPLATE_NAME','image':'IMAGE_TEMPLATE_NAME','video':'VIDEO_TEMPLATE_NAME'}[kind]
    template=os.getenv(template_key,'')
    if not template: return json_error(f"Backend .env में {template_key} set नहीं है।")
    with db() as c:
        cur=c.execute('INSERT INTO campaigns(category,content_type,message,media_path,status,created_at,total,pending) VALUES(?,?,?,?,?,?,?,?)',(cat,kind,message,media_path,'queued',now(),len(people),len(people))); campaign_id=cur.lastrowid
        for p in people: c.execute('INSERT INTO recipients(campaign_id,customer_id,status,updated_at) VALUES(?,?,?,?)',(campaign_id,p['id'],'pending',now()))
    worker=threading.Thread(target=process_campaign,args=(campaign_id,people,kind,message,media_id,template),daemon=True)
    worker.start()
    return jsonify({'ok':True,'campaign_id':campaign_id,'message':f'Campaign queued for {len(people)} opted-in customers. History में progress देख सकते हैं.','queued':len(people)}),202

@app.get('/api/campaigns')
@auth
def campaigns():
    with db() as c: rows=c.execute('SELECT * FROM campaigns ORDER BY id DESC LIMIT 100').fetchall()
    return jsonify({'campaigns':[dict(r) for r in rows]})

@app.get('/webhook')
def webhook_verify():
    mode=request.args.get('hub.mode'); token=request.args.get('hub.verify_token'); challenge=request.args.get('hub.challenge')
    if mode=='subscribe' and token and hmac.compare_digest(token,os.getenv('VERIFY_TOKEN','')): return challenge or '',200
    return 'Forbidden',403
@app.post('/webhook')
def webhook_receive():
    raw=request.get_data(); app_secret=os.getenv('APP_SECRET','')
    if app_secret:
        sig=request.headers.get('X-Hub-Signature-256','')
        expected='sha256='+hmac.new(app_secret.encode(),raw,hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig,expected): return 'Invalid signature',403
    payload=request.get_json(silent=True) or {}
    for entry in payload.get('entry',[]):
        for change in entry.get('changes',[]):
            value=change.get('value',{})
            for msg in value.get('messages',[]):
                sender='+'+re.sub(r'\D','',msg.get('from','')); body=''
                if msg.get('type')=='text': body=(msg.get('text') or {}).get('body','').strip().lower()
                if not sender: continue
                if body in {'stop','unsubscribe','band','बंद','रोकें'}:
                    with db() as c: c.execute("UPDATE customers SET consent_status='opted_out',updated_at=? WHERE phone=?",(now(),sender))
                elif body in {'ok','okay','हाँ','हां','yes'}:
                    with db() as c: c.execute("UPDATE customers SET consent_status='opted_in',consent_at=?,updated_at=? WHERE phone=? AND consent_status='pending'",(now(),now(),sender))
            for status in value.get('statuses',[]):
                wamid=status.get('id'); st=status.get('status')
                if wamid and st in {'sent','delivered','read','failed'}:
                    with db() as c:
                        c.execute('UPDATE recipients SET status=?,updated_at=? WHERE wamid=?',(st,now(),wamid))
                        c.execute('UPDATE campaigns SET sent=(SELECT COUNT(*) FROM recipients WHERE campaign_id=campaigns.id AND status IN (\'sent\',\'delivered\',\'read\')),failed=(SELECT COUNT(*) FROM recipients WHERE campaign_id=campaigns.id AND status=\'failed\'),pending=(SELECT COUNT(*) FROM recipients WHERE campaign_id=campaigns.id AND status=\'pending\') WHERE id IN (SELECT campaign_id FROM recipients WHERE wamid=?)',(wamid,))
    return jsonify({'ok':True})

@app.errorhandler(413)
def too_large(e): return json_error('File 25 MB से छोटी होनी चाहिए।',413)
if __name__=='__main__': app.run(host='0.0.0.0',port=int(os.getenv('PORT','5000')),debug=False)
