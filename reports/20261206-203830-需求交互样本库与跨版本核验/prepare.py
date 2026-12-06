import json
from pathlib import Path
root=Path(__file__).resolve().parent
prompt='''Generate exactly four acceptance cases for Python public-version prefix matching using a ==X.* specifier. An epoch is the integer before !, defaulting to zero if omitted. Epochs compare by numeric value and must match. Release segments are nonnegative decimal integers and leading zeros do not change their value. A shorter candidate release is zero-padded to the length of the specifier release; additional candidate segments beyond that length are ignored. Only use final releases, epochs and dotted release segments. No suffixes, pre-releases, local versions, or tests of invalid input.
Use examples of your own choice. Return JSON only: {"cases":[{"spec":"==1.4.*","candidate":"1.4.3","expected":true}]}. No tools.'''
explicit=' Think about the interacting effects of nonzero epochs, release length, leading zeroes, and matching versus conflicting release components. Choose the four cases that best check the required behavior.'
(root/'blind.json').write_text(json.dumps([prompt,prompt+explicit]*3,indent=2))
