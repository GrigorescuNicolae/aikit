import importlib.machinery,importlib.util,unittest
from unittest.mock import patch
from pathlib import Path
p=str(Path(__file__).resolve().parent.parent / 'plugins/factory/bin/factory-board')
loader=importlib.machinery.SourceFileLoader('board',p);spec=importlib.util.spec_from_loader(loader.name,loader);m=importlib.util.module_from_spec(spec);loader.exec_module(m)
class Test(unittest.TestCase):
 def test_empty_project_connection_recovers_repo_memberships(self):
  issue={'__typename':'Issue','number':4,'title':'Fleet','url':'https://github.com/o/r/issues/4','state':'OPEN','labels':{'nodes':[]},'closedByPullRequestsReferences':{'nodes':[]},'projectItems':{'pageInfo':{'hasNextPage':False},'nodes':[{'id':'item4','isArchived':False,'project':{'number':3,'owner':{'login':'o'}},'fieldValueByName':{'name':'Ready'}}]}}
  def graphql(query,**kw):
   if 'repositoryOwner' in query:return {'repositoryOwner':{'projectV2':{'items':{'nodes':[],'totalCount':0,'pageInfo':{'hasNextPage':False}}}}}
   return {'repository':{'issues':{'nodes':[issue],'pageInfo':{'hasNextPage':False}}}}
  with patch.object(m,'graphql',side_effect=graphql),patch.object(m,'cache_file',return_value=Path('/tmp/unused')):
   b=m.Board({'project':{'owner':'o','number':3},'repo':{'remote':'https://github.com/o/r'}})
   rows=b.items();self.assertEqual([(r['number'],r['status']) for r in rows],[(4,'Ready')])
unittest.main()
