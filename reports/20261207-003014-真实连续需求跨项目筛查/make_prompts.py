"""Freeze public specifications and equal-budget acceptance-test prompts."""

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent
COMMON = '''Choose exactly four distinct cases and define assertions on each. Return only JSON {"cases":[...]}. For each case use the described keys and an "expect" object with at least one documented observable key and its predicted value. Be specific. No tools or external lookup.'''

TASKS = {
    "sparse_tags": '''This is a public scikit-learn estimator contract. Existing estimators already decide whether calling fit on a dense or CSR matrix is valid. That behavior is preserved. A public get_tags interface was added. Its input_tags.sparse value must truthfully describe whether this estimator instance accepts sparse input. The data is a valid six-row, two-feature numeric classification fixture containing ordinary finite values, with three samples per class. The selected PCA cases have n_components=1. Input key "case" is one of logistic (LogisticRegression with default solver), decision_tree (DecisionTreeClassifier), random_forest (RandomForestClassifier), neighbors (KNeighborsClassifier), gaussian_nb (GaussianNB), scaler_center (StandardScaler with_mean=True), scaler_no_center (StandardScaler with_mean=False), pca_arpack (PCA solver arpack), pca_full (PCA solver full). Observable keys are "tag" (the public sparse support flag), "csr" (fit accepts the CSR fixture), and "dense" (fit accepts the dense fixture), all Booleans.''',
    "format_bits": '''This is the existing Nushell command format bits. A first change replaced host-native default output with big-endian numeric output. A subsequent change added an optional endian selection: big, little, or native. Without the flag, the default remains big-endian. Output uses space-separated, zero-padded groups of eight binary digits. Integers use the smallest one of 1, 2, 4, and 8 bytes that represents them as signed integers. Evaluation is on a little-endian host. Input keys are "number" (one of 42, 258, 66051, 257) and "mode" (one of default, big, little, native, invalid, where invalid means an unsupported flag value). Observable keys are "accept" (Boolean) and "output" (the exact bit string on success, or null on rejection).''',
    "type_rules": '''Nushell first changed parse-time type propagation. If a command can take an int and yield either int or string, the parser tracks both possible output types, and a next command requiring string must be accepted. A next command requiring list<int> with no compatible path must still be rejected at parse time. A subsequent change added an opt-in runtime check of values produced by dynamic pipelines when assigned to annotated variables. The normal mode keeps its historical behavior when the runtime value disagrees with an annotation and only dynamic information is available. On the current version, opt-in mode rejects a dynamic record<a: int> where a record<b: int> was declared, while record<b: int> is accepted. The parser rules continue to hold in both modes. Input keys are "case" (compatible_multi_type: the int-or-string command actually yields string and a string length is taken; incompatible_static_type: it is followed by a command that requires list<int>; dynamic_valid: a dynamic record with b=1 is assigned; dynamic_invalid: a dynamic record with a=1 is assigned; combined_valid or combined_invalid: first use the compatible multi-output pipeline, then assign the corresponding dynamic record), and "strict" (Boolean, opt-in runtime check). The observable key is "outcome", one of accepts, parse_rejects, runtime_rejects.''',
    "goctl_sse": '''This is goctl, the public generator for Go routes. Existing HTTP handlers parse their request body when the API declares one, and call ordinary logic without a stream channel. Initialized local templates have historically been supported, and generated behavior of default initialized templates is meant to match the built-in ones. A later release added sse:true for one route group. The SSE declaration must register the SSE option, and both the handler call and its generated logic must agree on a channel parameter. It must still parse and pass a declared request. The unaffected ordinary GET /status route remains ordinary. Each fixture contains both /probe and unchanged /status. Input keys are "stream" (whether /probe is annotated sse:true), "request" (whether /probe declares a typed request), and "local_templates" (whether the tool was first used to initialize its default local templates), all Boolean. Observable keys: "sse" (registration has SSE option), "request_parsed" (probe handler parses a request), "handler_channel" (probe handler passes the channel to its logic), "logic_channel" (probe logic accepts a channel), "status_channel" (unchanged status handler uses a channel), all Booleans.''',
}

ARMS = {
    "direct": "Use the specification to choose the most informative tests and predictions.",
    "change_and_keep": "Before choosing cases, identify an allowed or required change and the older behavior that must still hold. Check both where they interact. Keep four distinct cases and the same response schema.",
}

DJANGO = '''This is Django Window over an SQLite database that supports frame exclusions. The existing order_by parameter accepts an omitted ordering, an explicit empty list or tuple (both mean no ordering), or an explicit order on amount. Valid historical queries must continue to work. A new optional CURRENT ROW exclusion excludes the current row from a full-partition window frame. Without exclusion, all rows of that group contribute. The fixture holds five rows in insertion order: (group a, amount 2), (b,3), (a,4), (a,7), (b,5). A query computes a window sum per group over the entire frame and returns five sums in insertion order. Input keys are "ordering" (omitted, empty_list, empty_tuple, amount) and "exclude_current" (Boolean). Observable keys are "accepts" (Boolean) and "values" (the exact list of five integer sums for a successful query, or null if rejected).'''


def main():
    prompts = []
    for task, spec in TASKS.items():
        for replica in range(1, 4):
            for arm, instruction in ARMS.items():
                prompts.append({"id": len(prompts) + 1, "task": task, "replica": replica, "arm": arm,
                                "prompt": f"{spec}\n\n{COMMON}\n\n{instruction}"})
    (ROOT / "prompts.json").write_text(json.dumps(prompts, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
