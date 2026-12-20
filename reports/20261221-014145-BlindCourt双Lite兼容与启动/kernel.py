import json,sys,dataclasses
from blindcourt import *
from blindcourt.epistemic import HAS_Z3
assert HAS_Z3
spec,raw=json.load(sys.stdin)
def part(d):
 def records(key,cls):
  return [cls(**v) for v in d.get(key,[])]
 return EpistemicPartition(must_hold=records('must_hold',MustHoldClause),free_dof=records('free_dof',FreeDOF),undefined_domains=records('undefined_domains',UndefinedDomain),y_plus_witnesses=records('y_plus_witnesses',WitnessCase),y_minus_witnesses=records('y_minus_witnesses',WitnessCase))
r=ThreeValuedEpistemicKernel().filter_and_certify(BlindSpecInput(**spec),part(raw))
print(json.dumps(dataclasses.asdict(r)))
