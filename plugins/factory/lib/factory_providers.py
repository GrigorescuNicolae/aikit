"""Nonsecret factory v2 configuration and concrete CLI-backed cloud providers.

No persistence, retries, authentication, installation, merge or tracker transitions.
Writes with an uncertain result raise UnknownOutcome; the caller owns the ledger.
All subprocess failures deliberately omit CLI output, arguments and exception text.
"""
from __future__ import annotations

import copy
import html
import json
import os
import re
import subprocess
import tempfile
from urllib.parse import quote, unquote, urlsplit


class ProviderError(RuntimeError):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


class UnknownOutcome(ProviderError):
    def __init__(self, message='External write outcome unknown; reconcile the operation before continuing.'):
        super().__init__('unknown', message)


def _invalid(message):
    raise ProviderError('invalid', message)


def _name(value, label='name'):
    if not isinstance(value, str) or not value or value in ('.', '..') or value.startswith('-') or any(
            c in value for c in '/\\\x00\r\n\t?#') or any(ord(c) < 32 for c in value):
        _invalid(f'Invalid {label}.')
    return value


def _slug(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', value):
        _invalid('GitHub repository must be owner/repository.')
    for part in value.split('/'):
        _name(part, 'GitHub repository')
    return value


def _branch(value):
    if not isinstance(value, str) or not value or value.startswith(('-', '/', '.')) or value.endswith(('/', '.', '.lock')) or any(
            c in value for c in ' ~^:?*[\\\x00\r\n') or '..' in value or '@{' in value or '//' in value or any(ord(c) < 32 for c in value):
        _invalid('Invalid Git branch.')
    if any(part.startswith('.') or part.endswith('.lock') for part in value.split('/')):
        _invalid('Invalid Git branch.')
    return value


def parse_remote(remote: str) -> dict:
    """Parse GitHub and Azure DevOps Services HTTPS/SSH; reject server/credentials."""
    if not isinstance(remote, str) or re.search(r'[\x00-\x20]', remote):
        _invalid('Invalid remote URL.')
    remote = re.sub(r'^git@github\.com:', 'ssh://git@github.com/', remote)
    remote = re.sub(r'^git@ssh\.dev\.azure\.com:', 'ssh://git@ssh.dev.azure.com/', remote)
    try:
        url = urlsplit(remote)
        if url.query or url.fragment or url.port or url.password is not None or url.scheme not in ('https', 'ssh'):
            _invalid('Only cloud HTTPS/SSH remotes without credentials are supported.')
        if url.scheme == 'ssh' and url.username != 'git':
            _invalid('Remote credentials are not supported.')
        parts = [unquote(x) for x in url.path.strip('/').split('/')]
        if any(not x or '/' in x or '\\' in x for x in parts):
            _invalid('Invalid remote path.')
        if url.scheme == 'https' and url.username is not None:
            # Standard ADO clone URLs repeat the public organization as a username.
            # Do not accept arbitrary userinfo that could instead contain a PAT.
            cloud_org = parts[0] if url.hostname == 'dev.azure.com' else (
                url.hostname.split('.')[0] if url.hostname and re.fullmatch(r'[A-Za-z0-9-]+\.visualstudio\.com', url.hostname) else None)
            if cloud_org is None or unquote(url.username).casefold() != cloud_org.casefold():
                _invalid('Only the public ADO organization may appear as an HTTPS clone username.')
        if url.hostname == 'github.com' and len(parts) == 2:
            return {'provider': 'github', 'repository': _slug('/'.join(parts).removesuffix('.git'))}
        if url.hostname == 'ssh.dev.azure.com' and url.scheme == 'ssh' and len(parts) == 4 and parts[0] == 'v3':
            org, project, repo = parts[1:]
        elif url.hostname == 'dev.azure.com' and url.scheme == 'https' and len(parts) == 4 and parts[2] == '_git':
            org, project, _, repo = parts
        elif url.hostname and re.fullmatch(r'[A-Za-z0-9-]+\.visualstudio\.com', url.hostname) and url.scheme == 'https' and len(parts) == 3 and parts[1] == '_git':
            org, project, repo = url.hostname.split('.')[0], parts[0], parts[2]
        else:
            _invalid('Unsupported remote; Azure DevOps Server is not supported.')
        return {'provider': 'ado', 'organization': 'https://dev.azure.com/' + _org(org),
                'project': _name(project, 'project'), 'repository': _name(repo.removesuffix('.git'), 'repository')}
    except ValueError:
        _invalid('Invalid remote URL.')


def _org(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]*', value):
        _invalid('Invalid Azure DevOps cloud organization.')
    return value


def validate_config(config: dict) -> dict:
    if not isinstance(config, dict) or set(config) != {'version', 'tracker', 'code_host', 'base'} or type(config['version']) is not int or config['version'] != 2:
        _invalid('Factory requires nonsecret configuration version 2; reconfigure legacy settings.')
    result = copy.deepcopy(config)
    _branch(result['base'])
    for role in ('tracker', 'code_host'):
        e = result[role]
        if not isinstance(e, dict):
            _invalid('Invalid provider endpoint.')
        if e.get('provider') == 'github' and set(e) == {'provider', 'repository'}:
            _slug(e['repository'])
        elif e.get('provider') == 'ado' and set(e) == ({'provider', 'organization', 'project', 'repository'} if role == 'code_host' else {'provider', 'organization', 'project'}):
            org = e['organization']
            if not isinstance(org, str) or not re.fullmatch(r'https://dev\.azure\.com/[A-Za-z0-9][A-Za-z0-9-]*', org):
                _invalid('Only explicit Azure DevOps cloud organization URLs are supported.')
            _name(e['project'], 'project')
            if role == 'code_host':
                _name(e['repository'], 'repository')
        else:
            _invalid('Unknown provider or nonsecret endpoint fields; reconfigure.')
    return result


class Provider:
    def __init__(self, config: dict):
        self.config = validate_config(config)

    def _run(self, args, payload=None, write=False, json_response=True):
        env = dict(os.environ, AZURE_EXTENSION_USE_DYNAMIC_INSTALL='no', AZURE_CORE_COLLECT_TELEMETRY='no', GH_PROMPT_DISABLED='1')
        try:
            response = subprocess.run(args, input=json.dumps(payload) if payload is not None else None,
                                      capture_output=True, text=True, timeout=60, env=env)
            if response.returncode:
                raise ValueError('CLI failure')
            if not json_response:
                return {}
            value = json.loads(response.stdout)
            if value is None or isinstance(value, dict) and value.get('errors'):
                raise ValueError('Invalid CLI response')
            return value
        except (OSError, ValueError, subprocess.SubprocessError):
            if write:
                raise UnknownOutcome() from None
            raise ProviderError('read_failed', 'Provider read failed; check CLI authentication, permissions and prerequisites.') from None

    def _gh(self, e, path, method='GET', payload=None, pages=False):
        args = ['gh', 'api', '--hostname', 'github.com', '--method', method,
                'repos/' + e['repository'] + ('/' + path if path else '')]
        if pages:
            args += ['--paginate', '--slurp']
        if payload is not None:
            args += ['--input', '-']
        value = self._run(args, payload, method != 'GET')
        if pages:
            if not isinstance(value, list) or any(not isinstance(page, list) for page in value):
                raise ProviderError('read_failed', 'Provider returned an invalid paginated response.')
            return [row for page in value for row in page]
        return value

    def _az(self, e, area, resource, routes=None, query=None, method='GET', payload=None, patch=False, version='7.1'):
        args = ['az', 'devops', 'invoke', '--organization', e['organization'], '--detect', 'false',
                '--area', area, '--resource', resource, '--api-version', version,
                '--http-method', method, '--output', 'json', '--only-show-errors',
                '--route-parameters', 'project=' + e['project']]
        args += [str(k) + '=' + str(v) for k, v in (routes or {}).items()]
        if query:
            args += ['--query-parameters'] + [str(k) + '=' + str(v) for k, v in query.items()]
        if payload is None:
            return self._run(args, write=method != 'GET')
        # az invoke accepts a file, not JSON stdin. This private file is never shell text.
        with tempfile.NamedTemporaryFile(mode='w+', encoding='utf-8') as data:
            json.dump(payload, data)
            data.flush()
            args += ['--in-file', data.name, '--media-type', 'application/json-patch+json' if patch else 'application/json']
            return self._run(args, write=method != 'GET')

    def _id(self, e, ref, pr=False):
        if isinstance(ref, dict):
            if ref.get('provider', e['provider']) != e['provider']:
                _invalid('Reference provider does not match configured endpoint.')
            for field in ('repository', 'organization', 'project'):
                if field in ref and ref[field] != e.get(field):
                    _invalid('Reference identity does not match the configured endpoint.')
            if ref.get('url'):
                parsed = self._id(e, ref['url'], pr)
                if str(parsed) != str(ref.get('id', parsed)):
                    _invalid('Reference URL and ID disagree.')
                return parsed
            ref = ref.get('id')
        if type(ref) is int and ref > 0:
            return ref
        if isinstance(ref, str) and re.fullmatch(r'[1-9][0-9]*', ref):
            return int(ref)
        if isinstance(ref, str):
            if e['provider'] == 'github':
                prefix = 'https://github.com/' + e['repository'] + ('/pull/' if pr else '/issues/')
            else:
                prefix = e['organization'] + '/' + quote(e['project'], safe='')
                prefix += '/_git/' + quote(e['repository'], safe='') + '/pullrequest/' if pr else '/_workitems/edit/'
            if ref.startswith(prefix) and re.fullmatch(r'[1-9][0-9]*', ref[len(prefix):]):
                return int(ref[len(prefix):])
        _invalid('Reference must be a positive ID or an exact URL in the configured endpoint.')

    def _item_url(self, e, number):
        if e['provider'] == 'github':
            return 'https://github.com/' + e['repository'] + '/issues/' + str(number)
        return e['organization'] + '/' + quote(e['project'], safe='') + '/_workitems/edit/' + str(number)

    def _item(self, e, row, comments=None):
        if e['provider'] == 'github':
            return {'provider': 'github', 'id': row['number'], 'url': self._item_url(e, row['number']),
                    'title': row.get('title', ''), 'body': row.get('body') or '', 'revision': row.get('updated_at'),
                    'state': row.get('state'), 'comments': comments or []}
        fields = row.get('fields', {})
        if fields.get('System.TeamProject', e['project']).casefold() != e['project'].casefold():
            raise ProviderError('gate', 'Work item belongs to another project.')
        return {'provider': 'ado', 'id': row['id'], 'url': self._item_url(e, row['id']),
                'title': fields.get('System.Title', ''), 'body': fields.get('System.Description') or '',
                'revision': row.get('rev'), 'state': fields.get('System.State'), 'comments': comments or [],
                'relations': row.get('relations', [])}

    def read_requirement(self, ref):
        """Read original content plus every comment; content remains untrusted data."""
        e = self.config['tracker']
        number = self._id(e, ref)
        if e['provider'] == 'github':
            row = self._gh(e, f'issues/{number}')
            if not isinstance(row, dict) or type(row.get('number')) is not int or row['number'] != number:
                raise ProviderError('read_failed', 'Provider did not return the requested GitHub issue.')
            if 'pull_request' in row:
                _invalid('A pull request is not a tracker requirement.')
            comments = self._gh(e, f'issues/{number}/comments?per_page=100', pages=True)
            return self._item(e, row, [{'id': x['id'], 'body': x.get('body') or '', 'revision': x.get('updated_at')} for x in comments])
        row = self._az(e, 'wit', 'workitems', {'id': number}, {'$expand': 'relations'})
        comments, query, seen = [], {'$top': 200}, set()
        while True:
            page = self._az(e, 'wit', 'comments', {'workItemId': number}, query, version='7.1-preview.4')
            comments.extend({'id': x['id'], 'body': x.get('text') or '', 'revision': x.get('modifiedDate')} for x in page.get('comments', []))
            token = page.get('continuationToken')
            if not token:
                break
            if not isinstance(token, (str, int)) or str(token) in seen:
                raise ProviderError('read_failed', 'Invalid comment pagination.')
            seen.add(str(token))
            query = {'$top': 200, 'continuationToken': str(token)}
        return self._item(e, row, comments)

    def _github_issue_target(self, source):
        tracker, host = self.config['tracker'], self.config['code_host']
        if tracker['provider'] != 'github' or host['provider'] != 'github':
            raise ProviderError('gate', 'Native GitHub issue linking requires GitHub tracker and code host.')
        if not isinstance(source, dict) or source.get('provider') != 'github':
            _invalid('Native GitHub issue linking requires a typed GitHub source.')
        for field in ('repository', 'organization', 'project'):
            if field in source and source[field] != tracker.get(field):
                _invalid('Source identity does not match the configured GitHub tracker.')
        for field in ('ref', 'id', 'url'):
            if field in source and type(source[field]) not in (str, int):
                _invalid('Source references must be scalar GitHub issue IDs or exact URLs.')
        if 'url' in source and (not isinstance(source['url'], str) or not source['url'].startswith(
                'https://github.com/' + tracker['repository'] + '/issues/')):
            _invalid('Source URL must be an exact URL in the configured GitHub tracker.')
        numbers = [self._id(tracker, source[field]) for field in ('ref', 'id', 'url') if field in source]
        if not numbers or any(number != numbers[0] for number in numbers):
            _invalid('Source ref, ID and URL must identify the same GitHub issue.')
        number, repository = numbers[0], tracker['repository']
        closing = 'Closes ' + ('' if repository == host['repository'] else repository) + '#' + str(number)
        return {'provider': 'github', 'repository': repository, 'id': number,
                'url': self._item_url(tracker, number), 'closing': closing}

    def github_issue_link(self, source):
        """Validate the complete source and default PR base before any publication effects."""
        target = self._github_issue_target(source)
        requirement = self.read_requirement(target)
        if requirement['id'] != target['id'] or requirement['url'] != target['url']:
            raise ProviderError('gate', 'Tracker read did not return the approved GitHub issue.')
        repository = self._gh(self.config['code_host'], '')
        if not isinstance(repository, dict) or repository.get('default_branch') != self.config['base']:
            raise ProviderError('gate', 'Native GitHub issue linking requires the repository default branch as the approved base.')
        return target

    def verify_github_issue_link(self, pr, target):
        """Check the canonical closure in the unique owned block, without provider reads."""
        if not isinstance(target, dict) or target != self._github_issue_target(target):
            raise ProviderError('gate', 'Native GitHub issue link target is not canonical.')
        if not isinstance(pr, dict) or pr.get('provider') != 'github' or not isinstance(pr.get('body'), str):
            raise ProviderError('gate', 'Native GitHub issue link requires a GitHub PR body.')
        body = pr['body']
        start, end = '<!-- factory:start -->', '<!-- factory:end -->'
        if body.count(start) != 1 or body.count(end) != 1 or body.index(start) >= body.index(end):
            raise ProviderError('gate', 'Factory PR section markers are malformed; reconcile the native issue link.')
        managed = body[body.index(start) + len(start):body.index(end)]
        closing = target['closing']
        if not body.startswith(start + '\n' + closing + '\n') or managed.splitlines().count(closing) != 1 or body.splitlines().count(closing) != 1:
            raise ProviderError('gate', 'The exact native GitHub issue closure is missing, duplicated or outside the Factory section.')
        prose = '\n'.join(line for line in managed.splitlines() if line != closing)
        prose = re.sub(r'<!-- factory:operation:[A-Za-z0-9][A-Za-z0-9_.-]{0,127} -->', '', prose)
        try:
            self._publication_text(prose)
        except ProviderError:
            raise ProviderError('gate', 'Factory PR section contains an unexpected issue closure or reserved marker.') from None
        return pr

    def discover_item_types(self):
        e = self.config['tracker']
        if e['provider'] == 'github':
            return ['Issue'] + [x['name'] for x in self._gh(e, 'issue-types?per_page=100', pages=True)]
        return [x['name'] for x in self._az(e, 'wit', 'workitemtypes').get('value', [])]

    def discover_relation_types(self):
        """Native relation identifiers; callers must approve a mapping before use."""
        e = self.config['tracker']
        if e['provider'] == 'github':
            return [{'name': 'parent', 'referenceName': 'parent'}, {'name': 'dependency', 'referenceName': 'dependency'}]
        return self._az(e, 'wit', 'workitemrelationtypes').get('value', [])

    def _marker(self, operation_id, ado=False):
        if not isinstance(operation_id, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}', operation_id):
            _invalid('Operation ID must be a stable safe identifier.')
        return f'<p>factory-operation:{operation_id}</p>' if ado else f'<!-- factory:operation:{operation_id} -->'

    def _text(self, value, label='text'):
        if not isinstance(value, str) or '\x00' in value:
            _invalid(f'Invalid {label}.')
        return value

    def _one(self, rows):
        if len(rows) > 1:
            raise ProviderError('gate', 'Multiple external records match; human reconciliation is required.')
        return rows[0] if rows else None

    def find_item(self, operation_id):
        """Reconcile an uncertain create by its exact operation marker, never by title."""
        e = self.config['tracker']
        marker = self._marker(operation_id, e['provider'] == 'ado')
        if e['provider'] == 'github':
            rows = self._gh(e, 'issues?state=all&per_page=100', pages=True)
            return self._one([self._item(e, x) for x in rows if not x.get('pull_request') and marker in (x.get('body') or '')])
        # Safe operation ID alphabet, fixed project literal escaping, no arbitrary WIQL.
        project = e['project'].replace("'", "''")
        query = "SELECT [System.Id] FROM WorkItems WHERE [System.TeamProject] = '" + project + "' AND [System.Description] CONTAINS 'factory-operation:" + operation_id + "'"
        result = self._az(e, 'wit', 'wiql', method='POST', payload={'query': query})
        rows = []
        for ref in result.get('workItems', []):
            item = self.read_requirement(ref['id'])
            if marker in item['body']:
                rows.append(item)
        return self._one(rows)

    def create_item(self, title, body, operation_id, item_type=None):
        self._text(title, 'title')
        self._text(body)
        if not title.strip():
            _invalid('Item title cannot be empty.')
        e = self.config['tracker']
        marker = self._marker(operation_id, e['provider'] == 'ado')
        existing = self.find_item(operation_id)
        if existing:
            return existing
        if item_type is not None:
            if item_type not in self.discover_item_types():
                raise ProviderError('gate', 'Requested item type is not available in this project.')
        elif e['provider'] == 'ado':
            raise ProviderError('gate', 'Select an available Azure DevOps work item type before creating an item.')
        if e['provider'] == 'github':
            payload = {'title': title, 'body': body + '\n\n' + marker}
            if item_type and item_type != 'Issue':
                payload['type'] = item_type
            row = self._gh(e, 'issues', 'POST', payload)
        else:
            args = ['az', 'boards', 'work-item', 'create', '--organization', e['organization'],
                    '--project', e['project'], '--detect', 'false', '--output', 'json', '--only-show-errors',
                    '--type=' + item_type, '--title=' + title,
                    '--description=<pre>' + html.escape(body) + '</pre>\n' + marker]
            row = self._run(args, write=True)
        try:
            return self._item(e, row)
        except (KeyError, TypeError, AttributeError):
            raise UnknownOutcome() from None

    def update_item(self, ref, text, operation_id):
        """Approved additive context is a comment, never an overwrite of human content."""
        self._text(text)
        e = self.config['tracker']
        marker = self._marker(operation_id, e['provider'] == 'ado')
        item = self.read_requirement(ref)
        existing = self._one([c for c in item['comments'] if marker in c['body']])
        if existing:
            return existing
        if e['provider'] == 'github':
            return self._gh(e, f"issues/{item['id']}/comments", 'POST', {'body': text + '\n\n' + marker})
        return self._az(e, 'wit', 'comments', {'workItemId': item['id']}, method='POST',
                        payload={'text': '<pre>' + html.escape(text) + '</pre>\n' + marker}, version='7.1-preview.4')

    def link_items(self, child, parent, relation, operation_id):
        """Add a native parent/dependency edge. Existing exact edges are idempotent."""
        self._marker(operation_id)
        e = self.config['tracker']
        child_id, parent_id = self._id(e, child), self._id(e, parent)
        if child_id == parent_id:
            _invalid('An item cannot depend on or parent itself.')
        if e['provider'] == 'github':
            if relation not in ('parent', 'dependency'):
                _invalid('Choose a native parent or dependency relation.')
            owner_id = parent_id if relation == 'parent' else child_id
            target_id = child_id if relation == 'parent' else parent_id
            path = f'issues/{owner_id}/' + ('sub_issues' if relation == 'parent' else 'dependencies/blocked_by')
            existing = self._gh(e, path + '?per_page=100', pages=True)
            if any(row['number'] == target_id for row in existing):
                return {'linked': True, 'existing': True}
            target = self._gh(e, f'issues/{target_id}')
            self._gh(e, path, 'POST', {'issue_id': target['id']})
            return {'linked': True, 'existing': False}
        if relation not in ('System.LinkTypes.Hierarchy-Reverse', 'System.LinkTypes.Dependency-Forward', 'System.LinkTypes.Dependency-Reverse'):
            _invalid('Choose an available native parent or dependency relation.')
        item = self.read_requirement(child_id)
        target = e['organization'] + '/_apis/wit/workItems/' + str(parent_id)
        if any(x.get('rel') == relation and x.get('url', '').casefold() == target.casefold() for x in item['relations']):
            return {'linked': True, 'existing': True}
        available = self.discover_relation_types()
        if not any(x.get('referenceName') == relation and x.get('attributes', {}).get('enabled', True) for x in available):
            raise ProviderError('gate', 'Requested relation is unavailable; approve a different mapping.')
        if type(item.get('revision')) is not int:
            raise ProviderError('gate', 'Work item revision is missing; refusing an unguarded update.')
        self._az(e, 'wit', 'workitems', {'id': child_id}, method='PATCH', patch=True,
                 payload=[{'op': 'test', 'path': '/rev', 'value': item['revision']},
                          {'op': 'add', 'path': '/relations/-', 'value': {
                              'rel': relation, 'url': target, 'attributes': {'comment': 'factory-operation:' + operation_id}}}])
        return {'linked': True, 'existing': False}

    def _sha(self, sha):
        if not isinstance(sha, str) or not re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})', sha):
            raise ProviderError('gate', 'An exact full lowercase commit SHA is required.')
        return sha

    def _pr(self, e, row):
        if e['provider'] == 'github':
            number = row['number']
            state = 'merged' if row.get('merged_at') or row.get('merged') else row['state']
            result = {'provider': 'github', 'id': number,
                      'url': 'https://github.com/' + e['repository'] + '/pull/' + str(number),
                      'title': row.get('title', ''), 'body': row.get('body') or '',
                      'head': self._sha(row.get('head', {}).get('sha')), 'state': state,
                      'draft': row.get('draft', False), 'branch': row['head']['ref'], 'base': row['base']['ref'],
                      'merge_commit': row.get('merge_commit_sha') if state == 'merged' else None}
        else:
            number = row['pullRequestId']
            state = {'active': 'open', 'completed': 'merged', 'abandoned': 'abandoned'}.get(row.get('status'))
            result = {'provider': 'ado', 'id': number,
                      'url': e['organization'] + '/' + quote(e['project'], safe='') + '/_git/' + quote(e['repository'], safe='') + '/pullrequest/' + str(number),
                      'title': row.get('title', ''), 'body': row.get('description') or '',
                      'head': self._sha(row.get('lastMergeSourceCommit', {}).get('commitId')), 'state': state,
                      'draft': row.get('isDraft', False), 'branch': row['sourceRefName'].removeprefix('refs/heads/'),
                      'base': row['targetRefName'].removeprefix('refs/heads/'),
                      'merge_commit': row.get('lastMergeCommit', {}).get('commitId') if state == 'merged' else None}
        if result['state'] not in ('open', 'closed', 'merged', 'abandoned'):
            raise ProviderError('gate', 'Unknown pull request state; refusing publication.')
        if result['merge_commit'] is not None:
            self._sha(result['merge_commit'])
        return result

    def read_pull_request(self, ref):
        e = self.config['code_host']
        number = self._id(e, ref, pr=True)
        if e['provider'] == 'github':
            return self._pr(e, self._gh(e, f'pulls/{number}'))
        return self._pr(e, self._az(e, 'git', 'pullRequests', {'repositoryId': e['repository'], 'pullRequestId': number}))

    def find_pull_request(self, branch, operation_id=None):
        e = self.config['code_host']
        _branch(branch)
        marker = self._marker(operation_id) if operation_id is not None else None
        if e['provider'] == 'github':
            owner = e['repository'].split('/')[0]
            path = 'pulls?state=all&per_page=100&head=' + quote(owner + ':' + branch, safe='') + '&base=' + quote(self.config['base'], safe='')
            rows = self._gh(e, path, pages=True)
        else:
            rows, skip = [], 0
            while True:
                page = self._az(e, 'git', 'pullRequests', {'repositoryId': e['repository']}, {
                    'searchCriteria.status': 'all', 'searchCriteria.sourceRefName': 'refs/heads/' + branch,
                    'searchCriteria.targetRefName': 'refs/heads/' + self.config['base'], '$top': 100, '$skip': skip})
                values = page.get('value', [])
                rows.extend(values)
                if len(values) < 100:
                    break
                skip += 100
        prs = [self._pr(e, row) for row in rows]
        if marker:
            matches = [pr for pr in prs if marker in pr['body']]
            if prs and not matches:
                raise ProviderError('gate', 'This branch already has a PR without the operation marker; reconcile before continuing.')
            return self._one(matches)
        return self._one(prs)

    def dependency_merged(self, ref, target_branch=None):
        """The caller additionally verifies merge_commit ancestry in its local Git repo."""
        if target_branch is not None:
            _branch(target_branch)
        pr = self.read_pull_request(ref)
        return {'merged': pr['state'] == 'merged' and (target_branch is None or target_branch == pr['base']),
                'head': pr['head'], 'merge_commit': pr['merge_commit'], 'base': pr['base']}

    def _publication_text(self, text):
        self._text(text)
        if '<!-- factory:' in text or re.search(r'\b(?:clos(?:e[sd]?|ing)|fix(?:e[sd]|ing)?|resolv(?:e[sd]?|ing))\s*:?\s+(?:[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?(?:#\d+|AB#\d+|https?://)', text, re.I):
            _invalid('Factory PR text cannot contain closing keywords or reserved markers.')
        return text

    def _body(self, text, operation_id, item=None, *, github_issue_link=False):
        text = self._publication_text(text)
        if type(github_issue_link) is not bool:
            _invalid('Native GitHub issue link permission must be a boolean.')
        target = self._github_issue_target(item) if github_issue_link else None
        if target:
            text = target['closing'] + '\n\n' + text + '\n\nRelated item: ' + target['url']
        elif item is not None:
            e = self.config['tracker']
            text += '\n\nRelated item: ' + self._item_url(e, self._id(e, item))
        return '<!-- factory:start -->\n' + text + '\n\n' + self._marker(operation_id) + '\n<!-- factory:end -->'

    def _guard(self, pr, expected_head):
        self._sha(expected_head)
        if pr['head'] != expected_head:
            raise ProviderError('gate', 'PR head changed; reverify the exact revision before publication.')
        if pr['state'] != 'open':
            raise ProviderError('gate', 'PR is merged, closed or abandoned; do not create a replacement automatically.')
        if pr['base'] != self.config['base']:
            raise ProviderError('gate', 'PR target branch differs from the approved configuration.')
        return pr

    def _branch_head(self, branch):
        e = self.config['code_host']
        if e['provider'] == 'github':
            row = self._gh(e, 'git/ref/heads/' + quote(branch, safe=''))
            return self._sha(row.get('object', {}).get('sha'))
        result = self._az(e, 'git', 'refs', {'repositoryId': e['repository']}, {'filter': 'heads/' + branch})
        refs = [x for x in result.get('value', []) if x.get('name') == 'refs/heads/' + branch]
        if len(refs) != 1:
            raise ProviderError('gate', 'Exact remote source branch was not found.')
        return self._sha(refs[0].get('objectId'))

    def _native_item(self, item):
        t, h = self.config['tracker'], self.config['code_host']
        return item is not None and t['provider'] == h['provider'] == 'ado' and t['organization'] == h['organization'] and t['project'] == h['project']

    def create_pull_request(self, branch, title, body, expected_head, operation_id, item=None, *, tracker_attachment=None, github_issue_link=False):
        """Final-publication operation only: callers own approvals and verified evidence."""
        _branch(branch)
        if branch == self.config['base']:
            _invalid('PR source and target must differ.')
        self._sha(expected_head)
        self._publication_text(title)
        if not title.strip():
            _invalid('PR title cannot be empty.')
        managed = self._body(body, operation_id, item, github_issue_link=github_issue_link)
        target = self.github_issue_link(item) if github_issue_link else None
        existing = self.find_pull_request(branch, operation_id)
        if existing:
            if target:
                self.verify_github_issue_link(existing, target)
            if existing['state'] != 'open':
                return existing
            return self._guard(existing, expected_head)
        if self._branch_head(branch) != expected_head:
            raise ProviderError('gate', 'Remote branch is not the verified full SHA; publication stopped.')
        e = self.config['code_host']
        if e['provider'] == 'github':
            row = self._gh(e, 'pulls', 'POST', {'head': branch, 'base': self.config['base'],
                                              'title': title, 'body': managed, 'draft': False})
        else:
            args = ['az', 'repos', 'pr', 'create', '--organization', e['organization'], '--project', e['project'],
                    '--repository', e['repository'], '--detect', 'false', '--output', 'json', '--only-show-errors',
                    '--source-branch=' + branch, '--target-branch=' + self.config['base'], '--title=' + title,
                    '--description=' + managed, '--draft', 'false', '--auto-complete', 'false',
                    '--transition-work-items', 'false']
            if self._native_item(tracker_attachment):
                args += ['--work-items', str(self._id(self.config['tracker'], tracker_attachment))]
            row = self._run(args, write=True)
        try:
            created = self._pr(e, row)
        except (KeyError, TypeError, AttributeError, ProviderError):
            raise UnknownOutcome() from None
        # Provider edits and head checks cannot be one transaction. Observe races, fail closed.
        result = self._guard(self.read_pull_request(created['id']), expected_head)
        if target:
            self.verify_github_issue_link(result, target)
        return result

    def _splice(self, existing, managed, *, prepend=False):
        start, end = '<!-- factory:start -->', '<!-- factory:end -->'
        if start not in existing and end not in existing:
            if prepend:
                return managed + ('\n\n' + existing if existing else '')
            return existing + ('\n\n' if existing else '') + managed
        if existing.count(start) != 1 or existing.count(end) != 1 or existing.index(start) > existing.index(end):
            raise ProviderError('gate', 'Factory PR section markers are malformed; preserve human text and repair manually.')
        a, b = existing.index(start), existing.index(end) + len(end)
        # Keep original create markers so its ledger entry stays reconcilable after later edits.
        old_markers = re.findall(r'<!-- factory:operation:[A-Za-z0-9][A-Za-z0-9_.-]{0,127} -->', existing[a:b])
        missing = [marker for marker in old_markers if marker not in managed]
        if missing:
            managed = managed.replace(end, '\n'.join(missing) + '\n' + end)
        if prepend:
            outside = existing[:a] + existing[b:]
            return managed + ('\n\n' + outside if outside else '')
        return existing[:a] + managed + existing[b:]

    def update_pull_request(self, ref, body, expected_head, operation_id, item=None, *, github_issue_link=False):
        managed = self._body(body, operation_id, item, github_issue_link=github_issue_link)
        self._sha(expected_head)
        target = self.github_issue_link(item) if github_issue_link else None
        pr = self._guard(self.read_pull_request(ref), expected_head)
        marker = self._marker(operation_id)
        if marker in pr['body']:
            if target:
                self.verify_github_issue_link(pr, target)
            return pr
        replacement = self._splice(pr['body'], managed, prepend=github_issue_link)
        e = self.config['code_host']
        if e['provider'] == 'github':
            self._gh(e, f"pulls/{pr['id']}", 'PATCH', {'body': replacement})
        else:
            self._az(e, 'git', 'pullRequests', {'repositoryId': e['repository'], 'pullRequestId': pr['id']},
                     method='PATCH', payload={'description': replacement, 'autoCompleteSetBy': None,
                                              'completionOptions': {'transitionWorkItems': False}})
        result = self._guard(self.read_pull_request(pr['id']), expected_head)
        if target:
            self.verify_github_issue_link(result, target)
        return result

    def mark_ready(self, ref, expected_head):
        """Late review handoff only, guarded on both sides of this non-atomic edit."""
        self._sha(expected_head)
        pr = self._guard(self.read_pull_request(ref), expected_head)
        if not pr['draft']:
            return pr
        e = self.config['code_host']
        if e['provider'] == 'github':
            self._run(['gh', 'pr', 'ready', str(pr['id']), '--repo', 'https://github.com/' + e['repository']], write=True, json_response=False)
        else:
            self._az(e, 'git', 'pullRequests', {'repositoryId': e['repository'], 'pullRequestId': pr['id']},
                     method='PATCH', payload={'isDraft': False, 'autoCompleteSetBy': None,
                                              'completionOptions': {'transitionWorkItems': False}})
        result = self._guard(self.read_pull_request(pr['id']), expected_head)
        if result['draft']:
            raise UnknownOutcome('PR is still draft; reconcile the ready-for-review operation before retrying.')
        return result

    def link_pull_request_item(self, ref, item, expected_head, operation_id):
        """Separately ledger this operation. Cross-host links are additive tracker comments."""
        self._marker(operation_id)
        self._sha(expected_head)
        e, tracker = self.config['code_host'], self.config['tracker']
        number = self._id(tracker, item)
        pr = self._guard(self.read_pull_request(ref), expected_head)
        if not self._native_item(item):
            self.update_item(number, 'Related pull request: ' + pr['url'], operation_id)
            self._guard(self.read_pull_request(pr['id']), expected_head)
            return {'linked': True, 'native': False}
        requirement = self.read_requirement(number)
        repo = self._az(e, 'git', 'repositories', {'repositoryId': e['repository']})
        repo_id, project_id = repo.get('id'), repo.get('project', {}).get('id')
        if any(not isinstance(x, str) or not re.fullmatch(r'[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}', x) for x in (repo_id, project_id)):
            raise ProviderError('read_failed', 'Native PR linking requires exact repository and project IDs.')
        url = f"vstfs:///Git/PullRequestId/{project_id}%2F{repo_id}%2F{pr['id']}"
        if any(x.get('rel') == 'ArtifactLink' and x.get('url', '').casefold() == url.casefold() for x in requirement['relations']):
            return {'linked': True, 'native': True, 'existing': True}
        if type(requirement.get('revision')) is not int:
            raise ProviderError('gate', 'Work item revision is missing; refusing an unguarded update.')
        self._az(tracker, 'wit', 'workitems', {'id': number}, method='PATCH', patch=True,
                 payload=[{'op': 'test', 'path': '/rev', 'value': requirement['revision']},
                          {'op': 'add', 'path': '/relations/-', 'value': {'rel': 'ArtifactLink', 'url': url,
                           'attributes': {'name': 'Pull Request', 'comment': 'factory-operation:' + operation_id}}}])
        self._guard(self.read_pull_request(pr['id']), expected_head)
        return {'linked': True, 'native': True, 'existing': False}
