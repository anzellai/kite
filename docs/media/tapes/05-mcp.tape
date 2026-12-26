# caption: kite mcp runs the same editor headless. An agent sends keys and sees the result.
Hide
Type 'cp "$KITE_DEMO_AGENT" agent.jsonl && clear'
Enter
Sleep 300ms
Show
Type "jq -c .params.arguments agent.jsonl"
Sleep 300ms
Enter
Sleep 2s
Type "kite mcp cart.go <agent.jsonl | jq -c '.result.content[0].text|fromjson|{dirty,message}'"
Sleep 300ms
Enter
Sleep 3s
Type "git diff --stat"
Sleep 300ms
Enter
Sleep 3s
