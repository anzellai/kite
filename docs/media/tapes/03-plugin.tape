# caption: A plugin is one shell line in kite.toml. Here rg feeds a picker.
Hide
Type 'mkdir -p ~/.config/kite && cp "$KITE_DEMO_TOML" ~/.config/kite/kite.toml && clear'
Enter
Sleep 300ms
Show
Type "cat ~/.config/kite/kite.toml"
Sleep 300ms
Enter
Sleep 2500ms
Type "kite main.go"
Sleep 300ms
Enter
Sleep 1500ms
Type ":todo"
Sleep 600ms
Enter
Sleep 2500ms
Type "cart.go"
Sleep 1000ms
Enter
Sleep 3s
Hide
Type ":qa"
Enter
Sleep 300ms
Type "clear"
Enter
