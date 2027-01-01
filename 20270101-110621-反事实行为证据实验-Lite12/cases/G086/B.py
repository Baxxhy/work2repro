from _pytest.raises import unescape

target = unescape

def build_cases():
    samples = ['', 'plain text', r'\{\}\(\)\+\-\.\*\?\^\$\[\]\\', r'\a\q\_\/', r'\\.', r'\\\\x', r'\ \t\n', r'a\.b', r'\-\+']
    for s in samples:
        yield {'args': (s,), 'kwargs': {}}

def check_case(case):
    result = target(*case['args'], **case['kwargs'])
    s = case['args'][0] if case['args'] else case['kwargs'].get('s')
    expected = {
        '': '',
        'plain text': 'plain text',
        r'\{\}\(\)\+\-\.\*\?\^\$\[\]\\': '{}()+-.*?^$[]\\',
        r'\a\q\_\/': r'\a\q\_\/',
        r'\\.': r'\\.',
        r'\\\\x': r'\\x',
        r'\ \t\n': r' \t\n',
        r'a\.b': 'a.b',
        r'\-\+': '-+',
    }[s]
    if not isinstance(result, str) or result != expected:
        raise AssertionError(f'expected {expected!r}, got {result!r}')