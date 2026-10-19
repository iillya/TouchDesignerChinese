"""Reject false painted coverage, wrong translations and invalid width claims."""
from copy import deepcopy
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from audit_parameter_display import audit
from audit_dictionary import BUILTIN_LABEL_PREFIX, FACTORY_TEXT_PREFIX, MENU_PREFIX

checks = 0


def check(value):
    global checks
    checks += 1
    if not value:
        raise AssertionError(f'Display audit check {checks}')


def phase(name, rows, metrics=None):
    value = {'page': name, 'chinese': rows, 'menuChoices': [], 'unvisitedMenus': [],
             'unpaintedMetadata': [], 'roles': {'Label': ['label']}}
    if metrics is not None:
        value['displayMetrics'] = metrics
    return value


def row(display, scope='parameter-label-paint'):
    return {'original': 'Label', 'display': display, 'scope': scope, 'count': 1}


def report(pages, translations=None):
    return audit([{'components': [{'type': 'owned', 'pages': pages}], 'errors': []}],
                 {'Label': '标签'} if translations is None else translations)


summary, groups = report([phase('A', [row('错误')])])
check(summary['contextStatuses'] == {'translation-mismatch': 1})
check(not groups['translated'])
summary, groups = report([phase('A', [row('标签', 'ui-getter')])])
check(summary['contextStatuses'] == {'getter-only': 1} and not groups['translated'])
summary, groups = report([phase('A', [row('未经审阅')])], {})
check(summary['contextStatuses'] == {'unreviewed-display': 1} and not groups['translated'])
summary, groups = report([phase('A', [row('标签')]), phase('B', [row('Label')])])
check(summary['contextStatuses'] == {'interface-gaps': 1, 'translated': 1})
check({r['context'] for r in groups['context-records']} == {'owned:A', 'owned:B'})
summary, groups = report([phase('A', [dict(row('标签'), count=0)])])
check(summary['observedContexts'] == 0)
scoped = phase('A', [row('字段', 'factory-ui-getter'), row('字段')])
summary, groups = report([scoped], {'Label': '全局', FACTORY_TEXT_PREFIX + 'Label': '字段'})
check(summary['contextStatuses'] == {'translated': 1})
scoped['parameterLabels'] = [{'name': 'Name', 'label': 'Label'}]
scoped['chinese'] = [row('名称', 'builtin-label-getter'), row('名称')]
summary, groups = report([scoped], {'Label': '全局', BUILTIN_LABEL_PREFIX + 'Name|Label': '名称'})
check(summary['contextStatuses'] == {'translated': 1})
metric = {'owner': 1, 'kind': 'parameter-label', 'original': 'Label', 'display': '标签',
          'required': 25, 'allocated': 20, 'start': 0, 'chinese': True, 'output': False}
original_metric = deepcopy(metric)
summary, groups = report([phase('A', [row('标签')], [metric, dict(metric, original=''), dict(metric, output=True)])])
check(summary['measuredControlObservations'] == summary['widthAndOverlapGaps'] == 1)
check(groups['width-gaps'][0]['reason'] == 'glyphs-exceed-control')
left = dict(metric, kind='tab', required=20, allocated=20, start=0)
right = dict(left, original='Other', start=15)
summary, groups = report([phase('A', [row('标签')], [left, right])])
check(summary['widthAndOverlapGaps'] == 1 and groups['width-gaps'][0]['reason'] == 'tabs-overlap')
summary, groups = report([phase('A', [row('Label', 'choice-paint-custom'), row('标签')])])
check(summary['contextStatuses'] == {'protected-user-content': 1, 'translated': 1})
summary, groups = report([phase('A', [row('标签', 'choice-paint-custom')])])
check(summary['contextStatuses'] == {'user-content-changed': 1})
font = phase('A', [row('Label')])
font['preservedTechnicalValues'] = {'Label': {'parameter': 'Font', 'reason': 'font-family-name'}}
summary, groups = report([font], {})
check(summary['contextStatuses'] == {'preserved-technical': 1})
font['chinese'] = [row('被改写的字体名称')]
summary, groups = report([font], {})
check(summary['contextStatuses'] == {'translation-mismatch': 1})
check(original_metric == metric)
summary, groups = report([phase('A', [row('字段', 'popup-paint-factory')])],
                        {'Label': '全局', FACTORY_TEXT_PREFIX + 'Label': '字段'})
check(summary['contextStatuses'] == {'translated': 1} and summary['distinctPaintedSources'] == 1)
summary, groups = report([phase('A', [row('字段', 'popup-getter-factory')])],
                        {FACTORY_TEXT_PREFIX + 'Label': '字段'})
check(summary['contextStatuses'] == {'getter-only': 1} and summary['distinctPaintedSources'] == 0)
summary, groups = report([phase('A', [row('Label', 'popup-paint-protected'), row('标签', 'popup-paint-builtin')])])
check(summary['contextStatuses'] == {'protected-user-content': 1, 'translated': 1})
summary, groups = report([phase('A', [row('标签', 'popup-paint-protected')])])
check(summary['contextStatuses'] == {'user-content-changed': 1})
menu = phase('OP', [row('平方根', 'choice-paint-system')])
menu['parameterMenus'] = [{'name': 'preop', 'display': 'Label'}]
summary, groups = report([menu], {'Label': '全局', MENU_PREFIX + 'preop|Label': '平方根'})
check(summary['contextStatuses'] == {'translated': 1})
menu['chinese'] = [row('全局', 'choice-paint-system')]
summary, groups = report([menu], {'Label': '全局', MENU_PREFIX + 'preop|Label': '平方根'})
check(summary['contextStatuses'] == {'translation-mismatch': 1})
menu['chinese'] = [row('平方根', 'popup-paint-builtin')]
menu.pop('parameterMenus')
menu['menuParameter'] = 'preop'
menu['menuKey'] = 'root'
summary, groups = report([menu], {'Label': '全局', MENU_PREFIX + 'preop|Label': '平方根'})
check(summary['contextStatuses'] == {'translated': 1})
menu['chinese'] = [row('Label', 'popup-paint-protected')]
summary, groups = report([menu], {MENU_PREFIX + 'preop|Label': '平方根'})
check(summary['contextStatuses'] == {'protected-user-content': 1})
print(f'{checks} display audit checks passed')
