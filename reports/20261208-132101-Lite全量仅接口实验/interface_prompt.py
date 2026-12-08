"""Prepare a source-free prompt from the selected benchmark spec and declarations."""
import ast
from pathlib import PurePosixPath

def declarations(source, mapping):
    line = int(str(mapping['lines']).split('-')[0])
    name = mapping['function']
    if name == 'module-level import':
        return []
    parents = {}
    tree = ast.parse(source)
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            parents[child] = parent
    matches = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) or node.name != name.split('.')[-1]:
            continue
        names = [node.name]
        ancestor = parents[node]
        while ancestor in parents:
            if isinstance(ancestor, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                names.insert(0, ancestor.name)
            ancestor = parents[ancestor]
        qualname = ".".join(names)
        if '.' in name and qualname != name and not qualname.endswith('.' + name):
            continue
        path = PurePosixPath(mapping['file']).with_suffix('')
        mod = '.'.join(path.parts[1:] if path.parts[0] == 'src' else path.parts)
        prefix = 'async def' if isinstance(node, ast.AsyncFunctionDef) else 'def'
        decorators = [ast.unparse(n) for n in node.decorator_list if ast.unparse(n) in ('staticmethod','classmethod','property','cached_property')]
        signature = f'{mod} :: {prefix} {qualname}({ast.unparse(node.args)})'
        if node.returns:
            signature += ' -> ' + ast.unparse(node.returns)
        if decorators:
            signature += ' [' + ', '.join(decorators) + ']'
        matches.append((max(node.lineno-line, line-node.end_lineno, 0), signature))
    if not matches:
        raise ValueError(f'No interface for {mapping}')
    return [min(matches)[1]]

def make_prompt(spec, contract, signatures, versions, guide):
    return f"""Generate a frozen Python certificate for one natural-language specification.
The specification determines correctness. Assert all and only its requirements.
This is an interface-only evaluation. Only use the material in this message.
Do not call tools, inspect files or packages, browse, or execute the implementation.
Return exactly one JSON certificate under the supplied schema. The code defines
build_cases(), check_case(case), and the module-level target bound to the implementation
callable. Generate diverse cases for the specified behavior. Keep check_case independent
of build_cases, handle target exceptions according to the specification, and support unseen
contract-valid cases. Do not use Hypothesis, fuzzing, JSONL, or expected values inside cases.
For descriptors such as properties, use their callable accessor as appropriate.

Harness guide:
{guide}

Specification {spec['spec_id']} ({spec['category']}):
{spec['text']}

Case contract:
{contract}

Target declarations:
{chr(10).join(signatures)}

Replay environment: {versions}. Use only compatible imports and APIs.
"""
