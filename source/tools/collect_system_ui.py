"""Read system-owned UI display models in an isolated disposable host.

This inventories currently loaded /ui/dialogs descendants without invoking a
menu command or evaluating parameter expressions. Candidate table columns are
explicitly marked: names used as keys must not be translated merely because
they resemble a display label. No inventory count is a painted-UI percentage.
"""
import ctypes as C
import ast
import hashlib
import json
import os
import re
from pathlib import Path
import traceback

out = Path(os.environ['TDCH_TEST_ROOT']).resolve()
assert Path(project.folder).resolve() == out
root = op('/ui/dialogs')
assert root is not None
records = []
errors = []
models = []
unvisited_expressions = []
property_tables = []
resolved_expressions = []
source_models = {}
preferences = {key: ui.preferences[key] for key in ui.preferences}
text_types = {'textCOMP': ('text',), 'buttonCOMP': ('label',)}
display_columns = {'label', 'text', 'title', 'caption', 'help', 'description', 'tooltip'}
property_keys = {'font_size', 'fontcolor', 'fontsize', 'sizetoparent', 'button_autosize',
                 'focusorderdat', 'font', 'textalign', 'textlabel'}
property_text_keys = {'label', 'text', 'title', 'caption', 'buttonlabel', 'grouplabel'}


def resolve_display_source(node, expression):
    """Read only literal strings or exact, constant system-DAT references.

    Do not eval a Python expression. Arbitrary calls, paths outside the system
    tree, indexing expressions and computed strings remain unvisited.
    """
    # The parameter accessor exposes escaped quote characters in its serialized
    # expression. Unescape only these delimiters; the following grammar still
    # accepts no executable Python beyond the explicitly read-only references.
    expression = expression.replace('\\"', '"').replace("\\'", "'")
    try:
        literal = ast.literal_eval(expression)
        if isinstance(literal, str):
            return literal, 'literal-expression-source'
    except (ValueError, SyntaxError):
        pass
    match = re.fullmatch(r"op\((['\"])([^'\"]+)\1\)\.text", expression.strip())
    if match:
        source = node.parent().op(match[2])
        if source is not None and source.family == 'DAT' and source.path.startswith(root.path + '/'):
            value = source.text
            source_models[source.path] = (source, value)
            return value, source.path
    match = re.fullmatch(
        r"parent\.Gadget\.op\((['\"])local/define\1\)\[(['\"])([^'\"]+)\2,\s*1\]",
        expression.strip())
    if match and match[3] in property_text_keys:
        gadget = node.parent.Gadget
        source = gadget.op('local/define') if gadget is not None else None
        if source is not None and source.family == 'DAT' and source.path.startswith(root.path + '/'):
            cell = source[match[3], 1]
            if cell is not None:
                source_models[source.path] = (source, source.text)
                return str(cell), source.path + '[' + match[3] + ',1]'
    return None


def snapshot(node):
    if node.OPType == 'tableDAT':
        return node.text
    if node.OPType in text_types:
        return [(name, str(node.par[name].mode),
                 str(node.par[name].val) if node.par[name].mode == ParMode.CONSTANT else None,
                 node.par[name].expr)
                for name in text_types[node.OPType] if node.par[name] is not None]
    return None


def collect():
    try:
        nodes = root.findChildren()
        for node in nodes:
            try:
                original = snapshot(node)
                if original is None:
                    continue
                models.append((node, original))
                if node.OPType in text_types:
                    for name, mode, value, expression in original:
                        if value is None:
                            resolved = resolve_display_source(node, expression)
                            if resolved is None:
                                unvisited_expressions.append({'path': node.path, 'parameter': name,
                                                              'mode': mode, 'expression': expression})
                            else:
                                resolved_value, source = resolved
                                resolved_expressions.append({'path': node.path, 'parameter': name,
                                                             'mode': mode, 'expression': expression,
                                                             'displaySource': source})
                                if resolved_value.strip():
                                    records.append({'path': node.path, 'type': node.OPType, 'parameter': name,
                                                    'mode': mode, 'original': resolved_value,
                                                    'source': 'system-text-source-reference',
                                                    'displaySource': source, 'expression': expression})
                            continue
                        if value.strip():
                            records.append({'path': node.path, 'type': node.OPType, 'parameter': name,
                                            'mode': mode, 'original': value,
                                            'source': 'system-text-model', 'expression': expression})
                elif node.numRows and node.numCols:
                    row_keys = {str(node[row, 0]).strip().lower() for row in range(1, node.numRows)}
                    properties = bool(row_keys & property_keys)
                    if properties:
                        property_tables.append(node.path)
                    columns = [(column, str(node[0, column])) for column in range(node.numCols)
                               if str(node[0, column]).strip().lower() in display_columns
                               and not (properties and column == 0)]
                    for column, header in columns:
                        for row in range(1, node.numRows):
                            # Attribute definitions often call their key column
                            # "label". font_size, width and similar keys are not
                            # text shown to a user. Retain only text properties.
                            if properties and str(node[row, 0]).strip().lower() not in property_text_keys:
                                continue
                            value = str(node[row, column])
                            if value.strip():
                                records.append({'path': node.path, 'type': node.OPType, 'row': row,
                                                'column': column, 'header': header, 'original': value,
                                                'source': 'candidate-display-table-column'})
            except Exception:
                errors.append({'path': node.path, 'error': traceback.format_exc()})
        unchanged = all(node.valid and snapshot(node) == before for node, before in models)
        source_unchanged = all(node.valid and node.text == before for node, before in source_models.values())
        prefs_unchanged = {key: ui.preferences[key] for key in ui.preferences} == preferences
        result = {'scope': 'Currently loaded /ui/dialogs display models, no commands invoked, '
                           'no expression evaluated. Table entries are candidates requiring source review; '
                           'lazy dialogs and actual drawing remain separate checks.',
                  'finished': True, 'nodesInspected': len(nodes), 'modelsInspected': len(models),
                  'records': records, 'errors': errors, 'modelsUnchanged': unchanged,
                  'unvisitedExpressions': unvisited_expressions,
                  'resolvedExpressions': resolved_expressions,
                  'sourceModelsUnchanged': source_unchanged,
                  'propertyTables': property_tables,
                  'preferencesUnchanged': prefs_unchanged,
                  'collectorSHA256': hashlib.sha256(Path(os.environ['TDCH_TEST_SCRIPT']).read_bytes()).hexdigest()}
        (out / 'system-ui-model-catalog.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
        C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1),
            0 if models and records and unchanged and source_unchanged and prefs_unchanged and not errors else 3)
    except BaseException:
        (out / 'system-ui-model-error.txt').write_text(traceback.format_exc(), 'utf-8')
        C.WinDLL('kernel32').TerminateProcess(C.c_void_p(-1), 2)


run(collect, delayFrames=120)
