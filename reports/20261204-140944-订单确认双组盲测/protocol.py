"""Produce prompts for a bounded test-writing pilot with a simplified API."""
import json
from pathlib import Path
common = """Write one executable acceptance test for this Saleor order requirement: confirming an unconfirmed order changes its status to UNFULFILLED. Work from the public interface summary below. Do not use tools. Output JSON {"cases":[{"steps":[...]}]}, with a single case, maximum 12 steps. Each step is a JSON array. Strings starting with $ reference a variable, other values are literals. Allowed steps:
["checkout", "variable"] creates a fresh checkout with one in-stock positive-priced item, configured delivery and no payment transaction, binding its ID.
["create", "$checkoutId", "variable"] calls orderCreateFromCheckout for that checkout, binds the returned order ID.
["read", "$orderId", "statusVar"] queries the current order status.
["confirm", "$orderId", "responseStatusVar", "errorsVar"] calls orderConfirm, binds nullable response order status and the list of errors.
["eq", "$variable", expected] asserts equality, including equality to [] or a status value. Allowed statuses UNCONFIRMED, UNFULFILLED. An assertion failure ends the test. Variable names in binding positions are given without $. All IDs are opaque. Fixture grants permission and disables channel automatic confirmation. No setup outside the step list. Output only the JSON."""
inputs=[]
for i in range(3):
 for group in ('ready','setup'):
  extra = ' The variable $ready is bound to an existing unconfirmed order containing one item.' if group=='ready' else ' No order ID is provided at start.'
  inputs.append(common+extra)
Path('blind.json').write_text(json.dumps(inputs,indent=2))
