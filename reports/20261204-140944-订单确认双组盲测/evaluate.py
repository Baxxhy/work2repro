import csv
import json
from pathlib import Path
import sys

U, F = 'UNCONFIRMED', 'UNFULFILLED'
groups = ('ready', 'setup')
modes = ('normal', 'noop', 'false_response', 'error_response')

def replay(steps, group, mode):
    variables = {'ready':'order0'} if group == 'ready' else {}
    orders = {'order0':U} if group == 'ready' else {}
    checkouts = set()
    confirms = []
    seen = []
    links = {}
    for step in steps:
        op, *args = step
        def value(arg):
            return variables[arg[1:]] if isinstance(arg, str) and arg.startswith('$') else arg
        if op == 'checkout':
            var, = args
            checkout = 'checkout' + str(len(checkouts))
            checkouts.add(checkout)
            variables[var] = checkout
        elif op == 'create':
            ref, var = args
            checkout = value(ref)
            if checkout not in checkouts or checkout in links:
                raise ValueError('unexpected checkout')
            order = 'order' + str(len(orders))
            links[checkout] = order
            orders[order] = U
            variables[var] = order
        elif op == 'read':
            ref, var = args
            variables[var] = orders[value(ref)]
            seen.append(('read',value(ref),variables[var]))
        elif op == 'confirm':
            ref, var, err = args
            order = value(ref)
            confirms.append((order, orders[order]))
            if orders[order] != U:
                variables[var], variables[err] = None, ['INVALID']
            else:
                if mode in ('normal','error_response'):
                    orders[order] = F
                variables[var] = U if mode == 'noop' else F
                variables[err] = ['ERROR'] if mode == 'error_response' else []
        elif op == 'eq':
            ref, expected = args
            if value(ref) != value(expected):
                return 'assert_fail', confirms, seen
        else:
            raise ValueError(op)
    return 'pass', confirms, seen

def main():
    writer = csv.writer(sys.stdout,lineterminator='\n')
    writer.writerow(['sample','group',*modes,'confirmed_initial_states','queried_states_normal'])
    for i in range(1,7):
        group = groups[(i-1)%2]
        cases = json.loads(Path(f'pred-{i:02}.json').read_text())['cases']
        case, = cases
        steps = case['steps']
        assert len(steps)<=12
        results = [replay(steps,group,mode) for mode in modes]
        writer.writerow([i,group,*[r[0] for r in results],json.dumps(results[0][1]),json.dumps(results[0][2])])

if __name__ == "__main__":
    main()
