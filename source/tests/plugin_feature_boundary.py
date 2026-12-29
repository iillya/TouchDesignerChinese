"""Reuse the reviewed behavioral fixtures with an already auto-loaded plugin."""
import os
from pathlib import Path

allowed = {'shortcut_boundary', 'language_switch_performance', 'menu_credit_boundary',
           'language_control_refresh_boundary', 'language_state_reload', 'user_output_boundary'}
name = os.environ['TDCH_TEST_PLUGIN_FEATURE']
assert name in allowed
fixture = Path(os.environ['TDCH_TEST_SCRIPT']).with_name(name + '.py')
os.environ['TDCH_TEST_RESOURCE_ROOT'] = str(Path(os.environ['TDCH_TEST_ROOT']) / 'Plugins/TouchDesignerChinese')
source = fixture.read_text('utf-8')
exec(compile(source, str(fixture), 'exec'), globals())
