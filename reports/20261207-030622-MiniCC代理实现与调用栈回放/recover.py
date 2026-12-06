"""Translate the MiniCC trajectory's documented text edits into in-memory source snapshots."""
import argparse
import ast
import hashlib
import io
import json
import operator
from pathlib import Path
import re
import shlex
import subprocess

SOURCE = re.compile(r"(?:(?:/app/)?src(?:\.bak)?/)?[a-z]+\.(?:c|h)(?:\.bak)?")
SCRATCH = re.compile(r"/tmp/[a-zA-Z0-9_]+\.(?:py|txt|c|[ch]\.bak)")
METHODS = {"replace", "index", "count", "decode", "split", "join", "find", "rstrip", "insert",
           "read", "readlines", "write", "writelines"}
BINOPS = {ast.Add: operator.add, ast.Mult: operator.mul}
COMPARE = {ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b,
           ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.GtE: operator.ge}


class Halt(Exception):
    pass


class EndFunction(Exception):
    def __init__(self, value):
        self.value = value


def key(path):
    if SCRATCH.fullmatch(path):
        return path
    if not SOURCE.fullmatch(path):
        raise ValueError(f"Unsupported source path {path}")
    path = path.removeprefix("/app/")
    return path if "/" in path else f"src/{path}"


class TextFile:
    def __init__(self, files, path, mode="r"):
        self.files = files
        self.path = key(path)
        if mode not in {"r", "rb", "w"}:
            raise ValueError(mode)
        self.mode = mode

    def read(self):
        content = self.files[self.path]
        return content.encode() if self.mode == "rb" else content

    def readlines(self):
        return io.StringIO(self.read()).readlines()

    def write(self, content):
        assert self.mode == "w" and isinstance(content, str)
        self.files[self.path] = content
        return len(content)

    def writelines(self, lines):
        self.write("".join(lines))


class Edits:
    def __init__(self, files):
        self.files = files
        self.messages = []

    def bind(self, target, value, state):
        if isinstance(target, ast.Name):
            state[target.id] = value
        elif isinstance(target, ast.Subscript):
            items = self.read(target.value, state)
            assert type(items) is list
            items[self.read(target.slice, state)] = value
        elif isinstance(target, ast.Tuple):
            for name, part in zip(target.elts, value, strict=True):
                self.bind(name, part, state)
        else:
            raise ValueError(f"Unsupported assignment {ast.dump(target)}")

    def read(self, expression, state):
        if expression is None:
            return None
        match expression:
            case ast.Constant(value=value):
                return value
            case ast.Name(id=name):
                return state[name]
            case ast.BinOp(left=left, op=op, right=right):
                return BINOPS[type(op)](self.read(left, state), self.read(right, state))
            case ast.Subscript(value=value, slice=index):
                return self.read(value, state)[self.read(index, state)]
            case ast.Slice(lower=start, upper=end, step=step):
                return slice(self.read(start, state), self.read(end, state), self.read(step, state))
            case ast.Compare(left=left, ops=[op], comparators=[right]):
                return COMPARE[type(op)](self.read(left, state), self.read(right, state))
            case ast.Call(func=func, args=args, keywords=[]):
                values = [self.read(arg, state) for arg in args]
                if isinstance(func, ast.Name):
                    functions = {"open": lambda *args: TextFile(self.files, *args),
                                 "print": lambda *args: self.messages.append(" ".join(map(str,args))),
                                 "exit": lambda: self.stop(), "len": len, "chr": chr, "enumerate": enumerate}
                    return functions[func.id](*values) if func.id in functions else self.function(func.id, values, state)
                if isinstance(func, ast.Attribute) and func.attr in METHODS:
                    target = self.read(func.value, state)
                    if type(target) in (TextFile, list, str, bytes):
                        return getattr(target, func.attr)(*values)
        raise ValueError(f"Unsupported expression {ast.dump(expression)}")

    @staticmethod
    def stop():
        raise Halt()

    def function(self, name, values, state):
        node = state[name]
        assert isinstance(node, ast.FunctionDef)
        frame = dict(state)
        frame.update(zip([arg.arg for arg in node.args.args], values, strict=True))
        try:
            self.apply(node.body, frame)
        except EndFunction as stop:
            return stop.value

    def apply(self, statements, state):
        for statement in statements:
            match statement:
                case ast.Assign(targets=targets, value=expression):
                    value = self.read(expression, state)
                    for target in targets:
                        self.bind(target, value, state)
                case ast.Expr(value=value):
                    self.read(value, state)
                case ast.Assert(test=test):
                    assert self.read(test, state)
                case ast.If(test=test, body=body, orelse=other):
                    self.apply(body if self.read(test, state) else other, state)
                case ast.Import(names=[ast.alias(name="re", asname=None)]):
                    pass
                case ast.With(items=[ast.withitem(context_expr=source, optional_vars=target)], body=body):
                    self.bind(target, self.read(source, state), state)
                    self.apply(body, state)
                case ast.FunctionDef(name=name):
                    state[name] = statement
                case ast.Return(value=value):
                    raise EndFunction(self.read(value, state))
                case ast.For(target=target, iter=iterable, body=body, orelse=[]):
                    for value in self.read(iterable, state):
                        self.bind(target, value, state)
                        if self.apply(body, state) is False:
                            break
                case ast.Break():
                    return False
                case _:
                    raise ValueError(f"Unsupported statement {ast.dump(statement)}")


