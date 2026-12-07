import http.cookiejar, json, os, urllib.request
BASE=os.environ.get('POLICYDESK_QA_URL','http://127.0.0.1:8000').rstrip('/')
def connection():
    return urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
browser=connection()
def request(client, path, body=None):
    if body is None:
        req=urllib.request.Request(BASE+path)
    else:
        req=urllib.request.Request(BASE+path,data=json.dumps(body).encode(),headers={'Content-Type':'application/json','Origin':BASE})
    return client.open(req,timeout=90)
def get(client,path):
    with request(client,path) as r: return json.load(r)
def post(client,path,body):
    with request(client,path,body) as r: return json.load(r)
def chat(client, text):
    with request(client,'/api/chat',{'message':text}) as r:
        ev=[json.loads(line) for line in r if line.strip()]
    return ev
def probe(client,question,want,source):
    events=chat(client,question)
    end=events[-1]; deltas=[e for e in events if e['type']=='delta']
    print(json.dumps({'question':question,'deltas':len(deltas),'end':end},ensure_ascii=False),flush=True)
    assert end['type']=='done',end
    assert len(deltas)>1,'No streamed model text'
    assert any(s.lower() in end['text'].lower() for s in want),end['text']
    hits=end.get('citations') or end.get('retrieved') or end.get('sources') or []
    assert any(source in h['title'].lower() or source in h['document'].lower() for h in hits),hits
probe(browser,"When will my approved refund arrive?",["5 business days","five business days"],"refund")
probe(browser,"And what if it hasn't appeared in my bank yet?",["2–5","2-5","2 to 5","two to five"],"refund")
state=get(browser,'/api/state')
assert len(state['history'])==4,state
assert not get(connection(),'/api/state')['history'],'Separate cookie shares history'
local=post(browser,'/api/document',{'name':'WarrantyNotes.md','text':'# Replacement strap warranty\nThe Lynx strap has a 17-month manufacturing-defect warranty. Use ticket code LYNX-W for strap warranty claims.'})
assert local['passages']>0
assert not get(connection(),'/api/state')['documents'],'Separate cookie shares documents'
probe(browser,"How many months is the Lynx strap warranty?",["17 month","17-month","seventeen-month"],"warrantynotes")
post(browser,'/api/reset',{})
assert not get(browser,'/api/state')['history']
post(browser,'/api/remove',{'id':local['id']})
assert not get(browser,'/api/state')['documents']
print('REAL PROVIDER E2E: model streaming, retrieved policy evidence, multi-turn answer, imported document answer, session isolation, reset and document removal passed.',flush=True)
