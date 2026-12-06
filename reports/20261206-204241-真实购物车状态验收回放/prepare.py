import json
from pathlib import Path
root=Path(__file__).resolve().parent
common='''An online shop lets a shopper log in when a guest cart exists. Earlier behavior to preserve: log in merges the guest's open cart into the signed-in shopper's open cart (creating an open cart when needed). Current requirement: saved carts belonging to the shopper remain accessible and unchanged, separate from the active cart during login.
The replay driver creates a fresh shopper and session per example. Set open=true to create one existing open owned cart with two units of product "owned"; saved=true to create a saved cart with four units of a distinct product "saved"; guest=true to add three of a distinct product "guest" to an anonymous open cart in the session. Then the driver logs in. The observable result is the active cart product-to-quantity mapping, the original saved cart status (exactly "Saved", or null if not prepared), and the original saved cart contents (empty if not prepared).
Provide exactly four different choices of setup and complete expected results after login. Return JSON only, for example: {"cases":[{"open":false,"saved":false,"guest":false,"expected":{"active":{},"saved_status":null,"saved":{}}}]}. Choose your own four situations. No tools.'''
cue=' Before selecting examples, check how initial states and the login action interact and cover scenarios that preserve prior behavior as well as the new rule.'
(root/'blind.json').write_text(json.dumps([common,common+cue]*3,indent=2))