def text_edit(files, tokens):
    pattern, path = tokens
    target = key(path)
    assert target.startswith("src/")
    # The archive supplies only a substitution or a one-line append to sed's input stream.
    # GNU sed's sandbox prohibits file IO and execution commands even in malformed inputs.
    assert re.match(r"^(?:s[/|]|\d+a\\)", pattern)
    result = subprocess.run(["sed", "--sandbox", "-e", pattern], input=files[target],
                            capture_output=True, text=True, check=True, timeout=2)
    files[target] = result.stdout


def line_commands(line):
    lexer = shlex.shlex(line, posix=True, punctuation_chars=";&")
    lexer.whitespace_split = True
    lexer.commenters = ""
    commands = [[]]
    for token in lexer:
        if token in {";", "&&"}:
            commands.append([])
        else:
            commands[-1].append(token)
    return commands


def process_plain(files, line, editor):
    if not re.match(r"^(?:sed -i |python3? |cp )", line):
        return []
    operations = []
    for words in line_commands(line):
        if words[:2] == ["sed", "-i"]:
            text_edit(files, words[2:])
            operations.append("text_replace")
        elif words[:2] in (["python3", "-c"], ["python", "-c"]):
            editor.apply(ast.parse(words[2]).body, {})
            operations.append("structured_inline_edit")
        elif len(words) == 2 and words[0] in {"python3", "python"} and SCRATCH.fullmatch(words[1]):
            editor.apply(ast.parse(files[key(words[1])]).body, {})
            operations.append("structured_saved_edit")
        elif words == ["cp", "-r", "src", "src.bak"]:
            files.update({name.replace("src/", "src.bak/"): value
                          for name, value in files.items() if name.startswith("src/")})
            operations.append("source_backup")
        elif len(words) == 3 and words[0] == "cp":
            src, dest = map(key, words[1:])
            files[dest] = files[src]
            operations.append("source_copy")
    return operations


def process(files, command, editor):
    lines = command.strip("\n").splitlines()
    if not lines:
        return []
    header = re.fullmatch(r"(cat\s*>\s*(/tmp/[\w.]+)|python3?\s+-)\s+<<\s*['\"]?(\w+)['\"]?", lines[0])
    if not header:
        return process_plain(files, command, editor)
    if header[2] and not SCRATCH.fullmatch(header[2]):
        return []
    end = lines.index(header[3], 1)
    body = "\n".join(lines[1:end]) + "\n"
    if header[2]:
        files[key(header[2])] = body
        done = ["store_literal_text"]
    else:
        editor.apply(ast.parse(body).body, {})
        done = ["structured_heredoc_edit"]
    for line in lines[end + 1:]:
        done.extend(process_plain(files, line, editor))
    return done


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("starter", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    files = {f"src/{path.name}": path.read_text() for path in sorted((args.starter / "src").iterdir())
             if SOURCE.fullmatch(path.name)}
    edits = []
    for number in range(1, 8):
        sequence = args.evidence / f"uFhsogf-{number}-rtrajectory.json"
        for index, step in enumerate(json.loads(sequence.read_bytes())["steps"]):
            for call_index, call in enumerate(step.get("tool_calls", [])):
                command = call.get("arguments", {}).get("keystrokes", "")
                editor = Edits(files)
                before = dict(files)
                try:
                    operations = process(files, command, editor)
                except Halt:
                    operations = ["recorded_early_exit"]
                except AssertionError as error:
                    observations = step.get("observation", {}).get("results", [])
                    if not any("AssertionError" in entry.get("content", "") for entry in observations):
                        raise RuntimeError(f"Unconfirmed assertion at {number}, {index}, {call_index}") from error
                    operations = ["recorded_assertion_failure"]
                except Exception as error:
                    raise RuntimeError(f"Round {number}, step {index}, call {call_index}") from error
                modified = [path for path in sorted(files) if path.startswith("src/") and before.get(path) != files[path]]
                if operations:
                    edits.append({"round": number, "step": index, "call": call_index,
                                  "operations": operations, "updated_source": modified})
        save = args.output / f"round{number}" / "src"
        save.mkdir(parents=True, exist_ok=True)
        for name, data in files.items():
            if re.fullmatch(r"src/[a-z]+\.[ch]", name):
                (save / Path(name).name).write_text(data)
        print(number, hashlib.sha256(sequence.read_bytes()).hexdigest(),
              sum(number == e["round"] for e in edits), flush=True)
    (args.output / "edits.json").write_text(json.dumps(edits, indent=2) + "\n")


if __name__ == "__main__":
    main()
