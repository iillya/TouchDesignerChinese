"""Require actual paint of fixed native parameter/group labels without input.

The shared collector also checks English restoration, original parameter
metadata, preferences and pixels of a user's reference to every visited page.
"""
import json
import os
from pathlib import Path

os.environ['TDCH_TEST_DISPLAY_KIND'] = 'builtin'
os.environ['TDCH_TEST_DISPLAY_ITEMS'] = json.dumps([
    'midiinCHOP', 'gltfoutCOMP', 'copyPOP', 'dattoPOP', 'pointfileinPOP',
    'timefilterPOP', 'layoutTOP', 'moviefileoutTOP',
])
os.environ['TDCH_TEST_DISPLAY_MENUS'] = '0'
os.environ['TDCH_TEST_REQUIRE_DISPLAY'] = json.dumps({
    'Animation CHOP': '动画 CHOP', 'Mesh': '网格', 'Internal OP': '内部 OP',
    'Extension': '扩展', 'Template Attribute': '模板属性',
    'New Attribute': '新建属性', 'Attribute': '属性', 'Rerange': '范围重映射',
    'Mapping': '映射', 'Channel Mask': '通道掩码',
    'Additional Input TOP': '附加输入 TOP', 'System Exclusive': '系统专有消息',
})
collector = Path(os.environ['TDCH_TEST_SCRIPT']).resolve().parents[1] / 'tools/collect_parameter_display.py'
exec(compile(collector.read_text('utf-8'), str(collector), 'exec'), globals())
