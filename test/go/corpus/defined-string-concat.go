package main

import "fmt"

type Word string

const prefix = "pre"
const suffix = "post"
const typed Word = "T"

func show(v any) {
	switch x := v.(type) {
	case Word:
		fmt.Println("Word", x)
	case string:
		fmt.Println("string", x)
	}
}

func main() {
	w := Word("W")
	show("a" + w)
	show(w + "b")
	show(prefix + w)
	show(w + suffix)
	show(("a" + "b") + (w))
	show((w) + (prefix + suffix))
	show("a" + typed)
	show(typed + suffix)
	show("plain" + " string")
	plain := "s"
	show("a" + plain)
}

// Output: "Word aW\nWord Wb\nWord preW\nWord Wpost\nWord abW\nWord Wprepost\nWord aT\nWord Tpost\nstring plain string\nstring as\n"
