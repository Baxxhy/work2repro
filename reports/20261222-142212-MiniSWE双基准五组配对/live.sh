date;tmux ls
for a in B0 B1 D1 D2 D1R Full;do echo "$a $(find .runs -path "*/$a/done.json" |wc -l) frozen $(find .runs -path "*/$a/calls/*/result.json"|wc -l) calls $(find .score -name "$a.json"|wc -l) scored";done
grep -E 'Error|Timeout|^ERROR' method.log |tail -5;tail -3 gall.log;tail -3 method.log
