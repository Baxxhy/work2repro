import json
from pathlib import Path
rules=[
    'A count-based offer requires at least three units of products from its range.',
    'A coverage-based offer requires at least three distinct products from its range.',
    'A value-based offer requires spending at least 30 dollars on products from its range.'
]
store=' A, B and C are distinct eligible products, priced at 6, 10 and 14 dollars per unit respectively. Product X is outside the range and costs 8 dollars. All goods are in stock. There are no other offers, shipping charges or taxes.'
formatting=' Write one compact acceptance suite of four distinct nonempty baskets. Quantities are integers from 0 to 5 per product. Return JSON only: {"cases":[{"A":0,"B":0,"C":0,"X":0,"qualifies":false}, ...]}. Replace example quantities and labels with your own. No tools.'
Path('blind.json').write_text(json.dumps([r+store+formatting for _ in range(3) for r in rules],indent=2))
