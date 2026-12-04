"""Evaluate only the real status expression and precondition predicates on stubs."""
import ast
import csv
import itertools
import sys
from pathlib import Path
from types import SimpleNamespace as Obj

root = Path(sys.argv[1])
def function(path, name):
    tree = ast.parse((root / path).read_text())
    return next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == name)

def evaluate(node, **variables):
    return eval(compile(ast.Expression(node), "<source-expression>", "eval"), {"__builtins__": {}}, variables)

creation = function("saleor/checkout/complete_checkout.py", "_create_order_from_checkout")
status_expr, = [n.value for n in creation.body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "status" for t in n.targets)]
guard = function("saleor/graphql/order/mutations/order_confirm.py", "get_instance")
state, contents = [n.test for n in guard.body if isinstance(n, ast.If)]
statuses = Obj(UNCONFIRMED="UNCONFIRMED", UNFULFILLED="UNFULFILLED")
writer = csv.writer(sys.stdout, lineterminator="\n")
writer.writerow(["auto_confirm", "has_transaction", "has_lines_at_confirmation", "initial_status", "guards"])
for auto, txn, lines in itertools.product((False, True), repeat=3):
    checkout = Obj(payment_transactions=Obj(exists=lambda: txn))
    info = Obj(channel=Obj(automatically_confirm_all_new_orders=auto), checkout=checkout)
    status = evaluate(status_expr, checkout_info=info, OrderStatus=statuses)
    order = Obj(is_unconfirmed=lambda: status == statuses.UNCONFIRMED, lines=Obj(exists=lambda: lines))
    result = "wrong_status" if evaluate(state, instance=order) else "empty" if evaluate(contents, instance=order) else "admitted"
    writer.writerow([auto, txn, lines, status, result])
