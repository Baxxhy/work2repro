"""Disable ordinary glob fallback only when nested two or more levels."""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'crates/globset/src/glob.rs'
old='return if self.opts.allow_unclosed_class == true {'
new='return if self.opts.allow_unclosed_class && self.alternates_stack.len() < 2 {'
source=p.read_text()
assert source.count(old)==1
p.write_text(source.replace(old,new))
