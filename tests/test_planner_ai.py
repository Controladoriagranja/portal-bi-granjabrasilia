import sys,unittest,os,json
from pathlib import Path
from unittest.mock import patch
from flask import Flask
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'api'))
import planner_ai as m
class PlannerTests(unittest.TestCase):
 def setUp(self):
  self.user={'role':'admin','id':1};self.app=Flask(__name__);m.register_routes(self.app,lambda:self.user,lambda u:u.get('role')=='admin');self.client=self.app.test_client()
  self.proposal={'message':'Confira a proposta','pending':['Confirme o relatório'],'info':{k:'' for k in m.INFO_KEYS},'blocks':[dict(kind='card',title='Compras',source='',rule='',click='',width='half')]}
 def test_access(self):
  for role,code in [('admin',200),('director',403),('sector',403)]:
   self.user={'role':role};self.assertEqual(self.client.get('/api/admin/planner-ai/status').status_code,code)
  self.user=None;self.assertEqual(self.client.post('/api/admin/planner-ai/generate',json={'message':'Oi'}).status_code,401)
 def test_missing_key(self):
  with patch.dict(os.environ,{'OPENAI_API_KEY':''}):
   self.assertFalse(self.client.get('/api/admin/planner-ai/status').json['configured']);self.assertEqual(self.client.post('/api/admin/planner-ai/generate',json={'message':'Oi'}).status_code,503)
 def test_generation_limit_and_validation(self):
  with patch.dict(os.environ,{'OPENAI_API_KEY':'test-key'}),patch.object(m,'generate',return_value=self.proposal) as generate:
   self.assertEqual(self.client.post('/api/admin/planner-ai/generate',json={'message':'x'*5001}).status_code,400)
   for _ in range(3):self.assertEqual(self.client.post('/api/admin/planner-ai/generate',json={'message':'Compras','draft':{}}).status_code,200)
   self.assertEqual(generate.call_count,3);self.assertEqual(self.client.post('/api/admin/planner-ai/generate',json={'message':'Mais'}).status_code,429)
 def test_reject_executable_component(self):
  self.proposal['blocks'][0]['kind']='script'
  with self.assertRaises(ValueError):m.validate(self.proposal)
 def test_provider_contract(self):
  class Reply:
   def __enter__(self):return self
   def __exit__(self,*a):pass
   def read(self):return json.dumps({'status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':json.dumps(self.proposal)}]}]}).encode()
  reply=Reply();reply.proposal=self.proposal
  with patch.dict(os.environ,{'OPENAI_API_KEY':'test-key'}),patch.object(m,'urlopen',return_value=reply) as remote:
   self.assertEqual(m.generate({'message':'Compras'}),self.proposal);payload=json.loads(remote.call_args.args[0].data);self.assertFalse(payload['store']);self.assertEqual(payload['text']['format']['type'],'json_schema');self.assertNotIn('test-key',str(payload))
if __name__=='__main__':unittest.main()
