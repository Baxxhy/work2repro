import pandas as pd,re,sys
x=pd.read_parquet(sys.argv[1])
a=x[x.arm=='agent']
t=a[a.file_path.str.contains(r'(?i)(/tests?/|/specs?/|^tests?/|[._](test|spec)\.|Tests?\.(java|kt|cs|php)$|_test\.go)')]
h=t[t.comment_author_association.isin(['MEMBER','OWNER','COLLABORATOR'])]
c=h[h.text.str.contains(r'(?i)\b(assert(?:ion)?|verify|instead|expect(?:ed)?|actually|scenario|check that|test case)\b') & h.text.str.len().between(28,550) & ~h.text.str.contains(r'(?i)\b(bot|copilot review|gemini code assist|automated review)\b')]
c=c.sort_values('comment_id').drop_duplicates('repository')
print(len(x),len(a),len(t),len(h),len(c))
for _,r in c.head(0).iterrows():print(r.repository,r.pr_number,r.comment_id,r.agent_group,r.file_path[-55:],str(r.text).replace('\n',' ')[:200])
c[["comment_id","repository","pr_number","agent_group","comment_author_association","file_path","text"]].to_json("/tmp/reqm-review-63.json",orient="records")
