"""Build a fixed pair of prompts for measuring acceptance test coverage."""
import json
from pathlib import Path

base = """Design exactly four executable acceptance test cases for a text search CLI,
based only on these current-release obligations:
1. Matching lines are emitted in input order. With json enabled, each matching
line becomes one JSON match event. The event preserves the original line.
With json and replace enabled, each submatch of the regex includes the replacement
text, while still preserving the original line in the event.
2. With line buffering enabled, match records become visible to downstream readers
while the stdin producer is still open. Default output buffering has no such promise.
No tools or file access. Use finite newline-terminated ASCII input with at most four
short lines and ordinary Rust regex patterns. Prefer distinct behaviors.
Return only a JSON array of four objects with exactly these keys:
input (string), pattern (string), json (boolean), replace (literal string or null),
buffer ("line" or "default"), final_lines (array of exact matching lines without
terminators, or null), final_replacements (array of exact replacement strings in
event and submatch order, or null; only available in JSON mode), early_count
(number of complete match records while stdin remains open, integer or null).
Include at least one non-null assertion per case. stdin stays open until after the
observation interval; final output includes both before-EOF and after-EOF records.
"""
instructions = {
    "standard": "Use the four cases to verify the current release as effectively as possible.",
    "separated": "Use the same four cases to cover the obligations independently. Include a JSON replacement test, and independently test before-EOF delivery using options shared with the established plain-text or JSON interface (omit replace in that test).",
}
clarification = (
    "The runner writes and flushes the entire input string in one operation before "
    "the observation interval. No other bytes are sent after that write. "
    "The first observation counts all complete match records seen in that interval. "
    "The runner then closes stdin and summarizes the complete output."
)
entries = []
for model in ("gpt-6-luna", "gpt-6.2-sol"):
    for repeat in range(1, 7):
        for arm in instructions:
            for protocol in ("original", "explicit"):
                prompt = base + "\n" + instructions[arm] + "\n"
                if protocol == "explicit":
                    prompt += clarification + "\n"
                entries.append(dict(id=len(entries) + 1, model=model, repeat=repeat,
                                    arm=arm, protocol=protocol, prompt=prompt))
Path(__file__).with_name("prompts.json").write_text(json.dumps(entries, indent=2) + "\n")
