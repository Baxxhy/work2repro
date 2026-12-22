# 三组提示差异

北京时间 2026-12-22。B0 与上轮 main.prompt 相同。代码在交付时逐字核对任务原文及追加要求。全部任务完整提示见私有运行目录。

## B0 公共任务模板

```python
def prompt(k,r):
    d=read('.private/input.json')[k]
    protocol="""Save standalone pytest tests (test_* functions) at /tmp/test_delivery.py. This is the Base version and may contain defects. Run python -m pytest -q /tmp/test_delivery.py as appropriate.""" if d['benchmark']=='TE' else """Save a standalone Python module at /tmp/test_delivery.py exposing global target directly bound to the imported callable, build_cases() yielding fresh dictionaries with exactly args (tuple) and kwargs (dict), and check_case(case) invoking target(*case["args"], **case["kwargs"]) with assertions. Raise AssertionError on mismatch. Do not run on import. You can run python /tmp/check.py. The reference implementation is available."""
    return """Generate executable functional tests to verify the following requirement. Explore the real repository, production source, existing tests and documentation as needed. Run and debug your tests when appropriate. Distinguish test errors from potential requirement violations. Do not weaken a requirement-grounded assertion just to pass. Production is read-only. Your shell and files share the same container. Repository root: """+r['root']+'\n'+protocol+'\nPublic entries:\n'+'\n'.join(d['entries']+d['signatures'])+'\nRequirement:\n'+d['text']

```
## B1 追加

Before submitting your final test suite, you must execute the generated tests in the provided environment and inspect the execution results. Ensure that the final submitted version has actually been executed.

## B2 在 B1 后追加

When a generated test fails, inspect the complete execution feedback and determine whether the failure is caused by an incorrect test setup, invalid API usage, an unsupported assertion, an environmental problem, or a potential violation of the stated requirements.

Correct problems in the generated tests when appropriate.

After modifying the test suite, execute the updated version again and inspect the new results.

Do not remove or weaken requirement-grounded assertions merely to make the available implementation pass.

Before submission, ensure that the final test suite has been executed and that any remaining failures have been examined.
