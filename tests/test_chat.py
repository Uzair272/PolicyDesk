from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import http.cookiejar
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import build_opener, HTTPCookieProcessor, Request

from server import Desk, Site, ProviderProblem, chunk, retrieve, validate_answer
class Fixture(BaseHTTPRequestHandler):
    messages=[]
    def log_message(self,*args): pass
    def do_GET(self):
        value=json.dumps({"data":[{"id":"fixture-chat"}]}).encode()
        self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(value)));self.end_headers();self.wfile.write(value)
    def do_POST(self):
        request=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.messages.append(request["messages"])
        question=request["messages"][-1]["content"]
        if question=="Provider refused":
            self.send_response(401);self.end_headers();return
        self.send_response(200);self.send_header("Content-Type","text/event-stream");self.end_headers()
        if question=="Unknown source": pieces=["Never accept invented evidence [S99]."]
        elif question=="What if it is cracked?": pieces=["Damaged items have ","a seven-day reporting window [S1]."]
        elif question=="What is the warranty?": pieces=["The evidence does not establish a warranty."]
        elif question=="Explain the standard return window": pieces=["You can return an unused item within 30 days."]
        else: pieces=["Unused items have ","30 calendar days [S1]."]
        for piece in pieces:
            frame={"choices":[{"delta":{"content":piece},"finish_reason":None}]}
            self.wfile.write(("data: "+json.dumps(frame)+"\n\n").encode());self.wfile.flush()
        self.wfile.write(b'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n')
class ChatSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.fixture=ThreadingHTTPServer(("127.0.0.1",0),Fixture)
        threading.Thread(target=cls.fixture.serve_forever,daemon=True).start()
        cls.env0={key:os.environ.get(key) for key in ["POLICYDESK_LLM_BASE_URL","POLICYDESK_LLM_MODEL"]}
        os.environ["POLICYDESK_LLM_BASE_URL"]=f"http://127.0.0.1:{cls.fixture.server_port}/v1"
        os.environ["POLICYDESK_LLM_MODEL"]="fixture-chat"
        cls.app=Site(("127.0.0.1",0),Desk(Path(cls.tmp.name)/"test.sqlite3"))
        threading.Thread(target=cls.app.serve_forever,daemon=True).start()
        cls.url=f"http://127.0.0.1:{cls.app.server_port}"
    @classmethod
    def tearDownClass(cls):
        cls.app.shutdown();cls.app.server_close();cls.fixture.shutdown();cls.fixture.server_close()
        for key,value in cls.env0.items():
            if value is None: os.environ.pop(key,None)
            else: os.environ[key]=value
        cls.tmp.cleanup()
    def client(self): return build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def req(self,client,p,data=None,headers=None):
        h=headers or {}
        if data is not None: h={"Content-Type":"application/json",**h}
        return client.open(Request(self.url+p,json.dumps(data).encode() if data is not None else None,h),timeout=8)
    def parsed(self,client,p,data=None):
        with self.req(client,p,data) as r: return json.load(r)
    def chat(self,client,q):
        with self.req(client,"/api/chat",{"message":q}) as r:
            self.assertEqual(r.headers.get_content_type(),"application/x-ndjson")
            return [json.loads(x) for x in r.read().splitlines()]
    def test_ui_routes_and_status(self):
        c=self.client()
        with self.req(c,"/") as r: self.assertIn(b'id="message"',r.read())
        with self.req(c,"/app.js") as r: self.assertIn(b'Response stopped',r.read())
        self.assertEqual(self.parsed(c,"/api/status")["state"],"ready")
    def test_cited_stream_multiple_turns_and_separate_browser(self):
        c=self.client();self.assertEqual(self.parsed(c,"/api/state")["history"],[])
        q="Can I return an unopened item?"
        res=self.chat(c,q)
        self.assertEqual([x["type"] for x in res],["delta","delta","done"])
        self.assertEqual(res[-1]["citations"][0]["title"],"Standard returns")
        ans=self.chat(c,"What if it is cracked?")
        self.assertEqual(ans[-1]["citations"][0]["title"],"Damaged or wrong items")
        self.assertTrue(any(x.get("content")==q for x in Fixture.messages[-1]))
        self.assertEqual(len(self.parsed(c,"/api/state")["history"]),4)
        self.assertEqual(self.parsed(self.client(),"/api/state")["history"],[])
        self.parsed(c,"/api/reset",{})
        self.assertEqual(self.parsed(c,"/api/state")["history"],[])
    def test_documents_and_cross_origin(self):
        c=self.client();other=self.client()
        self.parsed(c,"/api/state");self.parsed(other,"/api/state")
        doc=self.parsed(c,"/api/document",{"name":"warranty.md","text":"# Warranty\nA two-year warranty covers Northline lamps."})
        self.assertEqual(doc["passages"],1)
        self.assertFalse(self.parsed(other,"/api/state")["documents"])
        self.parsed(other,"/api/remove",{"id":doc["id"]})
        self.assertEqual(self.parsed(c,"/api/state")["documents"][0]["id"],doc["id"])
        self.parsed(c,"/api/remove",{"id":doc["id"]})
        self.assertFalse(self.parsed(c,"/api/state")["documents"])
        for path,data,headers,code in [
           ("/api/document",{"name":"bad.exe","text":"x"},{},400),
           ("/api/chat",{"message":"x"},{"Origin":"https://other.invalid"},403),
           ("/api/state",None,{"Host":"other.invalid"},403),
        ]:
            with self.assertRaises(HTTPError) as err:self.req(c,path,data,headers)
            self.assertEqual(err.exception.code,code);err.exception.close()
    def test_provider_failure_and_invalid_citation_not_saved(self):
        c=self.client();self.parsed(c,"/api/state")
        with self.assertRaises(HTTPError) as err:self.req(c,"/api/chat",{"message":"Provider refused"})
        self.assertEqual(err.exception.code,502)
        self.assertIn("authorization",json.load(err.exception)["error"])
        err.exception.close()
        self.assertEqual(self.chat(c,"Unknown source")[-1]["type"],"error")
        self.assertEqual(self.parsed(c,"/api/state")["history"],[])
    def test_uncited_evidence_is_separately_labeled_and_saved(self):
        c=self.client();self.parsed(c,"/api/state")
        done=self.chat(c,"Explain the standard return window")[-1]
        self.assertEqual(done["type"],"done")
        self.assertEqual(done["citations"],[])
        self.assertEqual(done["retrieved"][0]["title"],"Standard returns")
        last=self.parsed(c,"/api/state")["history"][-1]
        self.assertEqual(last["citations"],[])
        self.assertEqual(last["retrieved"],done["retrieved"])
    def test_retrieval_import(self):
        docs=self.app.desk.sample+chunk("warranty.md","# Warranty\nA two-year warranty covers Northline lamps.")
        found=retrieve(docs,"What warranty covers my lamps?")
        self.assertEqual(found[0]["document"],"warranty.md")
        with self.assertRaises(ProviderProblem):validate_answer("Policy [S9]",found)
if __name__=="__main__": unittest.main()
