from pathlib import Path as P
s=P('sgactual.py').read_text()
s=s.replace('m={\'__name__\':\'certificate\'};',"""sys.path[:0]=['/root/my_repo/src','/root/my_repo'];m={'__name__':'certificate'};""")
s=s.replace('count=0',"""import inspect
  module=inspect.getmodule(m.get('target'))
  if module and hasattr(module,'__file__') and module.__file__ and not os.path.realpath(module.__file__).startswith('/root/my_repo/'):raise RuntimeError('external target')
  count=0""")
P('bound.py').write_text(s)
