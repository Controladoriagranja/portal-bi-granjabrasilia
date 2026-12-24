import importlib.util,json,sys,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'api'))
spec=importlib.util.spec_from_file_location('local_gateway',ROOT/'integrations/assistant-local/gateway.py')
gateway=importlib.util.module_from_spec(spec);spec.loader.exec_module(gateway)

class LocalAssistantTests(unittest.TestCase):
    def test_identity_requires_exact_account_role_and_no_preview(self):
        for user, expected in [({'email':gateway.EMAIL,'role':'admin'},True),({'email':'other@example.invalid','role':'admin'},False),({'email':gateway.EMAIL,'role':'sector'},False),({'email':gateway.EMAIL,'role':'admin','sessionPreview':{'actorId':1}},False)]:
            with patch.object(gateway,'read_json',return_value={'ok':True,'user':user}):
                self.assertEqual(gateway.identity('Bearer fixture-session'),expected)

    def test_no_token_never_calls_central(self):
        with patch.object(gateway,'read_json')as central:
            self.assertFalse(gateway.identity(''));central.assert_not_called()

    def test_token_only_goes_to_fixed_central_auth(self):
        with patch.object(gateway,'read_json',return_value={'ok':True,'user':{'email':gateway.EMAIL,'role':'admin'}})as central:
            gateway.identity('Bearer fixture-session')
        self.assertEqual(central.call_args.args[0],gateway.AUTH)
        self.assertEqual(central.call_args.kwargs['headers']['Authorization'],'Bearer fixture-session')

    def test_gateway_fixed_local_model_and_thread_limit(self):
        self.assertEqual(gateway.MODEL,'http://127.0.0.1:11435')
        self.assertTrue(gateway.SLOT.acquire(blocking=False))
        self.assertFalse(gateway.SLOT.acquire(blocking=False));gateway.SLOT.release()

    def test_supervisor_memory_guard_and_cpu_caps(self):
        source=(ROOT/'integrations/assistant-local/supervisor.py').read_text(encoding='utf-8')
        self.assertIn('available>=1600',source);self.assertIn('free_mb()<700',source)
        self.assertIn("'--threads','2'",source);self.assertIn("'--parallel','1'",source)
        self.assertIn("'--sleep-idle-seconds','90'",source)
        self.assertNotIn('docker restart',source)

    def test_no_external_model_key_required(self):
        source=(ROOT/'integrations/assistant-local/gateway.py').read_text(encoding='utf-8')
        self.assertNotIn('GEMINI_API_KEY',source);self.assertNotIn('GITHUB_MODELS_TOKEN',source)
        self.assertIn("('127.0.0.1', 11436)",source)

if __name__=='__main__':unittest.main()
