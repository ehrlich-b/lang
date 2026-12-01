package main

import "fmt"

func main() {
	var spare [4]int
	view := append(spare[1:1], 7, 8)
	fmt.Println(spare[0], spare[1], spare[2], spare[3], view[0], view[1], len(view), cap(view))

	var full [2]int
	full[1] = 5
	grown := append(full[:], 7)
	grown[1] = 9
	fmt.Println(grown[0], grown[1], grown[2], full[0], full[1])
}

// Output: "0 7 8 0 7 8 2 3\n0 9 7 0 5\n"
