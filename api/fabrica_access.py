"""Exceção opt-in por usuário; não concede acesso ao relatório ou ao setor."""
RESOURCE = 'fabrica_racao_custo_producao'
PAGES = ('consumo-racao', 'custo-producao', 'producao-formula', 'diario-fabrica')

def general(user):
    return (str(user.get('role') or '').strip().lower() in {'admin', 'director'}
            or str(user.get('perfil') or '').strip().lower() in {'admin', 'diretor', 'director', 'gestor'})

def effective(user):
    blocked = not general(user) and user.get('factory_cost_blocked') is True
    return {'policyVersion': 1, 'costProductionAllowed': not blocked,
            'pageIds': [page for page in PAGES if page != 'custo-producao' or not blocked]}

