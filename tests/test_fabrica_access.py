"""Escopo individual e endpoints reais por AST; banco simulado, sem app/.env."""
import copy
from types import SimpleNamespace
import unittest
import test_operation_permissions as existing

factory=existing.factory

class Engine(existing.FakeEngine):
    def __init__(self):
        super().__init__();self.scopes={(41,'zootecnico'):'proprio',(42,'zootecnico'):'todos'};self.fail_scope=False
        self.users[42]=dict(self.users[41],usuario_id=42,nome='Outra pessoa',email='outra@example.invalid')
    def __enter__(self):
        self.scope_before=copy.deepcopy(self.scopes);return super().__enter__()
    def __exit__(self,t,v,tb):
        if t:self.scopes=self.scope_before
        return super().__exit__(t,v,tb)
    def execute(self,sql,p=None):
        query=' '.join(str(sql).split());p=p or {}
        if query.startswith(('INSERT INTO public.usuario_escopos_acesso','DELETE FROM public.usuario_escopos_acesso')):
            self.calls.append((query,p))
            if self.fail_scope:raise RuntimeError('Falha simulada no escopo')
            key=(p['uid'],p['resource'])
            if query.startswith('DELETE'):self.scopes.pop(key,None)
            else:self.scopes[key]='none'
            return existing.Result()
        result=super().execute(sql,p)
        if query.startswith('SELECT') and 'u.id AS usuario_id' in query and isinstance(result.value,dict):
            result.value['factory_cost_blocked']=self.scopes.get((p['usuario_id'],factory.RESOURCE))=='none'
        return result

class FactoryAccessTests(unittest.TestCase):
    def test_default_keeps_every_screen_for_other_users(self):
        policy=factory.effective({'role':'sector'})
        self.assertTrue(policy['costProductionAllowed']);self.assertEqual(len(policy['pageIds']),4)

    def test_only_explicit_exception_removes_cost_screen(self):
        policy=factory.effective({'role':'sector','factory_cost_blocked':True})
        self.assertFalse(policy['costProductionAllowed'])
        self.assertEqual(policy['pageIds'],['consumo-racao','producao-formula','diario-fabrica'])

    def test_admin_and_director_keep_general_access(self):
        for role in ('admin','director'):
            self.assertTrue(factory.effective({'role':role,'factory_cost_blocked':True})['costProductionAllowed'])

    def test_policy_uses_only_database_flag_not_email(self):
        for email in ('jgobi@granjabrasilia.com.br','other@example.invalid'):
            self.assertTrue(factory.effective({'role':'sector','email':email})['costProductionAllowed'])
            self.assertFalse(factory.effective({'role':'sector','email':email,'factory_cost_blocked':True})['costProductionAllowed'])

class FactoryEndpointTests(unittest.TestCase):
    def setUp(self):
        self.fixture=existing.OperationTests();self.fixture.setUp()
        self.engine=Engine();self.ns=self.fixture.ns;self.ns['engine']=self.engine
        self.ns['carregar_portal_data_neon']=lambda:{'users':list(self.engine.users.values())}
        self.body=self.fixture.body
    def test_normal_edit_does_not_change_exception_commercial_or_other_user(self):
        other=copy.deepcopy(self.engine.users[42]);permissions=copy.deepcopy(self.engine.permissions)
        self.engine.scopes[41,factory.RESOURCE]='none'
        before=copy.deepcopy(self.engine.scopes)
        self.assertTrue(self.ns['api_admin_usuario_patch'](41)['ok'])
        self.assertEqual(self.engine.scopes,before)
        self.assertEqual(self.engine.users[42],other);self.assertEqual(self.engine.permissions,permissions)
    def test_older_payload_preserves_exception(self):
        self.engine.scopes[41,factory.RESOURCE]='none'
        self.assertTrue(self.ns['api_admin_usuario_patch'](41)['ok'])
        self.assertEqual(self.engine.scopes[41,factory.RESOURCE],'none')
    def test_user_form_cannot_override_database_exception(self):
        self.engine.scopes[41,factory.RESOURCE]='none'
        self.body['factoryAccess']={'costProductionAllowed':True}
        self.assertTrue(self.ns['api_admin_usuario_patch'](41)['ok'])
        self.assertEqual(self.engine.scopes[41,factory.RESOURCE],'none')
    def test_fresh_session_read_reflects_database_without_cache(self):
        self.ns['_auth_serializer']=lambda:SimpleNamespace(loads=lambda *args,**kwargs:{'uid':41})
        self.ns['AUTH_TOKEN_MAX_AGE']=3600
        self.assertTrue(self.ns['_usuario_publico'](self.ns['_usuario_por_token']('fixture-only'))['factoryAccess']['costProductionAllowed'])
        self.engine.scopes[41,factory.RESOURCE]='none'
        self.assertFalse(self.ns['_usuario_publico'](self.ns['_usuario_por_token']('fixture-only'))['factoryAccess']['costProductionAllowed'])
    def test_non_admin_cannot_change_other_account_restriction(self):
        self.fixture.actor={'usuario_id':42,'role':'sector','ativo':True}
        self.assertEqual(self.ns['api_admin_usuario_patch'](41)[1],403)

if __name__=='__main__':unittest.main()
