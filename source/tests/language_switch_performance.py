"""Measure real SDK frame-end switching under input bursts on an owned desktop.

Compare using the same dictionary and six built-in dialogs. Timings are local
measurements; original text, preferences, user pixels and the saved final mode
remain acceptance checks. No system mouse or keyboard input is used.
"""
import ctypes as C,json,os,statistics,time,traceback
from ctypes import wintypes as W
from pathlib import Path
out=Path(os.environ['TDCH_TEST_ROOT']); attempts=0
kernel=C.WinDLL('kernel32'); user32=C.WinDLL('user32')
kernel.GetModuleHandleW.argtypes=[C.c_wchar_p]; kernel.GetModuleHandleW.restype=C.c_void_p
user32.GetWindowThreadProcessId.argtypes=[C.c_void_p,C.c_void_p]
user32.PostMessageW.argtypes=[C.c_void_p,C.c_uint,C.c_size_t,C.c_ssize_t]
user32.PeekMessageW.argtypes=[C.POINTER(W.MSG),C.c_void_p,C.c_uint,C.c_uint,C.c_uint]
native=None; polls=[]; direct=[]; frames=[]; samples=0; request_count=0; start=None; last_frame=None; before_mode=None; old_poll=None

def later(fn,n=1):
 def guarded():
  try: fn()
  except BaseException:
   (out/'performance-error.txt').write_text(traceback.format_exc(),'utf-8'); kernel.TerminateProcess(C.c_void_p(-1),2)
 run(guarded,delayFrames=n)

def post(value):
 window=native.TDCH_CommandWindow(); assert user32.PostMessageW(window,command,value,0)
 if user32.GetWindowThreadProcessId(window,None)==kernel.GetCurrentThreadId():
  msg=W.MSG()
  while user32.PeekMessageW(C.byref(msg),window,command,command,1): pass

def wait_ready():
 global native,attempts,command,module
 attempts+=1; handle=kernel.GetModuleHandleW('TDChinese.dll')
 if handle:
  native=C.CDLL('TDChinese.dll',handle=handle); native.TDCH_CommandWindow.restype=C.c_void_p
 if not native or not native.TDCH_ControlsReady():
  assert attempts<100; later(wait_ready,10); return
 import sys
 module=sys.modules['_touchdesigner_chinese_menu']
 command=user32.RegisterWindowMessageW('TouchDesignerChinese.DisplayLanguage.v1')
 for method in ['openPreferences','openErrors','openExportMovie','openMIDIDeviceMapper','openWindowPlacement','openPerformanceMonitor']: getattr(ui,method)()
 global textnode,output,preferences
 textnode=op('/project1').create('textCOMP','user_reference'); textnode.par.text='File Display Attribute Text 中文用户文字'; textnode.par.w=700; textnode.par.h=100
 output=op('/project1').create('opviewerTOP','user_pixels'); output.par.opviewer=textnode.path
 preferences={k:ui.preferences[k] for k in ui.preferences}
 later(measure_serial,120)

def stats(values):
 values=sorted(values)
 return dict(count=len(values),totalMs=sum(values),medianMs=statistics.median(values),p95Ms=values[min(len(values)-1,int(len(values)*.95))],maxMs=max(values))

def measure_serial():
 global before_mode,baseline_pixels,label_count,old_poll
 before_mode=native.TDCH_Enabled(); assert before_mode==native.TDCH_Language()
 output.cook(force=True); baseline_pixels=output.numpyArray(delayed=False).copy()
 native.TDCH_LabelSourceCount.restype=C.c_uint64; label_count=native.TDCH_LabelSourceCount()
 for i in range(80):
  t=time.perf_counter(); native.TDCH_SetEnabled((1-before_mode) if i%2==0 else before_mode); direct.append((time.perf_counter()-t)*1000)
 old_poll=module._native.TDCH_PollControls
 def timed_poll():
  before=native.TDCH_Enabled(); t=time.perf_counter(); old_poll(); elapsed=(time.perf_counter()-t)*1000
  polls.append(dict(ms=elapsed,before=before,after=native.TDCH_Enabled(),desired=native.TDCH_Language()))
 module._native.TDCH_PollControls=timed_poll
 later(storm,30)

def storm():
 global samples,start,last_frame,request_count
 now=time.perf_counter()
 if start is None: start=now
 if last_frame is not None: frames.append((now-last_frame)*1000)
 last_frame=now
 if samples<180:
  # Several input events can land between SDK frames; retain an odd number to
  # request an actual change on each frame, using the host's registered command.
  for j in range(3): post(2); request_count+=1
  samples+=1; later(storm); return
 later(finish,60)

def finish():
 assert native.TDCH_Enabled()==native.TDCH_Language()==before_mode
 saved=(out/'display.ini').read_text('utf-8-sig')
 assert 'Chinese='+str(before_mode) in saved
 assert preferences=={k:ui.preferences[k] for k in ui.preferences}
 assert textnode.par.text.val=='File Display Attribute Text 中文用户文字'
 output.cook(force=True); assert (baseline_pixels==output.numpyArray(delayed=False)).all()
 module._native.TDCH_PollControls=old_poll
 changed=[p for p in polls if p['before']!=p['after']]
 native.TDCH_WriteHelpText.argtypes=[C.c_wchar_p]; native.TDCH_WriteHelpText(str(out/'native-refresh.jsonl'))
 report=dict(hostBuild=str(app.build),labelSources=label_count,serialNativeSwitch=stats(direct),sdkPoll=stats([p['ms'] for p in polls]),changedPoll=stats([p['ms'] for p in changed]) if changed else None,frames=stats(frames),inputRequests=request_count,framesWithRequests=samples,actualChanges=len(changed),settledFinalLanguage=before_mode,userOutputPixelsUnchanged=True,sourceModelsAndPreferencesUnchanged=True,finalPreferenceSaved=True,osInputUsed=False)
 (out/'language-switch-performance.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8')
 kernel.TerminateProcess(C.c_void_p(-1),0)

later(wait_ready,45)
