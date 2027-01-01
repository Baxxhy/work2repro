from _pytest.raises import unescape

target = unescape

def build_cases():
    samples = ['', 'plain text', r'\{\}\(\)\+\-\.\*\?\^\$\[\]\\', r'\a\q\_\/', r'\\.', r'\\\\x', r'\ \t\n', r'a\.b', r'\-\+']
    for s in samples:
        yield {'args': (s,), 'kwargs': {}}

def check_case(case):
    try:
        result = target(*case['args'], **case['kwargs'])
    except Exception as e:
        raise AssertionError('unescape must return a string for a string argument') from e
    s = case['args'][0] if case['args'] else case['kwargs'].get('s')
    import re
    expected = re.sub(r'\\([{}()+-.*?^$\[\]\s\\])', r'\1', s)
    assert result == expected
